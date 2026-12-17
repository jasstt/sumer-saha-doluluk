import json
import os
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from auth import UserStore, send_code_email
from app import MODEL_CANDIDATES, create_gemini_client, load_forecaster, run_pipeline
from occupancy import DISPLAY, FACILITY_MAP, FITNESS_CAPACITY, PERIOD_TR, summarize
from rule_engine import SportsRuleEngine

ROOT = Path(__file__).parent

st.set_page_config(
    page_title="AGÜ Sümer Kampüsü Spor Asistanı",
    page_icon="🏟️",
    layout="centered",
)


def get_secret(name: str) -> str | None:
    try:
        if name in st.secrets:
            return str(st.secrets[name])
    except Exception:
        pass
    return os.getenv(name)


def get_api_key() -> str | None:
    return get_secret("GEMINI_API_KEY")


@st.cache_resource
def get_user_store() -> UserStore:
    return UserStore(get_secret("DATABASE_URL"), pepper=get_secret("AUTH_PEPPER") or "")


@st.cache_resource
def load_engine() -> SportsRuleEngine:
    return SportsRuleEngine(str(ROOT / "rules.json"))


@st.cache_resource
def get_forecaster():
    return load_forecaster()


engine = load_engine()
forecaster = get_forecaster()
api_key = get_api_key()
client = create_gemini_client(api_key)

st.title("🏟️ AGÜ Sümer Kampüsü Spor Asistanı")
st.caption(
    "Hibrit Karar Destek Sistemi (RAG + Deterministik Kural Motoru + Doluluk Tahmini) • "
    "Resmi rezervasyonlar için: [booked.agu.edu.tr](https://booked.agu.edu.tr)"
)

# ---------------- Hesap: kayıt, doğrulama, giriş ----------------
users = get_user_store()
KVKK_TEXT = (
    "**Aydınlatma metni (KVKK):** Hesap için yalnızca AGÜ e-posta adresiniz saklanır; şifreniz geri çevrilemez "
    "biçimde özetlenerek tutulur. Adresiniz yalnızca doğrulama kodu göndermek ve giriş için kullanılır, üçüncü "
    "kişilerle paylaşılmaz ve yapay zekâ modeline gönderilmez. Sorularınız hesabınızla ilişkilendirilip kaydedilmez. "
    "Hesabınızı istediğiniz an kenar çubuğundan silebilirsiniz."
)


def flash(kind: str, msg: str) -> None:
    """Mesajı bir sonraki çizime taşır (st.rerun sonrası kaybolmasın)."""
    st.session_state.setdefault("flash", []).append((kind, msg))


def deliver_code(email: str, code: str) -> bool:
    smtp_user, smtp_pw = get_secret("SMTP_USER"), get_secret("SMTP_PASSWORD")
    if smtp_user and smtp_pw:
        try:
            send_code_email(email, code, smtp_user, smtp_pw)
            flash("success", f"Doğrulama kodu {email} adresine gönderildi. Gereksiz (spam) klasörünü de kontrol edin.")
            return True
        except Exception:
            flash("error", "Doğrulama maili gönderilemedi. Biraz sonra yeniden deneyin.")
            return False
    if get_secret("AUTH_DEV_SHOW_CODE") == "1":
        flash("info", f"Geliştirici modu (mail ayarı yok): doğrulama kodu **{code}**")
        return True
    flash("error", "Mail gönderimi henüz ayarlanmadı (SMTP_USER / SMTP_PASSWORD). Yöneticiye haber verin.")
    return False


def start_verification(email: str) -> None:
    code, err = users.issue_code(email)
    if code is None:
        flash("warning", err)
    else:
        deliver_code(email, code)
    st.session_state["pending_verify"] = email


def auth_screen() -> None:
    for kind, msg in st.session_state.pop("flash", []):
        getattr(st, kind)(msg)
    pending = st.session_state.get("pending_verify")
    if pending:
        st.subheader("E-posta doğrulama")
        st.write(f"**{pending}** adresine gönderilen 6 haneli kodu girin.")
        with st.form("verify"):
            code = st.text_input("Doğrulama kodu", max_chars=6, key="verify_code")
            ok = st.form_submit_button("Doğrula", type="primary")
        if ok:
            good, err = users.verify(pending, code)
            if good:
                st.session_state.pop("pending_verify")
                st.session_state["user_email"] = pending
                st.rerun()
            else:
                st.error(err)
        c1, c2 = st.columns(2)
        if c1.button("Kodu yeniden gönder"):
            start_verification(pending)
            st.rerun()
        if c2.button("Geri dön"):
            st.session_state.pop("pending_verify")
            st.rerun()
        return

    tab_in, tab_up = st.tabs(["Giriş yap", "Kayıt ol"])
    with tab_in:
        with st.form("login"):
            email = st.text_input("AGÜ e-posta", placeholder="ad.soyad@agu.edu.tr", key="login_email")
            pw = st.text_input("Şifre", type="password", key="login_pw")
            ok = st.form_submit_button("Giriş yap", type="primary")
        if ok:
            good, err = users.login(email, pw)
            if good:
                st.session_state["user_email"] = email.strip().lower()
                st.rerun()
            elif err == "UNVERIFIED":
                flash("warning", "Hesabınız henüz doğrulanmamış. Doğrulama kodu gönderiliyor.")
                start_verification(email.strip().lower())
                st.rerun()
            else:
                st.error(err)
    with tab_up:
        with st.form("register"):
            email = st.text_input("AGÜ e-posta", placeholder="ad.soyad@agu.edu.tr", key="reg_email")
            pw = st.text_input("Şifre (en az 8 karakter, harf ve rakam)", type="password", key="reg_pw")
            pw2 = st.text_input("Şifre (tekrar)", type="password", key="reg_pw2")
            st.markdown(KVKK_TEXT)
            consent = st.checkbox("Aydınlatma metnini okudum, kabul ediyorum.", key="reg_consent")
            ok = st.form_submit_button("Kayıt ol", type="primary")
        if ok:
            if not consent:
                st.error("Devam etmek için aydınlatma metnini kabul edin.")
            elif pw != pw2:
                st.error("Şifreler aynı değil.")
            else:
                good, err = users.register(email, pw)
                if good:
                    start_verification(email.strip().lower())
                    st.rerun()
                else:
                    st.error(err)


if "user_email" not in st.session_state:
    auth_screen()
    st.stop()

with st.sidebar:
    st.caption(f"Giriş: **{st.session_state['user_email']}**")
    if st.button("Çıkış yap", width="stretch"):
        for k in ("user_email", "messages"):
            st.session_state.pop(k, None)
        st.rerun()
    with st.expander("Hesabımı sil"):
        sure = st.checkbox("Hesabımın ve e-posta adresimin kalıcı olarak silinmesini istiyorum.", key="del_ok")
        if st.button("Hesabı sil", disabled=not sure, type="primary"):
            users.delete(st.session_state["user_email"])
            for k in ("user_email", "messages"):
                st.session_state.pop(k, None)
            st.rerun()
    st.divider()
    st.subheader("Sistem Durumu")
    if client:
        st.success(f"Gemini API Aktif ({MODEL_CANDIDATES[0]})")
    else:
        st.warning("Çevrimdışı Yedek Mod (API anahtarı bulunamadı)")
    if forecaster:
        st.success(f"Doluluk tahmini yüklü ({forecaster.first} – {forecaster.last})")
    else:
        st.warning("Doluluk tahmini yok (data/forecast.csv bulunamadı)")

    st.divider()
    st.subheader("Örnek Sorular")
    sample_questions = [
        "Saat 18:00 için fitness rezervasyonu yapabilir miyim?",
        "Saat 14:30 seansına terlik ile ve havlusuz girebilir miyim?",
        "Spor salonunda yüksek sesle konuşabilir miyim?",
        "2 misafirle halı saha kiralayabilir miyim?",
        "Yarın fitness ne kadar dolu olur?",
        "15 Nisan 2027 saat 19:00'da halı saha boş mu?",
    ]
    for q in sample_questions:
        if st.button(q, width="stretch"):
            st.session_state["pending_prompt"] = q

    st.divider()
    st.info(
        "Bu asistan yalnızca bilgilendirme amaçlıdır; resmi rezervasyon yapmaz. "
        "Doluluk değerleri tahmindir. İletişim: spor@agu.edu.tr"
    )
    st.caption(
        "KVKK: Sorularınıza ad, öğrenci numarası, telefon veya sağlık bilgisi yazmayın. "
        "API anahtarı varsa sorular Gemini'ye gönderilir."
    )

tab_chat, tab_occ, tab_model = st.tabs(["💬 Asistan", "📊 Doluluk tahmini", "ℹ️ Model hakkında"])

# ---------------- Chat ----------------
with tab_chat:
    if "messages" not in st.session_state:
        st.session_state.messages = [
            {
                "role": "assistant",
                "content": (
                    "Merhaba! AGÜ Sümer Kampüsü spor tesisleri, seans saatleri, kullanım kuralları "
                    "ve seansların ne kadar dolu olacağı hakkında soru sorabilirsin."
                ),
            }
        ]

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

prompt = st.chat_input("Sorunuzu yazın (ör. Yarın 16:00'da halı saha dolu olur mu?)")
if not prompt and "pending_prompt" in st.session_state:
    prompt = st.session_state.pop("pending_prompt")

if prompt:
    with tab_chat:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Kurallar ve doluluk kontrol ediliyor..."):
                reply = run_pipeline(prompt, engine, client=client, forecaster=forecaster)
            st.markdown(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})

# ---------------- Occupancy ----------------
with tab_occ:
    if not forecaster:
        st.warning("Tahmin dosyası bulunamadı. `python scripts/generate.py && python scripts/train.py` çalıştırın.")
    else:
        keys = list(FACILITY_MAP)
        col1, col2 = st.columns(2)
        fac_key = col1.selectbox("Tesis", keys, format_func=lambda k: DISPLAY[FACILITY_MAP[k]])
        lo, hi = date.fromisoformat(forecaster.first), date.fromisoformat(forecaster.last)
        default = min(max(date.today(), lo), hi)
        day = col2.date_input("Gün", value=default, min_value=lo, max_value=hi, format="DD.MM.YYYY")
        rows = forecaster.day(fac_key, day.isoformat())
        fac = FACILITY_MAP[fac_key]
        r0 = rows[0]
        info = f"Takvim: **{PERIOD_TR[r0['period']]}**"
        if any(r["closed"] for r in rows):
            info += " • Turnuva ayı: 17:30–22:00 seansları maçlar için kapalı"
        elif r0["tournament"]:
            info += " • Turnuva ayı"
        st.markdown(info)

        table = []
        for r in rows:
            s = summarize(fac, r)
            table.append({
                "Seans": r["slot"],
                "Doluluk": None if s["closed"] else s["share"],
                "Açıklama": s["text"],
            })
        open_rows = [t for t in table if t["Doluluk"] is not None]
        if open_rows:
            best = min(open_rows, key=lambda t: t["Doluluk"])["Seans"]
            st.success(f"En az yoğun görünen seans: **{best}**")
        st.dataframe(
            pd.DataFrame(table),
            hide_index=True,
            width="stretch",
            column_config={
                "Doluluk": st.column_config.ProgressColumn(
                    "Doluluk", min_value=0.0, max_value=1.0, format="percent",
                    help="Fitness: beklenen kişi / 35 kapasite. Sahalar: seansın dolu olma ihtimali.",
                ),
            },
        )
        if fac == "fitness":
            st.caption(f"Fitness kapasitesi {FITNESS_CAPACITY} kişi. Aralık, gerçekleşmenin %80 ihtimalle düşmesi beklenen bölgedir.")
        if fac == "basvol":
            st.caption("Basketbol ve voleybol aynı sahayı paylaşır: bir seansta yalnızca biri oynanır.")
        st.caption("Bu bir tahmindir. Kesin müsaitlik ve rezervasyon için: booked.agu.edu.tr")

# ---------------- Model ----------------
with tab_model:
    res_path = ROOT / "data" / "results.json"
    if res_path.exists():
        res = json.loads(res_path.read_text(encoding="utf-8"))
        st.markdown(
            f"**Eğitim:** {res['split']['train'][0]} – {res['split']['train'][1]}  \n"
            f"**Test:** {res['split']['test'][0]} – {res['split']['test'][1]} (test haftaları eğitimde hiç görülmedi)"
        )
        c1, c2, c3 = st.columns(3)
        c1.metric("Fitness ortalama hata", f"{res['fitness']['model_mae']:.1f} kişi",
                  f"geçmiş ortalaması {res['fitness']['baseline_mae']:.1f}", delta_color="off")
        c2.metric("Saha Brier skoru (düşük iyi)", f"{res['courts']['model']['brier']:.3f}",
                  f"geçmiş ortalaması {res['courts']['baseline']['brier']:.3f}", delta_color="off")
        tw = res["courts"]["tournament_weeks"]
        c3.metric("Turnuva ayı, açık sahalar", f"%{round(tw['model_mean_p'] * 100)} tahmin",
                  f"gerçekleşen %{round(tw['actual_rate'] * 100)}", delta_color="off")
    st.markdown(
        "- **Girdiler:** tesis, seans, gün, hafta sonu, akademik takvim dönemi, turnuva ayı. Tarih ve gerçekleşen değerler girdi değildir.\n"
        "- **Modeller:** sahalar için gradient boosting sınıflandırıcı; fitness için Poisson gradient boosting ve %10/%90 kantil modelleri.\n"
        "- **Kurallar:** turnuva aylarında kapalı seanslar ve basketbol–voleybol ortak saha kuralı modelden değil, kural motorundan gelir.\n"
        "- **Veri:** saatler, kapasite, ortak saha ve turnuva kuralları ekipten; dönemler AGÜ akademik takviminden. "
        "Henüz gerçek kullanım kaydı toplanmadığı için model bu kurallarla kurulan simülasyon verisiyle eğitildi; "
        "talep büyüklükleri `scripts/config.py` içinde varsayım olarak işaretlidir.\n"
        "- **Güvenilmemesi gereken yerler:** hava durumu, bakım kapanışları ve özel etkinlikler modelde yok; ortak sahada hangi sporun oynanacağı geçmiş orana göredir."
    )
