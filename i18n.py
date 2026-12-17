"""Arayüz ve yedek-mod yanıt metinleri: Türkçe (tr) ve İngilizce (en)."""
from typing import Any

LANGS = {"tr": "Türkçe", "en": "English"}

T: dict[str, dict[str, str]] = {
    # ---------- genel ----------
    "title": {"tr": "AGÜ Sümer Kampüsü Spor Asistanı", "en": "AGÜ Sümer Campus Sports Assistant"},
    "caption": {"tr": "Hibrit Karar Destek Sistemi (RAG + Deterministik Kural Motoru + Doluluk Tahmini) • Resmi rezervasyonlar için: [booked.agu.edu.tr](https://booked.agu.edu.tr)",
                "en": "Hybrid decision support (RAG + deterministic rule engine + occupancy forecast) • Official bookings: [booked.agu.edu.tr](https://booked.agu.edu.tr)"},
    "language": {"tr": "Dil", "en": "Language"},
    # ---------- hesap ----------
    "kvkk": {"tr": "**Aydınlatma metni (KVKK):** Hesap için yalnızca AGÜ e-posta adresiniz saklanır; şifreniz geri çevrilemez biçimde özetlenerek tutulur. Adresiniz yalnızca doğrulama kodu göndermek ve giriş için kullanılır, üçüncü kişilerle paylaşılmaz ve yapay zekâ modeline gönderilmez. Sorularınız hesabınızla ilişkilendirilip kaydedilmez. Hesabınızı istediğiniz an kenar çubuğundan silebilirsiniz.",
             "en": "**Privacy notice (KVKK):** Only your AGÜ e-mail address is stored for your account; your password is kept as a one-way hash. Your address is used only to send the verification code and to sign you in. It is not shared with third parties or sent to the AI model. Your questions are not linked to your account or stored. You can delete your account at any time from the sidebar."},
    "tab_login": {"tr": "Giriş yap", "en": "Sign in"},
    "tab_register": {"tr": "Kayıt ol", "en": "Sign up"},
    "email": {"tr": "AGÜ e-posta", "en": "AGÜ e-mail"},
    "password": {"tr": "Şifre", "en": "Password"},
    "password_new": {"tr": "Şifre (en az 8 karakter, harf ve rakam)", "en": "Password (at least 8 characters, letters and digits)"},
    "password_again": {"tr": "Şifre (tekrar)", "en": "Password (again)"},
    "consent": {"tr": "Aydınlatma metnini okudum, kabul ediyorum.", "en": "I have read and accept the privacy notice."},
    "btn_login": {"tr": "Giriş yap", "en": "Sign in"},
    "btn_register": {"tr": "Kayıt ol", "en": "Sign up"},
    "verify_title": {"tr": "E-posta doğrulama", "en": "E-mail verification"},
    "verify_prompt": {"tr": "**{email}** adresine gönderilen 6 haneli kodu girin.", "en": "Enter the 6-digit code sent to **{email}**."},
    "verify_code": {"tr": "Doğrulama kodu", "en": "Verification code"},
    "btn_verify": {"tr": "Doğrula", "en": "Verify"},
    "btn_resend": {"tr": "Kodu yeniden gönder", "en": "Resend code"},
    "btn_back": {"tr": "Geri dön", "en": "Back"},
    "need_consent": {"tr": "Devam etmek için aydınlatma metnini kabul edin.", "en": "Please accept the privacy notice to continue."},
    "pw_mismatch": {"tr": "Şifreler aynı değil.", "en": "Passwords do not match."},
    "code_sent": {"tr": "Doğrulama kodu {email} adresine gönderildi. Gereksiz (spam) klasörünü de kontrol edin.",
                  "en": "A verification code was sent to {email}. Please also check your spam folder."},
    "code_send_failed": {"tr": "Doğrulama maili gönderilemedi. Biraz sonra yeniden deneyin.", "en": "The verification e-mail could not be sent. Please try again shortly."},
    "code_dev": {"tr": "Geliştirici modu (mail ayarı yok): doğrulama kodu **{code}**", "en": "Developer mode (no mail settings): verification code **{code}**"},
    "smtp_missing": {"tr": "Mail gönderimi henüz ayarlanmadı (SMTP_USER / SMTP_PASSWORD). Yöneticiye haber verin.",
                     "en": "E-mail sending is not configured yet (SMTP_USER / SMTP_PASSWORD). Please contact the administrator."},
    "unverified": {"tr": "Hesabınız henüz doğrulanmamış. Doğrulama kodu gönderiliyor.", "en": "Your account is not verified yet. Sending a verification code."},
    "signed_in_as": {"tr": "Giriş: **{email}**", "en": "Signed in: **{email}**"},
    "btn_logout": {"tr": "Çıkış yap", "en": "Sign out"},
    "delete_account": {"tr": "Hesabımı sil", "en": "Delete my account"},
    "delete_confirm": {"tr": "Hesabımın ve e-posta adresimin kalıcı olarak silinmesini istiyorum.", "en": "I want my account and e-mail address to be deleted permanently."},
    "btn_delete": {"tr": "Hesabı sil", "en": "Delete account"},
    # auth.py mesaj anahtarları
    "auth_bad_domain": {"tr": "Yalnızca @agu.edu.tr uzantılı e-posta adresiyle kayıt olunabilir.", "en": "Only @agu.edu.tr e-mail addresses can sign up."},
    "auth_pw_short": {"tr": "Şifre en az {n} karakter olmalı.", "en": "The password must be at least {n} characters."},
    "auth_pw_mix": {"tr": "Şifrede en az bir harf ve bir rakam olmalı.", "en": "The password must contain at least one letter and one digit."},
    "auth_exists": {"tr": "Bu adresle zaten bir hesap var. Giriş yapın.", "en": "An account with this address already exists. Please sign in."},
    "auth_no_user": {"tr": "Bu adresle kayıt bulunamadı.", "en": "No account was found for this address."},
    "auth_already_verified": {"tr": "Hesap zaten doğrulanmış. Giriş yapın.", "en": "The account is already verified. Please sign in."},
    "auth_wait": {"tr": "Yeni kod için {s} saniye bekleyin.", "en": "Please wait {s} seconds before requesting a new code."},
    "auth_hour_limit": {"tr": "Bu adrese son bir saatte çok fazla kod gönderildi. Daha sonra tekrar deneyin.", "en": "Too many codes were sent to this address in the last hour. Please try again later."},
    "auth_no_pending": {"tr": "Bu adres için bekleyen kod yok. Yeni kod isteyin.", "en": "There is no pending code for this address. Request a new one."},
    "auth_expired": {"tr": "Kodun süresi doldu. Yeni kod isteyin.", "en": "The code has expired. Request a new one."},
    "auth_too_many": {"tr": "Çok fazla yanlış deneme. Yeni kod isteyin.", "en": "Too many wrong attempts. Request a new code."},
    "auth_wrong_code": {"tr": "Kod yanlış. {left} deneme hakkınız kaldı.", "en": "Wrong code. {left} attempts left."},
    "auth_wrong_code_last": {"tr": "Kod yanlış. Yeni kod isteyin.", "en": "Wrong code. Request a new code."},
    "auth_bad_login": {"tr": "E-posta veya şifre hatalı.", "en": "Wrong e-mail or password."},
    "auth_locked": {"tr": "Çok fazla yanlış deneme. Yaklaşık {m} dakika sonra tekrar deneyin.", "en": "Too many wrong attempts. Try again in about {m} minutes."},
    # ---------- kenar çubuğu ----------
    "status": {"tr": "Sistem Durumu", "en": "System status"},
    "gemini_on": {"tr": "Gemini API Aktif ({model})", "en": "Gemini API active ({model})"},
    "gemini_off": {"tr": "Çevrimdışı Yedek Mod (API anahtarı bulunamadı)", "en": "Offline fallback mode (no API key found)"},
    "fc_on": {"tr": "Doluluk tahmini yüklü ({a} – {b})", "en": "Occupancy forecast loaded ({a} – {b})"},
    "fc_off": {"tr": "Doluluk tahmini yok (data/forecast.csv bulunamadı)", "en": "No occupancy forecast (data/forecast.csv not found)"},
    "samples": {"tr": "Örnek Sorular", "en": "Sample questions"},
    "info_box": {"tr": "Bu asistan yalnızca bilgilendirme amaçlıdır; resmi rezervasyon yapmaz. Doluluk değerleri tahmindir. İletişim: spor@agu.edu.tr",
                 "en": "This assistant is for information only and does not make bookings. Occupancy values are forecasts. Contact: spor@agu.edu.tr"},
    "kvkk_hint": {"tr": "KVKK: Sorularınıza ad, öğrenci numarası, telefon veya sağlık bilgisi yazmayın. API anahtarı varsa sorular Gemini'ye gönderilir.",
                  "en": "Privacy: do not include your name, student ID, phone number or health details in questions. If an API key is set, questions are sent to Gemini."},
    # ---------- sekmeler ----------
    "tab_chat": {"tr": "💬 Asistan", "en": "💬 Assistant"},
    "tab_occ": {"tr": "📊 Doluluk tahmini", "en": "📊 Occupancy forecast"},
    "tab_model": {"tr": "ℹ️ Model hakkında", "en": "ℹ️ About the model"},
    "welcome": {"tr": "Merhaba! AGÜ Sümer Kampüsü spor tesisleri, seans saatleri, kullanım kuralları ve seansların ne kadar dolu olacağı hakkında soru sorabilirsin.",
                "en": "Hi! You can ask about the AGÜ Sümer Campus sports facilities, session times, usage rules and how busy each session will be."},
    "chat_placeholder": {"tr": "Sorunuzu yazın (ör. Yarın 16:00'da halı saha dolu olur mu?)", "en": "Type your question (e.g. Will the football pitch be busy tomorrow at 16:00?)"},
    "thinking": {"tr": "Kurallar ve doluluk kontrol ediliyor...", "en": "Checking rules and occupancy..."},
    "fc_missing_help": {"tr": "Tahmin dosyası bulunamadı. `python scripts/generate.py && python scripts/train.py` çalıştırın.",
                        "en": "Forecast file not found. Run `python scripts/generate.py && python scripts/train.py`."},
    "facility": {"tr": "Tesis", "en": "Facility"},
    "day": {"tr": "Gün", "en": "Day"},
    "calendar": {"tr": "Takvim: **{p}**", "en": "Calendar: **{p}**"},
    "tour_closed": {"tr": " • Turnuva ayı: 17:30–22:00 seansları maçlar için kapalı", "en": " • Tournament month: 17:30–22:00 sessions are closed for matches"},
    "tour_month": {"tr": " • Turnuva ayı", "en": " • Tournament month"},
    "least_busy": {"tr": "En az yoğun görünen seans: **{s}**", "en": "Least busy session: **{s}**"},
    "col_session": {"tr": "Seans", "en": "Session"},
    "col_occ": {"tr": "Doluluk", "en": "Occupancy"},
    "col_note": {"tr": "Açıklama", "en": "Details"},
    "occ_help": {"tr": "Fitness: beklenen kişi / 35 kapasite. Sahalar: seansın dolu olma ihtimali.", "en": "Fitness: expected people / 35 capacity. Courts: probability that the session is booked."},
    "fit_note": {"tr": "Fitness kapasitesi {c} kişi. Aralık, gerçekleşmenin %80 ihtimalle düşmesi beklenen bölgedir.", "en": "Fitness capacity is {c} people. The range is where the actual number is expected to fall with 80% probability."},
    "shared_note": {"tr": "Basketbol ve voleybol aynı sahayı paylaşır: bir seansta yalnızca biri oynanır.", "en": "Basketball and volleyball share one court: only one of them can be played in a session."},
    "forecast_note": {"tr": "Bu bir tahmindir. Kesin müsaitlik ve rezervasyon için: booked.agu.edu.tr", "en": "This is a forecast. For actual availability and bookings: booked.agu.edu.tr"},
    # ---------- model sekmesi ----------
    "m_train": {"tr": "**Eğitim:** {a} – {b}", "en": "**Training:** {a} – {b}"},
    "m_test": {"tr": "**Test:** {a} – {b} (test haftaları eğitimde hiç görülmedi)", "en": "**Test:** {a} – {b} (test weeks were never seen in training)"},
    "m_fit": {"tr": "Fitness ortalama hata", "en": "Fitness mean error"},
    "m_people": {"tr": "{v} kişi", "en": "{v} people"},
    "m_base": {"tr": "geçmiş ortalaması {v}", "en": "historical average {v}"},
    "m_brier": {"tr": "Saha Brier skoru (düşük iyi)", "en": "Court Brier score (lower is better)"},
    "m_tour": {"tr": "Turnuva ayı, açık sahalar", "en": "Tournament month, open courts"},
    "m_tour_val": {"tr": "%{v} tahmin", "en": "{v}% forecast"},
    "m_tour_act": {"tr": "gerçekleşen %{v}", "en": "actual {v}%"},
    "m_body": {"tr": ("- **Girdiler:** tesis, seans, gün, hafta sonu, akademik takvim dönemi, turnuva ayı. Tarih ve gerçekleşen değerler girdi değildir.\n"
                      "- **Modeller:** sahalar için gradient boosting sınıflandırıcı; fitness için Poisson gradient boosting ve %10/%90 kantil modelleri.\n"
                      "- **Kurallar:** turnuva aylarında kapalı seanslar ve basketbol–voleybol ortak saha kuralı modelden değil, kural motorundan gelir.\n"
                      "- **Veri:** saatler, kapasite, ortak saha ve turnuva kuralları ekipten; dönemler AGÜ akademik takviminden. Henüz gerçek kullanım kaydı toplanmadığı için model bu kurallarla kurulan simülasyon verisiyle eğitildi; talep büyüklükleri `scripts/config.py` içinde varsayım olarak işaretlidir.\n"
                      "- **Güvenilmemesi gereken yerler:** hava durumu, bakım kapanışları ve özel etkinlikler modelde yok; ortak sahada hangi sporun oynanacağı geçmiş orana göredir."),
               "en": ("- **Inputs:** facility, session, weekday, weekend, academic calendar period, tournament month. Dates and actual outcomes are not inputs.\n"
                      "- **Models:** gradient boosting classifier for courts; Poisson gradient boosting plus 10%/90% quantile models for the fitness centre.\n"
                      "- **Rules:** closed sessions in tournament months and the shared basketball–volleyball court come from the rule engine, not the model.\n"
                      "- **Data:** opening hours, capacity, the shared court and tournament rules come from the team; terms come from the AGÜ academic calendar. No real usage records have been collected yet, so the model was trained on simulation data built from these rules; demand sizes are marked as assumptions in `scripts/config.py`.\n"
                      "- **Do not rely on it for:** weather, maintenance closures and special events, which are not in the model; which sport is played on the shared court follows the historical share.")},
    # ---------- yanıt (yedek mod) ----------
    "r_decision": {"tr": "**Karar:** {s} ({f})", "en": "**Decision:** {s} ({f})"},
    "r_violations": {"tr": "**İhlal Edilen Kurallar:**", "en": "**Rules violated:**"},
    "r_escalations": {"tr": "**Yetkili Kanal / Yönlendirme (Kapsam Dışı Konu):**", "en": "**Where to ask (out of scope for this assistant):**"},
    "r_ok": {"tr": "Girilen parametreler resmi kurallara uygundur.", "en": "Your request meets the official rules."},
    "r_kb": {"tr": "**Bilgi Tabanı Yanıtı (Çevrimdışı / Yedek RAG Eşleşmesi):**", "en": "**Knowledge base answer (offline / fallback retrieval):**"},
    "r_clauses": {"tr": "**İlgili Resmi Maddeler:**", "en": "**Relevant official articles:**"},
    "r_note": {"tr": "*Not: Bu sistem yalnızca bilgilendirme amaçlıdır; resmi rezervasyonlar için https://booked.agu.edu.tr adresini kullanın (sorular için: spor@agu.edu.tr).*",
               "en": "*Note: This system is for information only; make official bookings at https://booked.agu.edu.tr (questions: spor@agu.edu.tr).*"},
    "o_title": {"tr": "**Doluluk tahmini — {f}, {d} ({p}):**", "en": "**Occupancy forecast — {f}, {d} ({p}):**"},
    "o_head": {"tr": "**Doluluk tahmini:** {r}", "en": "**Occupancy forecast:** {r}"},
    "o_least": {"tr": "En az yoğun görünen seans: **{s}**", "en": "Least busy session: **{s}**"},
    "o_note": {"tr": "_Bu bir tahmindir; kesin müsaitlik için booked.agu.edu.tr takvimine bakın._", "en": "_This is a forecast; check the booked.agu.edu.tr calendar for actual availability._"},
    "o_unavailable": {"tr": "Doluluk tahmini şu an yüklü değil.", "en": "The occupancy forecast is not loaded right now."},
}


def t(key: str, lang: str = "tr", **kw: Any) -> str:
    entry = T[key]
    text = entry.get(lang) or entry["tr"]
    return text.format(**kw) if kw else text
