from __future__ import annotations

import hashlib
import json
import os
from typing import Dict, Optional, Tuple, List

import requests
import streamlit as st
import streamlit.components.v1 as components

from data import BUDGET, CONSTRUCTORS, DRIVERS, LANGUAGES
from scoring import TeamResult, evaluate_team
from translations import t

st.set_page_config(
    page_title="Rate My F1 Team",
    page_icon="🏎️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

CSS = """
<style>
:root {
  --bg: #08090c;
  --card: #12141a;
  --text: #f3f5f9;
  --muted: #abb1c0;
  --line: rgba(255,255,255,0.08);
  --accent: #ff2e63;
  --accent2: #00d1ff;
  --success: #18d58b;
  --warn: #ffb020;
}
html, body, [data-testid="stAppViewContainer"] {
  background: radial-gradient(circle at top, #141826, #08090c 50%);
  color: var(--text);
}
[data-testid="stHeader"] {background: transparent;}
.block-container {padding-top: 0.9rem; padding-bottom: 2rem; max-width: 1120px;}
.hero {
  background: linear-gradient(135deg, rgba(255,46,99,.18), rgba(0,209,255,.14));
  border: 1px solid var(--line);
  border-radius: 22px;
  padding: 1.15rem 1.05rem;
  box-shadow: 0 20px 60px rgba(0,0,0,.25);
}
.hero h1 {margin:0; font-size: clamp(2rem, 4vw, 3.1rem); line-height: 1.05;}
.hero p {margin:.5rem 0 0; color: var(--muted); font-size: 1rem;}
.kicker {color: var(--muted); text-transform: uppercase; font-size:.74rem; letter-spacing:.08em;}
.card {
  background: rgba(18,20,26,.92);
  border: 1px solid var(--line);
  border-radius: 18px;
  padding: 1rem;
  box-shadow: 0 16px 40px rgba(0,0,0,.15);
}
.section-title {font-size:1.03rem; font-weight:700; margin-bottom:.55rem;}
.soft {color: var(--muted);}
.metric-shell {
  background: linear-gradient(180deg, rgba(255,255,255,.03), rgba(255,255,255,.01));
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: .82rem;
  height: 100%;
}
.metric-label {font-size:.82rem; color:var(--muted); margin-bottom:.35rem;}
.metric-val {font-size:1.33rem; font-weight:800;}
.verdict-chip {
  display:inline-block; padding:.38rem .7rem; border-radius:999px; font-size:.86rem; font-weight:800;
  background: linear-gradient(90deg, rgba(255,46,99,.18), rgba(0,209,255,.15)); border:1px solid var(--line);
}
.small-pill {
  display:inline-block; padding:.25rem .55rem; border-radius:999px; background:#11141d; border:1px solid var(--line);
  margin-right:.35rem; margin-bottom:.35rem; font-size:.78rem;
}
.lock-card {
  background: linear-gradient(145deg, rgba(255,255,255,.05), rgba(255,255,255,.02));
  border: 1px dashed rgba(255,255,255,.14);
  border-radius: 16px;
  padding: 0.95rem;
}
.notice {
  border:1px solid rgba(255,255,255,.12);
  border-radius: 14px;
  padding: .75rem .85rem;
  background: rgba(255,255,255,.03);
}
.stButton > button {
  width:100%; border-radius: 14px; border: 0; font-weight: 800; min-height: 2.9rem;
  background: linear-gradient(90deg, #ff2e63, #ff5b4f);
  color:white;
}
.secondary-btn button {
  background: linear-gradient(90deg, #141826, #141826) !important;
  border:1px solid var(--line) !important;
}
.footer-note {font-size:.83rem; color:var(--muted); text-align:center; margin-top:1rem;}
@media (max-width: 768px) {
  .block-container {padding-top:.65rem; padding-left:.75rem; padding-right:.75rem;}
  .hero {padding: 0.95rem .85rem; border-radius: 16px;}
  .card {padding: .9rem; border-radius: 16px;}
}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


PADDLE_API_VERSION = "2025-10-01"


def get_secret(name: str, default: str = "") -> str:
    try:
        if name in st.secrets:
            return str(st.secrets[name])
    except Exception:
        pass
    return os.getenv(name, default)


def paddle_env() -> str:
    value = get_secret("PADDLE_ENV", "sandbox").strip().lower()
    return "production" if value in {"prod", "production", "live"} else "sandbox"


def paddle_api_base() -> str:
    return "https://api.paddle.com" if paddle_env() == "production" else "https://sandbox-api.paddle.com"


def paddle_headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {get_secret('PADDLE_API_KEY')}",
        "Content-Type": "application/json",
        "Paddle-Version": PADDLE_API_VERSION,
    }


@st.cache_data(show_spinner=False)
def driver_map() -> Dict[str, dict]:
    return {d["name"]: d for d in DRIVERS}


@st.cache_data(show_spinner=False)
def constructor_map() -> Dict[str, dict]:
    return {c["name"]: c for c in CONSTRUCTORS}


def ensure_state() -> None:
    st.session_state.setdefault("language", "English")
    st.session_state.setdefault("premium", False)
    st.session_state.setdefault("email", "")
    st.session_state.setdefault("last_report_id", None)


def get_lang_code() -> str:
    return LANGUAGES.get(st.session_state.get("language", "English"), "en")


def default_team() -> tuple[list[str], list[str]]:
    return [
        "Max Verstappen",
        "Alex Albon",
        "Yuki Tsunoda",
        "Esteban Ocon",
        "Gabriel Bortoleto",
    ], ["McLaren", "Williams"]


def stable_report_id(drivers: list[str], constructors: list[str], planned_transfers: int, free_transfers: int, chip: str) -> str:
    payload = {
        "drivers": sorted(drivers),
        "constructors": sorted(constructors),
        "planned_transfers": planned_transfers,
        "free_transfers": free_transfers,
        "chip": chip,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def render_metric(label: str, value: str):
    st.markdown(
        f"<div class='metric-shell'><div class='metric-label'>{label}</div><div class='metric-val'>{value}</div></div>",
        unsafe_allow_html=True,
    )


def verdict_tone(score: int) -> str:
    if score >= 84:
        return "You are live to spike a week, not just survive it."
    if score >= 76:
        return "This is good, but a little too obvious."
    if score >= 68:
        return "Usable, but not scary."
    if score >= 58:
        return "You are spending like a contender and projecting like a grinder."
    return "This team needs surgery, not polish."


def free_fun_snack(result: TeamResult) -> tuple[str, str]:
    # A punchy line + a playful label to make free users share.
    if result.overall_score >= 84:
        return "You are the friend everyone hates playing against.", "Menace"
    if result.overall_score >= 76:
        return "Good team. Now find one leverage move and stop being polite.", "Try-hard"
    if result.overall_score >= 68:
        return "This is fine… which is why it won’t jump the field.", "Grinder"
    if result.overall_score >= 58:
        return "You’re paying premium for vibes. Cut one comfort pick.", "Overpay"
    return "This team is cooked. Post it anyway for content.", "Roast me"


def pick_boards(drivers: list[dict], constructors: list[dict]) -> dict[str, dict]:
    # Simple boards that feel useful + shareable for free.
    def value_score(x: dict) -> float:
        return (x["form"] * 0.6 + x["ceiling"] * 0.4) / max(x["price"], 1)

    def upside_score(x: dict) -> float:
        return x["ceiling"] - x["risk"] * 0.2

    all_items = drivers + constructors
    return {
        "Best value": max(all_items, key=value_score),
        "Highest upside": max(all_items, key=upside_score),
        "Contrarian": min(all_items, key=lambda x: x.get("ownership", 50)),
    }


def configured_for_paddle() -> bool:
    # Subscriptions require these.
    return bool(
        get_secret("PADDLE_CLIENT_TOKEN")
        and get_secret("PADDLE_API_KEY")
        and get_secret("PADDLE_SUBSCRIPTION_PRICE_ID")
        and get_secret("APP_BASE_URL")
    )


@st.cache_data(show_spinner=False, ttl=90)
def paddle_find_customer_id(email: str) -> Optional[str]:
    if not email:
        return None
    resp = requests.get(
        f"{paddle_api_base()}/customers",
        headers=paddle_headers(),
        params={"email": email},
        timeout=20,
    )
    resp.raise_for_status()
    data = resp.json().get("data", [])
    if not data:
        return None
    return data[0].get("id")


@st.cache_data(show_spinner=False, ttl=90)
def paddle_list_subscriptions(customer_id: str) -> list[dict]:
    if not customer_id:
        return []
    resp = requests.get(
        f"{paddle_api_base()}/subscriptions",
        headers=paddle_headers(),
        params={"customer_id": customer_id},
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json().get("data", [])


def has_premium_subscription(email: str) -> tuple[bool, str, list[dict]]:
    if not configured_for_paddle():
        return False, "Paddle not configured", []
    try:
        customer_id = paddle_find_customer_id(email)
        if not customer_id:
            return False, "No Paddle customer found for this email.", []
        subs = paddle_list_subscriptions(customer_id)
        if not subs:
            return False, "No subscription found for this email.", []

        target_price = get_secret("PADDLE_SUBSCRIPTION_PRICE_ID")
        allowed_status = {"active", "trialing", "paused"}
        for sub in subs:
            status = str(sub.get("status", "")).lower()
            if status not in allowed_status:
                continue
            # Check if the subscription includes the premium price.
            items = sub.get("items") or []
            if any((item.get("price", {}) or {}).get("id") == target_price for item in items):
                return True, f"Premium subscription ({status}).", subs
        return False, "Subscription exists, but it’s not the premium plan or not active.", subs
    except requests.RequestException as exc:
        return False, f"Subscription check failed: {exc}", []


def paddle_checkout_component(prefill_email: str) -> None:
    client_token = get_secret("PADDLE_CLIENT_TOKEN")
    env = paddle_env()
    price_id = get_secret("PADDLE_SUBSCRIPTION_PRICE_ID")
    app_base_url = get_secret("APP_BASE_URL")
    if not client_token or not price_id or not app_base_url:
        st.warning("Payments are not configured yet.")
        return

    # After checkout completes, we redirect back with the email so we can auto-check subscription.
    redirect_url = f"{app_base_url}?thanks=1&email=__EMAIL__"

    html = f"""
    <div class="notice">
      <div style="font-family: Inter, Arial, sans-serif; color:#f3f5f9; font-weight:700; margin-bottom:6px;">Monthly Premium</div>
      <div style="font-family: Inter, Arial, sans-serif; color:#abb1c0; font-size:13px; margin-bottom:10px;">
        Unlock full report, 3 better move ideas, chip advice, and saved access when you come back.
      </div>
      <button id="subBtn" style="width:100%;padding:14px 16px;border:none;border-radius:14px;background:linear-gradient(90deg,#ff2e63,#ff5b4f);color:#fff;font-weight:800;cursor:pointer;">Start Premium</button>
      <div style="margin-top:10px;text-align:center;font-family:Inter,Arial,sans-serif;font-size:12px;color:#abb1c0;">Secure checkout by Paddle · Cancel anytime</div>
    </div>
    <script src="https://cdn.paddle.com/paddle/v2/paddle.js"></script>
    <script>
      const token = {json.dumps(client_token)};
      const env = {json.dumps(env)};
      const priceId = {json.dumps(price_id)};
      const email = {json.dumps(prefill_email or "")};
      const redirectUrl = {json.dumps(redirect_url)};
      if (env === "sandbox") {{ Paddle.Environment.set("sandbox"); }}
      Paddle.Initialize({{ token }});
      document.getElementById('subBtn').addEventListener('click', function() {{
        Paddle.Checkout.open({{
          items: [{{ priceId, quantity: 1 }}],
          customer: email ? {{ email }} : undefined,
          settings: {{ displayMode: 'overlay', theme: 'dark', locale: 'en' }},
          eventCallback: function(evt) {{
            if (evt.name === 'checkout.completed') {{
              const next = redirectUrl.replace('__EMAIL__', encodeURIComponent(email || ''));
              window.top.location.href = next;
            }}
          }}
        }});
      }});
    </script>
    """
    components.html(html, height=160)


def main() -> None:
    ensure_state()

    # Language
    lang_names = list(LANGUAGES.keys())
    lang_name = st.selectbox("Language", lang_names, index=lang_names.index(st.session_state["language"]))
    st.session_state["language"] = lang_name
    lang = get_lang_code()

    # Auto-fill email from query param after checkout redirect.
    qp_email = st.query_params.get("email")
    if qp_email and not st.session_state.get("email"):
        st.session_state["email"] = str(qp_email)

    st.markdown(
        f"""
        <div class='hero'>
            <div class='kicker'>F1 Fantasy Verdict Tool</div>
            <h1>{t(lang, 'app_title')}</h1>
            <p><strong>{t(lang, 'tagline')}</strong><br>{t(lang, 'sub')}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.write("")

    # “Login” is just email-based premium check.
    with st.expander("Premium access (email)", expanded=False):
        st.write("Premium is tied to the email you used at checkout.")
        email = st.text_input("Email", value=st.session_state.get("email", ""), placeholder="you@example.com")
        st.session_state["email"] = email.strip()
        c1, c2 = st.columns(2)
        with c1:
            if st.button("Check premium status"):
                ok, msg, _ = has_premium_subscription(st.session_state["email"])
                st.session_state["premium"] = ok
                (st.success(msg) if ok else st.warning(msg))
        with c2:
            if st.button("Log out"):
                st.session_state["premium"] = False
                st.session_state["email"] = ""
                st.success("Logged out.")

    # Inputs
    dm = driver_map()
    cm = constructor_map()
    default_drivers, default_ctors = default_team()

    st.markdown(f"<div class='card'><div class='section-title'>{t(lang, 'input_title')}</div>", unsafe_allow_html=True)
    col1, col2 = st.columns([1.2, 1])
    with col1:
        selected_drivers = st.multiselect(
            t(lang, "drivers"),
            options=[d["name"] for d in DRIVERS],
            default=default_drivers,
            max_selections=5,
        )
    with col2:
        selected_ctors = st.multiselect(
            t(lang, "constructors"),
            options=[c["name"] for c in CONSTRUCTORS],
            default=default_ctors,
            max_selections=2,
        )

    c3, c4, c5 = st.columns(3)
    with c3:
        free_transfers = st.selectbox(t(lang, "free_transfers"), [0, 1, 2, 3], index=2)
    with c4:
        planned_transfers = st.selectbox(t(lang, "planned_transfers"), list(range(0, 7)), index=1)
    with c5:
        chip = st.selectbox(t(lang, "chip"), [t(lang, "no_chip"), "Wildcard", "No Negative", "3x Boost", "Limitless"])

    judge = st.button(t(lang, "judge_btn"), type="primary")
    st.markdown("</div>", unsafe_allow_html=True)

    if not judge and "result" not in st.session_state:
        st.info(t(lang, "demo_note"))
        return

    if len(selected_drivers) != 5 or len(selected_ctors) != 2:
        st.warning("Select exactly 5 drivers and 2 constructors.")
        return

    drivers = [dm[name] for name in selected_drivers]
    constructors = [cm[name] for name in selected_ctors]
    result: TeamResult = evaluate_team(drivers, constructors, planned_transfers, free_transfers)
    report_id = stable_report_id(selected_drivers, selected_ctors, planned_transfers, free_transfers, chip)

    # If team changed, keep premium (it is account-based now).
    st.session_state["last_report_id"] = report_id
    st.session_state["result"] = result

    # Free “sticky” content (viral)
    snack, label = free_fun_snack(result)
    boards = pick_boards(drivers, constructors)

    st.write("")
    st.markdown(
        f"<div class='card'><div class='kicker'>{t(lang, 'verdict')}</div><h2 style='margin:.2rem 0 .3rem'>{result.verdict}</h2><div class='verdict-chip'>{result.style_tag} · {label}</div><p class='soft' style='margin-top:.7rem'>{verdict_tone(result.overall_score)}</p><p style='margin-top:.3rem'><strong>{snack}</strong></p></div>",
        unsafe_allow_html=True,
    )

    st.write("")
    m1, m2, m3, m4, m5 = st.columns(5)
    with m1:
        render_metric(t(lang, "overall"), f"{result.overall_score}/100")
    with m2:
        render_metric(t(lang, "value"), f"{result.value_score}/100")
    with m3:
        render_metric(t(lang, "ceiling"), f"{result.ceiling_score}/100")
    with m4:
        render_metric(t(lang, "risk"), f"{result.risk_score}/100")
    with m5:
        render_metric(t(lang, "bankroll"), f"{result.budget_left:.1f}m")

    st.write("")
    a, b, c = st.columns(3)
    with a:
        st.markdown(f"<div class='card'><div class='section-title'>{t(lang, 'summary')}</div><p>{result.summary}</p></div>", unsafe_allow_html=True)
    with b:
        st.markdown(f"<div class='card'><div class='section-title'>{t(lang, 'biggest_problem')}</div><p>{result.biggest_problem}</p></div>", unsafe_allow_html=True)
    with c:
        st.markdown(f"<div class='card'><div class='section-title'>{t(lang, 'best_move')}</div><p>{result.best_move}</p><div class='soft'><strong>{t(lang, 'transfer')}:</strong> {result.transfer_judge}</div></div>", unsafe_allow_html=True)

    st.write("")
    st.markdown(f"<div class='card'><div class='section-title'>{t(lang, 'share')}</div>", unsafe_allow_html=True)
    share = result.share_text + f" | Free label: {label}"
    st.text_area("", share, height=95, label_visibility="collapsed")
    st.markdown("</div>", unsafe_allow_html=True)

    st.write("")
    # Free boards that feel like a reason to visit weekly.
    board_cols = st.columns(3)
    for col, (k, v) in zip(board_cols, boards.items()):
        with col:
            st.markdown(
                f"<div class='card'><div class='section-title'>{k}</div><div class='small-pill'>{v.get('name')}</div><div class='soft'>Team: {v.get('team','—')} · Price: {v.get('price')}m</div></div>",
                unsafe_allow_html=True,
            )

    st.write("")
    st.markdown(f"<div class='card'><div class='section-title'>{t(lang, 'premium')}</div><p class='soft'>{t(lang, 'premium_desc')}</p>", unsafe_allow_html=True)

    p1, p2, p3 = st.columns(3)
    with p1:
        st.markdown(f"<div class='lock-card'><div class='section-title'>{t(lang, 'premium_report')}</div><div class='small-pill'>Full breakdown</div><div class='small-pill'>Why this verdict</div><div class='small-pill'>Budget traps</div></div>", unsafe_allow_html=True)
    with p2:
        st.markdown(f"<div class='lock-card'><div class='section-title'>{t(lang, 'alt_moves')}</div><div class='small-pill'>3 upgrade ideas</div><div class='small-pill'>Hit math</div><div class='small-pill'>Leverage pivots</div></div>", unsafe_allow_html=True)
    with p3:
        st.markdown(f"<div class='lock-card'><div class='section-title'>{t(lang, 'chip_advice')}</div><div class='small-pill'>When to press</div><div class='small-pill'>When to hold</div><div class='small-pill'>Avoid traps</div></div>", unsafe_allow_html=True)

    if st.session_state.get("premium"):
        st.success("Premium active for this email.")
        st.markdown(f"<div class='card'><div class='section-title'>{t(lang, 'comparison')}</div>", unsafe_allow_html=True)
        for line in result.premium_report:
            st.write(f"- {line}")
        st.markdown(f"<div class='section-title' style='margin-top:1rem'>{t(lang, 'alt_moves')}</div>", unsafe_allow_html=True)
        for move in result.alt_moves:
            st.write(f"- {move}")
        st.markdown(f"<div class='section-title' style='margin-top:1rem'>{t(lang, 'chip_advice')}</div>", unsafe_allow_html=True)
        st.write(result.chip_advice)
        st.markdown("</div>", unsafe_allow_html=True)
    else:
        if configured_for_paddle():
            st.markdown("<div class='notice'>", unsafe_allow_html=True)
            st.write("Premium is monthly. Use the same email to access premium anytime.")
            paddle_checkout_component(st.session_state.get("email", ""))
            st.markdown("</div>", unsafe_allow_html=True)
            st.caption("After purchase, open ‘Premium access (email)’ and click ‘Check premium status’.")
        else:
            st.warning("Premium is not configured yet. Add Paddle subscription secrets.")

    st.markdown(
        "<div class='footer-note'>Next: add ads only after you have stable traffic. For reliability, deploy on an always-on host.</div>",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
