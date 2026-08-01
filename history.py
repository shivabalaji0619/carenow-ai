"""
CareNow AI — Records Dashboard (Landing Page)
Plug this into svm.py as a new page/tab.
Shows: Patient Records, Hospital Logs, Emergency History with Age & Gender filters.

FIX REQUIRED BEFORE USE:
  Rename svmdb.py → carenow_db.py  (or change the import below to match your filename)
"""

import streamlit as st
from datetime import datetime, timezone
import json

# ── Import DB layer (rename svmdb.py → carenow_db.py first) ──────
try:
    from carenow_db import (
        get_patient_profile, save_patient_profile,
        get_emergency_history, delete_emergency_record,
        get_severity_stats, get_hospital_search_logs,
        get_global_stats, ping_db,
    )
    DB_AVAILABLE = True
except ImportError:
    DB_AVAILABLE = False

# ─────────────────────────────────────────────────────────────────
#  DASHBOARD CSS  (matches svm.py dark theme)
# ─────────────────────────────────────────────────────────────────
DASH_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=DM+Sans:opsz,wght@9..40,300;9..40,400;9..40,500;9..40,600&family=DM+Mono:wght@400;500&display=swap');

:root {
  --bg:    #03060e; --bg1: #070b17; --bg2: #0b1020; --bg3: #0f1628; --bg4: #141d32;
  --border:#182235; --border2:#1f2e47; --border3:#2a3d5e;
  --text:  #e8f2ff; --text2:#7a90b8; --text3:#3d526e;
  --red:#ff3348; --orange:#ff6b2b; --yellow:#ffbe00;
  --green:#00e57a; --blue:#2979ff; --cyan:#00d4ff; --purple:#9b59ff;
  --font:'DM Sans',sans-serif; --mono:'DM Mono',monospace; --display:'Syne',sans-serif;
  --r:14px;
}

/* ── HEADER ── */
.dash-header {
  background: linear-gradient(135deg, rgba(7,11,23,.97), rgba(11,16,32,.97));
  border: 1px solid var(--border);
  border-radius: 20px;
  padding: 28px 32px 24px;
  margin-bottom: 24px;
  position: relative;
  overflow: hidden;
}
.dash-header::before {
  content:'';position:absolute;top:0;left:0;right:0;height:2px;
  background:linear-gradient(90deg,var(--red),var(--orange),var(--yellow),var(--green),var(--cyan),var(--blue),var(--purple));
}
.dash-title { font-family:var(--display);font-size:28px;font-weight:800;color:var(--text);letter-spacing:-.5px;margin-bottom:6px; }
.dash-sub   { font-size:13px;color:var(--text3);font-family:var(--mono); }

/* ── METRIC CARDS ── */
.metric-row { display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:24px; }
.metric-card {
  border-radius:var(--r);padding:20px 18px 16px;
  border:1px solid transparent;position:relative;overflow:hidden;
  transition:transform .3s cubic-bezier(.22,1,.36,1);cursor:default;
}
.metric-card:hover{transform:translateY(-6px);}
.mc-green { background:linear-gradient(145deg,rgba(0,229,122,.1),rgba(0,196,105,.03));border-color:rgba(0,229,122,.25); }
.mc-blue  { background:linear-gradient(145deg,rgba(41,121,255,.1),rgba(26,95,214,.03));border-color:rgba(41,121,255,.25); }
.mc-orange{ background:linear-gradient(145deg,rgba(255,107,43,.1),rgba(232,85,32,.03));border-color:rgba(255,107,43,.25); }
.mc-red   { background:linear-gradient(145deg,rgba(255,51,72,.12),rgba(196,31,50,.03));border-color:rgba(255,51,72,.3); }
.mc-purple{ background:linear-gradient(145deg,rgba(155,89,255,.1),rgba(120,60,220,.03));border-color:rgba(155,89,255,.25); }
.mc-cyan  { background:linear-gradient(145deg,rgba(0,212,255,.1),rgba(0,170,210,.03));border-color:rgba(0,212,255,.25); }
.mc-yellow{ background:linear-gradient(145deg,rgba(255,190,0,.1),rgba(220,160,0,.03));border-color:rgba(255,190,0,.25); }
.mc-n { font-family:var(--display);font-size:36px;font-weight:800;line-height:1;margin-bottom:6px;letter-spacing:-1.5px; }
.mc-l { font-size:9px;font-weight:700;letter-spacing:2.5px;text-transform:uppercase;color:var(--text3);font-family:var(--mono); }
.mc-bar { position:absolute;bottom:0;left:0;height:2px;width:100%; }
.mc-green .mc-n{color:var(--green);} .mc-blue .mc-n{color:var(--blue);}
.mc-orange .mc-n{color:var(--orange);} .mc-red .mc-n{color:var(--red);}
.mc-purple .mc-n{color:var(--purple);} .mc-cyan .mc-n{color:var(--cyan);}
.mc-yellow .mc-n{color:var(--yellow);}

/* ── FILTER STRIP ── */
.filter-strip {
  background:linear-gradient(135deg,var(--bg1),var(--bg2));
  border:1px solid var(--border);border-radius:var(--r);
  padding:18px 22px;margin-bottom:20px;
}
.filter-title { font-size:9px;font-weight:700;letter-spacing:2.5px;text-transform:uppercase;color:var(--text3);font-family:var(--mono);margin-bottom:14px; }

/* ── SECTION HEADING ── */
.sec-head {
  font-family:var(--mono);font-size:10px;font-weight:700;color:var(--text3);
  letter-spacing:3px;text-transform:uppercase;margin:0 0 16px;
  display:flex;align-items:center;gap:10px;
}
.sec-head::after{content:'';flex:1;height:1px;background:linear-gradient(to right,var(--border),transparent);}

/* ── PATIENT CARD ── */
.patient-card {
  background:linear-gradient(135deg,var(--bg1),var(--bg2));
  border:1px solid var(--border);border-radius:18px;padding:24px 26px;
  margin-bottom:16px;
}
.patient-name { font-family:var(--display);font-size:20px;font-weight:700;color:var(--text);margin-bottom:4px; }
.patient-sub  { font-size:12px;color:var(--text3);font-family:var(--mono);margin-bottom:18px; }
.patient-grid { display:grid;grid-template-columns:repeat(3,1fr);gap:10px; }
.pf { background:var(--bg3);border:1px solid var(--border);border-radius:10px;padding:12px 14px; }
.pf-label { font-size:9px;color:var(--text3);font-family:var(--mono);letter-spacing:1.5px;text-transform:uppercase;margin-bottom:5px; }
.pf-val   { font-size:14px;color:var(--text);font-weight:600; }

/* ── GENDER BADGE ── */
.gender-badge {
  display:inline-flex;align-items:center;gap:6px;
  padding:5px 13px;border-radius:20px;font-size:11px;font-family:var(--mono);font-weight:600;letter-spacing:.5px;
}
.gb-male   { background:rgba(41,121,255,.12);border:1px solid rgba(41,121,255,.3);color:var(--blue); }
.gb-female { background:rgba(255,75,165,.12);border:1px solid rgba(255,75,165,.3);color:#ff4fa3; }
.gb-other  { background:rgba(155,89,255,.12);border:1px solid rgba(155,89,255,.3);color:var(--purple); }

/* ── AGE CHIP ── */
.age-chip {
  display:inline-flex;align-items:center;gap:6px;
  padding:5px 13px;border-radius:20px;font-size:11px;font-family:var(--mono);font-weight:600;
  background:rgba(0,212,255,.1);border:1px solid rgba(0,212,255,.28);color:var(--cyan);
}

/* ── HISTORY CARD ── */
.hist-card {
  background:linear-gradient(135deg,var(--bg1),var(--bg2));
  border:1px solid var(--border);border-radius:var(--r);
  padding:18px 22px;margin-bottom:10px;
  transition:border-color .2s,transform .25s;position:relative;overflow:hidden;
}
.hist-card:hover{border-color:var(--border2);transform:translateX(5px);}
.hist-sev-bar { position:absolute;left:0;top:0;bottom:0;width:3px; }
.bar-CRITICAL{background:var(--red);} .bar-HIGH{background:var(--orange);}
.bar-MEDIUM{background:var(--blue);} .bar-LOW{background:var(--green);}
.sev-chip {
  display:inline-flex;align-items:center;gap:6px;
  font-size:10px;font-family:var(--mono);font-weight:700;letter-spacing:1.5px;
  padding:4px 12px;border-radius:6px;text-transform:uppercase;margin-bottom:8px;
}
.sev-chip::before{content:'';width:6px;height:6px;border-radius:50%;flex-shrink:0;}
.sc-CRITICAL{background:rgba(255,51,72,.12);color:#ff5569;border:1px solid rgba(255,51,72,.35);}
.sc-CRITICAL::before{background:var(--red);box-shadow:0 0 6px var(--red);}
.sc-HIGH{background:rgba(255,107,43,.1);color:#ff8450;border:1px solid rgba(255,107,43,.3);}
.sc-HIGH::before{background:var(--orange);}
.sc-MEDIUM{background:rgba(41,121,255,.1);color:#5a94ff;border:1px solid rgba(41,121,255,.28);}
.sc-MEDIUM::before{background:var(--blue);}
.sc-LOW{background:rgba(0,229,122,.08);color:#2ded8e;border:1px solid rgba(0,229,122,.22);}
.sc-LOW::before{background:var(--green);}
.hist-text { font-size:13px;color:var(--text2);line-height:1.8;margin:6px 0 10px; }
.hist-meta { font-size:11px;color:var(--text3);font-family:var(--mono);display:flex;gap:16px;flex-wrap:wrap; }

/* ── HOSPITAL LOG CARD ── */
.hosp-log {
  background:linear-gradient(135deg,var(--bg1),var(--bg2));
  border:1px solid var(--border);border-radius:var(--r);
  padding:16px 20px;margin-bottom:10px;
  display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;
  transition:border-color .2s,transform .2s;
}
.hosp-log:hover{border-color:var(--border2);transform:translateX(4px);}
.hosp-name{font-size:14px;font-weight:600;color:var(--text);}
.hosp-meta{font-size:11px;color:var(--text3);font-family:var(--mono);margin-top:3px;display:flex;gap:12px;flex-wrap:wrap;}
.hosp-maps{
  font-size:11px;color:var(--cyan);text-decoration:none;font-weight:600;font-family:var(--mono);
  padding:7px 13px;border:1px solid rgba(0,212,255,.25);border-radius:8px;
  background:rgba(0,212,255,.06);transition:all .2s;white-space:nowrap;
}
.hosp-maps:hover{background:rgba(0,212,255,.14);transform:translateY(-2px);}

/* ── EMPTY STATE ── */
.empty-state {
  text-align:center;padding:50px 20px;
  background:linear-gradient(135deg,var(--bg1),var(--bg2));
  border:1px dashed var(--border);border-radius:var(--r);
  color:var(--text3);font-family:var(--mono);font-size:13px;
}
.empty-icon{font-size:40px;margin-bottom:12px;}

/* ── SEVERITY BAR CHART ── */
.bar-chart { margin:16px 0; }
.bar-row { display:flex;align-items:center;gap:12px;margin-bottom:10px; }
.bar-label { width:70px;font-size:11px;font-family:var(--mono);color:var(--text2);text-align:right;flex-shrink:0; }
.bar-track { flex:1;background:var(--bg3);border-radius:4px;height:10px;overflow:hidden; }
.bar-fill  { height:100%;border-radius:4px;transition:width .8s cubic-bezier(.22,1,.36,1); }
.bar-count { width:30px;font-size:11px;font-family:var(--mono);color:var(--text3);flex-shrink:0; }

/* ── DIVIDER ── */
.dash-div{height:1px;background:linear-gradient(90deg,transparent,var(--border),transparent);margin:28px 0;}

/* ── DB OFFLINE NOTICE ── */
.db-offline {
  background:rgba(255,190,0,.06);border:1px solid rgba(255,190,0,.25);
  border-left:3px solid var(--yellow);border-radius:var(--r);
  padding:16px 22px;font-size:13px;color:#ffe066;margin-bottom:20px;
}
</style>
"""


# ─────────────────────────────────────────────────────────────────
#  HELPER: severity colour
# ─────────────────────────────────────────────────────────────────
SEV_COLOR = {
    "CRITICAL": "var(--red)", "HIGH": "var(--orange)",
    "MEDIUM": "var(--blue)", "LOW": "var(--green)",
}

def _age_group(age):
    if age is None: return "Unknown"
    age = int(age)
    if age <= 12:  return "👶 Child (0–12)"
    if age <= 17:  return "🧒 Teen (13–17)"
    if age <= 35:  return "🧑 Young Adult (18–35)"
    if age <= 59:  return "🧔 Adult (36–59)"
    return "👴 Senior (60+)"

def _gender_badge(gender):
    g = (gender or "").lower()
    if "female" in g or "girl" in g or "woman" in g:
        return f'<span class="gender-badge gb-female">♀ Female</span>'
    if "male" in g or "boy" in g or "man" in g:
        return f'<span class="gender-badge gb-male">♂ Male</span>'
    return f'<span class="gender-badge gb-other">⚧ {gender or "Not specified"}</span>'


# ─────────────────────────────────────────────────────────────────
#  MAIN DASHBOARD RENDER
# ─────────────────────────────────────────────────────────────────
def render_dashboard(user_id: str, username: str):
    """
    Call this from your main svm.py page/tab.
    user_id and username come from st.session_state.auth_user_id / auth_username.
    """
    st.markdown(DASH_CSS, unsafe_allow_html=True)

    # ── header ────────────────────────────────────────────────────
    st.markdown(f"""
    <div class="dash-header">
      <div class="dash-title">📊 Records Dashboard</div>
      <div class="dash-sub">
        Patient · Emergency History · Hospital Logs &nbsp;·&nbsp;
        Logged in as <strong style="color:var(--cyan)">{username}</strong>
      </div>
    </div>""", unsafe_allow_html=True)

    # ── DB check ──────────────────────────────────────────────────
    if not DB_AVAILABLE or not ping_db():
        st.markdown("""
        <div class="db-offline">
          ⚠️ <strong>MongoDB not connected.</strong>
          Records will not load. Check your <code>vasiso.env</code> file and make sure
          MongoDB is running (or add your Atlas URI). Also make sure you've renamed
          <code>svmdb.py → carenow_db.py</code>.
        </div>""", unsafe_allow_html=True)
        return

    # ── load all data ─────────────────────────────────────────────
    profile  = get_patient_profile(user_id) or {}
    sev_stats = get_severity_stats(user_id)
    global_stats = get_global_stats()
    all_history  = get_emergency_history(user_id, limit=100)
    hosp_logs    = get_hospital_search_logs(user_id, limit=50)

    # ── TOP METRICS ───────────────────────────────────────────────
    total_cases = sev_stats.get("total", 0)
    critical    = sev_stats.get("CRITICAL", 0)
    high        = sev_stats.get("HIGH", 0)
    medium      = sev_stats.get("MEDIUM", 0)
    low         = sev_stats.get("LOW", 0)
    hosp_count  = len(hosp_logs)

    st.markdown(f"""
    <div class="metric-row">
      <div class="metric-card mc-blue">
        <div class="mc-n">{total_cases}</div>
        <div class="mc-l">Total Analyses</div>
        <div class="mc-bar" style="background:var(--blue)"></div>
      </div>
      <div class="metric-card mc-red">
        <div class="mc-n">{critical}</div>
        <div class="mc-l">Critical Cases</div>
        <div class="mc-bar" style="background:var(--red)"></div>
      </div>
      <div class="metric-card mc-orange">
        <div class="mc-n">{high}</div>
        <div class="mc-l">High Severity</div>
        <div class="mc-bar" style="background:var(--orange)"></div>
      </div>
      <div class="metric-card mc-green">
        <div class="mc-n">{low}</div>
        <div class="mc-l">Low Severity</div>
        <div class="mc-bar" style="background:var(--green)"></div>
      </div>
    </div>
    """, unsafe_allow_html=True)

    # ── SECOND METRICS ROW ────────────────────────────────────────
    g_stats = global_stats or {}
    st.markdown(f"""
    <div class="metric-row">
      <div class="metric-card mc-purple">
        <div class="mc-n">{g_stats.get('total_users', '—')}</div>
        <div class="mc-l">Platform Users</div>
        <div class="mc-bar" style="background:var(--purple)"></div>
      </div>
      <div class="metric-card mc-cyan">
        <div class="mc-n">{g_stats.get('total_analyses', '—')}</div>
        <div class="mc-l">Total Platform Analyses</div>
        <div class="mc-bar" style="background:var(--cyan)"></div>
      </div>
      <div class="metric-card mc-yellow">
        <div class="mc-n">{hosp_count}</div>
        <div class="mc-l">Hospital Searches</div>
        <div class="mc-bar" style="background:var(--yellow)"></div>
      </div>
      <div class="metric-card mc-blue">
        <div class="mc-n">{medium}</div>
        <div class="mc-l">Medium Severity</div>
        <div class="mc-bar" style="background:var(--blue)"></div>
      </div>
    </div>
    """, unsafe_allow_html=True)

    # ─────────────────────────────────────────────────────────────
    #  TAB LAYOUT
    # ─────────────────────────────────────────────────────────────
    tab_patient, tab_history, tab_hospitals, tab_analytics = st.tabs([
        "👤 Patient Profile", "📋 Emergency History",
        "🏥 Hospital Logs", "📈 Analytics"
    ])

    # ══════════════════════════════════════════════════════════════
    #  TAB 1: PATIENT PROFILE
    # ══════════════════════════════════════════════════════════════
    with tab_patient:
        st.markdown("<br>", unsafe_allow_html=True)

        if not profile:
            st.markdown("""
            <div class="empty-state">
              <div class="empty-icon">👤</div>
              No patient profile saved yet.<br>
              Fill in the sidebar patient details and run an analysis to create your profile.
            </div>""", unsafe_allow_html=True)
        else:
            age    = profile.get("age", "—")
            bg     = profile.get("blood_group", "Unknown")
            gender = profile.get("gender", "Not specified")
            weight = profile.get("weight", "—")
            height = profile.get("height", "—")
            allergies  = profile.get("allergies", "None listed")
            conditions = profile.get("conditions", "None listed")
            ec_name    = profile.get("emergency_contact_name", "—")
            ec_phone   = profile.get("emergency_contact_phone", "—")
            updated    = profile.get("updated_at", "")
            if updated:
                try:
                    updated = updated.strftime("%d %b %Y, %H:%M") if hasattr(updated, "strftime") else str(updated)[:16]
                except Exception:
                    updated = str(updated)[:16]

            age_group_label = _age_group(age)
            gender_badge    = _gender_badge(gender)
            # BMI
            bmi_html = ""
            try:
                bmi = round(float(weight) / ((float(height) / 100) ** 2), 1)
                bmi_color = "var(--green)" if 18.5 <= bmi <= 24.9 else "var(--orange)" if bmi < 18.5 or bmi <= 29.9 else "var(--red)"
                bmi_html = f'<div class="pf"><div class="pf-label">BMI</div><div class="pf-val" style="color:{bmi_color}">{bmi}</div></div>'
            except Exception:
                pass

            st.markdown(f"""
            <div class="patient-card">
              <div class="patient-name">
                {username.title()}
                &nbsp; {gender_badge}
                &nbsp; <span class="age-chip">🎂 {age} yrs · {age_group_label}</span>
              </div>
              <div class="patient-sub">Last updated: {updated}</div>

              <div class="patient-grid">
                <div class="pf"><div class="pf-label">Blood Group</div>
                  <div class="pf-val" style="color:var(--red)">{bg}</div></div>
                <div class="pf"><div class="pf-label">Weight</div>
                  <div class="pf-val">{weight} kg</div></div>
                <div class="pf"><div class="pf-label">Height</div>
                  <div class="pf-val">{height} cm</div></div>
                {bmi_html}
                <div class="pf"><div class="pf-label">Gender</div>
                  <div class="pf-val">{gender}</div></div>
                <div class="pf"><div class="pf-label">Age Group</div>
                  <div class="pf-val">{age_group_label}</div></div>
              </div>
            </div>
            """, unsafe_allow_html=True)

            # Medical info
            st.markdown('<p class="sec-head">🩺 Medical Information</p>', unsafe_allow_html=True)
            c1, c2 = st.columns(2)
            with c1:
                st.markdown(f"""
                <div class="patient-card" style="margin-bottom:0">
                  <div class="pf-label">🤧 ALLERGIES</div>
                  <div style="font-size:14px;color:var(--text);margin-top:8px;line-height:1.7">{allergies}</div>
                </div>""", unsafe_allow_html=True)
            with c2:
                st.markdown(f"""
                <div class="patient-card" style="margin-bottom:0">
                  <div class="pf-label">💊 PRE-EXISTING CONDITIONS</div>
                  <div style="font-size:14px;color:var(--text);margin-top:8px;line-height:1.7">{conditions}</div>
                </div>""", unsafe_allow_html=True)

            # Emergency contact
            st.markdown('<p class="sec-head" style="margin-top:20px">📞 Emergency Contact</p>', unsafe_allow_html=True)
            st.markdown(f"""
            <div class="patient-card">
              <div class="patient-grid">
                <div class="pf"><div class="pf-label">Contact Name</div>
                  <div class="pf-val">{ec_name}</div></div>
                <div class="pf"><div class="pf-label">Phone</div>
                  <div class="pf-val" style="color:var(--cyan)">{ec_phone}</div></div>
              </div>
            </div>""", unsafe_allow_html=True)

        # ── Edit Profile Form ─────────────────────────────────────
        st.markdown('<div class="dash-div"></div>', unsafe_allow_html=True)
        st.markdown('<p class="sec-head">✏️ Update Profile</p>', unsafe_allow_html=True)

        with st.form("dashboard_profile_form"):
            c1, c2, c3 = st.columns(3)
            with c1:
                age_val = st.number_input("Age", 0, 120, int(profile.get("age", 25)))
                gender_val = st.selectbox("Gender",
                    ["Not specified", "Male", "Female", "Non-binary", "Other"],
                    index=["Not specified","Male","Female","Non-binary","Other"]
                          .index(profile.get("gender", "Not specified"))
                          if profile.get("gender","Not specified") in ["Not specified","Male","Female","Non-binary","Other"] else 0
                )
            with c2:
                weight_val = st.number_input("Weight (kg)", 0, 300, int(profile.get("weight", 0)))
                height_val = st.number_input("Height (cm)", 0, 250, int(profile.get("height", 0)))
            with c3:
                blood_val = st.selectbox("Blood Group",
                    ["Unknown","A+","A-","B+","B-","O+","O-","AB+","AB-"],
                    index=["Unknown","A+","A-","B+","B-","O+","O-","AB+","AB-"]
                          .index(profile.get("blood_group","Unknown"))
                )

            c4, c5 = st.columns(2)
            with c4:
                allergy_val = st.text_input("Allergies", value=profile.get("allergies",""),
                                            placeholder="e.g. Penicillin, Peanuts")
                ec_name_val = st.text_input("Emergency Contact Name",
                                            value=profile.get("emergency_contact_name",""))
            with c5:
                conditions_val = st.text_input("Pre-existing Conditions",
                                               value=profile.get("conditions",""),
                                               placeholder="e.g. Diabetes, Hypertension")
                ec_phone_val = st.text_input("Emergency Contact Phone",
                                             value=profile.get("emergency_contact_phone",""))

            if st.form_submit_button("💾 Save Profile", type="primary", use_container_width=True):
                from carenow_db import save_patient_profile
                save_patient_profile(user_id, {
                    "age": age_val, "gender": gender_val,
                    "weight": weight_val, "height": height_val,
                    "blood_group": blood_val,
                    "allergies": allergy_val, "conditions": conditions_val,
                    "emergency_contact_name": ec_name_val,
                    "emergency_contact_phone": ec_phone_val,
                })
                st.success("✅ Profile saved!")
                st.rerun()

    # ══════════════════════════════════════════════════════════════
    #  TAB 2: EMERGENCY HISTORY
    # ══════════════════════════════════════════════════════════════
    with tab_history:
        st.markdown("<br>", unsafe_allow_html=True)

        # ── Filters ───────────────────────────────────────────────
        st.markdown("""
        <div class="filter-strip">
          <div class="filter-title">🔍 Filter Records</div>
        </div>""", unsafe_allow_html=True)

        fc1, fc2, fc3 = st.columns(3)
        with fc1:
            sev_filter = st.selectbox("Severity", ["ALL","CRITICAL","HIGH","MEDIUM","LOW"],
                                      key="dash_sev_filter")
        with fc2:
            age_filter = st.selectbox("Age Group",
                ["All Ages","Child (0–12)","Teen (13–17)","Young Adult (18–35)",
                 "Adult (36–59)","Senior (60+)"],
                key="dash_age_filter")
        with fc3:
            gender_filter = st.selectbox("Gender",
                ["All Genders","Male","Female","Non-binary","Other","Not specified"],
                key="dash_gender_filter")

        # ── reload with severity filter ───────────────────────────
        filtered = get_emergency_history(
            user_id, limit=100,
            severity_filter=sev_filter if sev_filter != "ALL" else None
        )

        # apply age/gender filters client-side (stored in patient_snapshot)
        def _passes_age(rec):
            if age_filter == "All Ages": return True
            snap_age = rec.get("patient_snapshot", {}).get("age")
            if snap_age is None: return False
            a = int(snap_age)
            return (
                (age_filter == "Child (0–12)"      and a <= 12) or
                (age_filter == "Teen (13–17)"       and 13 <= a <= 17) or
                (age_filter == "Young Adult (18–35)" and 18 <= a <= 35) or
                (age_filter == "Adult (36–59)"      and 36 <= a <= 59) or
                (age_filter == "Senior (60+)"       and a >= 60)
            )

        def _passes_gender(rec):
            if gender_filter == "All Genders": return True
            snap_gender = rec.get("patient_snapshot", {}).get("gender", "Not specified")
            return (snap_gender or "Not specified").lower() == gender_filter.lower()

        filtered = [r for r in filtered if _passes_age(r) and _passes_gender(r)]

        st.markdown(f'<p class="sec-head">📋 Emergency Records ({len(filtered)} results)</p>',
                    unsafe_allow_html=True)

        if not filtered:
            st.markdown("""
            <div class="empty-state">
              <div class="empty-icon">📋</div>
              No emergency records match these filters.<br>
              Run an analysis from the main page to start logging history.
            </div>""", unsafe_allow_html=True)
        else:
            for rec in filtered:
                sev    = rec.get("severity","LOW")
                snap   = rec.get("patient_snapshot", {})
                loc    = rec.get("location", {})
                ts     = rec.get("created_at","")
                rec_id = rec.get("_id","")
                try:
                    ts = ts.strftime("%d %b %Y · %H:%M") if hasattr(ts,"strftime") else str(ts)[:16]
                except Exception:
                    ts = str(ts)[:16]

                text_preview = rec.get("ai_result","")[:280].replace("<","&lt;").replace(">","&gt;")
                city = loc.get("city","") or ""
                lat  = loc.get("lat")
                lon  = loc.get("lon")
                maps_link = ""
                if lat and lon:
                    maps_link = f'<a href="https://www.google.com/maps?q={lat},{lon}" target="_blank" class="hosp-maps" style="padding:4px 10px;font-size:10px">📍 Map</a>'

                snap_age    = snap.get("age","—")
                snap_gender = snap.get("gender", "—")
                snap_blood  = snap.get("blood_group","—")
                snap_allergy = snap.get("allergies","—")
                lang = rec.get("language","English")

                age_group_str = _age_group(snap_age)
                gender_badge_html = _gender_badge(snap_gender)

                st.markdown(f"""
                <div class="hist-card">
                  <div class="hist-sev-bar bar-{sev}"></div>
                  <div style="padding-left:10px">
                    <span class="sev-chip sc-{sev}">{sev}</span>
                    &nbsp; {gender_badge_html}
                    &nbsp; <span class="age-chip">🎂 {snap_age} yrs · {age_group_str}</span>
                    &nbsp; {maps_link}
                    <div class="hist-text">{text_preview}…</div>
                    <div class="hist-meta">
                      <span>🕐 {ts}</span>
                      <span>🩸 {snap_blood}</span>
                      <span>🌐 {lang}</span>
                      {"<span>📍 "+city+"</span>" if city else ""}
                      {"<span>🤧 "+snap_allergy+"</span>" if snap_allergy and snap_allergy != "—" else ""}
                    </div>
                  </div>
                </div>""", unsafe_allow_html=True)

                # expand full result
                with st.expander("View full AI analysis"):
                    st.markdown(
                        f'<div style="font-size:13px;color:var(--text2);line-height:1.8;'
                        f'background:var(--bg2);padding:16px;border-radius:10px;white-space:pre-wrap">'
                        f'{rec.get("ai_result","").replace("<","&lt;").replace(">","&gt;")}</div>',
                        unsafe_allow_html=True
                    )
                    # download
                    st.download_button(
                        "📄 Download this record",
                        data=rec.get("ai_result",""),
                        file_name=f"emergency_{rec_id[:8]}_{ts[:10]}.txt",
                        mime="text/plain",
                        key=f"dl_{rec_id}"
                    )
                    if st.button("🗑️ Delete this record", key=f"del_{rec_id}",
                                 help="Permanently delete this record"):
                        delete_emergency_record(rec_id, user_id)
                        st.warning("Record deleted.")
                        st.rerun()

    # ══════════════════════════════════════════════════════════════
    #  TAB 3: HOSPITAL LOGS
    # ══════════════════════════════════════════════════════════════
    with tab_hospitals:
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown(f'<p class="sec-head">🏥 Hospital Search History ({len(hosp_logs)} searches)</p>',
                    unsafe_allow_html=True)

        if not hosp_logs:
            st.markdown("""
            <div class="empty-state">
              <div class="empty-icon">🏥</div>
              No hospital searches logged yet.<br>
              Use the hospital finder on the main page to start logging.
            </div>""", unsafe_allow_html=True)
        else:
            for log in hosp_logs:
                st_type   = log.get("search_type","city").upper()
                query     = log.get("query","—")
                res_count = log.get("results_count", 0)
                sev_ctx   = log.get("severity_context","")
                lat       = log.get("lat")
                lon       = log.get("lon")
                ts        = log.get("searched_at","")
                try:
                    ts = ts.strftime("%d %b %Y · %H:%M") if hasattr(ts,"strftime") else str(ts)[:16]
                except Exception:
                    ts = str(ts)[:16]

                maps_href = ""
                if lat and lon:
                    maps_href = f'<a href="https://www.google.com/maps/search/hospitals/@{lat},{lon},14z" target="_blank" class="hosp-maps">🗺️ View on Maps</a>'

                sev_html = ""
                if sev_ctx:
                    sev_html = f'<span class="sev-chip sc-{sev_ctx}" style="font-size:9px;padding:3px 10px;">{sev_ctx}</span>'

                icon = "📍" if st_type == "GPS" else "🔍"
                st.markdown(f"""
                <div class="hosp-log">
                  <div>
                    <div class="hosp-name">{icon} {query}</div>
                    <div class="hosp-meta">
                      <span>🕐 {ts}</span>
                      <span>📊 {res_count} results</span>
                      <span>🛰 {st_type} search</span>
                      {"<span>"+sev_ctx+" context</span>" if sev_ctx else ""}
                    </div>
                  </div>
                  <div style="display:flex;align-items:center;gap:10px">
                    {sev_html} {maps_href}
                  </div>
                </div>""", unsafe_allow_html=True)

    # ══════════════════════════════════════════════════════════════
    #  TAB 4: ANALYTICS
    # ══════════════════════════════════════════════════════════════
    with tab_analytics:
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown('<p class="sec-head">📊 Your Severity Breakdown</p>', unsafe_allow_html=True)

        total = sev_stats.get("total", 0) or 1  # avoid div/0
        bars = [
            ("CRITICAL", sev_stats.get("CRITICAL",0), "var(--red)"),
            ("HIGH",     sev_stats.get("HIGH",0),     "var(--orange)"),
            ("MEDIUM",   sev_stats.get("MEDIUM",0),   "var(--blue)"),
            ("LOW",      sev_stats.get("LOW",0),       "var(--green)"),
        ]

        bar_html = '<div class="bar-chart">'
        for label, count, color in bars:
            pct = round(count / total * 100)
            bar_html += f"""
            <div class="bar-row">
              <div class="bar-label" style="color:{color}">{label}</div>
              <div class="bar-track">
                <div class="bar-fill" style="width:{pct}%;background:{color};"></div>
              </div>
              <div class="bar-count">{count}</div>
            </div>"""
        bar_html += "</div>"
        st.markdown(bar_html, unsafe_allow_html=True)

        # Age group breakdown from history
        if all_history:
            st.markdown('<div class="dash-div"></div>', unsafe_allow_html=True)
            st.markdown('<p class="sec-head">🎂 Age Group Breakdown</p>', unsafe_allow_html=True)

            age_groups = {"Child (0–12)":0,"Teen (13–17)":0,"Young Adult (18–35)":0,
                          "Adult (36–59)":0,"Senior (60+)":0,"Unknown":0}
            for rec in all_history:
                snap_age = rec.get("patient_snapshot",{}).get("age")
                grp = _age_group(snap_age).split(" ",1)[-1].strip("🧑🧒👶🧔👴 ")
                label = next((k for k in age_groups if any(p in k for p in grp.split())), "Unknown")
                age_groups[label] = age_groups.get(label, 0) + 1

            age_colors = {
                "Child (0–12)": "var(--cyan)", "Teen (13–17)": "var(--purple)",
                "Young Adult (18–35)": "var(--blue)", "Adult (36–59)": "var(--orange)",
                "Senior (60+)": "var(--red)", "Unknown": "var(--text3)"
            }
            total_age = len(all_history) or 1
            age_html = '<div class="bar-chart">'
            for grp, cnt in age_groups.items():
                if cnt == 0: continue
                pct = round(cnt / total_age * 100)
                color = age_colors.get(grp, "var(--text2)")
                age_html += f"""
                <div class="bar-row">
                  <div class="bar-label" style="color:{color};width:120px;font-size:10px">{grp}</div>
                  <div class="bar-track">
                    <div class="bar-fill" style="width:{pct}%;background:{color};"></div>
                  </div>
                  <div class="bar-count">{cnt}</div>
                </div>"""
            age_html += "</div>"
            st.markdown(age_html, unsafe_allow_html=True)

            # Gender breakdown
            st.markdown('<div class="dash-div"></div>', unsafe_allow_html=True)
            st.markdown('<p class="sec-head">⚧ Gender Breakdown</p>', unsafe_allow_html=True)

            gender_counts = {}
            for rec in all_history:
                g = rec.get("patient_snapshot",{}).get("gender","Not specified") or "Not specified"
                gender_counts[g] = gender_counts.get(g, 0) + 1

            g_colors = {
                "Male":"var(--blue)","Female":"#ff4fa3",
                "Non-binary":"var(--purple)","Not specified":"var(--text3)"
            }
            gender_html = '<div class="bar-chart">'
            for g, cnt in sorted(gender_counts.items(), key=lambda x:-x[1]):
                pct = round(cnt / total_age * 100)
                color = g_colors.get(g, "var(--text2)")
                gender_html += f"""
                <div class="bar-row">
                  <div class="bar-label" style="color:{color};width:120px;font-size:10px">{g}</div>
                  <div class="bar-track">
                    <div class="bar-fill" style="width:{pct}%;background:{color};"></div>
                  </div>
                  <div class="bar-count">{cnt}</div>
                </div>"""
            gender_html += "</div>"
            st.markdown(gender_html, unsafe_allow_html=True)

        # Platform stats
        st.markdown('<div class="dash-div"></div>', unsafe_allow_html=True)
        st.markdown('<p class="sec-head">🌐 Platform-Wide Stats</p>', unsafe_allow_html=True)
        g = global_stats or {}
        st.markdown(f"""
        <div class="metric-row" style="grid-template-columns:repeat(3,1fr);">
          <div class="metric-card mc-purple">
            <div class="mc-n">{g.get('total_users','—')}</div>
            <div class="mc-l">Total Users</div>
          </div>
          <div class="metric-card mc-cyan">
            <div class="mc-n">{g.get('total_analyses','—')}</div>
            <div class="mc-l">Total Analyses</div>
          </div>
          <div class="metric-card mc-yellow">
            <div class="mc-n">{g.get('total_searches','—')}</div>
            <div class="mc-l">Hospital Searches</div>
          </div>
        </div>
        """, unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────
#  STANDALONE TEST  (run: streamlit run carenow_dashboard.py)
# ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    st.set_page_config(page_title="CareNow Dashboard", page_icon="📊", layout="wide")

    # Dark bg to match main app
    st.markdown("""
    <style>
    .stApp { background: #03060e !important; color: #e8f2ff !important; }
    .block-container { padding: 0 1.75rem 3rem !important; }
    section.main > div { padding-top: 1rem !important; }
    div[data-baseweb="tab-list"] { background: #070b17 !important; border-radius: 12px; padding: 4px; }
    div[data-baseweb="tab"] { color: #7a90b8 !important; }
    div[data-baseweb="tab"][aria-selected="true"] { color: #e8f2ff !important; }
    .stNumberInput input, .stTextInput input, div[data-baseweb="select"]>div
      { background: #070b17 !important; border-color: #182235 !important; color: #e8f2ff !important; border-radius: 10px !important; }
    .stButton > button[kind="primary"]
      { background: linear-gradient(135deg,#ff3348,#c41f32) !important; border: none !important;
        color: white !important; border-radius: 12px !important; font-weight: 700 !important; }
    .stExpander { background: #070b17 !important; border: 1px solid #182235 !important; border-radius: 12px !important; }
    </style>""", unsafe_allow_html=True)

    # Demo with fake user when run standalone (no real DB needed for layout preview)
    render_dashboard(user_id="demo_user_123", username="demo_user")