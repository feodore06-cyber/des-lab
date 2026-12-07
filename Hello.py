# Copyright 2018-2022 Streamlit Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#    http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
# Modified 2026-10-14: DES preparation calculator and experimental results workbench.
"""Entry script: look and feel, the A*STAR intro, sign-in, page registration.

Logic lives in lab_core.py / lab_plots.py, accounts and record folders in auth.py, page content in views.py.
"""
from pathlib import Path

import time

import pandas as pd
import streamlit as st

import auth
import i18n
import landing
import store
import theme
import views
from i18n import t

ROOT = Path(__file__).parent
# ---- product identity: change these two lines to rename the whole app ----
APP_NAME = "BioMat Lab"
APP_TAGLINE = "Experiment Workbench"
APP_TITLE = f"{APP_NAME} {chr(183)} {APP_TAGLINE}"
# Institutional branding is opt-in: the A*STAR assets are only shown when the deployment says it is
# allowed to use them (DESLAB_ASTAR_BRAND=1 or [brand] astar = true). The default is our own mark, so
# nothing pretends to be an official institutional site.
# On by default at the lab's request (2026-10-30); DESLAB_ASTAR_BRAND=0 hides the institutional
# lockup and falls back to the plain wordmark if the permission ever lapses.
_brand_flag = str(auth._flag("DESLAB_ASTAR_BRAND")).strip().lower()
BRAND_IS_ASTAR = _brand_flag not in ("0", "false", "no", "off")

LOGO_PATH = ROOT / ("static/astar_logo.png" if BRAND_IS_ASTAR else "static/biomat_mark.png")
LOGO_MARK_PATH = ROOT / ("static/astar_mark.png" if BRAND_IS_ASTAR else "static/biomat_mark.png")
LOGO_URL = "app/static/astar_logo.png" if BRAND_IS_ASTAR else "app/static/biomat_mark.png"

# A*STAR brand colours sampled from the supplied logo: blue #002F86, red #D8291B.
STYLE = """
<style>
  /* ---------- layout ---------- */
  /* keep the first line clear of Streamlit's sticky header (about 3.75rem tall) */
  .stMainBlockContainer { max-width: 1180px; padding-top: 4rem; padding-bottom: 3rem; }
  /* NOTE: never animate the app container's opacity from 0. If such an animation fails to
     run (background tab, animations disabled, a re-render resetting it) the whole app would
     stay invisible behind a white shell. The intro overlay below is the only moving part. */
  /* serif display type: the single strongest signal that this is a research tool, not a template */
  h1, h2, h3, [data-testid="stMarkdownContainer"] h1, [data-testid="stMarkdownContainer"] h2,
  [data-testid="stMarkdownContainer"] h3 {
    font-family: Georgia, "Times New Roman", "Songti SC", serif !important;
    font-weight: 600 !important;
    letter-spacing: -0.015em;
    color: #0B1F4B;
  }
  h1 + div p, h1 ~ p { color: #33415C; }

  /* ---------- sidebar ---------- */
  [data-testid="stSidebar"] {
    background: #FAFBFE;
    border-right: 1px solid #E3E9F4;
  }
  /* st.logo defaults to a tiny mark; scale the brand up so the wordmark reads */
  [data-testid="stSidebarHeader"] { height: auto; padding: .9rem 1rem .3rem 1rem; }
  [data-testid="stSidebarHeader"] img,
  [data-testid="stLogo"] img,
  img[data-testid="stLogo"] { height: 50px !important; width: auto !important; border-radius: 0 !important; }
  [data-testid="stSidebar"] [data-testid="stSidebarNav"] a { border-radius: 10px; }
  [data-testid="stSidebar"] [data-testid="stSidebarNav"] a:hover { background: #E4EBF8; }
  [data-testid="stSidebar"] hr { border-color: #DCE4F2; }
  [data-testid="stSidebar"] img { display: block; }

  /* ---------- sign-in page ---------- */
  /* the logo is served from static/ and centred in the column, so it sits on the page centre line;
     it is drawn at 340 px because the source is 697 px wide (crisp at 2x scaling too) */
  .dsh-login-brand { display: flex; justify-content: center; margin: 2.2vh 0 1.5rem; }
  .dsh-login-brand img { width: min(370px, 100%); height: auto; display: block; }

  /* ---------- greeting after sign-in ---------- */
  .dsh-welcome {
    display: flex;
    flex-direction: column;
    gap: .15rem;
    margin: 0 0 1.4rem;
    padding: 0 0 0 1rem;
    border-left: 3px solid #002F86;
  }
  .dsh-welcome-hi { font: 650 1.05rem/1.35 Georgia, "Times New Roman", serif; color: #0B1F4B; }
  .dsh-welcome-sub { font: 400 .8rem/1.45 system-ui, "Segoe UI", sans-serif; color: #5A6478; }

  /* ---------- floating feedback button ---------- */
  .dsh-fab {
    position: fixed;
    right: 22px;
    bottom: 22px;
    z-index: 1000;
    display: flex;
    align-items: center;
    gap: .5rem;
    padding: .7rem 1.05rem;
    border-radius: 999px;
    background: #002F86;
    color: #FFFFFF !important;
    font: 600 .95rem/1 "Segoe UI", system-ui, sans-serif;
    text-decoration: none !important;
    box-shadow: 0 6px 20px rgba(0, 47, 134, .35);
    transition: transform .15s ease, box-shadow .15s ease, background .15s ease;
  }
  .dsh-fab:hover { background: #0B1F4B; transform: translateY(-2px); box-shadow: 0 10px 26px rgba(0, 47, 134, .45); }
  .dsh-fab-icon { font-size: 1.05rem; }
  @media (max-width: 640px) { .dsh-fab-label { display: none; } .dsh-fab { padding: .85rem; } }

  /* the real button behind the floating chip (Streamlit tags keyed widgets with st-key-<key>) */
  div.st-key-open_feedback {
    position: fixed;
    right: 22px;
    bottom: 22px;
    z-index: 1000;
    width: auto;
  }
  div.st-key-open_feedback button {
    border-radius: 999px !important;
    border: none !important;
    background: #002F86 !important;
    color: #FFFFFF !important;
    font-weight: 600 !important;
    padding: .7rem 1.1rem !important;
    box-shadow: 0 6px 20px rgba(0, 47, 134, .35);
    transition: transform .15s ease, box-shadow .15s ease, background .15s ease;
  }
  div.st-key-open_feedback button:hover {
    background: #0B1F4B !important;
    transform: translateY(-2px);
    box-shadow: 0 10px 26px rgba(0, 47, 134, .45);
  }

  /* ---------- the public schematic ---------- */
  .bm-flow { display: flex; align-items: stretch; gap: .4rem; }
  .bm-flow-step { flex: 1; display: flex; flex-direction: column; gap: .25rem;
                  padding: .9rem .95rem; border: 1px solid #DCE4F2; border-radius: 8px;
                  background: #FFFFFF; }
  .bm-flow-n { font: 600 .7rem/1 ui-monospace, Consolas, monospace; color: #8C99B0;
               letter-spacing: .08em; }
  .bm-flow-t { font: 600 .98rem/1.3 Georgia, "Times New Roman", serif; color: #0B1F4B; }
  .bm-flow-d { font: 400 .78rem/1.45 system-ui, "Segoe UI", sans-serif; color: #5A6478; }
  .bm-flow-arrow { align-self: center; color: #B7C2D6; font-size: 1rem; }

  /* ---------- brand + public page ---------- */
  [data-testid="stToolbar"], [data-testid="stStatusWidget"], [data-testid="stDecoration"],
  #MainMenu, .stDeployButton { display: none !important; }
  [data-testid="stHeader"] { background: transparent; }

  .bm-rule { max-width: 1080px; margin: .2rem auto 0; border-top: 1px solid #E8EDF6; }
  .bm-brand { display: flex; align-items: center; gap: .5rem; }
  [data-testid="stPageLink"] p { font-size: .87rem !important; white-space: nowrap; }
  [data-testid="stPageLink"] { padding: .1rem 0 !important; }
  div[role="radiogroup"] { gap: .45rem !important; flex-wrap: nowrap !important; }
  div[role="radiogroup"] label p { font-size: .8rem !important; white-space: nowrap; }
  .bm-brand img { height: 26px; width: auto; display: block; }
  .bm-wordmark { font: 600 1.05rem/1.2 Georgia, "Times New Roman", serif; color: #0B1F4B;
                 letter-spacing: -0.005em; }

  .bm-hero { max-width: 46rem; margin: 3.2rem auto 0; text-align: center; }
  .bm-hero-title { font: 600 clamp(1.9rem, 2.7vw, 2.7rem)/1.12 Georgia, "Times New Roman", serif !important;
                   letter-spacing: -0.03em !important; color: #0B1F4B; margin: 0; }
  .bm-hero-sub { font: 400 1.06rem/1.6 system-ui, "Segoe UI", sans-serif; color: #5A6478;
                 margin: 1.15rem 0 0 0; }

  .bm-positioning { max-width: 44rem; margin: 3.4rem auto 0; text-align: center;
                    font: 400 1.02rem/1.7 Georgia, "Times New Roman", serif; color: #33415C; }

  .bm-cols { display: grid; grid-template-columns: repeat(3, 1fr); gap: 2.4rem;
             max-width: 1020px; margin: 2.2rem auto 0; padding-top: 1.9rem;
             border-top: 1px solid #E8EDF6; }
  .bm-col-n { font: 600 .7rem/1 ui-monospace, Consolas, monospace; color: #93A0B7;
              letter-spacing: .14em; }
  .bm-col-t { font: 600 1rem/1.3 Georgia, "Times New Roman", serif; color: #0B1F4B;
              margin: .5rem 0 .4rem; }
  .bm-col-d { font: 400 .88rem/1.6 system-ui, "Segoe UI", sans-serif; color: #5A6478; }

  div[role="radiogroup"] label p { font-size: .78rem !important; }
  .stButton > button { min-height: 2.6rem; }
  .bm-foot { text-align: center; color: #8C99B0; font-size: .78rem; padding: 3rem 0 1.5rem; }
  @media (max-width: 780px) {
    .bm-cols { grid-template-columns: 1fr; gap: 1.6rem; }
    .bm-hero { margin-top: 3.2rem; }
  }

  /* ---------- experiment status ---------- */
  .bm-status { display: inline-block; font: 600 .68rem/1 system-ui, "Segoe UI", sans-serif;
               letter-spacing: .09em; text-transform: uppercase; padding: .3rem .5rem;
               border-radius: 4px; margin: .1rem 0 .45rem; }
  .bm-status-draft   { background: #EEF1F6; color: #6B7A99; }
  .bm-status-running { background: #E7EDFA; color: #002F86; }
  .bm-status-pending { background: #FDF1DF; color: #8A5A11; }
  .bm-status-done    { background: #E4F2EC; color: #0F7A5A; }
  .bm-status-review  { background: #FBEAEA; color: #A32A1C; }
  .bm-status-new     { background: #FFF3D6; color: #8A5A11; }

  /* ---------- cards ---------- */
  div[data-testid="stMetric"] {
    background: #FFFFFF;
    border: 1px solid #DCE4F2;
    border-radius: 8px;
    padding: 12px 14px 10px 14px;
  }
  div[data-testid="stMetricLabel"] p {
    color: #55637D; font-weight: 600; font-size: .76rem;
    text-transform: uppercase; letter-spacing: .07em;
  }
  div[data-testid="stMetricValue"] {
    color: #0B1F4B; font-weight: 700; font-variant-numeric: tabular-nums;
  }
  [data-testid="stExpander"] {
    border: 1px solid #E4EAF6;
    border-radius: 8px;
    background: #FCFDFF;
  }
  [data-testid="stDataFrame"], [data-testid="stDataEditor"] {
    border: 1px solid #E4EAF6;
    border-radius: 8px;
    overflow: hidden;
  }
  [data-testid="stAlert"] { border-radius: 8px; }

  /* ---------- buttons ---------- */
  .stButton > button, .stDownloadButton > button, .stLinkButton > a {
    border-radius: 6px;
    border: 1px solid #C9D5EC;
    font-weight: 600;
  }
  .stDownloadButton > button:hover, .stButton > button:hover, .stLinkButton > a:hover {
    border-color: #002F86;
    color: #002F86;
  }
  .stTextInput input, .stNumberInput input, .stDateInput input, .stTextArea textarea,
  [data-baseweb="select"] > div { border-radius: 6px; }
  /* keep the app chrome clean, but leave the ⋮ menu usable */
  [data-testid="stAppDeployButton"] { display: none; }
  [data-testid="stDecoration"] { display: none; }

  /* ---------- A*STAR intro (~3 s, once per session) ----------
     Fail-safe design: the overlay is hidden by default and the animation is what shows it.
     If the animation never runs (animations disabled, background tab, reduced motion),
     the overlay simply stays hidden and the app is fully visible. */
  #dsh-splash {
    position: fixed;
    inset: 0;
    z-index: 2147483647;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 30px;
    background: #FFFFFF;
    opacity: 0;
    visibility: hidden;
    pointer-events: none;
    animation: dshIntro 3s ease forwards;
  }
  #dsh-splash .dsh-shine-wrap {
    position: relative;
    display: inline-block;
    overflow: hidden;
    animation: dshLogoIn 1.1s cubic-bezier(.2, .75, .25, 1) both;
  }
  #dsh-splash img {
    display: block;
    width: min(440px, 64vw);
    height: auto;
  }
  /* Universal-style light sweep: a soft beam travels left to right across the wordmark.
     mix-blend-mode: screen keeps the white paper white and only brightens the navy/red ink. */
  #dsh-splash .dsh-beam {
    position: absolute;
    top: -30%;
    bottom: -30%;
    left: 0;
    width: 30%;
    background: linear-gradient(100deg,
      rgba(255, 255, 255, 0) 0%,
      rgba(255, 255, 255, .18) 24%,
      rgba(255, 255, 255, .85) 42%,
      rgba(255, 255, 255, 1) 52%,
      rgba(255, 255, 255, .18) 78%,
      rgba(255, 255, 255, 0) 100%);
    mix-blend-mode: screen;
    transform: translateX(-170%) skewX(-16deg);
    animation: dshBeam 2.0s cubic-bezier(.42, 0, .58, 1) .65s forwards;
    pointer-events: none;
  }
  #dsh-splash .dsh-bar {
    width: min(230px, 42vw);
    height: 4px;
    border-radius: 999px;
    background: #E7ECF6;
    overflow: hidden;
  }
  #dsh-splash .dsh-bar span {
    display: block;
    height: 100%;
    width: 0;
    border-radius: 999px;
    background: linear-gradient(90deg, #002F86 0%, #D8291B 100%);
    animation: dshBar 2.2s cubic-bezier(.4, .1, .2, 1) .2s forwards;
  }
  #dsh-splash .dsh-tag {
    font: 600 13px/1 "Segoe UI", system-ui, sans-serif;
    letter-spacing: .16em;
    text-transform: uppercase;
    color: #6B7A99;
    animation: dshLogoIn 1.1s ease .25s both;
  }
  @keyframes dshLogoIn {
    from { opacity: 0; transform: scale(.9) translateY(12px); }
    to   { opacity: 1; transform: none; }
  }
  @keyframes dshBar { to { width: 100%; } }
  @keyframes dshBeam {
    from { transform: translateX(-170%) skewX(-16deg); }
    to   { transform: translateX(400%) skewX(-16deg); }
  }
  /* 0–80 % opaque hold, last 20 % fade out and stop intercepting clicks */
  @keyframes dshIntro {
    0%   { opacity: 1; visibility: visible; }
    80%  { opacity: 1; visibility: visible; }
    100% { opacity: 0; visibility: hidden; }
  }

  @media (prefers-reduced-motion: reduce) {
    #dsh-splash { animation: dshIntro 1.4s ease forwards; }
    #dsh-splash img, #dsh-splash .dsh-bar span, #dsh-splash .dsh-tag,
    #dsh-splash .dsh-shine-wrap {
      animation-duration: .2s; animation-delay: 0s;
    }
    #dsh-splash .dsh-beam { display: none; }
  }
</style>
"""

SPLASH_MARK = ("app/static/astar_logo.png", "A*STAR - Agency for Science, Technology and Research, Singapore") \
    if BRAND_IS_ASTAR else ("app/static/biomat_mark.png", APP_NAME)

SPLASH = f"""
<div id="dsh-splash">
  <div class="dsh-shine-wrap">
    <img src="{SPLASH_MARK[0]}" alt="{SPLASH_MARK[1]}">
    <span class="dsh-beam" aria-hidden="true"></span>
  </div>
  <div class="dsh-bar"><span></span></div>
  <div class="dsh-tag">{APP_NAME} · {APP_TAGLINE}</div>
</div>
"""

st.set_page_config(page_title=APP_TITLE, page_icon=str(LOGO_MARK_PATH), layout="wide")
st.markdown(STYLE, unsafe_allow_html=True)

# a report link looks like ?share=TOKEN and opens a read-only view without a password
_share = st.query_params.get("share")
if _share and not st.session_state.get(auth.SESSION_KEY):
    if auth.share_login(str(_share)):
        st.session_state["share_banner"] = True
st.markdown(f"<style>{theme.CSS}</style>", unsafe_allow_html=True)
if st.session_state.get("share_banner"):
    st.caption("Read-only share view: you can browse every project, but saving is disabled.")

# Show the A*STAR intro once per browser session (about 3 seconds, then it fades away).
if not st.session_state.get("_intro_shown"):
    st.session_state["_intro_shown"] = True
    st.markdown(SPLASH, unsafe_allow_html=True)

# ---------------------------------------------------------------- sign in ----
# Every teammate signs in, then only sees their own record folder. Nothing is put in the sidebar
# before this point, so the sign-in page has no sidebar at all - just the form in the middle.
auth.ensure_store()
if not auth.current_user():
    # a remembered device: the token in the URL signs the person back in, so a refresh is silent
    remembered = auth.resume_session(st.query_params.get(auth.AUTO_KEY, ""))
    if remembered:
        st.session_state[auth.SESSION_KEY] = remembered
        st.session_state[auth.SESSION_SEEN] = time.time()
user = auth.current_user()


def _gate(view):
    """Every page keeps its URL in every state; signed out it shows the sign-in form instead."""

    def run():
        if auth.current_user():
            view()
        else:
            auth.login_form(LOGO_URL)

    return run


def _front():
    """Signed out: the public page, or the form itself once somebody clicks "Start an experiment"."""
    if auth.current_user():
        views.workspace()
        return
    params = st.query_params
    direct = (params.get("view") == "signin" or st.session_state.get("show_signin")
              or "reset" in params or "invite" in params)
    if direct:
        if st.button(t("land.back"), key="back_to_landing"):
            st.session_state["show_signin"] = False
            st.query_params.clear()
            st.rerun()
        auth.login_form(LOGO_URL)
        return
    landing.landing()


NAV = [
    ("dashboard", st.Page(_gate(views.dashboard), title=t("nav.dashboard"), url_path="dashboard"),
     t("nav.dashboard")),
    ("experiments", st.Page(_front, title=t("nav.experiments"), default=True), t("nav.experiments")),
    ("calculator", st.Page(_gate(views.calculator), title=t("app.page_calc"), url_path="calculator"),
     t("app.page_calc")),
    ("papers", st.Page(_gate(views.library), title=t("nav.papers"), url_path="papers"),
     t("nav.papers")),
    ("compare", st.Page(_gate(views.compare_page), title=t("nav.compare"), url_path="compare"),
     t("nav.compare")),
    ("profile", st.Page(_gate(views.guide), title=t("nav.profile"), url_path="guide"),
     t("nav.profile")),
    ("help", st.Page(_gate(views.software_help), title=t("nav.help"), url_path="help"),
     t("nav.help")),
    ("feedback", st.Page(_gate(views.feedback), title=t("app.page_feedback"), url_path="feedback"),
     t("app.page_feedback")),
]

EXTRA_PAGES = [
    ("results", st.Page(_gate(views.results), title=t("nav.results"), url_path="results")),
    ("insights", st.Page(_gate(views.insights), title=t("nav.insights"), url_path="insights")),
]
page = st.navigation([entry[1] for entry in NAV] + [entry[1] for entry in EXTRA_PAGES],
                     position="hidden")
# views needs the page objects to move between pages; a file path does not resolve for these pages
views.PAGE_OBJECTS = {key: page_object for key, page_object, _label in NAV}

if user:
        # two rows: the account sits above, the navigation gets the full width below. Eight buttons
    # plus a language switch and logout never fit on one line without truncating the labels.
    head = st.columns([1.7, 1.0, 1.0, 1.0])
    head[0].markdown(
        '<div class="bm-brand"><img src="app/static/astar_mark.png" alt="">'
        '<span class="bm-wordmark">BioMat Lab</span></div>', unsafe_allow_html=True)
    i18n.language_switch(head[2])
    with head[3]:
        if st.button(t("app.logout"), key="logout", use_container_width=True):
            auth.logout()
            st.query_params.clear()
            st.rerun()

    nav_box = st.container(key="bm_nav")
    nav = nav_box.columns(len(NAV[:8]) + 1)
    for column, entry in zip(nav[:len(NAV)], NAV):
        with column:
            # a page_link renders but does not navigate for function-defined pages; a button that
            # switches to the object created in this very run does work
            if st.button(entry[2], key=f"nav_{entry[0]}", use_container_width=True):
                st.session_state.pop("new_project_flash", None)
                st.switch_page(entry[1])

    if auth.hosted_mode() and not store.enabled():
        st.warning(t("app.hosted_warning"))

page.run()

if user:
    st.caption(t("app.sidebar_signed_in", user=user) + " · "
               + (t("app.sidebar_db") if store.enabled() else t("app.sidebar_records", user=user)))
