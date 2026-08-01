import streamlit as st

# ── MUST be the very first Streamlit command ──────────────────────
st.set_page_config(
    page_title="CareNow AI",
    page_icon="🚑",
    layout="wide",
    initial_sidebar_state="expanded"   # ← change "collapsed" to "expanded"
)
import time
import re
import os
from pathlib import Path
from datetime import datetime

# ── Auth gate (ADD #1) ────────────────────────────────────────────
from carenow_authui import is_logged_in, render_auth_page, render_sidebar_user, current_user
from carenow_db import save_emergency_record, ensure_indexes, ping_db

try:
    ensure_indexes()
except Exception:
    pass  # MongoDB offline — app still works, just won't save records

if not is_logged_in():
    render_auth_page()
    st.stop()

# ── Safe optional imports ─────────────────────────────────────────
try:
    from groq import Groq
    GROQ_AVAILABLE = True
except ImportError:
    GROQ_AVAILABLE = False
    st.error("❌ `groq` package not installed. Run: `pip install groq`")
    st.stop()

try:
    import speech_recognition as sr
    SR_AVAILABLE = True
except ImportError:
    SR_AVAILABLE = False

try:
    from geopy.distance import geodesic
    GEO_AVAILABLE = True
except ImportError:
    GEO_AVAILABLE = False

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False
    st.error("❌ `requests` package not installed. Run: `pip install requests`")
    st.stop()

# ── Load API key — tries env file first, then environment variable ─
GROQ_API_KEY = ""

# 1. Try vasiso.env file in same directory
env_path = Path(__file__).parent / "vasiso.env"
if env_path.exists():
    with open(env_path, "r", encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if line.startswith("GROQ_API_KEY="):
                GROQ_API_KEY = line.split("=", 1)[1].strip().strip('"').strip("'")

# 2. Fall back to environment variable
if not GROQ_API_KEY:
    GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")

# 3. Fall back to Streamlit secrets
if not GROQ_API_KEY:
    try:
        GROQ_API_KEY = st.secrets.get("GROQ_API_KEY", "")
    except Exception:
        pass

if not GROQ_API_KEY:
    st.error("❌ GROQ_API_KEY not found!")
    st.markdown("""
**To fix this, do ONE of the following:**

**Option A — Create a `vasiso.env` file** in the same folder as this script:
```
GROQ_API_KEY=gsk_your_key_here
```

**Option B — Set an environment variable** before running:
```bash
export GROQ_API_KEY=gsk_your_key_here
streamlit run carenow_ai.py
```

**Option C — Use Streamlit secrets** (`.streamlit/secrets.toml`):
```toml
GROQ_API_KEY = "gsk_your_key_here"
```

Get your free API key at: https://console.groq.com
""")
    st.stop()

client = Groq(api_key=GROQ_API_KEY)

# ── ENHANCED CSS ──────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;500;600;700;800&family=DM+Sans:ital,opsz,wght@0,9..40,300;0,9..40,400;0,9..40,500;0,9..40,600;1,9..40,400&family=DM+Mono:wght@400;500&display=swap');

:root {
  --bg:      #03060e;
  --bg1:     #070b17;
  --bg2:     #0b1020;
  --bg3:     #0f1628;
  --bg4:     #141d32;
  --border:  #182235;
  --border2: #1f2e47;
  --border3: #2a3d5e;
  --text:    #e8f2ff;
  --text2:   #7a90b8;
  --text3:   #3d526e;
  --red:       #ff3348;
  --red2:      #c41f32;
  --red-dim:   rgba(255,51,72,0.12);
  --orange:    #ff6b2b;
  --yellow:    #ffbe00;
  --green:     #00e57a;
  --green2:    #00c469;
  --blue:      #2979ff;
  --cyan:      #00d4ff;
  --purple:    #9b59ff;
  --pink:      #ff4fa3;
  --font:         'DM Sans', sans-serif;
  --font-mono:    'DM Mono', monospace;
  --font-display: 'Syne', sans-serif;
  --radius: 16px;
}

*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
#MainMenu, footer, header { visibility: hidden !important; }
.block-container { padding: 0 1.75rem 3rem !important; max-width: 100% !important; }
section.main > div { padding-top: 0 !important; }

.stApp {
  background: var(--bg) !important;
  color: var(--text) !important;
  font-family: var(--font) !important;
  position: relative;
  overflow-x: hidden;
}

.stApp::before {
  content: '';
  position: fixed;
  inset: 0;
  background:
    radial-gradient(ellipse 80% 50% at 10% 20%, rgba(255,51,72,0.06) 0%, transparent 60%),
    radial-gradient(ellipse 60% 40% at 90% 10%, rgba(41,121,255,0.05) 0%, transparent 50%),
    radial-gradient(ellipse 50% 60% at 80% 80%, rgba(155,89,255,0.04) 0%, transparent 55%),
    radial-gradient(ellipse 70% 30% at 20% 90%, rgba(0,229,122,0.03) 0%, transparent 50%);
  pointer-events: none;
  z-index: 0;
}

/* Ensure all content sits above background layer */
.stApp > div,
.stApp section,
.stApp .block-container,
section[data-testid="stSidebarContent"],
section[data-testid="stMain"],
.stMainBlockContainer,
div[data-testid="stVerticalBlock"] {
  position: relative !important;
  z-index: 1 !important;
}

/* Sidebar above background */
section[data-testid="stSidebar"] {
  z-index: 100 !important;
}

/* TOPBAR */
.cn-topbar {
  background: linear-gradient(180deg, rgba(7,11,23,0.97) 0%, rgba(7,11,23,0.93) 100%);
  border-bottom: 1px solid rgba(255,255,255,0.05);
  padding: 0 32px;
  height: 72px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin: 0 -1.75rem 32px;
  position: sticky;
  top: 0;
  z-index: 1000;
  backdrop-filter: blur(32px) saturate(1.8);
  -webkit-backdrop-filter: blur(32px) saturate(1.8);
}

.cn-topbar::after {
  content: '';
  position: absolute;
  bottom: 0; left: 0; right: 0;
  height: 2px;
  background: linear-gradient(90deg, var(--red) 0%, var(--orange) 20%, var(--yellow) 35%, var(--green) 50%, var(--cyan) 65%, var(--blue) 80%, var(--purple) 100%);
  background-size: 200% 100%;
  animation: rainbow-slide 6s linear infinite;
}

@keyframes rainbow-slide { 0% { background-position: 0% 0%; } 100% { background-position: 200% 0%; } }

.cn-logo {
  font-family: var(--font-display);
  font-weight: 800;
  font-size: 23px;
  color: var(--text);
  display: flex;
  align-items: center;
  gap: 14px;
  letter-spacing: -0.5px;
  text-decoration: none;
}

.cn-logo-mark {
  width: 44px; height: 44px;
  background: linear-gradient(135deg, var(--red), var(--red2));
  border-radius: 13px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 22px;
  animation: hb 2.2s ease-in-out infinite;
  flex-shrink: 0;
}

@keyframes hb {
  0%,100% { box-shadow: 0 0 0 0 rgba(255,51,72,0); transform: scale(1); }
  40%     { box-shadow: 0 0 0 12px rgba(255,51,72,0.2); transform: scale(1.05); }
  70%     { box-shadow: 0 0 0 22px rgba(255,51,72,0); transform: scale(1); }
}

.cn-topbar-right { display: flex; align-items: center; gap: 20px; }

.cn-topbar-loc {
  font-size: 12px;
  color: var(--text3);
  font-family: var(--font-mono);
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 6px 12px;
  background: rgba(255,255,255,0.03);
  border: 1px solid var(--border);
  border-radius: 8px;
}

.cn-topbar-loc::before {
  content: '';
  width: 7px; height: 7px;
  border-radius: 50%;
  background: var(--green);
  box-shadow: 0 0 10px var(--green);
  animation: loc-pulse 2s ease-in-out infinite;
  flex-shrink: 0;
}

@keyframes loc-pulse {
  0%,100% { box-shadow: 0 0 6px var(--green); }
  50%     { box-shadow: 0 0 16px var(--green), 0 0 24px rgba(0,229,122,0.3); }
}

.cn-status-pill {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 18px;
  border-radius: 22px;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 1.2px;
  text-transform: uppercase;
  font-family: var(--font-mono);
}

.status-online {
  background: rgba(0,229,122,0.08);
  border: 1px solid rgba(0,229,122,0.3);
  color: var(--green);
}

.status-critical {
  background: rgba(255,51,72,0.12);
  border: 1px solid rgba(255,51,72,0.5);
  color: var(--red);
  animation: crit-pill 1.2s ease-in-out infinite;
}

@keyframes crit-pill {
  0%,100% { opacity:1; } 50% { opacity:0.6; }
}

.cn-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.dot-online   { background: var(--green); box-shadow: 0 0 8px var(--green); }
.dot-critical { background: var(--red); box-shadow: 0 0 10px var(--red); animation: dot-blink 0.7s ease-in-out infinite; }
@keyframes dot-blink { 0%,100% { opacity:1; } 50% { opacity:0.15; } }

/* HERO STATS */
.cn-hero-stats {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 26px;
}

.cn-stat {
  border-radius: 18px;
  padding: 22px 20px 18px;
  position: relative;
  overflow: hidden;
  cursor: default;
  transition: transform 0.35s cubic-bezier(.22,1,.36,1), box-shadow 0.35s;
  border: 1px solid transparent;
}

.cn-stat:hover { transform: translateY(-8px) scale(1.02); }

.cn-stat.s-low  { background: linear-gradient(145deg, rgba(0,229,122,0.1) 0%, rgba(0,196,105,0.04) 100%); border-color: rgba(0,229,122,0.25); box-shadow: 0 4px 24px rgba(0,229,122,0.06); }
.cn-stat.s-med  { background: linear-gradient(145deg, rgba(41,121,255,0.1) 0%, rgba(26,95,214,0.04) 100%); border-color: rgba(41,121,255,0.25); box-shadow: 0 4px 24px rgba(41,121,255,0.06); }
.cn-stat.s-high { background: linear-gradient(145deg, rgba(255,107,43,0.1) 0%, rgba(232,85,32,0.04) 100%); border-color: rgba(255,107,43,0.25); box-shadow: 0 4px 24px rgba(255,107,43,0.06); }
.cn-stat.s-crit { background: linear-gradient(145deg, rgba(255,51,72,0.12) 0%, rgba(196,31,50,0.04) 100%); border-color: rgba(255,51,72,0.3); box-shadow: 0 4px 24px rgba(255,51,72,0.08); }

.cn-stat.s-low  .cn-stat-n { color: var(--green); }
.cn-stat.s-med  .cn-stat-n { color: var(--blue); }
.cn-stat.s-high .cn-stat-n { color: var(--orange); }
.cn-stat.s-crit .cn-stat-n { color: var(--red); }

.cn-stat-n {
  font-family: var(--font-display);
  font-size: 42px;
  font-weight: 800;
  line-height: 1;
  margin-bottom: 8px;
  letter-spacing: -2px;
}

.cn-stat-l {
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 2.5px;
  text-transform: uppercase;
  color: var(--text3);
  font-family: var(--font-mono);
}

.cn-stat-bar {
  position: absolute;
  bottom: 0; left: 0;
  height: 3px;
  width: 100%;
  border-radius: 0 0 18px 18px;
}

/* SECTION TITLES */
.cn-sec {
  font-family: var(--font-display);
  font-size: 10px;
  font-weight: 700;
  color: var(--text3);
  letter-spacing: 3px;
  text-transform: uppercase;
  margin: 0 0 18px;
  display: flex;
  align-items: center;
  gap: 10px;
}
.cn-sec::after { content: ''; flex: 1; height: 1px; background: linear-gradient(to right, var(--border), transparent); }

/* DISCLAIMER */
.cn-disc {
  background: linear-gradient(135deg, rgba(255,190,0,0.06) 0%, rgba(255,107,43,0.03) 100%);
  border: 1px solid rgba(255,190,0,0.2);
  border-left: 3px solid var(--yellow);
  border-radius: var(--radius);
  padding: 14px 22px;
  font-size: 13px;
  color: var(--text2);
  margin-bottom: 24px;
  line-height: 1.65;
}

/* LOCATION CARD */
.cn-loc {
  background: linear-gradient(135deg, var(--bg1), var(--bg2));
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 18px 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
  flex-wrap: wrap;
  gap: 14px;
  position: relative;
  overflow: hidden;
}

.cn-loc-info { display: flex; align-items: center; gap: 14px; }
.cn-loc-dot { width: 13px; height: 13px; border-radius: 50%; flex-shrink: 0; position: relative; }
.cn-loc-dot::after { content: ''; position: absolute; inset: -5px; border-radius: 50%; animation: ripple 2.2s ease-out infinite; }
@keyframes ripple { 0% { opacity: 0.7; transform: scale(1); } 100% { opacity: 0; transform: scale(2.5); } }

.ld-green  { background: var(--green); box-shadow: 0 0 14px rgba(0,229,122,0.7); }
.ld-green::after  { border: 2px solid var(--green); }
.ld-yellow { background: var(--yellow); box-shadow: 0 0 12px rgba(255,190,0,0.6); }
.ld-yellow::after { border: 2px solid var(--yellow); }
.ld-red    { background: var(--red); box-shadow: 0 0 12px rgba(255,51,72,0.6); }

.cn-loc-name { font-size: 15px; font-weight: 600; color: var(--text); }
.cn-loc-meta { font-size: 11px; color: var(--text3); margin-top: 3px; font-family: var(--font-mono); }

.cn-maps-btn {
  font-size: 12px;
  color: var(--cyan);
  text-decoration: none;
  font-weight: 600;
  padding: 9px 16px;
  border: 1px solid rgba(0,212,255,0.28);
  border-radius: 10px;
  transition: all 0.2s;
  background: rgba(0,212,255,0.06);
  white-space: nowrap;
  font-family: var(--font-mono);
}
.cn-maps-btn:hover { background: rgba(0,212,255,0.14); color: var(--cyan); transform: translateY(-2px); }

/* BUTTONS */
.stButton > button[kind="primary"] {
  background: linear-gradient(135deg, var(--red) 0%, var(--red2) 60%, #9a1525 100%) !important;
  border: none !important;
  color: white !important;
  font-family: var(--font-display) !important;
  font-weight: 800 !important;
  font-size: 15px !important;
  border-radius: var(--radius) !important;
  padding: 20px 32px !important;
  width: 100% !important;
  box-shadow: 0 8px 32px rgba(255,51,72,0.3) !important;
  transition: all 0.25s !important;
  text-transform: uppercase !important;
}
.stButton > button[kind="primary"]:hover {
  transform: translateY(-4px) !important;
  box-shadow: 0 16px 50px rgba(255,51,72,0.5) !important;
}

.stButton > button:not([kind="primary"]) {
  background: linear-gradient(135deg, var(--bg2), var(--bg3)) !important;
  border: 1px solid var(--border) !important;
  color: var(--text2) !important;
  border-radius: 11px !important;
  font-family: var(--font) !important;
  font-size: 13px !important;
  font-weight: 500 !important;
  transition: all 0.2s !important;
}
.stButton > button:not([kind="primary"]):hover {
  border-color: var(--border3) !important;
  color: var(--text) !important;
  transform: translateY(-2px) !important;
}

/* RESULT CARDS */
.cn-result {
  border-radius: 20px;
  overflow: hidden;
  margin: 16px 0;
  animation: slide-up 0.5s cubic-bezier(.22,1,.36,1);
}

@keyframes slide-up {
  from { opacity:0; transform:translateY(24px) scale(0.97); }
  to   { opacity:1; transform:translateY(0) scale(1); }
}

.cn-result-head {
  padding: 18px 26px;
  border-bottom: 1px solid rgba(255,255,255,0.04);
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}

.cn-result-body {
  padding: 26px;
  font-size: 14px;
  line-height: 1.95;
  color: var(--text2);
  white-space: pre-wrap;
  font-family: var(--font);
}

.r-crit { background: linear-gradient(160deg, rgba(255,51,72,0.1) 0%, rgba(7,11,23,0.98) 40%); border: 1px solid rgba(255,51,72,0.4); border-left: 5px solid var(--red); box-shadow: 0 8px 40px rgba(255,51,72,0.15); animation: slide-up 0.5s cubic-bezier(.22,1,.36,1), crit-glow 2.5s ease-in-out infinite; }
.r-high { background: linear-gradient(160deg, rgba(255,107,43,0.08) 0%, rgba(7,11,23,0.98) 40%); border: 1px solid rgba(255,107,43,0.35); border-left: 5px solid var(--orange); }
.r-med  { background: linear-gradient(160deg, rgba(41,121,255,0.08) 0%, rgba(7,11,23,0.98) 40%); border: 1px solid rgba(41,121,255,0.3); border-left: 5px solid var(--blue); }
.r-low  { background: linear-gradient(160deg, rgba(0,229,122,0.07) 0%, rgba(7,11,23,0.98) 40%); border: 1px solid rgba(0,229,122,0.28); border-left: 5px solid var(--green); }

@keyframes crit-glow {
  0%,100% { box-shadow: 0 8px 40px rgba(255,51,72,0.15); }
  50%     { box-shadow: 0 8px 60px rgba(255,51,72,0.32); }
}

.sev-badge {
  font-family: var(--font-mono);
  font-size: 10px;
  font-weight: 600;
  padding: 6px 16px;
  border-radius: 8px;
  letter-spacing: 2px;
  text-transform: uppercase;
  display: flex;
  align-items: center;
  gap: 8px;
}
.sev-badge::before { content: ''; width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }

.b-crit { background: rgba(255,51,72,0.12); color: #ff5569; border: 1px solid rgba(255,51,72,0.4); }
.b-crit::before { background: var(--red); box-shadow: 0 0 8px var(--red); animation: dot-blink 0.8s ease-in-out infinite; }
.b-high { background: rgba(255,107,43,0.1); color: #ff8450; border: 1px solid rgba(255,107,43,0.3); }
.b-high::before { background: var(--orange); }
.b-med  { background: rgba(41,121,255,0.1); color: #5a94ff; border: 1px solid rgba(41,121,255,0.28); }
.b-med::before  { background: var(--blue); }
.b-low  { background: rgba(0,229,122,0.08); color: #2ded8e; border: 1px solid rgba(0,229,122,0.22); }
.b-low::before  { background: var(--green); }

.result-ts { font-size: 11px; color: var(--text3); font-family: var(--font-mono); display: flex; align-items: center; gap: 6px; }
.result-ts::before { content: ''; width: 4px; height: 4px; background: var(--text3); border-radius: 50%; }

/* CRITICAL BANNER */
.cn-crit-banner {
  background: linear-gradient(135deg, rgba(255,51,72,0.18) 0%, rgba(255,107,43,0.08) 50%, rgba(255,51,72,0.15) 100%);
  border: 2px solid rgba(255,51,72,0.6);
  border-radius: var(--radius);
  padding: 24px 36px;
  text-align: center;
  font-family: var(--font-display);
  font-weight: 800;
  font-size: 17px;
  color: #ff5569;
  letter-spacing: 2.5px;
  text-transform: uppercase;
  animation: crit-banner 1.4s ease-in-out infinite;
  margin-top: 20px;
}
@keyframes crit-banner { 0%,100% { opacity:1; } 50% { opacity:0.55; } }

/* HOSPITAL CARDS */
.cn-hosp {
  background: linear-gradient(135deg, var(--bg1), var(--bg2));
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 18px 22px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
  transition: all 0.3s cubic-bezier(.22,1,.36,1);
  animation: slide-up 0.35s ease;
  position: relative;
  overflow: hidden;
}
.cn-hosp:hover { border-color: var(--border3); transform: translateX(8px); box-shadow: 0 8px 30px rgba(0,0,0,0.4); }
.cn-hosp-name { font-size: 14px; font-weight: 600; color: var(--text); margin-bottom: 7px; }
.cn-hosp-meta { font-size: 11px; color: var(--text3); display: flex; gap: 14px; flex-wrap: wrap; font-family: var(--font-mono); }

.cn-dir-btn {
  padding: 10px 18px;
  background: rgba(0,212,255,0.06);
  border: 1px solid rgba(0,212,255,0.22);
  border-radius: 10px;
  color: var(--cyan);
  font-size: 12px;
  font-weight: 600;
  text-decoration: none;
  white-space: nowrap;
  transition: all 0.2s;
  flex-shrink: 0;
  font-family: var(--font-mono);
}
.cn-dir-btn:hover { background: rgba(0,212,255,0.15); transform: translateY(-2px); }

/* DIVIDER */
.cn-div {
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--border), transparent);
  margin: 32px 0;
  position: relative;
}
.cn-div::after { content: '✦'; position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%); color: var(--text3); font-size: 10px; background: var(--bg); padding: 0 10px; }

/* FORM OVERRIDES */
.stTextArea textarea {
  background: var(--bg1) !important;
  border: 1px solid var(--border) !important;
  border-radius: 14px !important;
  color: var(--text) !important;
  font-family: var(--font) !important;
  font-size: 14px !important;
  line-height: 1.75 !important;
  caret-color: var(--red) !important;
  transition: border-color 0.25s, box-shadow 0.25s !important;
  resize: none !important;
}
.stTextArea textarea:focus { border-color: rgba(255,51,72,0.45) !important; box-shadow: 0 0 0 3px rgba(255,51,72,0.07) !important; }

.stTextInput input { background: var(--bg1) !important; border: 1px solid var(--border) !important; border-radius: 11px !important; color: var(--text) !important; font-family: var(--font) !important; transition: border-color 0.25s !important; }
.stTextInput input:focus { border-color: rgba(255,51,72,0.4) !important; }

.stNumberInput input { background: var(--bg1) !important; border-color: var(--border) !important; color: var(--text) !important; }

div[data-baseweb="select"] > div { background: var(--bg1) !important; border-color: var(--border) !important; color: var(--text) !important; border-radius: 11px !important; }
div[data-baseweb="popover"] ul { background: var(--bg2) !important; border: 1px solid var(--border) !important; border-radius: 11px !important; }
div[data-baseweb="popover"] li { color: var(--text) !important; }
div[data-baseweb="popover"] li:hover { background: var(--bg3) !important; }

/* SIDEBAR */
section[data-testid="stSidebar"] {
  background: linear-gradient(180deg, rgba(7,11,23,0.99) 0%, rgba(11,16,32,0.99) 100%) !important;
  border-right: 1px solid var(--border) !important;
}
section[data-testid="stSidebar"] * { color: var(--text2) !important; }
section[data-testid="stSidebar"] h1, section[data-testid="stSidebar"] h2, section[data-testid="stSidebar"] h3 { color: var(--text) !important; }
section[data-testid="stSidebar"] strong { color: var(--text) !important; }

section[data-testid="stSidebar"] .stRadio label {
  background: linear-gradient(135deg, var(--bg2), var(--bg3)) !important;
  border: 1px solid var(--border) !important;
  border-radius: 11px !important;
  padding: 11px 16px !important;
  font-size: 14px !important;
  font-weight: 500 !important;
  color: var(--text2) !important;
  cursor: pointer !important;
  transition: all 0.2s !important;
  display: flex !important;
  align-items: center !important;
  gap: 8px !important;
  margin: 0 !important;
}
section[data-testid="stSidebar"] .stRadio label:hover { border-color: var(--border3) !important; color: var(--text) !important; transform: translateX(4px) !important; }
section[data-testid="stSidebar"] .stRadio > div > label > div:first-child { display: none !important; }

/* PROGRESS */
.stProgress > div > div { background: linear-gradient(90deg, var(--red), var(--orange), var(--yellow)) !important; border-radius: 4px !important; }

/* HINTS */
.cn-hint { background: linear-gradient(135deg, rgba(255,190,0,0.08), rgba(255,107,43,0.04)); border: 1px solid rgba(255,190,0,0.3); border-left: 3px solid var(--yellow); border-radius: 11px; padding: 13px 20px; font-size: 13px; color: #ffe066; margin-bottom: 14px; line-height: 1.65; }
.cn-info { background: linear-gradient(135deg, var(--bg1), var(--bg2)); border: 1px solid var(--border); border-radius: 11px; padding: 14px 20px; font-size: 13px; color: var(--text2); margin-bottom: 16px; }

/* SCROLLBAR */
::-webkit-scrollbar { width: 5px; }
::-webkit-scrollbar-track { background: var(--bg); }
::-webkit-scrollbar-thumb { background: linear-gradient(180deg, var(--border2), var(--border)); border-radius: 3px; }

hr { border-color: var(--border) !important; margin: 24px 0 !important; }
.stSpinner > div { border-top-color: var(--red) !important; }

/* FOOTER */
.cn-footer { text-align: center; padding: 32px 0 16px; font-size: 11px; color: var(--text3); font-family: var(--font-mono); letter-spacing: 0.5px; }
.cn-footer::before { content: ''; display: block; width: 120px; height: 1px; background: linear-gradient(90deg, transparent, var(--border), transparent); margin: 0 auto 20px; }

/* LANGUAGE BAR */
.cn-lang-wrap { background: linear-gradient(135deg, rgba(255,255,255,0.02), transparent); border: 1px solid var(--border); border-radius: var(--radius); padding: 18px 22px; margin-bottom: 24px; }
.cn-lang-label { font-size: 9px; font-weight: 700; color: var(--text3); letter-spacing: 2.5px; text-transform: uppercase; font-family: var(--font-mono); margin-bottom: 12px; }

/* VOICE BAR */
.cn-voice-bar { display: flex; align-items: center; gap: 14px; padding: 14px 20px; background: linear-gradient(135deg, rgba(0,229,122,0.08), rgba(0,212,255,0.04)); border: 1px solid rgba(0,229,122,0.25); border-radius: 12px; font-size: 13px; color: var(--green); font-weight: 600; margin-top: 12px; }
.cn-wave { display: flex; gap: 4px; align-items: center; height: 22px; }
.cn-wave span { width: 3px; border-radius: 3px; background: linear-gradient(180deg, var(--cyan), var(--green)); animation: wave 0.8s ease-in-out infinite; }
.cn-wave span:nth-child(1) { height: 5px; animation-delay: 0s; }
.cn-wave span:nth-child(2) { height: 15px; animation-delay: 0.1s; }
.cn-wave span:nth-child(3) { height: 22px; animation-delay: 0.2s; }
.cn-wave span:nth-child(4) { height: 13px; animation-delay: 0.15s; }
.cn-wave span:nth-child(5) { height: 7px; animation-delay: 0.05s; }
@keyframes wave { 0%,100% { transform: scaleY(0.3); opacity: 0.5; } 50% { transform: scaleY(1); opacity: 1; } }

.stDownloadButton > button { background: linear-gradient(135deg, var(--bg2), var(--bg3)) !important; border: 1px solid var(--border) !important; color: var(--text2) !important; border-radius: 11px !important; font-family: var(--font) !important; transition: all 0.2s !important; }
.stDownloadButton > button:hover { border-color: var(--border3) !important; color: var(--text) !important; transform: translateY(-2px) !important; }
</style>
""", unsafe_allow_html=True)

# ── Translations ──────────────────────────────────────────────────
UI_TEXT = {
    "English": {
        "flag":"🇬🇧","name":"English",
        "reanalyze_hint":"Previous result was in a different language. Press Analyze again.",
        "section_analyze":"Emergency Analysis",
        "placeholder":"e.g. A 45-year-old man has severe chest pain, difficulty breathing, and is sweating heavily...",
        "textarea_label":"Describe the emergency situation:",
        "analyze_btn":"🚨  Analyze Emergency",
        "analyzing":"🚑 Analyzing...",
        "warn_empty":"Please describe the emergency situation first.",
        "ai_result":"AI Analysis Result",
        "download":"📄 Download Summary",
        "crit_banner":"🚨 CRITICAL EMERGENCY — CALL 108 IMMEDIATELY 🚨",
        "voice_btn":"🎙️ Voice",
        "hospitals_title":"Nearby Hospitals",
        "city_placeholder":"e.g. Hyderabad, Banjara Hills",
        "city_label":"City or area:",
        "gps_search_btn":"📍 Search Near GPS",
        "city_search_btn":"🔍 Search by City",
        "gps_first":"Detect GPS first ↑",
        "no_city":"Please enter a city name.",
        "call_title":"Quick Emergency Calls",
        "firstaid_title":"First Aid Reference",
        "disclaimer":"First-aid guidance only — not a substitute for professional medical care. In any life-threatening situation call <strong style='color:#ff5569'>108</strong> immediately.",
        "loc_title":"Location",
        "gps_btn":"📍 Detect My GPS Location",
        "loc_hint":"Click the button above to detect your GPS location",
        "view_maps":"View on Maps →",
        "ip_btn":"📡 Use IP Location Instead",
        "lang_label":"Language",
        "age_label":"Patient Age",
        "blood_label":"Blood Group",
        "allergy_label":"Allergies",
        "conditions_label":"Pre-existing Conditions",
        "contacts_title":"Emergency Numbers",
        "log_title":"Session Log",
        "loc_sidebar":"Location",
    },
    "Hindi": {
        "flag":"🇮🇳","name":"हिंदी",
        "reanalyze_hint":"पिछला परिणाम दूसरी भाषा में था। हिंदी में पाने के लिए फिर से विश्लेषण करें।",
        "section_analyze":"आपातकालीन विश्लेषण",
        "placeholder":"उदा. 45 वर्षीय व्यक्ति को सीने में तेज दर्द...",
        "textarea_label":"आपातकालीन स्थिति का वर्णन करें:",
        "analyze_btn":"🚨 विश्लेषण करें",
        "analyzing":"🚑 विश्लेषण हो रहा है...",
        "warn_empty":"कृपया पहले स्थिति का वर्णन करें।",
        "ai_result":"AI विश्लेषण परिणाम",
        "download":"📄 सारांश डाउनलोड",
        "crit_banner":"🚨 गंभीर आपातकाल — तुरंत 108 पर कॉल करें 🚨",
        "voice_btn":"🎙️ बोलें",
        "hospitals_title":"नज़दीकी अस्पताल",
        "city_placeholder":"उदा. हैदराबाद",
        "city_label":"शहर या क्षेत्र:",
        "gps_search_btn":"📍 GPS से खोजें",
        "city_search_btn":"🔍 शहर से खोजें",
        "gps_first":"पहले GPS चालू करें ↑",
        "no_city":"कृपया शहर का नाम दर्ज करें।",
        "call_title":"आपातकालीन कॉल",
        "firstaid_title":"प्राथमिक उपचार",
        "disclaimer":"यह केवल मार्गदर्शन है। तुरंत <strong style='color:#ff5569'>108</strong> पर कॉल करें।",
        "loc_title":"स्थान",
        "gps_btn":"📍 GPS स्थान पता लगाएं",
        "loc_hint":"स्थान जानने के लिए ऊपर बटन दबाएं",
        "view_maps":"नक्शे पर देखें →",
        "ip_btn":"📡 IP स्थान उपयोग करें",
        "lang_label":"भाषा",
        "age_label":"मरीज की उम्र",
        "blood_label":"ब्लड ग्रुप",
        "allergy_label":"एलर्जी",
        "conditions_label":"पहले से बीमारियां",
        "contacts_title":"आपातकालीन नंबर",
        "log_title":"सत्र लॉग",
        "loc_sidebar":"स्थान",
    },
    "Telugu": {
        "flag":"🏳","name":"తెలుగు",
        "reanalyze_hint":"మునుపటి ఫలితం వేరే భాషలో ఉంది. తెలుగులో పొందడానికి మళ్ళీ విశ్లేషించండి.",
        "section_analyze":"అత్యవసర విశ్లేషణ",
        "placeholder":"ఉదా. 45 సంవత్సరాల వ్యక్తికి తీవ్రమైన ఛాతీ నొప్పి...",
        "textarea_label":"అత్యవసర పరిస్థితిని వివరించండి:",
        "analyze_btn":"🚨 విశ్లేషించు",
        "analyzing":"🚑 విశ్లేషిస్తున్నాము...",
        "warn_empty":"దయచేసి పరిస్థితిని వివరించండి.",
        "ai_result":"AI విశ్లేషణ ఫలితం",
        "download":"📄 సారాంశం డౌన్‌లోడ్",
        "crit_banner":"🚨 తీవ్రమైన అత్యవసరం — వెంటనే 108 కు కాల్ చేయండి 🚨",
        "voice_btn":"🎙️ మాట్లాడు",
        "hospitals_title":"సమీప ఆసుపత్రులు",
        "city_placeholder":"ఉదా. హైదరాబాద్",
        "city_label":"నగరం లేదా ప్రాంతం:",
        "gps_search_btn":"📍 GPS ద్వారా వెతకండి",
        "city_search_btn":"🔍 నగరం పేరుతో",
        "gps_first":"ముందు GPS చెక్ చేయండి ↑",
        "no_city":"నగరం పేరు నమోదు చేయండి.",
        "call_title":"అత్యవసర కాల్‌లు",
        "firstaid_title":"ప్రాథమిక చికిత్స",
        "disclaimer":"ప్రాణాంతక స్థితిలో వెంటనే <strong style='color:#ff5569'>108</strong> కు కాల్ చేయండి.",
        "loc_title":"స్థానం",
        "gps_btn":"📍 GPS స్థానాన్ని గుర్తించండి",
        "loc_hint":"స్థానం గుర్తించడానికి పైన బటన్ నొక్కండి",
        "view_maps":"మ్యాప్‌లో చూడండి →",
        "ip_btn":"📡 IP స్థానం ఉపయోగించండి",
        "lang_label":"భాష",
        "age_label":"రోగి వయస్సు",
        "blood_label":"రక్త సమూహం",
        "allergy_label":"అలర్జీలు",
        "conditions_label":"ముందస్తు వ్యాధులు",
        "contacts_title":"అత్యవసర నంబర్లు",
        "log_title":"సెషన్ లాగ్",
        "loc_sidebar":"స్థానం",
    },
    "Tamil": {
        "flag":"🏳","name":"தமிழ்",
        "reanalyze_hint":"முந்தைய பதில் வேறு மொழியில். தமிழில் பெற மீண்டும் பகுப்பாய்வு செய்யவும்.",
        "section_analyze":"அவசர பகுப்பாய்வு",
        "placeholder":"எ.கா. 45 வயது நபருக்கு மார்பு வலி...",
        "textarea_label":"அவசர நிலையை விவரிக்கவும்:",
        "analyze_btn":"🚨 பகுப்பாய்வு செய்",
        "analyzing":"🚑 பகுப்பாய்வு செய்கிறோம்...",
        "warn_empty":"அவசர நிலையை விவரிக்கவும்.",
        "ai_result":"AI பகுப்பாய்வு முடிவு",
        "download":"📄 சுருக்கம் பதிவிறக்கு",
        "crit_banner":"🚨 அவசர நிலை — உடனடியாக 108 ஐ அழைக்கவும் 🚨",
        "voice_btn":"🎙️ பேசு",
        "hospitals_title":"அருகிலுள்ள மருத்துவமனைகள்",
        "city_placeholder":"எ.கா. சென்னை",
        "city_label":"நகரம் அல்லது பகுதி:",
        "gps_search_btn":"📍 GPS மூலம் தேடு",
        "city_search_btn":"🔍 நகரம் பெயரில்",
        "gps_first":"முதலில் GPS இயக்கவும் ↑",
        "no_city":"நகரம் பெயரை உள்ளிடவும்.",
        "call_title":"அவசர அழைப்புகள்",
        "firstaid_title":"முதலுதவி வழிகாட்டி",
        "disclaimer":"உயிருக்கு ஆபத்தில் உடனே <strong style='color:#ff5569'>108</strong> ஐ அழைக்கவும்.",
        "loc_title":"இருப்பிடம்",
        "gps_btn":"📍 GPS இருப்பிடத்தை கண்டறி",
        "loc_hint":"GPS இயக்க மேலே உள்ள பொத்தானை அழுத்தவும்",
        "view_maps":"வரைபடத்தில் காண்க →",
        "ip_btn":"📡 IP இருப்பிடம் பயன்படுத்து",
        "lang_label":"மொழி",
        "age_label":"நோயாளி வயது",
        "blood_label":"இரத்த வகை",
        "allergy_label":"ஒவ்வாமை",
        "conditions_label":"முன்பிருந்த நோய்கள்",
        "contacts_title":"அவசர எண்கள்",
        "log_title":"அமர்வு பதிவு",
        "loc_sidebar":"இருப்பிடம்",
    },
    "Kannada": {
        "flag":"🏳","name":"ಕನ್ನಡ",
        "reanalyze_hint":"ಹಿಂದಿನ ಫಲಿತಾಂಶ ಬೇರೆ ಭಾಷೆಯಲ್ಲಿತ್ತು. ಕನ್ನಡದಲ್ಲಿ ಪಡೆಯಲು ಮತ್ತೆ ವಿಶ್ಲೇಷಿಸಿ.",
        "section_analyze":"ತುರ್ತು ವಿಶ್ಲೇಷಣೆ",
        "placeholder":"ಉದಾ. 45 ವರ್ಷದ ವ್ಯಕ್ತಿಗೆ ಎದೆ ನೋವು...",
        "textarea_label":"ತುರ್ತು ಪರಿಸ್ಥಿತಿಯನ್ನು ವಿವರಿಸಿ:",
        "analyze_btn":"🚨 ವಿಶ್ಲೇಷಿಸಿ",
        "analyzing":"🚑 ವಿಶ್ಲೇಷಿಸಲಾಗುತ್ತಿದೆ...",
        "warn_empty":"ತುರ್ತು ಪರಿಸ್ಥಿತಿಯನ್ನು ವಿವರಿಸಿ.",
        "ai_result":"AI ವಿಶ್ಲೇಷಣಾ ಫಲಿತಾಂಶ",
        "download":"📄 ಸಾರಾಂಶ ಡೌನ್‌ಲೋಡ್",
        "crit_banner":"🚨 ತುರ್ತು — ತಕ್ಷಣ 108 ಗೆ ಕರೆ ಮಾಡಿ 🚨",
        "voice_btn":"🎙️ ಮಾತಾಡು",
        "hospitals_title":"ಹತ್ತಿರದ ಆಸ್ಪತ್ರೆಗಳು",
        "city_placeholder":"ಉದಾ. ಬೆಂಗಳೂರು",
        "city_label":"ನಗರ ಅಥವಾ ಪ್ರದೇಶ:",
        "gps_search_btn":"📍 GPS ಮೂಲಕ ಹುಡುಕಿ",
        "city_search_btn":"🔍 ನಗರದ ಹೆಸರಿನಿಂದ",
        "gps_first":"ಮೊದಲು GPS ಪತ್ತೆ ↑",
        "no_city":"ನಗರದ ಹೆಸರನ್ನು ನಮೂದಿಸಿ.",
        "call_title":"ತುರ್ತು ಕರೆಗಳು",
        "firstaid_title":"ಪ್ರಥಮ ಚಿಕಿತ್ಸಾ ಮಾರ್ಗದರ್ಶಿ",
        "disclaimer":"ಜೀವಕ್ಕೆ ಅಪಾಯದಲ್ಲಿ ತಕ್ಷಣ <strong style='color:#ff5569'>108</strong> ಗೆ ಕರೆ ಮಾಡಿ.",
        "loc_title":"ಸ್ಥಳ",
        "gps_btn":"📍 GPS ಸ್ಥಳ ಪತ್ತೆ ಮಾಡಿ",
        "loc_hint":"GPS ಸಕ್ರಿಯಗೊಳಿಸಲು ಮೇಲಿನ ಬಟನ್ ಒತ್ತಿ",
        "view_maps":"ನಕ್ಷೆಯಲ್ಲಿ ನೋಡಿ →",
        "ip_btn":"📡 IP ಸ್ಥಳ ಬಳಸಿ",
        "lang_label":"ಭಾಷೆ",
        "age_label":"ರೋಗಿಯ ವಯಸ್ಸು",
        "blood_label":"ರಕ್ತದ ಗುಂಪು",
        "allergy_label":"ಅಲರ್ಜಿಗಳು",
        "conditions_label":"ಮೊದಲಿನ ಕಾಯಿಲೆಗಳು",
        "contacts_title":"ತುರ್ತು ಸಂಖ್ಯೆಗಳು",
        "log_title":"ಸೆಷನ್ ಲಾಗ್",
        "loc_sidebar":"ಸ್ಥಳ",
    },
}

LANG_KEYS  = list(UI_TEXT.keys())
LANG_CODES = {"English":"en-IN","Hindi":"hi-IN","Telugu":"te-IN","Tamil":"ta-IN","Kannada":"kn-IN"}
LISTEN_LABEL = {
    "English":"🎙️ Listening… speak clearly",
    "Hindi":  "🎙️ सुन रहा हूँ… स्पष्ट बोलें",
    "Telugu": "🎙️ వింటున్నాను… స్పష్టంగా మాట్లాడండి",
    "Tamil":  "🎙️ கேட்கிறேன்… தெளிவாக பேசுங்கள்",
    "Kannada":"🎙️ ಕೇಳುತ್ತಿದ್ದೇನೆ… ಸ್ಪಷ್ಟವಾಗಿ ಮಾತನಾಡಿ",
}

# ── Session state ─────────────────────────────────────────────────
DEFAULTS = {
    "system_status": "ONLINE",
    "history": [],
    "voice_input": "",
    "gps_lat": None, "gps_lon": None, "gps_city": "",
    "gps_status": "not_requested",
    "counts": {"LOW":0,"MEDIUM":0,"HIGH":0,"CRITICAL":0},
    "language": "English",
    "last_result": None, "last_severity": None,
    "last_language": "English",
}
for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

# ── Helper functions ──────────────────────────────────────────────
def voice_to_text(language="English"):
    if not SR_AVAILABLE:
        st.warning("Voice input unavailable. Install: `pip install SpeechRecognition pyaudio`")
        return ""
    r = sr.Recognizer()
    r.energy_threshold = 300
    r.dynamic_energy_threshold = True
    try:
        with sr.Microphone() as src:
            st.markdown(
                f'<div class="cn-voice-bar">'
                f'<div class="cn-wave"><span></span><span></span><span></span><span></span><span></span></div>'
                f'{LISTEN_LABEL.get(language,"")}</div>',
                unsafe_allow_html=True
            )
            r.adjust_for_ambient_noise(src, duration=1)
            audio = r.listen(src, timeout=6, phrase_time_limit=12)
        return r.recognize_google(audio, language=LANG_CODES.get(language,"en-IN"))
    except sr.WaitTimeoutError:
        st.warning("No speech detected. Try again.")
        return ""
    except sr.UnknownValueError:
        st.warning("Could not understand. Please speak more clearly.")
        return ""
    except Exception as e:
        st.error(f"Microphone error: {e}")
        return ""

def get_ip_location():
    try:
        d = requests.get("https://ipinfo.io/json", timeout=5).json()
        loc = d.get("loc","")
        if loc:
            lat, lon = loc.split(",")
            return float(lat), float(lon), f"{d.get('city','')}, {d.get('region','')}"
    except Exception:
        pass
    return None, None, ""

def reverse_geocode(lat, lon):
    try:
        r = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={"lat": lat, "lon": lon, "format": "json"},
            headers={"User-Agent": "CareNowAI/2.1"},
            timeout=5
        ).json()
        a = r.get("address", {})
        city = (a.get("city") or a.get("town") or a.get("suburb") or a.get("village") or "")
        return f"{city}, {a.get('state','')}".strip(", ")
    except Exception:
        return ""

@st.cache_data(ttl=300)
def find_hospitals_by_coords(lat, lon):
    q = (f'[out:json];(node["amenity"="hospital"](around:5000,{lat},{lon});'
         f'node["amenity"="clinic"](around:5000,{lat},{lon}););out body 10;')
    try:
        return requests.post(
            "https://overpass-api.de/api/interpreter",
            data=q, headers={"User-Agent":"CareNowAI/2.1"}, timeout=10
        ).json().get("elements", [])
    except Exception:
        return []

@st.cache_data(ttl=300)
def find_hospitals_by_city(city):
    try:
        g = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": city, "format": "json", "limit": 1},
            headers={"User-Agent":"CareNowAI/2.1"},
            timeout=5
        ).json()
        if not g:
            return [], None, None
        lat, lon = float(g[0]["lat"]), float(g[0]["lon"])
        return find_hospitals_by_coords(lat, lon), lat, lon
    except Exception:
        return [], None, None

def analyze_emergency(user_input, age, allergies, blood_group, conditions, language):
    ag = "child" if age <= 12 else "elderly" if age >= 60 else "adult"
    cw = ["chest pain","unconscious","not breathing","heavy bleeding","seizure",
          "stroke","heart attack","burn","accident","choking","overdose","poisoning","drowning"]
    cw_local = ["సీనలో నొప్పి","بیہوش","ఛాతీ నొప్పి","మూర్చ","ఊపిరి","மார்பு வலி","சுவாசம்","ಎದೆ ನೋವು","ಉಸಿರು"]
    is_critical = (any(w in user_input.lower() for w in cw) or any(w in user_input for w in cw_local))
    flagged = ("CRITICAL CASE: " + user_input) if is_critical else user_input

    mc = ""
    if allergies.strip():                        mc += f"\n- Allergies: {allergies}"
    if blood_group and blood_group != "Unknown": mc += f"\n- Blood Group: {blood_group}"
    if conditions.strip():                       mc += f"\n- Conditions: {conditions}"

    lang_instruction = ""
    if language == "Hindi":
        lang_instruction = "\nIMPORTANT: Write ALL content in Hindi (हिंदी). Do NOT translate the SEVERITY_TAG line."
    elif language == "Telugu":
        lang_instruction = "\nIMPORTANT: Write ALL content in Telugu (తెలుగు). Do NOT translate the SEVERITY_TAG line."
    elif language == "Tamil":
        lang_instruction = "\nIMPORTANT: Write ALL content in Tamil (தமிழ்). Do NOT translate the SEVERITY_TAG line."
    elif language == "Kannada":
        lang_instruction = "\nIMPORTANT: Write ALL content in Kannada (ಕನ್ನಡ). Do NOT translate the SEVERITY_TAG line."

    prompt = f"""You are a certified emergency medical first-aid assistant.{lang_instruction}

PATIENT: Age group: {ag} (Age: {age})
{"Medical History:" + mc if mc else "No prior medical history."}

TRIAGE RULES:
- Cardiac arrest/not breathing/heavy bleeding/seizure/stroke → CRITICAL
- Severe pain/major burns/fractures/high fever → HIGH
- Moderate pain/minor burns/vomiting → MEDIUM
- Minor cuts/mild pain/general questions → LOW

STRICT OUTPUT FORMAT:
SEVERITY_TAG: [ONE word only: LOW or MEDIUM or HIGH or CRITICAL — ALWAYS in English]

[Full first-aid response in {language} covering:]
1. Immediate First Aid Steps (numbered)
2. Warning Signs to Watch
3. When to Call Emergency Services (108)
4. Confidence: High / Medium / Low

RULES:
- SEVERITY_TAG line must always be in English exactly as shown
- All other content in {language}
- Simple, action-focused language — no medical jargon

EMERGENCY: {flagged}"""

    resp = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role":"system","content":f"Emergency medical first-aid assistant. Always output SEVERITY_TAG in English. Respond in {language}."},
            {"role":"user","content":prompt}
        ],
        temperature=0.1,
        max_tokens=700
    )
    return resp.choices[0].message.content

def get_severity(text):
    m = re.search(r'SEVERITY_TAG\s*:\s*(CRITICAL|HIGH|MEDIUM|LOW)', text, re.IGNORECASE)
    if m:
        return m.group(1).upper()
    tu = text.upper()
    if "CRITICAL" in tu: return "CRITICAL"
    if "HIGH"     in tu: return "HIGH"
    if "MEDIUM"   in tu: return "MEDIUM"
    return "LOW"

def render_result_card(result, severity):
    cfg = {
        "CRITICAL": ("r-crit","b-crit","🔴  CRITICAL"),
        "HIGH":     ("r-high","b-high","🟠  HIGH"),
        "MEDIUM":   ("r-med", "b-med", "🔵  MEDIUM"),
        "LOW":      ("r-low", "b-low", "🟢  LOW"),
    }
    card_cls, badge_cls, label = cfg.get(severity, cfg["LOW"])
    clean = re.sub(r'SEVERITY_TAG\s*:\s*(CRITICAL|HIGH|MEDIUM|LOW)\s*\n?', '', result, flags=re.IGNORECASE).strip()
    safe  = clean.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;")
    ts    = datetime.now().strftime("%H:%M:%S")
    st.markdown(
        f'<div class="cn-result {card_cls}">'
        f'<div class="cn-result-head">'
        f'<span class="sev-badge {badge_cls}">{label}</span>'
        f'<span class="result-ts">Analysis complete · {ts}</span>'
        f'</div>'
        f'<div class="cn-result-body">{safe}</div>'
        f'</div>',
        unsafe_allow_html=True
    )

def render_hospital_cards(hospitals, user_lat, user_lon):
    if not hospitals:
        st.warning("No hospitals found nearby. Try a broader city name.")
        return
    if user_lat and GEO_AVAILABLE:
        hospitals = sorted(
            [p for p in hospitals if p.get("lat") and p.get("lon")],
            key=lambda p: geodesic((user_lat,user_lon),(p["lat"],p["lon"])).km
        )
    else:
        hospitals = [p for p in hospitals if p.get("lat") and p.get("lon")]
    st.markdown(f'<p class="cn-sec" style="margin-top:8px">🏥 {len(hospitals)} results — sorted by distance</p>', unsafe_allow_html=True)
    for place in hospitals:
        name  = place.get("tags",{}).get("name","Unnamed Hospital")
        h_lat = place.get("lat")
        h_lon = place.get("lon")
        if not h_lat or not h_lon:
            continue
        phone    = place.get("tags",{}).get("phone","")
        has_emrg = place.get("tags",{}).get("emergency") == "yes"
        dist     = geodesic((user_lat,user_lon),(h_lat,h_lon)).km if (user_lat and GEO_AVAILABLE) else None
        dist_txt = f"📏 {dist:.1f} km" if dist is not None else "📏 —"
        directions = f"https://www.google.com/maps/dir/?api=1&destination={h_lat},{h_lon}"
        ph = f'<span>📞 {phone}</span>' if phone else ""
        eh = '<span style="color:var(--green)">✅ Emergency</span>' if has_emrg else ""
        st.markdown(
            f'<div class="cn-hosp">'
            f'<div><div class="cn-hosp-name">🏥 {name}</div>'
            f'<div class="cn-hosp-meta"><span>{dist_txt}</span>{ph}{eh}</div></div>'
            f'<a href="{directions}" target="_blank" class="cn-dir-btn">🧭 Directions</a>'
            f'</div>',
            unsafe_allow_html=True
        )

# ── First Aid Data ────────────────────────────────────────────────
FA_DATA = {
    "🫀 CPR — Adult": ["Call 108 immediately. Do not delay.","Place heel of hand on the centre of the chest.","Push hard and fast — 30 compressions at 100–120/min, depth ≥ 5 cm.","Give 2 rescue breaths if trained (tilt head, lift chin).","Continue until help arrives or the person breathes normally."],
    "🍽️ Choking — Heimlich": ["Call 108 if the person cannot speak or breathe.","Stand behind the person and lean them slightly forward.","Give 5 firm back blows between shoulder blades with heel of hand.","Give 5 abdominal thrusts — hands above navel, thrust inward and upward.","Alternate back blows and abdominal thrusts until dislodged or help arrives."],
    "🔥 Burns": ["Cool immediately under cool running water for at least 20 minutes.","Do NOT use ice, butter, toothpaste, or any cream.","Cover loosely with a clean, non-fluffy cloth or cling film.","Do NOT pop blisters — risk of infection.","Seek medical help for burns larger than palm, on face/hands/genitals, or deep burns."],
    "🩸 Severe Bleeding": ["Apply firm direct pressure with a clean cloth or bandage.","Do NOT remove the cloth — add more material on top if soaked through.","Maintain constant firm pressure for at least 10 minutes.","Elevate the injured limb above heart level if possible.","Call 108 immediately for severe, uncontrolled, or spurting bleeding."],
    "⚡ Seizure": ["Clear the area — remove hard or sharp objects immediately.","Do NOT hold down or restrain the person.","Place something soft under their head to prevent injury.","Turn gently onto their side after convulsions stop (recovery position).","Call 108 if the seizure lasts more than 5 minutes or the person doesn't regain consciousness."],
    "💉 Diabetic Emergency": ["If conscious and able to swallow — give sugary drink, glucose tablets, or sweet food.","If unconscious — do NOT give anything by mouth, call 108.","Loosen tight clothing and keep the person comfortable.","If no improvement in 15 minutes after giving sugar — call 108.","Note time of onset and any medications taken — share with paramedics."],
    "🐍 Snake / Animal Bite": ["Keep the person calm and still — movement spreads venom faster.","Immobilise the bitten limb below heart level.","Do NOT cut, suck the wound, or apply a tourniquet.","Remove rings/watches near the bite in case of swelling.","Call 108 immediately and note the snake's appearance if safe to do so."],
}

# ── SIDEBAR ───────────────────────────────────────────────────────
LANG_DISPLAY   = [f'{UI_TEXT[k]["flag"]} {UI_TEXT[k]["name"]}' for k in LANG_KEYS]
DISPLAY_TO_KEY = {f'{UI_TEXT[k]["flag"]} {UI_TEXT[k]["name"]}': k for k in LANG_KEYS}

with st.sidebar:
    render_sidebar_user()  
    st.markdown("## ⚙️ Settings")
    st.divider()
    st.markdown("#### 🌐 Language / भाषा / భాష")
    current_display  = f'{UI_TEXT[st.session_state["language"]]["flag"]} {UI_TEXT[st.session_state["language"]]["name"]}'
    selected_display = st.radio("select_language", options=LANG_DISPLAY, index=LANG_DISPLAY.index(current_display), label_visibility="collapsed")
    selected_key = DISPLAY_TO_KEY[selected_display]
    if selected_key != st.session_state["language"]:
        st.session_state["language"] = selected_key
        st.session_state["voice_input"] = ""
        st.rerun()

    language = st.session_state["language"]
    t = UI_TEXT[language]

    st.divider()
    st.markdown("#### 👤 Patient Profile")
    age         = st.number_input(t["age_label"], 0, 120, 25)
    blood_group = st.selectbox(t["blood_label"], ["Unknown","A+","A-","B+","B-","O+","O-","AB+","AB-"])
    allergies   = st.text_input(t["allergy_label"], placeholder="e.g. Penicillin")
    conditions  = st.text_input(t["conditions_label"], placeholder="e.g. Diabetes")

    st.divider()
    st.markdown(f"#### 📍 {t['loc_sidebar']}")
    if st.session_state.gps_status == "granted":
        st.success(f"🛰 GPS Active\n**{st.session_state.gps_city}**")
        st.caption(f"Lat: {st.session_state.gps_lat:.4f} · Lon: {st.session_state.gps_lon:.4f}")
    elif st.session_state.gps_status == "ip_fallback":
        st.warning(f"📡 IP Location\n**{st.session_state.gps_city}**")
    elif st.session_state.gps_status == "denied":
        st.error("📵 GPS access denied by browser")
    else:
        st.info("Location not yet detected")

    st.divider()
    st.markdown(f"#### 🚨 {t['contacts_title']}")
    st.markdown("| Service | Number |\n|---|---|\n| 🚑 Ambulance | **108** |\n| 🚓 Police | **100** |\n| 🔥 Fire | **101** |\n| 👩‍⚕️ Women Helpline | **1091** |\n| 🏥 AIIMS | **011-26588500** |")

    st.divider()
    if st.session_state.history:
        st.markdown(f"#### 📋 {t['log_title']} (last 5)")
        icons = {"CRITICAL":"🔴","HIGH":"🟠","MEDIUM":"🔵","LOW":"🟢"}
        for entry in reversed(st.session_state.history[-5:]):
            with st.expander(f"{icons.get(entry['severity'],'⚪')} {entry['time']} — {entry['severity']}"):
                st.caption(entry["summary"])

# Re-read after sidebar
language = st.session_state["language"]
t = UI_TEXT[language]

# ── TOPBAR ────────────────────────────────────────────────────────
bc = "status-critical" if st.session_state.system_status == "CRITICAL" else "status-online"
bd = "dot-critical"    if st.session_state.system_status == "CRITICAL" else "dot-online"
bt = "⚠ CRITICAL MODE" if st.session_state.system_status == "CRITICAL" else "SYSTEM ONLINE"
city_label = st.session_state.gps_city or "Hyderabad, IN"
st.markdown(
    f'<div class="cn-topbar">'
    f'<div class="cn-logo"><div class="cn-logo-mark">🚑</div>CareNow<span style="color:var(--red)">AI</span></div>'
    f'<div class="cn-topbar-right">'
    f'<span class="cn-topbar-loc">{city_label}</span>'
    f'<div class="cn-status-pill {bc}"><div class="cn-dot {bd}"></div>{bt}</div>'
    f'</div></div>',
    unsafe_allow_html=True
)

# ── LANGUAGE BAR ──────────────────────────────────────────────────
st.markdown(f'<div class="cn-lang-wrap"><div class="cn-lang-label">🌐 {t["lang_label"]}</div></div>', unsafe_allow_html=True)

LANG_COLORS = {
    "English": ("41,121,255",  "#2979ff"),
    "Hindi":   ("255,107,43",  "#ff6b2b"),
    "Telugu":  ("155,89,255",  "#9b59ff"),
    "Tamil":   ("0,212,255",   "#00d4ff"),
    "Kannada": ("0,229,122",   "#00e57a"),
}

lang_cols = st.columns(len(LANG_KEYS))
for col, lk in zip(lang_cols, LANG_KEYS):
    ld  = UI_TEXT[lk]
    label = f'{ld["flag"]} {ld["name"]}'
    rgb, hex_c = LANG_COLORS.get(lk, ("255,51,72","#ff3348"))
    with col:
        if lk == language:
            st.markdown(
                f'<div style="background:linear-gradient(135deg,rgba({rgb},0.2),rgba({rgb},0.08));'
                f'color:{hex_c};border:1px solid rgba({rgb},0.5);border-radius:11px;padding:10px 4px;'
                f'text-align:center;font-size:13px;font-weight:700;box-shadow:0 4px 20px rgba({rgb},0.25);'
                f'font-family:var(--font);">{label}</div>',
                unsafe_allow_html=True
            )
        else:
            if st.button(label, key=f"langbar_{lk}", use_container_width=True):
                st.session_state["language"] = lk
                st.session_state["voice_input"] = ""
                st.rerun()

st.markdown("<div style='margin-bottom:20px'></div>", unsafe_allow_html=True)

# ── STATS ─────────────────────────────────────────────────────────
c = st.session_state.counts
st.markdown(f"""
<div class="cn-hero-stats">
  <div class="cn-stat s-low">
    <div class="cn-stat-n">{c['LOW']}</div>
    <div class="cn-stat-l">Low Severity</div>
    <div class="cn-stat-bar" style="background:var(--green)"></div>
  </div>
  <div class="cn-stat s-med">
    <div class="cn-stat-n">{c['MEDIUM']}</div>
    <div class="cn-stat-l">Medium Severity</div>
    <div class="cn-stat-bar" style="background:var(--blue)"></div>
  </div>
  <div class="cn-stat s-high">
    <div class="cn-stat-n">{c['HIGH']}</div>
    <div class="cn-stat-l">High Severity</div>
    <div class="cn-stat-bar" style="background:var(--orange)"></div>
  </div>
  <div class="cn-stat s-crit">
    <div class="cn-stat-n">{c['CRITICAL']}</div>
    <div class="cn-stat-l">Critical Cases</div>
    <div class="cn-stat-bar" style="background:var(--red)"></div>
  </div>
</div>
<div class="cn-disc">⚠️ {t['disclaimer']}</div>
""", unsafe_allow_html=True)

# ── GPS DETECTION ─────────────────────────────────────────────────
st.markdown(f'<p class="cn-sec">📍 {t["loc_title"]}</p>', unsafe_allow_html=True)

st.components.v1.html(f"""
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;600&display=swap" rel="stylesheet">
<style>
  body {{ margin:0; padding:4px 0; background:transparent; }}
  .gps-btn {{
    padding: 12px 26px;
    background: linear-gradient(135deg, rgba(0,229,122,0.1), rgba(0,212,255,0.06));
    border: 1px solid rgba(0,229,122,0.32);
    border-radius: 12px;
    color: #00e57a;
    font-size: 14px;
    font-weight: 600;
    cursor: pointer;
    font-family: 'DM Sans', sans-serif;
    transition: all 0.25s;
    display: inline-flex;
    align-items: center;
    gap: 9px;
  }}
  .gps-btn:hover {{
    background: linear-gradient(135deg, rgba(0,229,122,0.18), rgba(0,212,255,0.1));
    border-color: rgba(0,229,122,0.55);
    transform: translateY(-3px);
    box-shadow: 0 8px 24px rgba(0,229,122,0.22);
  }}
</style>
<button class="gps-btn" onclick="go()">{t["gps_btn"]}</button>
<script>
function go() {{
  if (!navigator.geolocation) {{
    window.parent.location.href = window.parent.location.pathname + "?gps_status=denied";
    return;
  }}
  navigator.geolocation.getCurrentPosition(
    function(p) {{
      window.parent.location.href = window.parent.location.pathname
        + "?gps_lat=" + p.coords.latitude.toFixed(6)
        + "&gps_lon=" + p.coords.longitude.toFixed(6)
        + "&gps_status=granted";
    }},
    function() {{
      window.parent.location.href = window.parent.location.pathname + "?gps_status=denied";
    }},
    {{ enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }}
  );
}}
</script>
""", height=56)

# Handle GPS query params
params = st.query_params
if "gps_status" in params:
    s = params["gps_status"]
    if s == "granted" and "gps_lat" in params:
        nl  = float(params["gps_lat"])
        nlo = float(params["gps_lon"])
        if nl != st.session_state.gps_lat:
            st.session_state.gps_lat    = nl
            st.session_state.gps_lon    = nlo
            st.session_state.gps_status = "granted"
            st.session_state.gps_city   = reverse_geocode(nl, nlo)
            st.query_params.clear()
            st.rerun()
    elif s == "denied" and st.session_state.gps_status != "ip_fallback":
        st.session_state.gps_status = "denied"
        st.query_params.clear()
        st.rerun()

# Location display
if st.session_state.gps_status == "granted":
    ml = f"https://www.google.com/maps?q={st.session_state.gps_lat},{st.session_state.gps_lon}"
    st.markdown(
        f'<div class="cn-loc"><div class="cn-loc-info"><div class="cn-loc-dot ld-green"></div>'
        f'<div><div class="cn-loc-name">{st.session_state.gps_city}</div>'
        f'<div class="cn-loc-meta">{st.session_state.gps_lat:.4f}°N · {st.session_state.gps_lon:.4f}°E · GPS Active</div>'
        f'</div></div><a href="{ml}" target="_blank" class="cn-maps-btn">{t["view_maps"]}</a></div>',
        unsafe_allow_html=True
    )
elif st.session_state.gps_status == "denied":
    st.markdown(
        '<div class="cn-loc" style="border-color:rgba(255,51,72,0.3)">'
        '<div class="cn-loc-info"><div class="cn-loc-dot ld-red"></div>'
        '<span style="color:var(--red);font-size:13px;font-weight:500">GPS access denied by browser</span>'
        '</div></div>',
        unsafe_allow_html=True
    )
    if st.button(t["ip_btn"]):
        il, ilo, ic = get_ip_location()
        if il:
            st.session_state.update({"gps_lat":il,"gps_lon":ilo,"gps_city":ic,"gps_status":"ip_fallback"})
            st.rerun()
elif st.session_state.gps_status == "ip_fallback":
    ml = f"https://www.google.com/maps?q={st.session_state.gps_lat},{st.session_state.gps_lon}"
    st.markdown(
        f'<div class="cn-loc"><div class="cn-loc-info"><div class="cn-loc-dot ld-yellow"></div>'
        f'<div><div class="cn-loc-name">{st.session_state.gps_city}</div>'
        f'<div class="cn-loc-meta">IP-based · approximate location</div></div></div>'
        f'<a href="{ml}" target="_blank" class="cn-maps-btn">{t["view_maps"]}</a></div>',
        unsafe_allow_html=True
    )
else:
    st.markdown(
        f'<div class="cn-loc" style="justify-content:center;border-style:dashed;border-color:rgba(255,255,255,0.07)">'
        f'<span style="font-size:13px;color:var(--text3)">{t["loc_hint"]}</span></div>',
        unsafe_allow_html=True
    )

st.markdown('<div class="cn-div"></div>', unsafe_allow_html=True)

# ── EMERGENCY INPUT ───────────────────────────────────────────────
st.markdown(f'<p class="cn-sec">⚡ {t["section_analyze"]}</p>', unsafe_allow_html=True)

col_text, col_voice = st.columns([5, 1])
with col_text:
    user_input = st.text_area(
        t["textarea_label"],
        value=st.session_state.voice_input,
        height=130,
        placeholder=t["placeholder"],
        label_visibility="collapsed"
    )
with col_voice:
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button(t["voice_btn"], use_container_width=True):
        spoken = voice_to_text(language=language)
        if spoken:
            st.session_state.voice_input = spoken
            st.rerun()

if st.button(t["analyze_btn"], type="primary", use_container_width=True):
    if not user_input.strip():
        st.warning(t["warn_empty"])
    else:
        with st.spinner(t["analyzing"]):
            prog = st.progress(0)
            for i in range(60):
                time.sleep(0.006)
                prog.progress(i + 1)
            try:
                result   = analyze_emergency(user_input, age, allergies, blood_group, conditions, language)
                for i in range(60, 101):
                    time.sleep(0.004)
                    prog.progress(i)
                severity = get_severity(result)
                st.session_state.system_status = "CRITICAL" if severity == "CRITICAL" else "ONLINE"
                try:
                     u = current_user()
                     if u["user_id"] and ping_db():
                        save_emergency_record(
                            user_id    = u["user_id"],
                            input_text = user_input,
                            ai_result  = result,
                            severity   = severity,
                            language   = language,
                            age        = age,
                            blood_group = blood_group,
                            allergies  = allergies,
                            conditions = conditions,
                            lat        = st.session_state.gps_lat,
                            lon        = st.session_state.gps_lon,
                            city       = st.session_state.gps_city,
                        )
                except Exception:
                     pass  # don't crash the app if DB is down
                st.session_state.counts[severity] += 1
                st.session_state.history.append({"time": datetime.now().strftime("%H:%M:%S"), "severity": severity, "summary": result[:200] + "…"})
                st.session_state.last_result   = result
                st.session_state.last_severity = severity
                st.session_state.last_language = language
            except Exception as e:
                st.error(f"❌ AI Error: {e}")

# Persistent result display
if st.session_state.last_result:
    if st.session_state.last_language != language:
        st.markdown(f'<div class="cn-hint">⚠️ {t["reanalyze_hint"]}</div>', unsafe_allow_html=True)
    st.markdown(f'<p class="cn-sec" style="margin-top:14px">🧠 {t["ai_result"]}</p>', unsafe_allow_html=True)
    render_result_card(st.session_state.last_result, st.session_state.last_severity)
    if st.session_state.last_severity == "CRITICAL":
        st.markdown(f'<div class="cn-crit-banner">{t["crit_banner"]}</div>', unsafe_allow_html=True)
    col_dl, _ = st.columns([1, 3])
    with col_dl:
        st.download_button(t["download"], data=st.session_state.last_result, file_name=f"emergency_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt", mime="text/plain")

st.markdown('<div class="cn-div"></div>', unsafe_allow_html=True)

# ── HOSPITAL FINDER ───────────────────────────────────────────────
st.markdown(f'<p class="cn-sec">🏥 {t["hospitals_title"]}</p>', unsafe_allow_html=True)

dc = st.session_state.gps_city.split(",")[0].strip() if st.session_state.gps_city else ""
location = st.text_input(t["city_label"], value=dc, placeholder=t["city_placeholder"], label_visibility="collapsed")

col_a, col_b = st.columns(2)
gps_ok = st.session_state.gps_lat is not None

with col_a:
    gb = st.button(t["gps_search_btn"], use_container_width=True, disabled=not gps_ok)
    if not gps_ok:
        st.caption(t["gps_first"])

with col_b:
    cityb = st.button(t["city_search_btn"], use_container_width=True)

if gb:
    with st.spinner("Searching near GPS location…"):
        try:
            h = find_hospitals_by_coords(st.session_state.gps_lat, st.session_state.gps_lon)
            render_hospital_cards(h, st.session_state.gps_lat, st.session_state.gps_lon)
        except Exception as e:
            st.error(f"❌ {e}")

if cityb:
    if not location.strip():
        st.warning(t["no_city"])
    else:
        with st.spinner("Searching via OpenStreetMap…"):
            try:
                h, cl, co = find_hospitals_by_city(location)
                ul = st.session_state.gps_lat or cl
                uo = st.session_state.gps_lon or co
                render_hospital_cards(h, ul, uo)
            except Exception as e:
                st.error(f"❌ {e}")

st.markdown('<div class="cn-div"></div>', unsafe_allow_html=True)

# ── QUICK CALL BUTTONS ────────────────────────────────────────────
st.markdown(f'<p class="cn-sec">📞 {t["call_title"]}</p>', unsafe_allow_html=True)

sev_now = st.session_state.get("last_severity")
if sev_now:
    sev_colors = {"CRITICAL":"var(--red)","HIGH":"var(--orange)","MEDIUM":"var(--blue)","LOW":"var(--green)"}
    sc = sev_colors.get(sev_now,"var(--text2)")
    st.markdown(f'<div class="cn-info">Current severity: <strong style="color:{sc}">{sev_now}</strong></div>', unsafe_allow_html=True)

st.components.v1.html("""
<link href="https://fonts.googleapis.com/css2?family=Syne:wght@800&family=DM+Sans:wght@400;500&display=swap" rel="stylesheet">
<style>
  body { margin:0; padding:0; background:transparent; }
  .call-row { display:grid; grid-template-columns:1fr 1fr; gap:14px; }
  .call-btn {
    padding: 20px 16px;
    border-radius: 16px;
    text-align: center;
    font-family: 'Syne', sans-serif;
    font-weight: 800;
    font-size: 17px;
    text-decoration: none;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 5px;
    transition: all 0.25s;
    cursor: pointer;
    border: none;
  }
  .call-108 { background: linear-gradient(135deg, #ff3348, #c41f32, #8b0f20); color: white; box-shadow: 0 6px 28px rgba(255,51,72,0.4); }
  .call-108:hover { transform: translateY(-5px) scale(1.02); box-shadow: 0 16px 48px rgba(255,51,72,0.55); }
  .call-100 { background: linear-gradient(135deg, #2979ff, #1a5fd6, #103db0); color: white; box-shadow: 0 6px 28px rgba(41,121,255,0.35); }
  .call-100:hover { transform: translateY(-5px) scale(1.02); box-shadow: 0 16px 48px rgba(41,121,255,0.5); }
  .call-sub { font-size: 11px; font-weight: 400; opacity: 0.75; font-family: 'DM Sans', sans-serif; }
</style>
<div class="call-row">
  <a href="tel:108" class="call-btn call-108">🚑 Ambulance — 108<span class="call-sub">Tap to call now</span></a>
  <a href="tel:100" class="call-btn call-100">🚓 Police — 100<span class="call-sub">Tap to call now</span></a>
</div>
""", height=90)

st.markdown('<div class="cn-div"></div>', unsafe_allow_html=True)

# ── FIRST AID ACCORDION ───────────────────────────────────────────
st.markdown(f'<p class="cn-sec">📋 {t["firstaid_title"]}</p>', unsafe_allow_html=True)

FA_COLORS = [
    ("255,51,72","#ff3348"), ("255,107,43","#ff6b2b"), ("255,190,0","#ffbe00"),
    ("155,89,255","#9b59ff"), ("0,212,255","#00d4ff"), ("41,121,255","#2979ff"), ("0,229,122","#00e57a"),
]

fa_cards = ""
for idx, ((title, steps), (rgb, hex_c)) in enumerate(zip(FA_DATA.items(), FA_COLORS)):
    steps_html = "".join(
        f'<div class="fa-step">'
        f'<div class="fa-num" style="background:rgba({rgb},0.12);color:{hex_c};border:1px solid rgba({rgb},0.25)">{i+1:02d}</div>'
        f'<div class="fa-txt">{s}</div>'
        f'</div>'
        for i, s in enumerate(steps)
    )
    fa_cards += f"""
    <div class="fa-card" style="--accent-rgb:{rgb};--accent:{hex_c}">
      <div class="fa-head" onclick="toggle({idx})" id="h{idx}">
        <div class="fa-head-left">
          <span class="fa-dot"></span>
          <span class="fa-title">{title}</span>
        </div>
        <span class="fa-icon" id="i{idx}">▶</span>
      </div>
      <div class="fa-body" id="b{idx}">{steps_html}</div>
    </div>"""

st.components.v1.html(f"""
<link href="https://fonts.googleapis.com/css2?family=Syne:wght@700;800&family=DM+Sans:wght@400;500;600&family=DM+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
  :root {{ --bg1:#070b17;--bg2:#0b1020;--bg3:#0f1628;--border:#182235;--border2:#1f2e47;--text:#e8f2ff;--text2:#7a90b8;--text3:#3d526e;--font:'DM Sans',sans-serif;--font-d:'Syne',sans-serif;--font-m:'DM Mono',monospace; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0;padding:0;background:var(--bg1);font-family:var(--font); }}
  .fa-card {{ background:linear-gradient(135deg,var(--bg2),var(--bg3));border:1px solid var(--border);border-radius:16px;overflow:hidden;margin-bottom:10px;transition:border-color 0.25s,transform 0.25s;position:relative; }}
  .fa-card::before {{ content:'';position:absolute;left:0;top:0;bottom:0;width:3px;background:var(--accent);opacity:0;transition:opacity 0.3s; }}
  .fa-card.open-card {{ border-color:rgba(var(--accent-rgb),0.35); }}
  .fa-card.open-card::before {{ opacity:1; }}
  .fa-card:hover {{ border-color:var(--border2);transform:translateX(4px); }}
  .fa-head {{ padding:17px 22px;display:flex;align-items:center;justify-content:space-between;cursor:pointer;user-select:none;transition:background 0.18s; }}
  .fa-head:hover {{ background:rgba(var(--accent-rgb),0.06); }}
  .fa-head-left {{ display:flex;align-items:center;gap:12px; }}
  .fa-dot {{ width:9px;height:9px;border-radius:50%;background:var(--accent);flex-shrink:0;transition:box-shadow 0.3s; }}
  .fa-card.open-card .fa-dot {{ box-shadow:0 0 12px var(--accent); }}
  .fa-title {{ font-family:var(--font-d);font-size:14px;font-weight:700;color:var(--text);transition:color 0.2s; }}
  .fa-card.open-card .fa-title {{ color:var(--accent); }}
  .fa-icon {{ color:var(--text3);font-size:11px;transition:transform 0.35s;flex-shrink:0; }}
  .fa-icon.open {{ transform:rotate(90deg);color:var(--accent); }}
  .fa-body {{ padding:0 22px;max-height:0;overflow:hidden;transition:max-height 0.45s ease,padding 0.35s ease;border-top:1px solid transparent; }}
  .fa-body.open {{ max-height:600px;padding:14px 22px 22px;border-top-color:rgba(var(--accent-rgb),0.12); }}
  .fa-step {{ display:flex;align-items:flex-start;gap:14px;padding:11px 0;border-bottom:1px solid rgba(var(--accent-rgb),0.07); }}
  .fa-step:last-child {{ border-bottom:none; }}
  .fa-num {{ min-width:30px;height:30px;border-radius:8px;font-size:10px;font-weight:700;display:flex;align-items:center;justify-content:center;flex-shrink:0;font-family:var(--font-m);margin-top:1px; }}
  .fa-txt {{ font-size:13px;color:var(--text2);line-height:1.78;padding-top:4px; }}
  .fa-step:hover .fa-txt {{ color:var(--text); }}
</style>
{fa_cards}
<script>
function toggle(idx) {{
  var body = document.getElementById("b" + idx);
  var icon = document.getElementById("i" + idx);
  var card = icon.closest(".fa-card");
  var isOpen = body.classList.contains("open");
  document.querySelectorAll(".fa-body").forEach(b => b.classList.remove("open"));
  document.querySelectorAll(".fa-icon").forEach(i => i.classList.remove("open"));
  document.querySelectorAll(".fa-card").forEach(c => c.classList.remove("open-card"));
  if (!isOpen) {{
    body.classList.add("open");
    icon.classList.add("open");
    card.classList.add("open-card");
  }}
}}
</script>
""", height=len(FA_DATA) * 62 + 10)

# ── FOOTER ───────────────────────────────────────────────────────
st.markdown(
    '<div class="cn-footer">'
    'CareNow<span style="color:var(--red)">AI</span> v2.2 &nbsp;·&nbsp; '
    'First-aid guidance only &nbsp;·&nbsp; '
    'Always call emergency services in life-threatening situations'
    '</div>',
    unsafe_allow_html=True
)











# import streamlit as st
# import speech_recognition as sr
# import requests
# import time
# from pathlib import Path
# from datetime import datetime

# # ── Backend API client ────────────────────────────────────────────
# import sys
# sys.path.insert(0, str(Path(__file__).parent / "carenow_backend"))
# from api_client import api   # talks to FastAPI backend at localhost:8000

# # ── Fallback: direct Groq (used if backend is offline) ───────────
# try:
#     from groq import Groq as _Groq
#     _GROQ_AVAILABLE = True
# except ImportError:
#     _GROQ_AVAILABLE = False

# env_path = Path(__file__).parent / "vasiso.env"
# GROQ_API_KEY = ""
# if env_path.exists():
#     with open(env_path, "r", encoding="utf-8-sig") as f:
#         for line in f:
#             line = line.strip()
#             if line.startswith("GROQ_API_KEY="):
#                 GROQ_API_KEY = line.split("=", 1)[1].strip()

# _groq_client = _Groq(api_key=GROQ_API_KEY) if (_GROQ_AVAILABLE and GROQ_API_KEY) else None


# st.set_page_config(page_title="CareNow AI", page_icon="🚑", layout="wide", initial_sidebar_state="expanded")

# # ── Inject CSS ────────────────────────────────────────────────────
# st.markdown("""
# <style>
# @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;700&family=Outfit:wght@300;400;600;800;900&display=swap');

# :root {
#   --bg: #080b10;
#   --bg1: #0d1117;
#   --bg2: #111722;
#   --bg3: #161d2b;
#   --border: #1c2538;
#   --border2: #243047;
#   --text: #e2e8f8;
#   --text2: #8899bb;
#   --text3: #4a5a7a;
#   --red: #f03e3e;
#   --red-dim: rgba(240,62,62,0.12);
#   --red-glow: rgba(240,62,62,0.25);
#   --orange: #f97316;
#   --blue: #3b82f6;
#   --green: #22c55e;
#   --green-dim: rgba(34,197,94,0.1);
#   --yellow: #eab308;
#   --font: 'Space Grotesk', sans-serif;
#   --font-mono: 'JetBrains Mono', monospace;
#   --font-display: 'Outfit', sans-serif;
# }

# * { box-sizing: border-box; }

# #MainMenu, footer, header { visibility: hidden !important; }
# .block-container { padding: 0 1.5rem 2rem !important; max-width: 100% !important; }
# section.main > div { padding-top: 0 !important; }

# .stApp {
#   background: var(--bg) !important;
#   color: var(--text) !important;
#   font-family: var(--font) !important;
# }

# /* ── TOPBAR ── */
# .cn-topbar {
#   background: linear-gradient(135deg, #0a0f18 0%, #0d1420 100%);
#   border-bottom: 1px solid var(--border);
#   padding: 0 28px;
#   height: 64px;
#   display: flex;
#   align-items: center;
#   justify-content: space-between;
#   margin: 0 -1.5rem 24px;
#   position: sticky;
#   top: 0;
#   z-index: 100;
#   backdrop-filter: blur(20px);
# }

# .cn-logo {
#   font-family: var(--font-display);
#   font-weight: 900;
#   font-size: 20px;
#   color: var(--text);
#   display: flex;
#   align-items: center;
#   gap: 12px;
#   letter-spacing: -0.5px;
# }

# .cn-logo-icon {
#   width: 36px;
#   height: 36px;
#   background: linear-gradient(135deg, #f03e3e, #c92a2a);
#   border-radius: 10px;
#   display: flex;
#   align-items: center;
#   justify-content: center;
#   font-size: 18px;
#   box-shadow: 0 4px 16px rgba(240,62,62,0.4);
#   animation: logopulse 3s ease-in-out infinite;
# }

# @keyframes logopulse {
#   0%, 100% { box-shadow: 0 4px 16px rgba(240,62,62,0.4); }
#   50% { box-shadow: 0 4px 28px rgba(240,62,62,0.7); }
# }

# .cn-status-pill {
#   display: flex;
#   align-items: center;
#   gap: 8px;
#   padding: 6px 14px;
#   border-radius: 20px;
#   font-size: 12px;
#   font-weight: 600;
#   letter-spacing: 0.5px;
# }

# .status-online {
#   background: rgba(34,197,94,0.1);
#   border: 1px solid rgba(34,197,94,0.3);
#   color: #4ade80;
# }

# .status-critical {
#   background: rgba(240,62,62,0.12);
#   border: 1px solid rgba(240,62,62,0.4);
#   color: #ff6b6b;
#   animation: critpulse 1.2s ease-in-out infinite;
# }

# @keyframes critpulse {
#   0%, 100% { opacity: 1; }
#   50% { opacity: 0.5; }
# }

# .cn-status-dot {
#   width: 8px;
#   height: 8px;
#   border-radius: 50%;
# }

# .dot-online { background: #4ade80; box-shadow: 0 0 8px #4ade80; }
# .dot-critical { background: #ff3b3b; box-shadow: 0 0 8px #ff3b3b; }

# /* ── LANGUAGE BAR ── */
# .cn-lang-section {
#   background: var(--bg1);
#   border: 1px solid var(--border);
#   border-radius: 14px;
#   padding: 16px 20px;
#   margin-bottom: 20px;
# }

# .cn-lang-title {
#   font-size: 10px;
#   font-weight: 700;
#   color: var(--text3);
#   letter-spacing: 1.5px;
#   text-transform: uppercase;
#   margin-bottom: 12px;
#   display: flex;
#   align-items: center;
#   gap: 6px;
# }

# .cn-lang-grid {
#   display: flex;
#   flex-wrap: wrap;
#   gap: 8px;
# }

# /* Override Streamlit button styling for language buttons */
# .lang-btn-row button {
#   background: var(--bg2) !important;
#   border: 1px solid var(--border) !important;
#   border-radius: 8px !important;
#   color: var(--text2) !important;
#   font-family: var(--font) !important;
#   font-size: 13px !important;
#   font-weight: 500 !important;
#   padding: 8px 16px !important;
#   transition: all 0.15s !important;
#   min-width: 0 !important;
# }

# .lang-btn-row button:hover {
#   border-color: var(--border2) !important;
#   color: var(--text) !important;
#   background: var(--bg3) !important;
#   transform: translateY(-1px) !important;
# }

# .lang-btn-active button {
#   background: linear-gradient(135deg, var(--red), #c92a2a) !important;
#   border-color: var(--red) !important;
#   color: white !important;
#   font-weight: 700 !important;
#   box-shadow: 0 4px 12px var(--red-glow) !important;
# }

# /* ── STATS CARDS ── */
# .cn-stats-row {
#   display: grid;
#   grid-template-columns: repeat(4, 1fr);
#   gap: 12px;
#   margin-bottom: 20px;
# }

# .cn-stat-card {
#   background: var(--bg1);
#   border-radius: 14px;
#   padding: 18px 16px;
#   text-align: center;
#   position: relative;
#   overflow: hidden;
#   transition: transform 0.2s, box-shadow 0.2s;
#   border: 1px solid var(--border);
# }

# .cn-stat-card::before {
#   content: '';
#   position: absolute;
#   top: 0; left: 0; right: 0;
#   height: 2px;
#   border-radius: 14px 14px 0 0;
# }

# .cn-stat-card:hover {
#   transform: translateY(-4px);
#   box-shadow: 0 12px 32px rgba(0,0,0,0.3);
# }

# .cn-stat-card.low::before { background: var(--green); }
# .cn-stat-card.medium::before { background: var(--blue); }
# .cn-stat-card.high::before { background: var(--orange); }
# .cn-stat-card.critical::before { background: var(--red); }

# .cn-stat-num {
#   font-family: var(--font-display);
#   font-size: 32px;
#   font-weight: 900;
#   line-height: 1;
#   margin-bottom: 6px;
# }

# .cn-stat-label {
#   font-size: 10px;
#   font-weight: 700;
#   letter-spacing: 1.5px;
#   text-transform: uppercase;
#   color: var(--text3);
# }

# /* ── SECTION TITLES ── */
# .cn-section-title {
#   font-family: var(--font-display);
#   font-size: 11px;
#   font-weight: 700;
#   color: var(--text3);
#   letter-spacing: 2px;
#   text-transform: uppercase;
#   margin: 0 0 14px;
#   display: flex;
#   align-items: center;
#   gap: 8px;
# }

# .cn-section-title::after {
#   content: '';
#   flex: 1;
#   height: 1px;
#   background: linear-gradient(to right, var(--border), transparent);
# }

# /* ── DISCLAIMER ── */
# .cn-disclaimer {
#   background: linear-gradient(135deg, rgba(240,62,62,0.06), rgba(240,62,62,0.02));
#   border: 1px solid rgba(240,62,62,0.2);
#   border-left: 3px solid var(--red);
#   border-radius: 12px;
#   padding: 14px 18px;
#   font-size: 13px;
#   color: var(--text2);
#   margin-bottom: 20px;
#   line-height: 1.6;
# }

# /* ── LOCATION BAR ── */
# .cn-loc-bar {
#   background: var(--bg1);
#   border: 1px solid var(--border);
#   border-radius: 12px;
#   padding: 16px 20px;
#   display: flex;
#   align-items: center;
#   justify-content: space-between;
#   margin-bottom: 8px;
#   flex-wrap: wrap;
#   gap: 10px;
# }

# .cn-loc-left { display: flex; align-items: center; gap: 10px; }

# .cn-loc-dot {
#   width: 10px;
#   height: 10px;
#   border-radius: 50%;
#   flex-shrink: 0;
# }

# .loc-green { background: var(--green); box-shadow: 0 0 10px rgba(34,197,94,0.6); }
# .loc-yellow { background: var(--yellow); box-shadow: 0 0 10px rgba(234,179,8,0.5); }
# .loc-red { background: var(--red); }

# .cn-loc-name { font-size: 14px; font-weight: 600; color: var(--text); }
# .cn-loc-meta { font-size: 11px; color: var(--text3); margin-top: 2px; }

# .cn-maps-link {
#   font-size: 12px;
#   color: var(--red);
#   text-decoration: none;
#   font-weight: 600;
#   padding: 6px 12px;
#   border: 1px solid rgba(240,62,62,0.3);
#   border-radius: 8px;
#   transition: all 0.15s;
#   background: rgba(240,62,62,0.06);
# }

# .cn-maps-link:hover {
#   background: rgba(240,62,62,0.15);
#   color: var(--red);
# }

# /* ── ANALYZE BUTTON ── */
# .stButton > button[kind="primary"] {
#   background: linear-gradient(135deg, #f03e3e, #c92a2a) !important;
#   border: none !important;
#   color: white !important;
#   font-family: var(--font-display) !important;
#   font-weight: 800 !important;
#   font-size: 15px !important;
#   border-radius: 12px !important;
#   padding: 16px 28px !important;
#   letter-spacing: 0.5px !important;
#   transition: all 0.2s !important;
#   width: 100% !important;
#   box-shadow: 0 4px 20px rgba(240,62,62,0.3) !important;
# }

# .stButton > button[kind="primary"]:hover {
#   transform: translateY(-2px) !important;
#   box-shadow: 0 8px 32px rgba(240,62,62,0.5) !important;
#   background: linear-gradient(135deg, #e03535, #b52424) !important;
# }

# .stButton > button:not([kind="primary"]) {
#   background: var(--bg2) !important;
#   border: 1px solid var(--border) !important;
#   color: var(--text2) !important;
#   border-radius: 10px !important;
#   font-family: var(--font) !important;
#   font-size: 13px !important;
#   font-weight: 500 !important;
#   transition: all 0.15s !important;
# }

# .stButton > button:not([kind="primary"]):hover {
#   border-color: var(--border2) !important;
#   color: var(--text) !important;
#   background: var(--bg3) !important;
#   transform: translateY(-1px) !important;
# }

# /* ── RESULT CARD ── */
# .cn-result-card {
#   border-radius: 16px;
#   overflow: hidden;
#   margin: 12px 0;
#   background: var(--bg1);
#   animation: cardslide 0.4s ease;
# }

# @keyframes cardslide {
#   from { opacity: 0; transform: translateY(12px); }
#   to { opacity: 1; transform: translateY(0); }
# }

# .cn-result-header {
#   padding: 16px 22px;
#   border-bottom: 1px solid var(--border);
#   display: flex;
#   align-items: center;
#   justify-content: space-between;
#   flex-wrap: wrap;
#   gap: 10px;
# }

# .cn-result-body {
#   padding: 22px;
#   font-size: 14px;
#   line-height: 2;
#   color: var(--text2);
#   white-space: pre-wrap;
#   font-family: var(--font);
# }

# .result-crit {
#   border: 1px solid rgba(240,62,62,0.4);
#   border-left: 4px solid var(--red);
#   animation: critglow 2s ease-in-out infinite;
# }

# .result-high { border: 1px solid rgba(249,115,22,0.35); border-left: 4px solid var(--orange); }
# .result-med { border: 1px solid rgba(59,130,246,0.35); border-left: 4px solid var(--blue); }
# .result-low { border: 1px solid rgba(34,197,94,0.35); border-left: 4px solid var(--green); }

# @keyframes critglow {
#   0%, 100% { box-shadow: 0 0 0 rgba(240,62,62,0); }
#   50% { box-shadow: 0 0 30px rgba(240,62,62,0.15); }
# }

# .sev-badge {
#   font-family: var(--font-mono);
#   font-size: 12px;
#   font-weight: 700;
#   padding: 5px 12px;
#   border-radius: 6px;
#   letter-spacing: 1px;
# }

# .sev-crit { background: rgba(240,62,62,0.15); color: #ff6b6b; border: 1px solid rgba(240,62,62,0.4); }
# .sev-high { background: rgba(249,115,22,0.12); color: #fb923c; border: 1px solid rgba(249,115,22,0.35); }
# .sev-med { background: rgba(59,130,246,0.12); color: #60a5fa; border: 1px solid rgba(59,130,246,0.3); }
# .sev-low { background: rgba(34,197,94,0.1); color: #4ade80; border: 1px solid rgba(34,197,94,0.25); }

# /* ── CRITICAL BANNER ── */
# .cn-crit-banner {
#   background: linear-gradient(135deg, rgba(240,62,62,0.12), rgba(240,62,62,0.05));
#   border: 2px solid rgba(240,62,62,0.5);
#   border-radius: 14px;
#   padding: 20px 28px;
#   text-align: center;
#   font-family: var(--font-display);
#   font-weight: 900;
#   font-size: 17px;
#   color: #ff6b6b;
#   letter-spacing: 1.5px;
#   animation: cblink 1.2s ease-in-out infinite;
#   margin-top: 16px;
#   text-transform: uppercase;
# }

# @keyframes cblink {
#   0%, 100% { opacity: 1; transform: scale(1); }
#   50% { opacity: 0.6; transform: scale(0.99); }
# }

# /* ── HOSPITAL CARDS ── */
# .cn-hosp-card {
#   background: var(--bg1);
#   border: 1px solid var(--border);
#   border-radius: 12px;
#   padding: 16px 20px;
#   display: flex;
#   align-items: center;
#   justify-content: space-between;
#   margin-bottom: 10px;
#   transition: border-color 0.2s, transform 0.2s, box-shadow 0.2s;
#   animation: cardslide 0.3s ease;
# }

# .cn-hosp-card:hover {
#   border-color: var(--border2);
#   transform: translateX(4px);
#   box-shadow: 0 4px 20px rgba(0,0,0,0.3);
# }

# .cn-hosp-name { font-size: 14px; font-weight: 600; color: var(--text); margin-bottom: 5px; }
# .cn-hosp-meta { font-size: 11px; color: var(--text3); display: flex; gap: 10px; flex-wrap: wrap; }

# .cn-dir-btn {
#   padding: 9px 16px;
#   background: rgba(240,62,62,0.08);
#   border: 1px solid rgba(240,62,62,0.25);
#   border-radius: 9px;
#   color: #ff6b6b;
#   font-size: 12px;
#   font-weight: 600;
#   text-decoration: none;
#   white-space: nowrap;
#   transition: all 0.15s;
#   flex-shrink: 0;
# }

# .cn-dir-btn:hover {
#   background: rgba(240,62,62,0.18);
#   border-color: rgba(240,62,62,0.5);
#   color: #ff6b6b;
#   transform: translateY(-1px);
# }

# /* ── CALL BUTTONS ── */
# .cn-call-row {
#   display: flex;
#   gap: 12px;
#   margin-bottom: 8px;
# }

# .cn-call-108 {
#   flex: 1;
#   padding: 16px;
#   border-radius: 12px;
#   text-align: center;
#   font-family: var(--font-display);
#   font-weight: 900;
#   font-size: 16px;
#   text-decoration: none;
#   display: block;
#   transition: all 0.2s;
#   letter-spacing: 0.5px;
#   background: linear-gradient(135deg, #f03e3e, #c92a2a);
#   color: white;
#   box-shadow: 0 4px 16px rgba(240,62,62,0.35);
# }

# .cn-call-108:hover {
#   transform: translateY(-3px);
#   box-shadow: 0 8px 28px rgba(240,62,62,0.55);
#   color: white;
# }

# .cn-call-100 {
#   flex: 1;
#   padding: 16px;
#   border-radius: 12px;
#   text-align: center;
#   font-family: var(--font-display);
#   font-weight: 900;
#   font-size: 16px;
#   text-decoration: none;
#   display: block;
#   transition: all 0.2s;
#   letter-spacing: 0.5px;
#   background: linear-gradient(135deg, #1d4ed8, #1e3a8a);
#   color: white;
#   box-shadow: 0 4px 16px rgba(29,78,216,0.3);
# }

# .cn-call-100:hover {
#   transform: translateY(-3px);
#   box-shadow: 0 8px 28px rgba(29,78,216,0.5);
#   color: white;
# }

# /* ── FIRST AID ACCORDION ── */
# .cn-fa-card {
#   background: var(--bg1);
#   border: 1px solid var(--border);
#   border-radius: 12px;
#   overflow: hidden;
#   margin-bottom: 10px;
#   transition: border-color 0.2s, transform 0.2s;
# }

# .cn-fa-card:hover { border-color: var(--border2); transform: translateX(2px); }

# .cn-fa-header {
#   background: linear-gradient(135deg, rgba(240,62,62,0.05), transparent);
#   border-bottom: 1px solid transparent;
#   padding: 16px 20px;
#   display: flex;
#   align-items: center;
#   justify-content: space-between;
#   cursor: pointer;
#   user-select: none;
#   transition: background 0.15s;
# }

# .cn-fa-header:hover { background: rgba(240,62,62,0.08); }

# .cn-fa-title {
#   font-family: var(--font-display);
#   font-size: 14px;
#   font-weight: 700;
#   color: var(--text);
# }

# .cn-fa-body {
#   padding: 0 20px;
#   max-height: 0;
#   overflow: hidden;
#   transition: max-height 0.4s ease, padding 0.35s ease;
#   border-top: 1px solid transparent;
# }

# .cn-fa-body.open {
#   max-height: 500px;
#   padding: 12px 20px 18px;
#   border-top-color: var(--border);
# }

# .cn-fa-step {
#   display: flex;
#   align-items: flex-start;
#   gap: 14px;
#   padding: 10px 0;
#   border-bottom: 1px solid rgba(28,37,56,0.6);
# }

# .cn-fa-step:last-child { border-bottom: none; }

# .cn-fa-num {
#   min-width: 28px;
#   height: 28px;
#   border-radius: 8px;
#   background: linear-gradient(135deg, rgba(240,62,62,0.15), rgba(240,62,62,0.05));
#   color: #ff6b6b;
#   font-size: 11px;
#   font-weight: 800;
#   display: flex;
#   align-items: center;
#   justify-content: center;
#   flex-shrink: 0;
#   font-family: var(--font-mono);
#   border: 1px solid rgba(240,62,62,0.2);
# }

# .cn-fa-text { font-size: 13px; color: var(--text2); line-height: 1.7; padding-top: 4px; }

# .cn-fa-chevron {
#   color: var(--text3);
#   font-size: 11px;
#   transition: transform 0.3s, color 0.2s;
#   flex-shrink: 0;
# }

# .cn-fa-chevron.open { transform: rotate(90deg); color: var(--red); }

# /* ── FORM OVERRIDES ── */
# .stTextArea textarea {
#   background: var(--bg1) !important;
#   border: 1px solid var(--border) !important;
#   border-radius: 10px !important;
#   color: var(--text) !important;
#   font-family: var(--font) !important;
#   font-size: 14px !important;
#   line-height: 1.7 !important;
# }

# .stTextArea textarea:focus {
#   border-color: rgba(240,62,62,0.5) !important;
#   box-shadow: 0 0 0 3px rgba(240,62,62,0.08) !important;
# }

# .stTextInput input {
#   background: var(--bg1) !important;
#   border: 1px solid var(--border) !important;
#   border-radius: 10px !important;
#   color: var(--text) !important;
#   font-family: var(--font) !important;
# }

# .stTextInput input:focus {
#   border-color: rgba(240,62,62,0.5) !important;
#   box-shadow: 0 0 0 3px rgba(240,62,62,0.08) !important;
# }

# .stNumberInput input {
#   background: var(--bg1) !important;
#   border-color: var(--border) !important;
#   color: var(--text) !important;
# }

# div[data-baseweb="select"] > div {
#   background: var(--bg1) !important;
#   border-color: var(--border) !important;
#   color: var(--text) !important;
#   border-radius: 10px !important;
# }

# div[data-baseweb="popover"] ul { background: var(--bg2) !important; border: 1px solid var(--border) !important; }
# div[data-baseweb="popover"] li { color: var(--text) !important; }
# div[data-baseweb="popover"] li:hover { background: var(--bg3) !important; }

# section[data-testid="stSidebar"] {
#   background: var(--bg1) !important;
#   border-right: 1px solid var(--border) !important;
# }

# section[data-testid="stSidebar"] * { color: var(--text2); }
# section[data-testid="stSidebar"] h1,
# section[data-testid="stSidebar"] h2,
# section[data-testid="stSidebar"] h3 { color: var(--text) !important; }
# section[data-testid="stSidebar"] strong { color: var(--text) !important; }

# .stProgress > div > div {
#   background: linear-gradient(to right, #f03e3e, #ff6b6b) !important;
#   border-radius: 4px !important;
# }

# .stDownloadButton > button {
#   background: var(--bg2) !important;
#   border: 1px solid var(--border) !important;
#   color: var(--text2) !important;
#   border-radius: 10px !important;
#   font-family: var(--font) !important;
#   transition: all 0.15s !important;
# }

# .stDownloadButton > button:hover {
#   border-color: var(--border2) !important;
#   color: var(--text) !important;
# }

# hr { border-color: var(--border) !important; margin: 20px 0 !important; }

# .stSpinner > div { border-top-color: var(--red) !important; }

# /* ── VOICE ROW ── */
# .cn-voice-active {
#   display: flex;
#   align-items: center;
#   gap: 12px;
#   padding: 12px 16px;
#   background: rgba(34,197,94,0.07);
#   border: 1px solid rgba(34,197,94,0.2);
#   border-radius: 10px;
#   font-size: 13px;
#   color: #4ade80;
#   font-weight: 500;
#   margin-top: 8px;
# }

# .cn-vbars {
#   display: flex;
#   gap: 3px;
#   align-items: center;
#   height: 20px;
# }

# .cn-vbar {
#   width: 3px;
#   border-radius: 3px;
#   background: #4ade80;
#   animation: vbar 0.7s ease-in-out infinite;
# }

# .cn-vbar:nth-child(2) { animation-delay: 0.1s; height: 8px; }
# .cn-vbar:nth-child(3) { animation-delay: 0.2s; height: 16px; }
# .cn-vbar:nth-child(4) { animation-delay: 0.15s; height: 10px; }
# .cn-vbar:nth-child(1) { height: 6px; }

# @keyframes vbar {
#   0%, 100% { transform: scaleY(0.4); }
#   50% { transform: scaleY(1); }
# }

# /* ── DIVIDER ── */
# .cn-divider {
#   height: 1px;
#   background: linear-gradient(to right, transparent, var(--border), transparent);
#   margin: 24px 0;
# }

# /* ── LANGUAGE RADIO STYLING ── */
# section[data-testid="stSidebar"] .stRadio > div {
#   display: flex !important;
#   flex-direction: column !important;
#   gap: 6px !important;
# }

# section[data-testid="stSidebar"] .stRadio label {
#   background: var(--bg2) !important;
#   border: 1px solid var(--border) !important;
#   border-radius: 10px !important;
#   padding: 10px 16px !important;
#   font-size: 14px !important;
#   font-weight: 500 !important;
#   color: var(--text2) !important;
#   cursor: pointer !important;
#   transition: all 0.15s !important;
#   display: flex !important;
#   align-items: center !important;
#   gap: 8px !important;
#   margin: 0 !important;
# }

# section[data-testid="stSidebar"] .stRadio label:hover {
#   border-color: var(--border2) !important;
#   color: var(--text) !important;
#   background: var(--bg3) !important;
# }

# section[data-testid="stSidebar"] .stRadio label[data-checked="true"],
# section[data-testid="stSidebar"] .stRadio [aria-checked="true"] + label,
# section[data-testid="stSidebar"] .stRadio input:checked + div label {
#   background: linear-gradient(135deg, rgba(240,62,62,0.18), rgba(240,62,62,0.06)) !important;
#   border-color: rgba(240,62,62,0.5) !important;
#   color: #ff6b6b !important;
#   font-weight: 700 !important;
# }

# /* Hide the actual radio circle dots */
# section[data-testid="stSidebar"] .stRadio [data-testid="stMarkdownContainer"] p {
#   margin: 0 !important;
# }

# section[data-testid="stSidebar"] .stRadio > div > label > div:first-child {
#   display: none !important;
# }


# /* ── CALL BUTTONS styled via data-testid wrapper ── */
# [data-testid="stButton"] button[kind="secondary"]:has(span:contains("🚑")) {
#   background: linear-gradient(135deg, #f03e3e, #c92a2a) !important;
#   color: white !important; border: none !important; font-weight: 900 !important;
#   font-size: 15px !important; box-shadow: 0 4px 20px rgba(240,62,62,0.35) !important;
# }
# [data-testid="stButton"] button[kind="secondary"]:has(span:contains("🚓")) {
#   background: linear-gradient(135deg, #1d4ed8, #1e3a8a) !important;
#   color: white !important; border: none !important; font-weight: 900 !important;
#   font-size: 15px !important; box-shadow: 0 4px 16px rgba(29,78,216,0.3) !important;
# }

# ::-webkit-scrollbar { width: 6px; }
# ::-webkit-scrollbar-track { background: var(--bg); }
# ::-webkit-scrollbar-thumb { background: var(--border2); border-radius: 3px; }
# ::-webkit-scrollbar-thumb:hover { background: var(--text3); }


# /* ── FOOTER ── */
# .cn-footer {
#   text-align: center;
#   padding: 24px 0 12px;
#   font-size: 11px;
#   color: var(--text3);
#   font-family: var(--font-mono);
#   letter-spacing: 0.5px;
# }
# </style>
# """, unsafe_allow_html=True)

# # ── Backend status banner ─────────────────────────────────────────
# # (shown once at top of page — defined after CSS injection)

# # ── UI Text translations ──────────────────────────────────────────
# UI_TEXT = {
#     "English":  {"flag":"🇬🇧", "name":"English",    "reanalyze_hint":"The previous result was in a different language. Press Analyze again to get the response in English.", "section_analyze":"Emergency Analysis",    "placeholder":"e.g. A 45-year-old man has severe chest pain, difficulty breathing, and is sweating heavily...", "textarea_label":"Describe the emergency situation:", "analyze_btn":"🚨 Analyze Emergency", "analyzing":"🚑 Analyzing...", "warn_empty":"Please describe the emergency situation first.", "ai_result":"AI Analysis Result", "download":"📄 Download Summary", "crit_banner":"🚨 CRITICAL EMERGENCY — CALL 108 IMMEDIATELY 🚨", "voice_btn":"🎙️ Voice", "hospitals_title":"Nearby Hospitals", "city_placeholder":"e.g. Hyderabad, Banjara Hills", "city_label":"City or area:", "gps_search_btn":"📍 Search Near GPS", "city_search_btn":"🔍 Search by City", "gps_first":"Detect GPS first ↑", "no_city":"Please enter a city name.", "call_title":"Quick Emergency Calls", "firstaid_title":"First Aid Reference", "disclaimer":"First-aid guidance only — not a substitute for professional medical care. In any life-threatening situation call <strong style='color:#ff6b6b'>108</strong> immediately.", "loc_title":"Location", "gps_btn":"📍 Detect My GPS Location", "loc_hint":"Click the button above to detect your location", "view_maps":"View on Maps →", "ip_btn":"📡 Use IP Location Instead", "lang_label":"Language", "select_lang":"Select language:", "age_label":"Patient Age", "blood_label":"Blood Group", "allergy_label":"Allergies", "conditions_label":"Pre-existing Conditions", "contacts_title":"Emergency Numbers", "log_title":"Session Log", "loc_sidebar":"Location"},
#     "Hindi":    {"flag":"🇮🇳", "name":"हिंदी",      "reanalyze_hint":"पिछला परिणाम दूसरी भाषा में था। हिंदी में उत्तर पाने के लिए फिर से विश्लेषण करें।", "section_analyze":"आपातकालीन विश्लेषण",   "placeholder":"उदा. 45 वर्षीय व्यक्ति को सीने में तेज दर्द और सांस लेने में कठिनाई...", "textarea_label":"आपातकालीन स्थिति का वर्णन करें:", "analyze_btn":"🚨 विश्लेषण करें", "analyzing":"🚑 विश्लेषण हो रहा है...", "warn_empty":"कृपया पहले आपातकालीन स्थिति का वर्णन करें।", "ai_result":"AI विश्लेषण परिणाम", "download":"📄 सारांश डाउनलोड", "crit_banner":"🚨 गंभीर आपातकाल — तुरंत 108 पर कॉल करें 🚨", "voice_btn":"🎙️ बोलें", "hospitals_title":"नज़दीकी अस्पताल", "city_placeholder":"उदा. हैदराबाद, बंजारा हिल्स", "city_label":"शहर या क्षेत्र:", "gps_search_btn":"📍 GPS से खोजें", "city_search_btn":"🔍 शहर से खोजें", "gps_first":"पहले GPS चालू करें ↑", "no_city":"कृपया शहर का नाम दर्ज करें।", "call_title":"आपातकालीन कॉल", "firstaid_title":"प्राथमिक उपचार", "disclaimer":"यह केवल प्राथमिक उपचार मार्गदर्शन है। जानलेवा स्थिति में तुरंत <strong style='color:#ff6b6b'>108</strong> पर कॉल करें।", "loc_title":"स्थान", "gps_btn":"📍 मेरा GPS स्थान पता लगाएं", "loc_hint":"स्थान जानने के लिए ऊपर बटन दबाएं", "view_maps":"नक्शे पर देखें →", "ip_btn":"📡 IP स्थान उपयोग करें", "lang_label":"भाषा", "select_lang":"भाषा चुनें:", "age_label":"मरीज की उम्र", "blood_label":"ब्लड ग्रुप", "allergy_label":"एलर्जी", "conditions_label":"पहले से बीमारियां", "contacts_title":"आपातकालीन नंबर", "log_title":"सत्र लॉग", "loc_sidebar":"स्थान"},
#     "Telugu":   {"flag":"🏳", "name":"తెలుగు",       "reanalyze_hint":"మునుపటి ఫలితం వేరే భాషలో ఉంది. తెలుగులో సమాధానం పొందడానికి మళ్ళీ విశ్లేషించండి.", "section_analyze":"అత్యవసర విశ్లేషణ",    "placeholder":"ఉదా. 45 సంవత్సరాల వ్యక్తికి తీవ్రమైన ఛాతీ నొప్పి మరియు శ్వాస ఇబ్బంది...", "textarea_label":"అత్యవసర పరిస్థితిని వివరించండి:", "analyze_btn":"🚨 విశ్లేషించు", "analyzing":"🚑 విశ్లేషిస్తున్నాము...", "warn_empty":"దయచేసి అత్యవసర పరిస్థితిని మొదట వివరించండి.", "ai_result":"AI విశ్లేషణ ఫలితం", "download":"📄 సారాంశం డౌన్‌లోడ్", "crit_banner":"🚨 తీవ్రమైన అత్యవసరం — వెంటనే 108 కు కాల్ చేయండి 🚨", "voice_btn":"🎙️ మాట్లాడు", "hospitals_title":"సమీప ఆసుపత్రులు", "city_placeholder":"ఉదా. హైదరాబాద్, బంజారా హిల్స్", "city_label":"నగరం లేదా ప్రాంతం:", "gps_search_btn":"📍 GPS ద్వారా వెతకండి", "city_search_btn":"🔍 నగరం పేరుతో", "gps_first":"ముందు GPS చెక్ చేయండి ↑", "no_city":"దయచేసి నగరం పేరు నమోదు చేయండి.", "call_title":"అత్యవసర కాల్‌లు", "firstaid_title":"ప్రాథమిక చికిత్స", "disclaimer":"ఇది ప్రాథమిక చికిత్స మార్గదర్శనం మాత్రమే. ప్రాణాంతక స్థితిలో వెంటనే <strong style='color:#ff6b6b'>108</strong> కు కాల్ చేయండి.", "loc_title":"స్థానం", "gps_btn":"📍 నా GPS స్థానాన్ని గుర్తించండి", "loc_hint":"స్థానం గుర్తించడానికి పైన బటన్ నొక్కండి", "view_maps":"మ్యాప్‌లో చూడండి →", "ip_btn":"📡 IP స్థానం ఉపయోగించండి", "lang_label":"భాష", "select_lang":"భాష ఎంచుకోండి:", "age_label":"రోగి వయస్సు", "blood_label":"రక్త సమూహం", "allergy_label":"అలర్జీలు", "conditions_label":"ముందస్తు వ్యాధులు", "contacts_title":"అత్యవసర నంబర్లు", "log_title":"సెషన్ లాగ్", "loc_sidebar":"స్థానం"},
#     "Tamil":    {"flag":"🏳", "name":"தமிழ்",        "reanalyze_hint":"முந்தைய பதில் வேறு மொழியில் இருந்தது. தமிழில் பதில் பெற மீண்டும் பகுப்பாய்வு செய்யவும்.", "section_analyze":"அவசர பகுப்பாய்வு",     "placeholder":"எ.கா. 45 வயது நபருக்கு கடுமையான மார்பு வலி மற்றும் சுவாசிக்க சிரமம்...", "textarea_label":"அவசர நிலையை விவரிக்கவும்:", "analyze_btn":"🚨 பகுப்பாய்வு செய்", "analyzing":"🚑 பகுப்பாய்வு செய்கிறோம்...", "warn_empty":"முதலில் அவசர நிலையை விவரிக்கவும்.", "ai_result":"AI பகுப்பாய்வு முடிவு", "download":"📄 சுருக்கம் பதிவிறக்கு", "crit_banner":"🚨 அவசர நிலை — உடனடியாக 108 ஐ அழைக்கவும் 🚨", "voice_btn":"🎙️ பேசு", "hospitals_title":"அருகிலுள்ள மருத்துவமனைகள்", "city_placeholder":"எ.கா. சென்னை, அண்ணா நகர்", "city_label":"நகரம் அல்லது பகுதி:", "gps_search_btn":"📍 GPS மூலம் தேடு", "city_search_btn":"🔍 நகரம் பெயரில்", "gps_first":"முதலில் GPS இயக்கவும் ↑", "no_city":"நகரம் பெயரை உள்ளிடவும்.", "call_title":"அவசர அழைப்புகள்", "firstaid_title":"முதலுதவி வழிகாட்டி", "disclaimer":"இது முதலுதவி வழிகாட்டல் மட்டுமே. உயிருக்கு ஆபத்தான நிலையில் உடனே <strong style='color:#ff6b6b'>108</strong> ஐ அழைக்கவும்.", "loc_title":"இருப்பிடம்", "gps_btn":"📍 என் GPS இருப்பிடத்தை கண்டறி", "loc_hint":"GPS இயக்க மேலே உள்ள பொத்தானை அழுத்தவும்", "view_maps":"வரைபடத்தில் காண்க →", "ip_btn":"📡 IP இருப்பிடம் பயன்படுத்து", "lang_label":"மொழி", "select_lang":"மொழியை தேர்ந்தெடுக்கவும்:", "age_label":"நோயாளி வயது", "blood_label":"இரத்த வகை", "allergy_label":"ஒவ்வாமை", "conditions_label":"முன்பிருந்த நோய்கள்", "contacts_title":"அவசர எண்கள்", "log_title":"அமர்வு பதிவு", "loc_sidebar":"இருப்பிடம்"},
#     "Kannada":  {"flag":"🏳", "name":"ಕನ್ನಡ",        "reanalyze_hint":"ಹಿಂದಿನ ಫಲಿತಾಂಶ ಬೇರೆ ಭಾಷೆಯಲ್ಲಿತ್ತು. ಕನ್ನಡದಲ್ಲಿ ಉತ್ತರ ಪಡೆಯಲು ಮತ್ತೆ ವಿಶ್ಲೇಷಿಸಿ.", "section_analyze":"ತುರ್ತು ವಿಶ್ಲೇಷಣೆ",    "placeholder":"ಉದಾ. 45 ವರ್ಷದ ವ್ಯಕ್ತಿಗೆ ತೀವ್ರ ಎದೆ ನೋವು ಮತ್ತು ಉಸಿರಾಡಲು ತೊಂದರೆ...", "textarea_label":"ತುರ್ತು ಪರಿಸ್ಥಿತಿಯನ್ನು ವಿವರಿಸಿ:", "analyze_btn":"🚨 ವಿಶ್ಲೇಷಿಸಿ", "analyzing":"🚑 ವಿಶ್ಲೇಷಿಸಲಾಗುತ್ತಿದೆ...", "warn_empty":"ದಯವಿಟ್ಟು ಮೊದಲು ತುರ್ತು ಪರಿಸ್ಥಿತಿಯನ್ನು ವಿವರಿಸಿ.", "ai_result":"AI ವಿಶ್ಲೇಷಣಾ ಫಲಿತಾಂಶ", "download":"📄 ಸಾರಾಂಶ ಡೌನ್‌ಲೋಡ್", "crit_banner":"🚨 ತುರ್ತು ಪರಿಸ್ಥಿತಿ — ತಕ್ಷಣ 108 ಗೆ ಕರೆ ಮಾಡಿ 🚨", "voice_btn":"🎙️ ಮಾತಾಡು", "hospitals_title":"ಹತ್ತಿರದ ಆಸ್ಪತ್ರೆಗಳು", "city_placeholder":"ಉದಾ. ಬೆಂಗಳೂರು, ಕೋರಮಂಗಲ", "city_label":"ನಗರ ಅಥವಾ ಪ್ರದೇಶ:", "gps_search_btn":"📍 GPS ಮೂಲಕ ಹುಡುಕಿ", "city_search_btn":"🔍 ನಗರದ ಹೆಸರಿನಿಂದ", "gps_first":"ಮೊದಲು GPS ಪತ್ತೆ ↑", "no_city":"ದಯವಿಟ್ಟು ನಗರದ ಹೆಸರನ್ನು ನಮೂದಿಸಿ.", "call_title":"ತುರ್ತು ಕರೆಗಳು", "firstaid_title":"ಪ್ರಥಮ ಚಿಕಿತ್ಸಾ ಮಾರ್ಗದರ್ಶಿ", "disclaimer":"ಇದು ಪ್ರಥಮ ಚಿಕಿತ್ಸಾ ಮಾರ್ಗದರ್ಶನ ಮಾತ್ರ. ಜೀವಕ್ಕೆ ಅಪಾಯಕಾರಿ ಸ್ಥಿತಿಯಲ್ಲಿ ತಕ್ಷಣ <strong style='color:#ff6b6b'>108</strong> ಗೆ ಕರೆ ಮಾಡಿ.", "loc_title":"ಸ್ಥಳ", "gps_btn":"📍 ನನ್ನ GPS ಸ್ಥಳ ಪತ್ತೆ ಮಾಡಿ", "loc_hint":"GPS ಸಕ್ರಿಯಗೊಳಿಸಲು ಮೇಲಿನ ಬಟನ್ ಒತ್ತಿ", "view_maps":"ನಕ್ಷೆಯಲ್ಲಿ ನೋಡಿ →", "ip_btn":"📡 IP ಸ್ಥಳ ಬಳಸಿ", "lang_label":"ಭಾಷೆ", "select_lang":"ಭಾಷೆ ಆಯ್ಕೆ ಮಾಡಿ:", "age_label":"ರೋಗಿಯ ವಯಸ್ಸು", "blood_label":"ರಕ್ತದ ಗುಂಪು", "allergy_label":"ಅಲರ್ಜಿಗಳು", "conditions_label":"ಮೊದಲಿನ ಕಾಯಿಲೆಗಳು", "contacts_title":"ತುರ್ತು ಸಂಖ್ಯೆಗಳು", "log_title":"ಸೆಷನ್ ಲಾಗ್", "loc_sidebar":"ಸ್ಥಳ"},
# }

# LANG_KEYS = list(UI_TEXT.keys())
# LANG_CODES = {"English": "en-IN", "Hindi": "hi-IN", "Telugu": "te-IN", "Tamil": "ta-IN", "Kannada": "kn-IN"}
# LISTEN_LABEL = {
#     "English": "🎙️ Listening... speak clearly",
#     "Hindi":   "🎙️ सुन रहा हूँ... स्पष्ट बोलें",
#     "Telugu":  "🎙️ వింటున్నాను... స్పష్టంగా మాట్లాడండి",
#     "Tamil":   "🎙️ கேட்கிறேன்... தெளிவாக பேசுங்கள்",
#     "Kannada": "🎙️ ಕೇಳುತ್ತಿದ್ದೇನೆ... ಸ್ಪಷ್ಟವಾಗಿ ಮಾತನಾಡಿ",
# }

# # ── Session state ─────────────────────────────────────────────────
# defaults = {
#     "system_status": "ONLINE", "history": [], "voice_input": "",
#     "gps_lat": None, "gps_lon": None, "gps_city": "",
#     "gps_status": "not_requested",
#     "counts": {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0},
#     "language": "English",
#     "last_result": None, "last_severity": None,
#     "last_language": "English",   # language used when last analysis ran
#     "last_case_id": None,          # backend case_id from last analysis
#     "call_pending": None,
# }
# for k, v in defaults.items():
#     if k not in st.session_state:
#         st.session_state[k] = v

# # ── Functions ─────────────────────────────────────────────────────
# def voice_to_text(language="English"):
#     r = sr.Recognizer()
#     r.energy_threshold = 300
#     r.dynamic_energy_threshold = True
#     try:
#         with sr.Microphone() as src:
#             st.markdown(
#                 f'<div class="cn-voice-active"><div class="cn-vbars"><div class="cn-vbar"></div><div class="cn-vbar"></div><div class="cn-vbar"></div><div class="cn-vbar"></div></div>'
#                 f'{LISTEN_LABEL.get(language, "")}</div>',
#                 unsafe_allow_html=True
#             )
#             r.adjust_for_ambient_noise(src, duration=1)
#             audio = r.listen(src, timeout=6, phrase_time_limit=12)
#         return r.recognize_google(audio, language=LANG_CODES.get(language, "en-IN"))
#     except sr.WaitTimeoutError:
#         st.warning("No speech detected. Try again.")
#         return ""
#     except sr.UnknownValueError:
#         st.warning("Could not understand. Speak more clearly.")
#         return ""
#     except Exception as e:
#         st.error(f"Microphone error: {e}")
#         return ""

# def get_ip_location():
#     try:
#         d = requests.get("https://ipinfo.io/json", timeout=5).json()
#         loc = d.get("loc", "")
#         if loc:
#             lat, lon = loc.split(",")
#             return float(lat), float(lon), f"{d.get('city','')}, {d.get('region','')}"
#     except:
#         pass
#     return None, None, ""

# def reverse_geocode(lat, lon):
#     try:
#         r = requests.get(
#             "https://nominatim.openstreetmap.org/reverse",
#             params={"lat": lat, "lon": lon, "format": "json"},
#             headers={"User-Agent": "CareNowAI/2.0"},
#             timeout=5
#         ).json()
#         a = r.get("address", {})
#         city = a.get("city") or a.get("town") or a.get("suburb") or a.get("village") or ""
#         return f"{city}, {a.get('state', '')}".strip(", ")
#     except:
#         return ""

# @st.cache_data(ttl=300)
# def find_hospitals_by_coords(lat, lon):
#     q = f'[out:json];(node["amenity"="hospital"](around:5000,{lat},{lon});node["amenity"="clinic"](around:5000,{lat},{lon}););out body 10;'
#     return requests.post(
#         "https://overpass-api.de/api/interpreter",
#         data=q, headers={"User-Agent": "CareNowAI/2.0"}, timeout=10
#     ).json().get("elements", [])

# @st.cache_data(ttl=300)
# def find_hospitals_by_city(city):
#     g = requests.get(
#         "https://nominatim.openstreetmap.org/search",
#         params={"q": city, "format": "json", "limit": 1},
#         headers={"User-Agent": "CareNowAI/2.0"},
#         timeout=5
#     ).json()
#     if not g:
#         return [], None, None
#     lat, lon = float(g[0]["lat"]), float(g[0]["lon"])
#     return find_hospitals_by_coords(lat, lon), lat, lon

# def analyze_emergency(user_input, age, allergies, blood_group, conditions, language,
#                        gps_lat=None, gps_lon=None, city=""):
#     """
#     Backend-first: calls FastAPI /api/analyze.
#     Falls back to direct Groq if backend is unreachable.
#     Returns (ai_text, severity, case_id).
#     """
#     import re

#     # ── Try backend first ─────────────────────────────────────────
#     if api.health():
#         data = api.analyze(
#             description = user_input,
#             language    = language,
#             age         = age,
#             blood_group = blood_group,
#             allergies   = allergies,
#             conditions  = conditions,
#             gps_lat     = gps_lat,
#             gps_lon     = gps_lon,
#             city        = city,
#         )
#         return data["ai_response"], data["severity"], data["case_id"]

#     # ── Fallback: direct Groq ─────────────────────────────────────
#     if not _groq_client:
#         raise RuntimeError("Backend offline and no GROQ_API_KEY configured.")

#     ag = "child" if age <= 12 else "elderly" if age >= 60 else "adult"
#     cw = ["chest pain","unconscious","not breathing","heavy bleeding","seizure",
#           "stroke","heart attack","burn","accident","choking","overdose","poisoning","drowning"]
#     cw_local = ["\u0938\u0940\u0928\u0947 \u092e\u0947\u0902 \u0926\u0930\u094d\u0926","\u092c\u0947\u0939\u094b\u0936","\u0938\u093e\u0902\u0938 \u0928\u0939\u0940\u0902","\u0c1b\u0c3e\u0c24\u0c40 \u0c28\u0c4a\u0c2a\u0c4d\u0c2a\u0c3f","\u0c2e\u0c42\u0c30\u0c4d\u0c1b","\u0c0a\u0c2a\u0c3f\u0c30\u0c3f",
#                 "\u0bae\u0bbe\u0bb0\u0bcd\u0baa\u0bc1 \u0bb5\u0bb2\u0bbf","\u0b9a\u0bc1\u0bb5\u0bbe\u0b9a\u0bae\u0bcd","\u0c8e\u0ca6\u0cc6 \u0ca8\u0ccb\u0cb5\u0cc1","\u0c89\u0cb8\u0cbf\u0cb0\u0cc1"]
#     is_crit = any(w in user_input.lower() for w in cw) or any(w in user_input for w in cw_local)
#     flagged = ("CRITICAL CASE: " + user_input) if is_crit else user_input
#     mc = ""
#     if allergies.strip(): mc += f"\n- Allergies: {allergies}"
#     if blood_group != "Unknown": mc += f"\n- Blood Group: {blood_group}"
#     if conditions.strip(): mc += f"\n- Conditions: {conditions}"
#     lang_map = {"Hindi":"Hindi (\u0939\u093f\u0902\u0926\u0940)","Telugu":"Telugu (\u0c24\u0c46\u0c32\u0c41\u0c17\u0c41)",
#                 "Tamil":"Tamil (\u0ba4\u0bae\u0bbf\u0bb4\u0bcd)","Kannada":"Kannada (\u0c95\u0ca8\u0ccd\u0ca8\u0ca1)"}
#     lang_instr = (f"\nIMPORTANT: Write ALL content in {lang_map[language]}. "
#                   f"Do NOT translate the SEVERITY_TAG line.") if language in lang_map else ""
#     prompt = f"""You are a certified emergency medical first-aid assistant.{lang_instr}
# PATIENT: Age group: {ag} (Age: {age})
# {"Medical History:" + mc if mc else "No prior medical history."}
# TRIAGE: cardiac arrest/not breathing/heavy bleeding/seizure->CRITICAL severe pain/burns/fractures->HIGH moderate pain->MEDIUM minor->LOW
# STRICT OUTPUT:
# SEVERITY_TAG: [LOW|MEDIUM|HIGH|CRITICAL -- always English]
# [Full response in {language}: 1.First Aid Steps 2.Warning Signs 3.When to call 108 4.Confidence]
# RULES: SEVERITY_TAG always English. All content in {language}. No diagnosis. Simple language.
# CONTEXT: {flagged}"""
#     resp = _groq_client.chat.completions.create(
#         model="llama-3.1-8b-instant",
#         messages=[
#             {"role":"system","content":f"Emergency first-aid assistant. SEVERITY_TAG always in English. Respond in {language}."},
#             {"role":"user","content":prompt},
#         ],
#         temperature=0.1, max_tokens=700,
#     )
#     ai_text = resp.choices[0].message.content
#     sev = _extract_severity(ai_text)
#     return ai_text, sev, None   # no case_id in fallback mode


# def _extract_severity(text: str) -> str:
#     import re
#     m = re.search(r'SEVERITY_TAG\s*:\s*(CRITICAL|HIGH|MEDIUM|LOW)', text, re.IGNORECASE)
#     if m: return m.group(1).upper()
#     up = text.upper()
#     for s in ("CRITICAL","HIGH","MEDIUM"):
#         if s in up: return s
#     return "LOW"


# def render_result_card(result, severity):
#     cfg = {
#         "CRITICAL": ("result-crit", "sev-crit", "🔴 CRITICAL"),
#         "HIGH":     ("result-high", "sev-high", "🟠 HIGH"),
#         "MEDIUM":   ("result-med",  "sev-med",  "🔵 MEDIUM"),
#         "LOW":      ("result-low",  "sev-low",  "🟢 LOW"),
#     }
#     card_cls, badge_cls, label = cfg[severity]
#     # Remove the internal SEVERITY_TAG line — users only see the translated content
#     import re
#     clean = re.sub(r'SEVERITY_TAG\s*:\s*(CRITICAL|HIGH|MEDIUM|LOW)\s*\n?', '', result, flags=re.IGNORECASE).strip()
#     safe = clean.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
#     st.markdown(
#         f'<div class="cn-result-card {card_cls}">'
#         f'<div class="cn-result-header">'
#         f'<span class="sev-badge {badge_cls}">{label}</span>'
#         f'<span style="font-size:12px;color:var(--text3);font-family:var(--font-mono)">AI Analysis Complete</span>'
#         f'</div>'
#         f'<div class="cn-result-body">{safe}</div>'
#         f'</div>',
#         unsafe_allow_html=True
#     )

# def render_hospital_cards(hospitals, user_lat, user_lon):
#     if not hospitals:
#         st.warning("No hospitals found. Try a broader city name.")
#         return
#     if user_lat:
#         hospitals = sorted(
#             [p for p in hospitals if p.get("lat") and p.get("lon")],
#             key=lambda p: geodesic((user_lat, user_lon), (p["lat"], p["lon"])).km
#         )
#     st.markdown(f'<p class="cn-section-title">{len(hospitals)} results — sorted by distance</p>', unsafe_allow_html=True)
#     for place in hospitals:
#         name = place.get("tags", {}).get("name", "Unnamed Hospital")
#         h_lat, h_lon = place.get("lat"), place.get("lon")
#         if not h_lat or not h_lon: continue
#         phone = place.get("tags", {}).get("phone", "")
#         has_emerg = place.get("tags", {}).get("emergency") == "yes"
#         dist = geodesic((user_lat, user_lon), (h_lat, h_lon)).km if user_lat else None
#         dist_txt = f"📏 {dist:.1f} km" if dist is not None else "📏 —"
#         directions = f"https://www.google.com/maps/dir/?api=1&destination={h_lat},{h_lon}"
#         ph = f'<span>📞 {phone}</span>' if phone else ""
#         eh = '<span style="color:#4ade80">✅ Emergency</span>' if has_emerg else ""
#         st.markdown(
#             f'<div class="cn-hosp-card">'
#             f'<div><div class="cn-hosp-name">🏥 {name}</div>'
#             f'<div class="cn-hosp-meta"><span>{dist_txt}</span>{ph}{eh}</div></div>'
#             f'<a href="{directions}" target="_blank" class="cn-dir-btn">🧭 Directions</a>'
#             f'</div>',
#             unsafe_allow_html=True
#         )

# def _raw_to_api_format(elements: list, user_lat, user_lon) -> list:
#     """Convert raw Overpass API elements to the same dict shape as /api/hospitals/search."""
#     from geopy.distance import geodesic as _gd
#     out = []
#     for p in elements:
#         h_lat, h_lon = p.get("lat"), p.get("lon")
#         if not h_lat or not h_lon:
#             continue
#         tags = p.get("tags", {})
#         dist = round(_gd((user_lat, user_lon), (h_lat, h_lon)).km, 2) if user_lat else None
#         out.append({
#             "name": tags.get("name", "Unnamed Hospital"),
#             "lat": h_lat, "lon": h_lon,
#             "phone": tags.get("phone", ""),
#             "has_emergency": tags.get("emergency") == "yes",
#             "distance_km": dist,
#         })
#     out.sort(key=lambda r: r["distance_km"] if r["distance_km"] is not None else 9999)
#     return out


# def render_hospital_cards_api(hospitals: list):
#     """Render hospital cards from the unified dict format (backend or fallback)."""
#     if not hospitals:
#         st.warning("No hospitals found. Try a broader city name.")
#         return
#     st.markdown(f'<p class="cn-section-title">{len(hospitals)} results — sorted by distance</p>', unsafe_allow_html=True)
#     for h in hospitals:
#         name      = h.get("name", "Unnamed Hospital")
#         h_lat     = h.get("lat"); h_lon = h.get("lon")
#         if not h_lat or not h_lon:
#             continue
#         phone     = h.get("phone", "")
#         has_emerg = h.get("has_emergency", False)
#         dist      = h.get("distance_km")
#         dist_txt  = f"📏 {dist:.1f} km" if dist is not None else "📏 —"
#         directions = f"https://www.google.com/maps/dir/?api=1&destination={h_lat},{h_lon}"
#         ph = f'<span>📞 {phone}</span>' if phone else ""
#         eh = '<span style="color:#4ade80">✅ Emergency</span>' if has_emerg else ""
#         st.markdown(
#             f'<div class="cn-hosp-card">' 
#             f'<div><div class="cn-hosp-name">🏥 {name}</div>'
#             f'<div class="cn-hosp-meta"><span>{dist_txt}</span>{ph}{eh}</div></div>'
#             f'<a href="{directions}" target="_blank" class="cn-dir-btn">🧭 Directions</a>'
#             f'</div>',
#             unsafe_allow_html=True
#         )


# # ── First aid data ────────────────────────────────────────────────
# FA_DATA = {
#     "🫀 CPR — Adult": [
#         "Call 108 immediately. Do not delay.",
#         "Place heel of hand on centre of chest.",
#         "Push hard and fast — 30 compressions at 100–120/min.",
#         "Give 2 rescue breaths if trained.",
#         "Continue until help arrives.",
#     ],
#     "🍽️ Choking — Heimlich": [
#         "Call 108 if severe.",
#         "Stand behind the person.",
#         "Give 5 firm back blows between shoulder blades.",
#         "Give 5 abdominal thrusts — hands above navel, thrust inward and upward.",
#         "Alternate until dislodged or help arrives.",
#     ],
#     "🔥 Burns": [
#         "Cool under running water for 20 minutes.",
#         "Do NOT use ice, butter, or toothpaste.",
#         "Cover loosely with a clean, non-fluffy cloth.",
#         "Do NOT pop any blisters.",
#         "Seek medical help for burns larger than palm size.",
#     ],
#     "🩸 Severe Bleeding": [
#         "Apply firm direct pressure with a clean cloth.",
#         "Do NOT remove cloth — add more on top if soaked.",
#         "Maintain pressure for at least 10 minutes.",
#         "Elevate injured area above heart level if possible.",
#         "Call 108 for severe or uncontrolled bleeding.",
#     ],
#     "⚡ Seizure": [
#         "Clear the area of sharp or hard objects immediately.",
#         "Do NOT restrain the person.",
#         "Place something soft under their head.",
#         "Turn on side after convulsions stop.",
#         "Call 108 if seizure lasts more than 5 minutes.",
#     ],
# }

# # ── Sidebar ───────────────────────────────────────────────────────
# # Language must be read BEFORE the sidebar so the radio default is correct
# if "language" not in st.session_state:
#     st.session_state["language"] = "English"

# # Build display labels for the radio (flag + name, English key stored)
# LANG_DISPLAY = [f'{UI_TEXT[k]["flag"]} {UI_TEXT[k]["name"]}' for k in LANG_KEYS]
# DISPLAY_TO_KEY = {f'{UI_TEXT[k]["flag"]} {UI_TEXT[k]["name"]}': k for k in LANG_KEYS}

# with st.sidebar:
#     st.markdown("## ⚙️ Settings")
#     st.divider()

#     # ── LANGUAGE SELECTOR — st.radio is the only reliable way ──────
#     st.markdown("#### 🌐 Language / भाषा / భాష")

#     current_display = f'{UI_TEXT[st.session_state["language"]]["flag"]} {UI_TEXT[st.session_state["language"]]["name"]}'
#     selected_display = st.radio(
#         "select_language",
#         options=LANG_DISPLAY,
#         index=LANG_DISPLAY.index(current_display),
#         label_visibility="collapsed",
#     )
#     selected_key = DISPLAY_TO_KEY[selected_display]
#     if selected_key != st.session_state["language"]:
#         st.session_state["language"] = selected_key
#         st.session_state["voice_input"] = ""
#         st.rerun()

#     language = st.session_state["language"]
#     t = UI_TEXT[language]

#     st.divider()
#     st.markdown(f"#### 👤 Patient Profile")
#     age = st.number_input(t["age_label"], 0, 120, 25)
#     blood_group = st.selectbox(t["blood_label"], ["Unknown", "A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"])
#     allergies = st.text_input(t["allergy_label"], placeholder="e.g. Penicillin")
#     conditions = st.text_input(t["conditions_label"], placeholder="e.g. Diabetes")

#     st.divider()
#     st.markdown(f"#### 📍 {t['loc_sidebar']}")
#     if st.session_state.gps_status == "granted":
#         st.success(f"🛰 GPS Active\n**{st.session_state.gps_city}**")
#         st.caption(f"Lat: {st.session_state.gps_lat:.4f} · Lon: {st.session_state.gps_lon:.4f}")
#     elif st.session_state.gps_status == "ip_fallback":
#         st.warning(f"📡 IP Location\n**{st.session_state.gps_city}**")
#     elif st.session_state.gps_status == "denied":
#         st.error("📵 GPS denied")
#     else:
#         st.info("Location not detected")

#     st.divider()
#     st.markdown(f"#### 🚨 {t['contacts_title']}")
#     st.markdown("| | Number |\n|--|--|\n| 🚑 Ambulance | **108** |\n| 🚓 Police | **100** |\n| 🔥 Fire | **101** |\n| 👩‍⚕️ Women | **1091** |")

#     st.divider()
#     if st.session_state.history:
#         st.markdown(f"#### 📋 {t['log_title']}")
#         icons = {"CRITICAL": "🔴", "HIGH": "🟠", "MEDIUM": "🔵", "LOW": "🟢"}
#         for entry in reversed(st.session_state.history[-5:]):
#             with st.expander(f"{icons.get(entry['severity'], '⚪')} {entry['time']} — {entry['severity']}"):
#                 st.caption(entry["summary"])

# # Re-read language after sidebar (in case of rerun)
# language = st.session_state["language"]
# t = UI_TEXT[language]

# # ── Sync triage counts from backend on first load ────────────────
# if "backend_synced" not in st.session_state:
#     try:
#         totals = api.get_triage()
#         st.session_state.counts = {
#             "LOW":      totals["low"],
#             "MEDIUM":   totals["medium"],
#             "HIGH":     totals["high"],
#             "CRITICAL": totals["critical"],
#         }
#         st.session_state.backend_synced = True
#     except Exception:
#         st.session_state.backend_synced = False

# # ── TOPBAR ───────────────────────────────────────────────────────
# bc = "status-critical" if st.session_state.system_status == "CRITICAL" else "status-online"
# bd = "dot-critical" if st.session_state.system_status == "CRITICAL" else "dot-online"
# bt = "⚠ CRITICAL MODE" if st.session_state.system_status == "CRITICAL" else "● System Online"
# city_label = st.session_state.gps_city or "Hyderabad, IN"
# _backend_ok = api.health()
# _backend_badge = (
#     '<span style="font-size:11px;padding:4px 10px;border-radius:20px;'
#     'background:rgba(34,197,94,0.1);border:1px solid rgba(34,197,94,0.3);color:#4ade80;font-weight:600;">'
#     '⚡ Backend Online</span>'
#     if _backend_ok else
#     '<span style="font-size:11px;padding:4px 10px;border-radius:20px;'
#     'background:rgba(234,179,8,0.1);border:1px solid rgba(234,179,8,0.3);color:#fbbf24;font-weight:600;">'
#     '⚠ Backend Offline</span>'
# )
# st.markdown(
#     f'<div class="cn-topbar">'
#     f'<div class="cn-logo"><div class="cn-logo-icon">🚑</div>CareNow<span style="color:var(--red)">AI</span></div>'
#     f'<div style="display:flex;align-items:center;gap:12px;">'
#     f'{_backend_badge}'
#     f'<span style="font-size:12px;color:var(--text3);font-family:var(--font-mono)">📍 {city_label}</span>'
#     f'<div class="cn-status-pill {bc}"><div class="cn-status-dot {bd}"></div>{bt}</div>'
#     f'</div></div>',
#     unsafe_allow_html=True
# )

# # ── LANGUAGE BAR — real clickable buttons ────────────────────────
# st.markdown(
#     f'<div style="background:var(--bg1);border:1px solid var(--border);border-radius:14px;'
#     f'padding:14px 20px 10px;margin-bottom:20px;">'
#     f'<div style="font-size:10px;font-weight:700;color:var(--text3);letter-spacing:1.5px;'
#     f'text-transform:uppercase;margin-bottom:12px;">🌐 {t["lang_label"]}</div>'
#     f'</div>',
#     unsafe_allow_html=True
# )

# # One row of columns, one per language
# lang_cols = st.columns(len(LANG_KEYS))
# for col, lk in zip(lang_cols, LANG_KEYS):
#     ld = UI_TEXT[lk]
#     label = f'{ld["flag"]} {ld["name"]}'
#     with col:
#         if lk == language:
#             st.markdown(
#                 f'<div style="background:linear-gradient(135deg,#f03e3e,#c92a2a);color:white;'
#                 f'border:1px solid #f03e3e;border-radius:9px;padding:9px 4px;text-align:center;'
#                 f'font-size:13px;font-weight:700;box-shadow:0 3px 12px rgba(240,62,62,0.35);'
#                 f'font-family:var(--font);">{label}</div>',
#                 unsafe_allow_html=True
#             )
#         else:
#             if st.button(label, key=f"langbar_{lk}", use_container_width=True):
#                 st.session_state["language"] = lk
#                 st.session_state["voice_input"] = ""
#                 st.rerun()

# st.markdown("<div style='margin-bottom:12px'></div>", unsafe_allow_html=True)


# # ── TRIAGE STATS ─────────────────────────────────────────────────
# c = st.session_state.counts
# st.markdown(f"""
# <div class="cn-stats-row">
#   <div class="cn-stat-card low">
#     <div class="cn-stat-num" style="color:var(--green)">{c['LOW']}</div>
#     <div class="cn-stat-label">Low</div>
#   </div>
#   <div class="cn-stat-card medium">
#     <div class="cn-stat-num" style="color:var(--blue)">{c['MEDIUM']}</div>
#     <div class="cn-stat-label">Medium</div>
#   </div>
#   <div class="cn-stat-card high">
#     <div class="cn-stat-num" style="color:var(--orange)">{c['HIGH']}</div>
#     <div class="cn-stat-label">High</div>
#   </div>
#   <div class="cn-stat-card critical">
#     <div class="cn-stat-num" style="color:var(--red)">{c['CRITICAL']}</div>
#     <div class="cn-stat-label">Critical</div>
#   </div>
# </div>
# <div class="cn-disclaimer">⚠️ {t['disclaimer']}</div>
# """, unsafe_allow_html=True)

# # ── GPS DETECTION ─────────────────────────────────────────────────
# st.markdown(f'<p class="cn-section-title">{t["loc_title"]}</p>', unsafe_allow_html=True)

# st.components.v1.html(f"""
# <style>
#   body {{ margin:0; padding:0; background:transparent; }}
#   .gps-btn {{
#     padding: 11px 24px;
#     background: rgba(34,197,94,0.08);
#     border: 1px solid rgba(34,197,94,0.3);
#     border-radius: 10px;
#     color: #4ade80;
#     font-size: 14px;
#     font-weight: 600;
#     cursor: pointer;
#     font-family: 'Space Grotesk', sans-serif;
#     transition: all 0.15s;
#     letter-spacing: 0.3px;
#   }}
#   .gps-btn:hover {{
#     background: rgba(34,197,94,0.16);
#     border-color: rgba(34,197,94,0.5);
#     transform: translateY(-1px);
#   }}
# </style>
# <button class="gps-btn" onclick="go()">{t["gps_btn"]}</button>
# <script>
# function go() {{
#   if (!navigator.geolocation) {{
#     window.parent.location.href = window.parent.location.pathname + "?gps_status=denied";
#     return;
#   }}
#   navigator.geolocation.getCurrentPosition(
#     function(p) {{
#       window.parent.location.href = window.parent.location.pathname
#         + "?gps_lat=" + p.coords.latitude.toFixed(6)
#         + "&gps_lon=" + p.coords.longitude.toFixed(6)
#         + "&gps_status=granted";
#     }},
#     function() {{
#       window.parent.location.href = window.parent.location.pathname + "?gps_status=denied";
#     }},
#     {{ enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }}
#   );
# }}
# </script>
# """, height=52)

# # Handle GPS params
# params = st.query_params
# if "gps_status" in params:
#     s = params["gps_status"]
#     if s == "granted" and "gps_lat" in params:
#         nl, nlo = float(params["gps_lat"]), float(params["gps_lon"])
#         if nl != st.session_state.gps_lat:
#             st.session_state.gps_lat = nl
#             st.session_state.gps_lon = nlo
#             st.session_state.gps_status = "granted"
#             st.session_state.gps_city = reverse_geocode(nl, nlo)
#             st.query_params.clear()
#             st.rerun()
#     elif s == "denied" and st.session_state.gps_status != "ip_fallback":
#         st.session_state.gps_status = "denied"
#         st.query_params.clear()
#         st.rerun()

# if st.session_state.gps_status == "granted":
#     ml = f"https://www.google.com/maps?q={st.session_state.gps_lat},{st.session_state.gps_lon}"
#     st.markdown(
#         f'<div class="cn-loc-bar">'
#         f'<div class="cn-loc-left">'
#         f'<div class="cn-loc-dot loc-green"></div>'
#         f'<div><div class="cn-loc-name">{st.session_state.gps_city}</div>'
#         f'<div class="cn-loc-meta">{st.session_state.gps_lat:.4f}°N · {st.session_state.gps_lon:.4f}°E · GPS Active</div></div>'
#         f'</div><a href="{ml}" target="_blank" class="cn-maps-link">{t["view_maps"]}</a></div>',
#         unsafe_allow_html=True
#     )
# elif st.session_state.gps_status == "denied":
#     st.markdown(
#         '<div class="cn-loc-bar" style="border-color:rgba(240,62,62,0.3)">'
#         '<div class="cn-loc-left"><div class="cn-loc-dot loc-red"></div>'
#         '<span style="color:#ff6b6b;font-size:13px;font-weight:500">GPS access denied by browser</span></div></div>',
#         unsafe_allow_html=True
#     )
#     if st.button(t["ip_btn"]):
#         il, ilo, ic = get_ip_location()
#         if il:
#             st.session_state.update({"gps_lat": il, "gps_lon": ilo, "gps_city": ic, "gps_status": "ip_fallback"})
#             st.rerun()
# elif st.session_state.gps_status == "ip_fallback":
#     ml = f"https://www.google.com/maps?q={st.session_state.gps_lat},{st.session_state.gps_lon}"
#     st.markdown(
#         f'<div class="cn-loc-bar">'
#         f'<div class="cn-loc-left"><div class="cn-loc-dot loc-yellow"></div>'
#         f'<div><div class="cn-loc-name">{st.session_state.gps_city}</div>'
#         f'<div class="cn-loc-meta">IP-based · approximate location</div></div></div>'
#         f'<a href="{ml}" target="_blank" class="cn-maps-link">{t["view_maps"]}</a></div>',
#         unsafe_allow_html=True
#     )
# else:
#     st.markdown(
#         f'<div class="cn-loc-bar" style="justify-content:center;">'
#         f'<span style="font-size:13px;color:var(--text3)">{t["loc_hint"]}</span></div>',
#         unsafe_allow_html=True
#     )

# st.markdown('<div class="cn-divider"></div>', unsafe_allow_html=True)

# # ── EMERGENCY INPUT ───────────────────────────────────────────────
# st.markdown(f'<p class="cn-section-title">⚡ {t["section_analyze"]}</p>', unsafe_allow_html=True)

# col1, col2 = st.columns([5, 1])
# with col1:
#     user_input = st.text_area(
#         t["textarea_label"],
#         value=st.session_state.voice_input,
#         height=120,
#         placeholder=t["placeholder"],
#         label_visibility="collapsed"
#     )
# with col2:
#     st.markdown("<br>", unsafe_allow_html=True)
#     if st.button(t["voice_btn"], use_container_width=True):
#         spoken = voice_to_text(language=language)
#         if spoken:
#             st.session_state.voice_input = spoken
#             st.rerun()

# if st.button(t["analyze_btn"], type="primary", use_container_width=True):
#     if not user_input.strip():
#         st.warning(t["warn_empty"])
#     else:
#         with st.spinner(t["analyzing"]):
#             prog = st.progress(0)
#             for i in range(50):
#                 time.sleep(0.006)
#                 prog.progress(i + 1)
#             try:
#                 ai_text, severity, case_id = analyze_emergency(
#                     user_input, age, allergies, blood_group, conditions, language,
#                     gps_lat=st.session_state.gps_lat,
#                     gps_lon=st.session_state.gps_lon,
#                     city=st.session_state.gps_city,
#                 )
#                 for i in range(50, 101):
#                     time.sleep(0.004)
#                     prog.progress(i)
#                 st.session_state.system_status = "CRITICAL" if severity == "CRITICAL" else "ONLINE"
#                 st.session_state.counts[severity] += 1
#                 st.session_state.last_case_id = case_id
#                 st.session_state.history.append({
#                     "time": datetime.now().strftime("%H:%M:%S"),
#                     "severity": severity,
#                     "summary": ai_text[:200] + "..."
#                 })
#                 st.session_state.last_result = ai_text
#                 st.session_state.last_severity = severity
#                 st.session_state.last_language = language
#             except Exception as e:
#                 st.error(f"❌ AI Error: {e}")

# # Show last result persistently
# if st.session_state.last_result:
#     # Hint if result is in a different language than current
#     if st.session_state.last_language != language:
#         prev_lang = st.session_state.last_language
#         st.markdown(
#             f'<div style="background:rgba(234,179,8,0.08);border:1px solid rgba(234,179,8,0.35);'
#             f'border-radius:10px;padding:12px 18px;margin-bottom:10px;font-size:13px;color:#fbbf24;">'
#             f'⚠️ {t["reanalyze_hint"]}</div>',
#             unsafe_allow_html=True
#         )
#     st.markdown(f'<p class="cn-section-title" style="margin-top:12px">🧠 {t["ai_result"]}</p>', unsafe_allow_html=True)
#     render_result_card(st.session_state.last_result, st.session_state.last_severity)
#     if st.session_state.last_severity == "CRITICAL":
#         st.markdown(f'<div class="cn-crit-banner">{t["crit_banner"]}</div>', unsafe_allow_html=True)
#     col_dl, _ = st.columns([1, 3])
#     with col_dl:
#         st.download_button(
#             t["download"],
#             data=st.session_state.last_result,
#             file_name=f"emergency_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
#             mime="text/plain"
#         )

# st.markdown('<div class="cn-divider"></div>', unsafe_allow_html=True)

# # ── HOSPITAL FINDER ───────────────────────────────────────────────
# st.markdown(f'<p class="cn-section-title">🏥 {t["hospitals_title"]}</p>', unsafe_allow_html=True)

# dc = st.session_state.gps_city.split(",")[0].strip() if st.session_state.gps_city else ""
# location = st.text_input(
#     t["city_label"], value=dc, placeholder=t["city_placeholder"],
#     label_visibility="collapsed"
# )

# ca, cb = st.columns(2)
# gps_ok = st.session_state.gps_lat is not None
# with ca:
#     gb = st.button(t["gps_search_btn"], use_container_width=True, disabled=not gps_ok)
#     if not gps_ok:
#         st.caption(t["gps_first"])
# with cb:
#     cityb = st.button(t["city_search_btn"], use_container_width=True)

# if gb:
#     with st.spinner("Searching near GPS location..."):
#         try:
#             if api.health():
#                 hospitals = api.search_hospitals(lat=st.session_state.gps_lat, lon=st.session_state.gps_lon)
#             else:
#                 raw = find_hospitals_by_coords(st.session_state.gps_lat, st.session_state.gps_lon)
#                 hospitals = _raw_to_api_format(raw, st.session_state.gps_lat, st.session_state.gps_lon)
#             render_hospital_cards_api(hospitals)
#         except Exception as e:
#             st.error(f"❌ {e}")

# if cityb:
#     if not location.strip():
#         st.warning(t["no_city"])
#     else:
#         with st.spinner("Searching via OpenStreetMap..."):
#             try:
#                 if api.health():
#                     hospitals = api.search_hospitals(city=location)
#                 else:
#                     raw, cl, co = find_hospitals_by_city(location)
#                     hospitals = _raw_to_api_format(raw, cl, co)
#                 render_hospital_cards_api(hospitals)
#             except Exception as e:
#                 st.error(f"❌ {e}")

# st.markdown('<div class="cn-divider"></div>', unsafe_allow_html=True)

# # ── QUICK CALL BUTTONS ────────────────────────────────────────────
# st.markdown(f'<p class="cn-section-title">📞 {t["call_title"]}</p>', unsafe_allow_html=True)

# # Show which severity will be counted
# if st.session_state.last_severity:
#     sev = st.session_state.last_severity
#     sev_colors = {"CRITICAL": "#ff6b6b", "HIGH": "#fb923c", "MEDIUM": "#60a5fa", "LOW": "#4ade80"}
#     sev_color = sev_colors.get(sev, "#8899bb")
#     st.markdown(
#         f'<div style="background:var(--bg1);border:1px solid var(--border);border-radius:10px;'
#         f'padding:12px 18px;margin-bottom:14px;font-size:13px;color:var(--text2);">'
#         f'Calling will count <strong style="color:{sev_color}">1 {sev}</strong> patient. '
#         f'The counter updates the moment you press the call button.</div>',
#         unsafe_allow_html=True
#     )
# else:
#     st.markdown(
#         f'<div style="background:var(--bg1);border:1px solid var(--border);border-radius:10px;'
#         f'padding:12px 18px;margin-bottom:14px;font-size:13px;color:var(--text3);">'
#         f'Analyze an emergency first — the severity counter will update when you call.</div>',
#         unsafe_allow_html=True
#     )

# call_c1, call_c2 = st.columns(2)

# with call_c1:
#     if st.button("🚑 Ambulance — 108", key="call_amb", use_container_width=True):
#         sev = st.session_state.get("last_severity") or "LOW"
#         st.session_state.counts[sev] += 1
#         # Log to backend
#         try:
#             if api.health():
#                 api.log_call(
#                     service="ambulance", severity=sev,
#                     case_id=st.session_state.get("last_case_id"),
#                     gps_lat=st.session_state.gps_lat,
#                     gps_lon=st.session_state.gps_lon,
#                     city=st.session_state.gps_city,
#                 )
#         except Exception:
#             pass
#         st.session_state.call_pending = "ambulance"
#         st.rerun()

# with call_c2:
#     if st.button("🚓 Police — 100", key="call_pol", use_container_width=True):
#         sev = st.session_state.get("last_severity") or "LOW"
#         st.session_state.counts[sev] += 1
#         try:
#             if api.health():
#                 api.log_call(
#                     service="police", severity=sev,
#                     case_id=st.session_state.get("last_case_id"),
#                     gps_lat=st.session_state.gps_lat,
#                     gps_lon=st.session_state.gps_lon,
#                     city=st.session_state.gps_city,
#                 )
#         except Exception:
#             pass
#         st.session_state.call_pending = "police"
#         st.rerun()

# # After rerun, open the phone dialer via JS redirect
# if st.session_state.call_pending == "ambulance":
#     st.session_state.call_pending = None
#     st.components.v1.html('<script>window.open("tel:108","_self");</script>', height=0)
#     st.success(f"📞 Dialing 108 — Ambulance. {st.session_state.get('last_severity','LOW')} case logged.")
# elif st.session_state.call_pending == "police":
#     st.session_state.call_pending = None
#     st.components.v1.html('<script>window.open("tel:100","_self");</script>', height=0)
#     st.success(f"📞 Dialing 100 — Police. {st.session_state.get('last_severity','LOW')} case logged.")


# st.markdown('<div class="cn-divider"></div>', unsafe_allow_html=True)

# # ── FIRST AID ACCORDION ───────────────────────────────────────────
# st.markdown(f'<p class="cn-section-title">📋 {t["firstaid_title"]}</p>', unsafe_allow_html=True)

# fa_html = ""
# for idx, (title, steps) in enumerate(FA_DATA.items()):
#     steps_html = "".join(
#         f'<div class="cn-fa-step">'
#         f'<div class="cn-fa-num">{i+1:02d}</div>'
#         f'<div class="cn-fa-text">{s}</div>'
#         f'</div>'
#         for i, s in enumerate(steps)
#     )
#     fa_html += f"""
#     <div class="cn-fa-card">
#         <div class="cn-fa-header" onclick="toggle({idx})">
#             <span class="cn-fa-title">{title}</span>
#             <span class="cn-fa-chevron" id="chev{idx}">▶</span>
#         </div>
#         <div class="cn-fa-body" id="body{idx}">{steps_html}</div>
#     </div>"""

# st.components.v1.html(f"""
# <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@700;900&family=Space+Grotesk:wght@400;500&family=JetBrains+Mono:wght@700&display=swap" rel="stylesheet">
# <style>
#   :root {{
#     --bg1:#111722; --bg2:#161d2b; --bg3:#1a2235;
#     --border:#1c2538; --border2:#243047;
#     --text:#e2e8f8; --text2:#8899bb; --text3:#4a5a7a;
#     --red:#f03e3e; --font:'Space Grotesk',sans-serif; --font-d:'Outfit',sans-serif; --font-m:'JetBrains Mono',monospace;
#   }}
#   body {{ margin:0; padding:0; background:#080b10; font-family:var(--font); }}
#   .cn-fa-card {{
#     background:var(--bg1); border:1px solid var(--border); border-radius:12px;
#     overflow:hidden; margin-bottom:10px; transition:border-color .2s, transform .2s;
#   }}
#   .cn-fa-card:hover {{ border-color:var(--border2); transform:translateX(2px); }}
#   .cn-fa-header {{
#     background:linear-gradient(135deg,rgba(240,62,62,.05),transparent);
#     padding:16px 20px; display:flex; align-items:center;
#     justify-content:space-between; cursor:pointer; user-select:none; transition:background .15s;
#   }}
#   .cn-fa-header:hover {{ background:rgba(240,62,62,.09); }}
#   .cn-fa-title {{ font-family:var(--font-d); font-size:14px; font-weight:700; color:var(--text); }}
#   .cn-fa-body {{
#     padding:0 20px; max-height:0; overflow:hidden;
#     transition:max-height .4s ease, padding .35s ease; border-top:1px solid transparent;
#   }}
#   .cn-fa-body.open {{ max-height:500px; padding:12px 20px 18px; border-top-color:var(--border); }}
#   .cn-fa-step {{
#     display:flex; align-items:flex-start; gap:14px; padding:10px 0;
#     border-bottom:1px solid rgba(28,37,56,.7);
#   }}
#   .cn-fa-step:last-child {{ border-bottom:none; }}
#   .cn-fa-num {{
#     min-width:28px; height:28px; border-radius:7px;
#     background:linear-gradient(135deg,rgba(240,62,62,.15),rgba(240,62,62,.04));
#     color:#ff6b6b; font-size:11px; font-weight:800;
#     display:flex; align-items:center; justify-content:center; flex-shrink:0;
#     font-family:var(--font-m); border:1px solid rgba(240,62,62,.22); margin-top:2px;
#   }}
#   .cn-fa-text {{ font-size:13px; color:var(--text2); line-height:1.7; padding-top:3px; }}
#   .cn-fa-chevron {{ color:var(--text3); font-size:11px; transition:transform .3s, color .2s; flex-shrink:0; }}
#   .cn-fa-chevron.open {{ transform:rotate(90deg); color:var(--red); }}
# </style>
# {fa_html}
# <script>
# function toggle(idx) {{
#   var body = document.getElementById("body" + idx);
#   var chev = document.getElementById("chev" + idx);
#   var isOpen = body.classList.contains("open");
#   document.querySelectorAll(".cn-fa-body").forEach(b => b.classList.remove("open"));
#   document.querySelectorAll(".cn-fa-chevron").forEach(c => c.classList.remove("open"));
#   if (!isOpen) {{ body.classList.add("open"); chev.classList.add("open"); }}
# }}
# </script>
# """, height=430)

# st.markdown(
#     '<div class="cn-footer">CareNow AI v2.0 · Educational and first-aid guidance only · '
#     'Always call emergency services in life-threatening situations</div>',
#     unsafe_allow_html=True
# )