import json
import os
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from app import MODEL_CANDIDATES, create_gemini_client, load_forecaster, run_pipeline
from auth import UserStore, normalize_email, send_code_email
from i18n import LANGS, t
from occupancy import DISPLAY_L, FACILITY_MAP, FITNESS_CAPACITY, PERIOD_L, summarize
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
client = create_gemini_client(get_secret("GEMINI_API_KEY"))
users = get_user_store()

# ---------------- Dil / Language ----------------
with st.sidebar:
    L = st.radio("Dil / Language", list(LANGS), format_func=LANGS.get, horizontal=True, key="lang")

st.title("🏟️ " + t("title", L))
st.caption(t("caption", L))

SAMPLES = {
    "tr": [
        "Saat 18:00 için fitness rezervasyonu yapabilir miyim?",
        "Saat 14:30 seansına terlik ile ve havlusuz girebilir miyim?",
        "Spor salonunda yüksek sesle konuşabilir miyim?",
        "2 misafirle halı saha kiralayabilir miyim?",
        "Yarın fitness ne kadar dolu olur?",
        "15 Nisan 2027 saat 19:00'da halı saha boş mu?",
    ],
    "en": [
        "Can I book the fitness centre at 18:00?",
        "Can I join the 14:30 session in slippers and without a towel?",
        "Can I talk loudly in the gym?",
        "Can I rent the football pitch with 2 guests?",
        "How busy will the fitness centre be tomorrow?",
        "Is the football pitch free on 15 April 2027 at 19:00?",
    ],
}


# ---------------- Hesap: kayıt, doğrulama, giriş ----------------
def msg(m) -> str:
    key, kw = m
    return t(key, L, **kw)


def flash(kind: str, text: str) -> None:
    """Mesajı bir sonraki çizime taşır (st.rerun sonrası kaybolmasın)."""
    st.session_state.setdefault("flash", []).append((kind, text))


def deliver_code(email: str, code: str) -> None:
    smtp_user, smtp_pw = get_secret("SMTP_USER"), get_secret("SMTP_PASSWORD")
    if smtp_user and smtp_pw:
        try:
            send_code_email(email, code, smtp_user, smtp_pw.replace(" ", ""))
            flash("success", t("code_sent", L, email=email))
        except Exception:
            flash("error", t("code_send_failed", L))
    elif get_secret("AUTH_DEV_SHOW_CODE") == "1":
        flash("info", t("code_dev", L, code=code))
    else:
        flash("error", t("smtp_missing", L))


def start_verification(email: str) -> None:
    code, err = users.issue_code(email)
    if code is None:
        flash("warning", msg(err))
    else:
        deliver_code(email, code)
    st.session_state["pending_verify"] = email


def auth_screen() -> None:
    for kind, text in st.session_state.pop("flash", []):
        getattr(st, kind)(text)
    pending = st.session_state.get("pending_verify")
    if pending:
        st.subheader(t("verify_title", L))
        st.write(t("verify_prompt", L, email=pending))
        with st.form("verify"):
            code = st.text_input(t("verify_code", L), max_chars=6, key="verify_code")
            ok = st.form_submit_button(t("btn_verify", L), type="primary")
        if ok:
            good, err = users.verify(pending, code)
            if good:
                st.session_state.pop("pending_verify")
                st.session_state["user_email"] = pending
                st.rerun()
            else:
                st.error(msg(err))
        c1, c2 = st.columns(2)
        if c1.button(t("btn_resend", L)):
            start_verification(pending)
            st.rerun()
        if c2.button(t("btn_back", L)):
            st.session_state.pop("pending_verify")
            st.rerun()
        return

    tab_in, tab_up = st.tabs([t("tab_login", L), t("tab_register", L)])
    with tab_in:
        with st.form("login"):
            email = st.text_input(t("email", L), placeholder="ad.soyad@agu.edu.tr", key="login_email")
            pw = st.text_input(t("password", L), type="password", key="login_pw")
            ok = st.form_submit_button(t("btn_login", L), type="primary")
        if ok:
            good, err = users.login(email, pw)
            if good:
                st.session_state["user_email"] = normalize_email(email)
                st.rerun()
            elif err[0] == "UNVERIFIED":
                flash("warning", t("unverified", L))
                start_verification(normalize_email(email))
                st.rerun()
            else:
                st.error(msg(err))
    with tab_up:
        with st.form("register"):
            email = st.text_input(t("email", L), placeholder="ad.soyad@agu.edu.tr", key="reg_email")
            pw = st.text_input(t("password_new", L), type="password", key="reg_pw")
            pw2 = st.text_input(t("password_again", L), type="password", key="reg_pw2")
            st.markdown(t("kvkk", L))
            consent = st.checkbox(t("consent", L), key="reg_consent")
            ok = st.form_submit_button(t("btn_register", L), type="primary")
        if ok:
            if not consent:
                st.error(t("need_consent", L))
            elif pw != pw2:
                st.error(t("pw_mismatch", L))
            else:
                good, err = users.register(email, pw)
                if good:
                    start_verification(normalize_email(email))
                    st.rerun()
                else:
                    st.error(msg(err))


if "user_email" not in st.session_state:
    auth_screen()
    st.stop()

# ---------------- Kenar çubuğu ----------------
with st.sidebar:
    st.caption(t("signed_in_as", L, email=st.session_state["user_email"]))
    if st.button(t("btn_logout", L), width="stretch"):
        for k in ("user_email", "messages"):
            st.session_state.pop(k, None)
        st.rerun()
    with st.expander(t("delete_account", L)):
        sure = st.checkbox(t("delete_confirm", L), key="del_ok")
        if st.button(t("btn_delete", L), disabled=not sure, type="primary"):
            users.delete(st.session_state["user_email"])
            for k in ("user_email", "messages"):
                st.session_state.pop(k, None)
            st.rerun()
    st.divider()
    st.subheader(t("status", L))
    if client:
        st.success(t("gemini_on", L, model=MODEL_CANDIDATES[0]))
    else:
        st.warning(t("gemini_off", L))
    if forecaster:
        st.success(t("fc_on", L, a=forecaster.first, b=forecaster.last))
    else:
        st.warning(t("fc_off", L))
    st.divider()
    st.subheader(t("samples", L))
    for q in SAMPLES[L]:
        if st.button(q, width="stretch"):
            st.session_state["pending_prompt"] = q
    st.divider()
    st.info(t("info_box", L))
    st.caption(t("kvkk_hint", L))

tab_chat, tab_occ, tab_model = st.tabs([t("tab_chat", L), t("tab_occ", L), t("tab_model", L)])

# ---------------- Asistan ----------------
with tab_chat:
    if "messages" not in st.session_state:
        st.session_state.messages = []
    with st.chat_message("assistant"):
        st.markdown(t("welcome", L))
    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])

prompt = st.chat_input(t("chat_placeholder", L))
if not prompt and "pending_prompt" in st.session_state:
    prompt = st.session_state.pop("pending_prompt")

if prompt:
    with tab_chat:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner(t("thinking", L)):
                reply = run_pipeline(prompt, engine, client=client, forecaster=forecaster, lang=L)
            st.markdown(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})

# ---------------- Doluluk tahmini ----------------
with tab_occ:
    if not forecaster:
        st.warning(t("fc_missing_help", L))
    else:
        keys = list(FACILITY_MAP)
        col1, col2 = st.columns(2)
        fac_key = col1.selectbox(t("facility", L), keys, format_func=lambda k: DISPLAY_L[L][FACILITY_MAP[k]])
        lo, hi = date.fromisoformat(forecaster.first), date.fromisoformat(forecaster.last)
        default = min(max(date.today(), lo), hi)
        day = col2.date_input(t("day", L), value=default, min_value=lo, max_value=hi, format="DD.MM.YYYY")
        rows = forecaster.day(fac_key, day.isoformat())
        fac = FACILITY_MAP[fac_key]
        r0 = rows[0]
        info = t("calendar", L, p=PERIOD_L[L][r0["period"]])
        if any(r["closed"] for r in rows):
            info += t("tour_closed", L)
        elif r0["tournament"]:
            info += t("tour_month", L)
        st.markdown(info)

        c_s, c_o, c_n = t("col_session", L), t("col_occ", L), t("col_note", L)
        table = []
        for r in rows:
            s = summarize(fac, r, L)
            table.append({c_s: r["slot"], c_o: None if s["closed"] else s["share"], c_n: s["text"]})
        open_rows = [x for x in table if x[c_o] is not None]
        if open_rows:
            st.success(t("least_busy", L, s=min(open_rows, key=lambda x: x[c_o])[c_s]))
        st.dataframe(
            pd.DataFrame(table),
            hide_index=True,
            width="stretch",
            column_config={
                c_o: st.column_config.ProgressColumn(c_o, min_value=0.0, max_value=1.0, format="percent",
                                                     help=t("occ_help", L)),
            },
        )
        if fac == "fitness":
            st.caption(t("fit_note", L, c=FITNESS_CAPACITY))
        if fac == "basvol":
            st.caption(t("shared_note", L))
        st.caption(t("forecast_note", L))

# ---------------- Model ----------------
with tab_model:
    res_path = ROOT / "data" / "results.json"
    if res_path.exists():
        res = json.loads(res_path.read_text(encoding="utf-8"))
        st.markdown(t("m_train", L, a=res["split"]["train"][0], b=res["split"]["train"][1]) + "  \n" +
                    t("m_test", L, a=res["split"]["test"][0], b=res["split"]["test"][1]))
        c1, c2, c3 = st.columns(3)
        c1.metric(t("m_fit", L), t("m_people", L, v=f"{res['fitness']['model_mae']:.1f}"),
                  t("m_base", L, v=f"{res['fitness']['baseline_mae']:.1f}"), delta_color="off")
        c2.metric(t("m_brier", L), f"{res['courts']['model']['brier']:.3f}",
                  t("m_base", L, v=f"{res['courts']['baseline']['brier']:.3f}"), delta_color="off")
        tw = res["courts"]["tournament_weeks"]
        c3.metric(t("m_tour", L), t("m_tour_val", L, v=round(tw["model_mean_p"] * 100)),
                  t("m_tour_act", L, v=round(tw["actual_rate"] * 100)), delta_color="off")
    st.markdown(t("m_body", L))
