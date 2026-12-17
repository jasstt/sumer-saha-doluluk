"""AGÜ e-postası + şifre ile hesap, e-posta doğrulama kodu ve giriş.

Akış:
  1. Kayıt: öğrenci @agu.edu.tr adresi ve şifre girer -> hesap "doğrulanmamış" olarak açılır,
     6 haneli doğrulama kodu e-postayla gönderilir.
  2. Doğrulama: kod girilince hesap doğrulanır.
  3. Giriş: yalnızca doğrulanmış hesaplar e-posta + şifreyle girebilir.

Veritabanı: DATABASE_URL (ör. Supabase Postgres) verilirse oraya, verilmezse yerel users.db (SQLite) dosyasına yazar.
Saklanan kişisel veri yalnızca e-posta adresidir. Şifre ve kod düz metin olarak saklanmaz:
şifre scrypt ile tuzlanıp özetlenir, kod yalnızca özet olarak tutulur.
"""
import hashlib
import hmac
import re
import secrets
import smtplib
import time
from email.message import EmailMessage
from typing import Optional

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

ALLOWED_DOMAIN = "agu.edu.tr"          # alt alan adları da kabul edilir (ör. ogr.agu.edu.tr)
MIN_PASSWORD_LEN = 8                   # en az 8 karakter
CODE_TTL_SECONDS = 10 * 60             # doğrulama kodu 10 dakika geçerli
MAX_CODE_ATTEMPTS = 5                  # bir kod için en fazla 5 yanlış deneme
RESEND_COOLDOWN_SECONDS = 60           # aynı adrese 60 saniyede en fazla bir kod
MAX_CODES_PER_HOUR = 5                 # aynı adrese saatte en fazla 5 kod
MAX_FAILED_LOGINS = 5                  # 5 yanlış şifreden sonra hesap 15 dakika kilitlenir
LOCK_SECONDS = 15 * 60

_EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@([a-z0-9-]+\.)*" + re.escape(ALLOWED_DOMAIN) + r"$")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    email VARCHAR(254) PRIMARY KEY,
    pw_hash TEXT NOT NULL,
    verified INTEGER NOT NULL DEFAULT 0,
    created_at BIGINT NOT NULL,
    code_hash TEXT,
    code_expires BIGINT,
    code_attempts INTEGER NOT NULL DEFAULT 0,
    code_sent_at BIGINT,
    codes_hour_start BIGINT,
    codes_sent_hour INTEGER NOT NULL DEFAULT 0,
    failed_logins INTEGER NOT NULL DEFAULT 0,
    locked_until BIGINT
)
"""


def normalize_email(raw: str) -> str:
    return (raw or "").strip().lower()


def is_agu_email(email: str) -> bool:
    return bool(_EMAIL_RE.match(normalize_email(email)))


def password_problem(pw: str) -> Optional[str]:
    if len(pw or "") < MIN_PASSWORD_LEN:
        return f"Şifre en az {MIN_PASSWORD_LEN} karakter olmalı."
    if not (re.search(r"[A-Za-zÇĞİÖŞÜçğıöşü]", pw) and re.search(r"\d", pw)):
        return "Şifrede en az bir harf ve bir rakam olmalı."
    return None


def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${h.hex()}"


def check_password(pw: str, stored: str) -> bool:
    try:
        _, salt_hex, h_hex = stored.split("$")
        h = hashlib.scrypt((pw or "").encode(), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1, dklen=32)
        return hmac.compare_digest(h.hex(), h_hex)
    except ValueError:
        return False


class UserStore:
    def __init__(self, database_url: Optional[str] = None, pepper: str = "") -> None:
        url = database_url or "sqlite:///users.db"
        # Postgres adreslerini psycopg (3) sürücüsüne yönlendir; Python 3.14'te psycopg2 yok
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                url = "postgresql+psycopg://" + url[len(prefix):]
        self.engine: Engine = create_engine(url, pool_pre_ping=True)
        self.pepper = pepper
        with self.engine.begin() as c:
            c.execute(text(SCHEMA))

    # --- helpers ---
    def _code_hash(self, email: str, code: str) -> str:
        return hashlib.sha256(f"{self.pepper}:{email}:{code}".encode()).hexdigest()

    def _get(self, c, email: str):
        return c.execute(text("SELECT * FROM users WHERE email = :e"), {"e": email}).mappings().first()

    # --- registration ---
    def register(self, email: str, password: str, now: Optional[int] = None) -> tuple[bool, str]:
        """Hesap açar (ya da doğrulanmamış hesabın şifresini yeniler). Kod göndermez; issue_code ayrı çağrılır."""
        now = now or int(time.time())
        email = normalize_email(email)
        if not is_agu_email(email):
            return False, "Yalnızca @agu.edu.tr uzantılı e-posta adresiyle kayıt olunabilir."
        problem = password_problem(password)
        if problem:
            return False, problem
        with self.engine.begin() as c:
            u = self._get(c, email)
            if u and u["verified"]:
                return False, "Bu adresle zaten bir hesap var. Giriş yapın."
            if u:
                c.execute(text("UPDATE users SET pw_hash = :p WHERE email = :e"),
                          {"p": hash_password(password), "e": email})
            else:
                c.execute(text("INSERT INTO users (email, pw_hash, verified, created_at) VALUES (:e, :p, 0, :t)"),
                          {"e": email, "p": hash_password(password), "t": now})
        return True, ""

    def issue_code(self, email: str, now: Optional[int] = None) -> tuple[Optional[str], str]:
        """Yeni doğrulama kodu üretir ve özetini kaydeder. Kodu döndürür (mail ile gönderilmesi için)."""
        now = now or int(time.time())
        email = normalize_email(email)
        with self.engine.begin() as c:
            u = self._get(c, email)
            if not u:
                return None, "Bu adresle kayıt bulunamadı."
            if u["verified"]:
                return None, "Hesap zaten doğrulanmış. Giriş yapın."
            if u["code_sent_at"] and now - u["code_sent_at"] < RESEND_COOLDOWN_SECONDS:
                return None, f"Yeni kod için {RESEND_COOLDOWN_SECONDS - (now - u['code_sent_at'])} saniye bekleyin."
            hour_start, sent = u["codes_hour_start"], u["codes_sent_hour"]
            if not hour_start or now - hour_start >= 3600:
                hour_start, sent = now, 0
            if sent >= MAX_CODES_PER_HOUR:
                return None, "Bu adrese son bir saatte çok fazla kod gönderildi. Daha sonra tekrar deneyin."
            code = f"{secrets.randbelow(1_000_000):06d}"
            c.execute(text("""UPDATE users SET code_hash = :h, code_expires = :x, code_attempts = 0,
                              code_sent_at = :t, codes_hour_start = :hs, codes_sent_hour = :n WHERE email = :e"""),
                      {"h": self._code_hash(email, code), "x": now + CODE_TTL_SECONDS, "t": now,
                       "hs": hour_start, "n": sent + 1, "e": email})
        return code, ""

    def verify(self, email: str, code: str, now: Optional[int] = None) -> tuple[bool, str]:
        now = now or int(time.time())
        email = normalize_email(email)
        with self.engine.begin() as c:
            u = self._get(c, email)
            if not u or not u["code_hash"]:
                return False, "Bu adres için bekleyen kod yok. Yeni kod isteyin."
            if now > u["code_expires"]:
                c.execute(text("UPDATE users SET code_hash = NULL WHERE email = :e"), {"e": email})
                return False, "Kodun süresi doldu. Yeni kod isteyin."
            if u["code_attempts"] >= MAX_CODE_ATTEMPTS:
                c.execute(text("UPDATE users SET code_hash = NULL WHERE email = :e"), {"e": email})
                return False, "Çok fazla yanlış deneme. Yeni kod isteyin."
            if hmac.compare_digest(u["code_hash"], self._code_hash(email, (code or "").strip())):
                c.execute(text("UPDATE users SET verified = 1, code_hash = NULL, code_attempts = 0 WHERE email = :e"),
                          {"e": email})
                return True, ""
            attempts = u["code_attempts"] + 1
            c.execute(text("UPDATE users SET code_attempts = :a WHERE email = :e"), {"a": attempts, "e": email})
            left = MAX_CODE_ATTEMPTS - attempts
            return False, (f"Kod yanlış. {left} deneme hakkınız kaldı." if left > 0 else "Kod yanlış. Yeni kod isteyin.")

    # --- login ---
    def login(self, email: str, password: str, now: Optional[int] = None) -> tuple[bool, str]:
        now = now or int(time.time())
        email = normalize_email(email)
        with self.engine.begin() as c:
            u = self._get(c, email)
            if not u:
                return False, "E-posta veya şifre hatalı."
            if u["locked_until"] and now < u["locked_until"]:
                mins = (u["locked_until"] - now) // 60 + 1
                return False, f"Çok fazla yanlış deneme. Yaklaşık {mins} dakika sonra tekrar deneyin."
            if not check_password(password, u["pw_hash"]):
                fails = u["failed_logins"] + 1
                lock = now + LOCK_SECONDS if fails >= MAX_FAILED_LOGINS else None
                c.execute(text("UPDATE users SET failed_logins = :f, locked_until = :l WHERE email = :e"),
                          {"f": 0 if lock else fails, "l": lock, "e": email})
                return False, "E-posta veya şifre hatalı."
            c.execute(text("UPDATE users SET failed_logins = 0, locked_until = NULL WHERE email = :e"), {"e": email})
            if not u["verified"]:
                return False, "UNVERIFIED"
        return True, ""

    def delete(self, email: str) -> None:
        with self.engine.begin() as c:
            c.execute(text("DELETE FROM users WHERE email = :e"), {"e": normalize_email(email)})


def send_code_email(to_email: str, code: str, smtp_user: str, smtp_password: str,
                    sender_name: str = "AGÜ Spor Asistanı",
                    host: str = "smtp.gmail.com", port: int = 465) -> None:
    msg = EmailMessage()
    msg["Subject"] = f"Doğrulama kodunuz: {code}"
    msg["From"] = f"{sender_name} <{smtp_user}>"
    msg["To"] = to_email
    msg.set_content(
        f"Merhaba,\n\nAGÜ Sümer Kampüsü Spor Asistanı hesabınızın doğrulama kodu: {code}\n\n"
        f"Kod {CODE_TTL_SECONDS // 60} dakika geçerlidir. Bu kaydı siz yapmadıysanız bu e-postayı yok sayın.\n"
    )
    with smtplib.SMTP_SSL(host, port, timeout=15) as s:
        s.login(smtp_user, smtp_password)
        s.send_message(msg)
