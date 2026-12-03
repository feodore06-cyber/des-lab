"""One stylesheet for the whole app: surfaces, type, motion.

Design rules (kept deliberately small so the app stays fast and readable):
- paper background, navy ink, one teal accent, one amber signal
- every surface is a card: hairline border + two-layer shadow + 14px radius
- motion is limited to hover/press/focus (120-180ms). Nothing animates opacity on load:
  if such an animation ever fails the page would stay invisible.
- numbers use tabular figures; headings keep the serif display face already in use
"""

CSS = """
/* ============ tokens ============ */
:root {
  --bm-ink: #0B1F4B;
  --bm-ink-soft: #33415C;
  --bm-muted: #596981;
  --bm-paper: #FBFAF7;
  --bm-card: #FFFFFF;
  --bm-line: #E4E7EE;
  --bm-line-strong: #D2D8E4;
  --bm-teal: #0E7C7B;
  --bm-teal-soft: #E6F3F2;
  --bm-amber: #B4761A;
  --bm-amber-soft: #FDF3E2;
  --bm-red: #A32A1C;
  --bm-red-soft: #FBEAEA;
  --bm-radius: 14px;
  --bm-radius-sm: 10px;
  --bm-shadow: 0 1px 2px rgba(11, 31, 75, .05), 0 8px 24px rgba(11, 31, 75, .06);
  --bm-shadow-lift: 0 2px 4px rgba(11, 31, 75, .07), 0 14px 34px rgba(11, 31, 75, .10);
  --bm-ring: 0 0 0 3px rgba(14, 124, 123, .16);
  --bm-ease: cubic-bezier(.2, .7, .2, 1);
}

/* ============ page ============ */
.stApp {
  background:
    radial-gradient(1200px 600px at 8% -10%, rgba(14, 124, 123, .06), transparent 60%),
    radial-gradient(900px 500px at 100% 0%, rgba(180, 118, 26, .05), transparent 55%),
    var(--bm-paper);
}
.stMainBlockContainer {
  max-width: 1160px;
  padding-top: 4.25rem;
  padding-bottom: 4rem;
}
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li {
  color: var(--bm-ink-soft);
  line-height: 1.62;
}
[data-testid="stCaptionContainer"] p {
  color: var(--bm-muted);
  letter-spacing: .01em;
}
hr { border-color: var(--bm-line); }
a { color: var(--bm-teal); }
a:hover { color: #0a5f5e; }

/* numeric fields read as instruments, not prose */
[data-testid="stMetricValue"], [data-testid="stMetricDelta"],
.stDataFrame, [data-testid="stDataFrame"] {
  font-variant-numeric: tabular-nums;
}

/* ============ top bar ============ */
header[data-testid="stHeader"] {
  background: rgba(251, 250, 247, .82);
  backdrop-filter: saturate(180%) blur(14px);
  border-bottom: 1px solid rgba(228, 231, 238, .9);
}
.bm-brand { display: flex; align-items: center; gap: .55rem; padding: .1rem 0; }
.bm-brand-name {
  font-family: Georgia, "Times New Roman", "Songti SC", serif;
  font-size: 1.18rem; letter-spacing: -.01em; color: var(--bm-ink);
}
.st-key-bm_nav .stButton > button {
  width: 100%;
  border: 1px solid transparent;
  background: transparent;
  color: var(--bm-ink-soft);
  border-radius: 999px;
  padding: .42rem .5rem;
  font-weight: 500;
  transition: background 140ms var(--bm-ease), color 140ms var(--bm-ease),
              border-color 140ms var(--bm-ease);
}
.st-key-bm_nav .stButton > button:not(:disabled):hover {
  background: rgba(11, 31, 75, .05);
  border-color: var(--bm-line);
  color: var(--bm-ink);
}

/* ============ cards (bento) ============ */
[data-testid="stVerticalBlockBorderWrapper"] {
  background: var(--bm-card);
  border: 1px solid var(--bm-line);
  border-radius: var(--bm-radius);
  box-shadow: var(--bm-shadow);
  transition: box-shadow 160ms var(--bm-ease), transform 160ms var(--bm-ease);
}
[data-testid="stVerticalBlockBorderWrapper"]:hover {
  box-shadow: var(--bm-shadow-lift);
  transform: translateY(-1px);
}
[data-testid="stMetric"] {
  background: var(--bm-card);
  border: 1px solid var(--bm-line);
  border-radius: var(--bm-radius);
  box-shadow: var(--bm-shadow);
  padding: 1rem 1.1rem;
}
[data-testid="stMetricLabel"] p {
  color: var(--bm-muted);
  font-size: .78rem;
  letter-spacing: .06em;
  text-transform: uppercase;
}
[data-testid="stMetricValue"] {
  font-family: Georgia, "Times New Roman", serif;
  color: var(--bm-ink);
  letter-spacing: -.02em;
}

/* ============ buttons ============ */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
  border-radius: var(--bm-radius-sm);
  border: 1px solid var(--bm-line-strong);
  background: var(--bm-card);
  color: var(--bm-ink);
  font-weight: 550;
  padding: .5rem .95rem;
  transition: transform 120ms var(--bm-ease), box-shadow 140ms var(--bm-ease),
              background 140ms var(--bm-ease), border-color 140ms var(--bm-ease);
}
.stButton > button:not(:disabled):hover, .stDownloadButton > button:not(:disabled):hover,
.stFormSubmitButton > button:not(:disabled):hover {
  border-color: var(--bm-ink);
  box-shadow: 0 2px 10px rgba(11, 31, 75, .10);
  transform: translateY(-1px);
}
.stButton > button:not(:disabled):active, .stDownloadButton > button:not(:disabled):active,
.stFormSubmitButton > button:not(:disabled):active {
  transform: translateY(0);
  box-shadow: inset 0 1px 2px rgba(11, 31, 75, .12);
}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {
  background: var(--bm-ink);
  border-color: var(--bm-ink);
  color: #fff;
  box-shadow: 0 1px 2px rgba(11, 31, 75, .18), 0 8px 20px rgba(11, 31, 75, .18);
}
.stButton > button[kind="primary"]:not(:disabled):hover,
.stFormSubmitButton > button[kind="primary"]:not(:disabled):hover {
  background: #122a5e;
  border-color: #122a5e;
}
.stButton > button:focus-visible, .stDownloadButton > button:focus-visible,
.stFormSubmitButton > button:focus-visible,
[data-testid="stTextInput"] input:focus-visible, [data-baseweb="tab"]:focus-visible {
  outline: 2px solid var(--bm-teal);
  outline-offset: 2px;
  box-shadow: var(--bm-ring);
}
.stButton > button:disabled { opacity: .45; transform: none; box-shadow: none; }


/* the label lives in a nested <p>; without this it keeps the dark body colour on a navy fill */
.stButton > button[kind=primary] p, .stButton > button[kind=primary] span,
.stFormSubmitButton > button[kind=primary] p, .stFormSubmitButton > button[kind=primary] span {
  color: #fff !important;
}
.stButton > button p, .stDownloadButton > button p, .stFormSubmitButton > button p {
  margin: 0;
  font-weight: 550;
}

/* ============ inputs ============ */
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input,
[data-testid="stTextArea"] textarea, [data-baseweb="select"] > div {
  background: #fff;
  color: var(--bm-ink) !important;
  border: 1px solid var(--bm-line-strong) !important;
  border-radius: var(--bm-radius-sm) !important;
  transition: border-color 140ms var(--bm-ease), box-shadow 140ms var(--bm-ease);
}
[data-testid="stTextInput"] input:focus, [data-testid="stNumberInput"] input:focus,
[data-testid="stTextArea"] textarea:focus {
  border-color: var(--bm-teal) !important;
  box-shadow: var(--bm-ring);
}

/* ============ tabs ============ */
[data-baseweb="tab-list"] {
  gap: .35rem;
  border-bottom: 1px solid var(--bm-line);
}
[data-baseweb="tab"] {
  border-radius: 0;
  color: var(--bm-muted);
  font-weight: 550;
  padding: .5rem .2rem;
  transition: color 140ms var(--bm-ease);
}
[data-baseweb="tab"]:hover { color: var(--bm-ink); }
[data-baseweb="tab"][aria-selected="true"] { color: var(--bm-ink); }
[data-baseweb="tab-highlight"] { background: var(--bm-ink); height: 2px; }

/* ============ expanders, alerts, code ============ */
[data-testid="stExpander"] details {
  border: 1px solid var(--bm-line);
  border-radius: var(--bm-radius-sm);
  background: var(--bm-card);
  box-shadow: 0 1px 2px rgba(11, 31, 75, .04);
}
[data-testid="stExpander"] summary { font-weight: 550; color: var(--bm-ink); }
[data-testid="stAlert"] {
  border-radius: var(--bm-radius-sm);
  border: 1px solid var(--bm-line);
  box-shadow: 0 1px 2px rgba(11, 31, 75, .04);
}

/* ============ tables ============ */
[data-testid="stDataFrame"] {
  border: 1px solid var(--bm-line);
  border-radius: var(--bm-radius-sm);
  overflow: hidden;
  box-shadow: 0 1px 2px rgba(11, 31, 75, .04);
}

/* ============ chips ============ */
.bm-status {
  display: inline-block;
  font-size: .68rem;
  line-height: 1.5;
  letter-spacing: .1em;
  text-transform: uppercase;
  padding: .16rem .5rem;
  border-radius: 999px;
  border: 1px solid transparent;
  margin-bottom: .35rem;
}
.bm-status-running { background: var(--bm-teal-soft); color: #0b5f5e; }
.bm-status-done { background: #EAF2EA; color: #2F6034; }
.bm-status-paused { background: var(--bm-amber-soft); color: var(--bm-amber); }
.bm-status-review { background: var(--bm-red-soft); color: var(--bm-red); }
.bm-status-new { background: var(--bm-amber-soft); color: var(--bm-amber); }

/* ============ motion, with an escape hatch ============ */
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    transition-duration: .01ms !important;
    animation-duration: .01ms !important;
  }
}
"""
