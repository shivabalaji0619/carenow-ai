"""
CareNow AI — Auth & Profile UI Components
Drop-in Streamlit pages for Login / Register / Profile / History / Analytics
"""

import streamlit as st
from datetime import datetime, timezone
from carenow_db import (
    register_user, login_user, logout_user, validate_session,
    save_patient_profile, get_patient_profile,
    get_emergency_history, delete_emergency_record, get_severity_stats,
    get_hospital_search_logs, change_password, get_global_stats, ping_db,
)

# ── Shared CSS injected once ──────────────────────────────────────
AUTH_CSS = """
<style>
.auth-wrap{max-width:480px;margin:40px auto;padding:40px 44px;background:linear-gradient(160deg,#0b1020,#0f1628);border:1px solid #182235;border-radius:22px;box-shadow:0 24px 80px rgba(0,0,0,0.55)}
.auth-title{font-family:'Syne',sans-serif;font-size:26px;font-weight:800;color:#e8f2ff;margin-bottom:6px}
.auth-sub{font-size:13px;color:#3d526e;margin-bottom:30px}
.auth-logo{font-size:36px;margin-bottom:14px}
.db-pill{display:inline-flex;align-items:center;gap:7px;padding:5px 13px;border-radius:20px;font-size:11px;font-family:'DM Mono',monospace;font-weight:600;letter-spacing:.5px}
.db-ok{background:rgba(0,229,122,.1);border:1px solid rgba(0,229,122,.3);color:#00e57a}
.db-fail{background:rgba(255,51,72,.1);border:1px solid rgba(255,51,72,.3);color:#ff3348}
.db-dot{width:7px;height:7px;border-radius:50%;flex-shrink:0}
.dot-g{background:#00e57a;box-shadow:0 0 8px #00e57a}
.dot-r{background:#ff3348;box-shadow:0 0 8px #ff3348}
.stat-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:12px;margin:16px 0}
.stat-box{background:linear-gradient(135deg,#070b17,#0b1020);border:1px solid #182235;border-radius:14px;padding:16px 18px;text-align:center}
.stat-n{font-family:'Syne',sans-serif;font-size:32px;font-weight:800;line-height:1}
.stat-l{font-size:9px;color:#3d526e;letter-spacing:2px;text-transform:uppercase;font-family:'DM Mono',monospace;margin-top:5px}
.hist-card{background:linear-gradient(135deg,#0b1020,#0f1628);border:1px solid #182235;border-radius:14px;padding:16px 20px;margin-bottom:10px;transition:border-color .2s}
.hist-card:hover{border-color:#2a3d5e}
.hist-sev{font-size:10px;font-family:'DM Mono',monospace;font-weight:700;letter-spacing:1.5px;padding:4px 12px;border-radius:6px;display:inline-block;margin-bottom:8px}
.s-CRITICAL{background:rgba(255,51,72,.12);color:#ff5569;border:1px solid rgba(255,51,72,.35)}
.s-HIGH{background:rgba(255,107,43,.1);color:#ff8450;border:1px solid rgba(255,107,43,.3)}
.s-MEDIUM{background:rgba(41,121,255,.1);color:#5a94ff;border:1px solid rgba(41,121,255,.28)}
.s-LOW{background:rgba(0,229,122,.08);color:#2ded8e;border:1px solid rgba(0,229,122,.22)}
.hist-text{font-size:13px;color:#7a90b8;line-height:1.7;margin-bottom:8px}
.hist-meta{font-size:11px;color:#3d526e;font-family:'DM Mono',monospace;display:flex;gap:16px;flex-wrap:wrap}
.section-head{font-family:'Syne',sans-serif;font-size:11px;font-weight:700;color:#3d526e;letter-spacing:3px;text-transform:uppercase;margin:24px 0 14px;display:flex;align-items:center;gap:10px}
.section-head::after{content:'';flex:1;height:1px;background:linear-gradient(to right,#182235,transparent)}
.profile-field{background:#070b17;border:1px solid #182235;border-radius:10px;padding:12px 16px;margin-bottom:8px;display:flex;justify-content:space-between;align-items:center}
.pf-label{font-size:11px;color:#3d526e;font-family:'DM Mono',monospace;letter-spacing:.5px}
.pf-value{font-size:14px;color:#e8f2ff;font-weight:500}
</style>
"""

SEV_ICONS = {"CRITICAL": "🔴", "HIGH": "🟠", "MEDIUM": "🔵", "LOW": "🟢"}


# ── Session helpers ───────────────────────────────────────────────
def _init_auth_state():
    for k, v in [("auth_token", None), ("auth_user_id", None),
                 ("auth_username", None), ("auth_page", "login")]:
        if k not in st.session_state:
            st.session_state[k] = v


def is_logged_in() -> bool:
    _init_auth_state()
    if not st.session_state.auth_token:
        return False
    sess = validate_session(st.session_state.auth_token)
    if not sess:
        st.session_state.auth_token    = None
        st.session_state.auth_user_id  = None
        st.session_state.auth_username = None
        return False
    return True


def current_user() -> dict:
    return {
        "user_id":  st.session_state.get("auth_user_id"),
        "username": st.session_state.get("auth_username"),
    }


# ── DB status badge ───────────────────────────────────────────────
def render_db_badge():
    ok = ping_db()
    if ok:
        st.markdown(
            '<span class="db-pill db-ok"><span class="db-dot dot-g"></span>MongoDB Connected</span>',
            unsafe_allow_html=True
        )
    else:
        st.markdown(
            '<span class="db-pill db-fail"><span class="db-dot dot-r"></span>MongoDB Offline</span>',
            unsafe_allow_html=True
        )
    return ok


# ════════════════════════════════════════════════════════════════════
#  AUTH PAGE  (login + register tabs)
# ════════════════════════════════════════════════════════════════════
def render_auth_page():
    """Full-page auth — call this when user is NOT logged in."""
    st.markdown(AUTH_CSS, unsafe_allow_html=True)
    st.markdown(
        '<div class="auth-wrap">'
        '<div class="auth-logo">🚑</div>'
        '<div class="auth-title">CareNow<span style="color:#ff3348">AI</span></div>'
        '<div class="auth-sub">Emergency medical first-aid assistant</div>',
        unsafe_allow_html=True
    )
    render_db_badge()

    tab_login, tab_reg = st.tabs(["🔐 Sign In", "📝 Register"])

    with tab_login:
        st.markdown("<br>", unsafe_allow_html=True)
        username = st.text_input("Username", key="login_user", placeholder="your username")
        password = st.text_input("Password", key="login_pass", type="password", placeholder="••••••••")
        if st.button("Sign In →", type="primary", use_container_width=True, key="login_btn"):
            if not username or not password:
                st.warning("Please enter username and password.")
            else:
                with st.spinner("Authenticating…"):
                    res = login_user(username, password)
                if res["ok"]:
                    st.session_state.auth_token    = res["token"]
                    st.session_state.auth_user_id  = res["user_id"]
                    st.session_state.auth_username = res["username"]
                    st.success(f"Welcome back, **{res['username']}**! 👋")
                    st.rerun()
                else:
                    st.error(f"❌ {res['error']}")

    with tab_reg:
        st.markdown("<br>", unsafe_allow_html=True)
        r_user  = st.text_input("Username *", key="reg_user",  placeholder="choose a username")
        r_email = st.text_input("Email",      key="reg_email", placeholder="optional")
        r_pass  = st.text_input("Password *", key="reg_pass",  type="password", placeholder="min 8 characters")
        r_pass2 = st.text_input("Confirm Password *", key="reg_pass2", type="password", placeholder="repeat password")
        if st.button("Create Account →", type="primary", use_container_width=True, key="reg_btn"):
            if not r_user or not r_pass:
                st.warning("Username and password are required.")
            elif len(r_pass) < 8:
                st.warning("Password must be at least 8 characters.")
            elif r_pass != r_pass2:
                st.error("Passwords do not match.")
            else:
                with st.spinner("Creating account…"):
                    res = register_user(r_user, r_pass, r_email)
                if res["ok"]:
                    st.success("Account created! Please sign in.")
                else:
                    st.error(f"❌ {res['error']}")

    st.markdown("</div>", unsafe_allow_html=True)


# ════════════════════════════════════════════════════════════════════
#  SIDEBAR USER WIDGET  (shown when logged in)
# ════════════════════════════════════════════════════════════════════
def render_sidebar_user():
    """Call inside `with st.sidebar:` when the user is logged in."""
    st.markdown(AUTH_CSS, unsafe_allow_html=True)
    u = current_user()
    st.markdown(
        f'<div style="background:linear-gradient(135deg,rgba(41,121,255,.1),rgba(0,212,255,.05));'
        f'border:1px solid rgba(41,121,255,.25);border-radius:14px;padding:14px 18px;margin-bottom:12px">'
        f'<div style="font-size:11px;color:#3d526e;font-family:\'DM Mono\',monospace;letter-spacing:1px">SIGNED IN AS</div>'
        f'<div style="font-size:15px;font-weight:700;color:#e8f2ff;margin-top:4px">👤 {u["username"]}</div>'
        f'</div>',
        unsafe_allow_html=True
    )
    if st.button("🚪 Sign Out", use_container_width=True):
        logout_user(st.session_state.auth_token)
        for k in ("auth_token", "auth_user_id", "auth_username"):
            st.session_state[k] = None
        st.rerun()


# ════════════════════════════════════════════════════════════════════
#  PATIENT PROFILE PAGE
# ════════════════════════════════════════════════════════════════════
def render_profile_page():
    st.markdown(AUTH_CSS, unsafe_allow_html=True)
    u   = current_user()
    uid = u["user_id"]

    st.markdown('<p class="section-head">👤 Patient Profile</p>', unsafe_allow_html=True)

    existing = get_patient_profile(uid) or {}

    with st.form("profile_form"):
        col1, col2 = st.columns(2)
        with col1:
            age = st.number_input("Age", 0, 120,
                                  value=int(existing.get("age", 25)))
            blood_group = st.selectbox("Blood Group",
                ["Unknown","A+","A-","B+","B-","O+","O-","AB+","AB-"],
                index=["Unknown","A+","A-","B+","B-","O+","O-","AB+","AB-"]
                      .index(existing.get("blood_group","Unknown")))
        with col2:
            weight = st.number_input("Weight (kg)", 0, 300,
                                     value=int(existing.get("weight", 0)))
            height = st.number_input("Height (cm)", 0, 300,
                                     value=int(existing.get("height", 0)))

        allergies  = st.text_area("Allergies",
                                  value=existing.get("allergies",""),
                                  placeholder="e.g. Penicillin, Peanuts", height=80)
        conditions = st.text_area("Pre-existing Conditions",
                                  value=existing.get("conditions",""),
                                  placeholder="e.g. Diabetes, Hypertension", height=80)
        em_contact = st.text_input("Emergency Contact",
                                   value=existing.get("emergency_contact",""),
                                   placeholder="Name — Phone")

        if st.form_submit_button("💾 Save Profile", type="primary", use_container_width=True):
            res = save_patient_profile(uid, {
                "age": age, "blood_group": blood_group,
                "weight": weight, "height": height,
                "allergies": allergies, "conditions": conditions,
                "emergency_contact": em_contact,
            })
            st.success("✅ Profile saved!" if res["ok"] else "❌ Save failed.")

    # Change password
    st.markdown('<p class="section-head" style="margin-top:28px">🔒 Change Password</p>',
                unsafe_allow_html=True)
    with st.form("pw_form"):
        old_pw  = st.text_input("Current Password", type="password")
        new_pw  = st.text_input("New Password",     type="password")
        new_pw2 = st.text_input("Confirm New Password", type="password")
        if st.form_submit_button("Update Password", use_container_width=True):
            if new_pw != new_pw2:
                st.error("New passwords do not match.")
            elif len(new_pw) < 8:
                st.warning("Password must be at least 8 characters.")
            else:
                res = change_password(uid, old_pw, new_pw)
                if res["ok"]:
                    st.success("✅ Password updated.")
                else:
                    st.error(f"❌ {res['error']}")


# ════════════════════════════════════════════════════════════════════
#  EMERGENCY HISTORY PAGE
# ════════════════════════════════════════════════════════════════════
def render_history_page():
    st.markdown(AUTH_CSS, unsafe_allow_html=True)
    uid   = current_user()["user_id"]
    stats = get_severity_stats(uid)

    # Stats row
    st.markdown('<p class="section-head">📊 Your Statistics</p>', unsafe_allow_html=True)
    cols = st.columns(4)
    sev_colors = {"LOW":"#00e57a","MEDIUM":"#2979ff","HIGH":"#ff6b2b","CRITICAL":"#ff3348"}
    for col, sev in zip(cols, ["LOW","MEDIUM","HIGH","CRITICAL"]):
        with col:
            st.markdown(
                f'<div class="stat-box">'
                f'<div class="stat-n" style="color:{sev_colors[sev]}">{stats[sev]}</div>'
                f'<div class="stat-l">{sev}</div>'
                f'</div>',
                unsafe_allow_html=True
            )

    st.markdown(
        f'<div style="text-align:right;font-size:12px;color:#3d526e;font-family:\'DM Mono\',monospace;margin-bottom:18px">'
        f'Total analyses: <strong style="color:#7a90b8">{stats["total"]}</strong></div>',
        unsafe_allow_html=True
    )

    # Filter
    st.markdown('<p class="section-head">📋 Analysis History</p>', unsafe_allow_html=True)
    col_f, col_l = st.columns([2, 1])
    with col_f:
        sev_filter = st.selectbox("Filter by severity", ["ALL","CRITICAL","HIGH","MEDIUM","LOW"],
                                  label_visibility="collapsed")
    with col_l:
        limit = st.selectbox("Show", [10, 25, 50], label_visibility="collapsed")

    records = get_emergency_history(uid, limit=limit, severity_filter=sev_filter)

    if not records:
        st.info("No emergency analyses found. Use the main page to analyze an emergency.")
        return

    for rec in records:
        sev   = rec.get("severity", "LOW")
        ts    = rec.get("created_at")
        ts_str = ts.strftime("%d %b %Y · %H:%M") if isinstance(ts, datetime) else str(ts)
        lang  = rec.get("language", "English")
        city  = rec.get("location", {}).get("city", "")
        snap  = rec.get("patient_snapshot", {})
        text  = rec.get("input_text", "")[:200]
        result_preview = rec.get("ai_result", "")
        # Strip SEVERITY_TAG line from preview
        import re
        clean_preview = re.sub(r'SEVERITY_TAG\s*:\s*(CRITICAL|HIGH|MEDIUM|LOW)\s*\n?', '',
                               result_preview, flags=re.IGNORECASE).strip()[:300]

        with st.expander(
            f"{SEV_ICONS.get(sev,'⚪')} {sev}  ·  {ts_str}  ·  {text[:60]}…"
        ):
            st.markdown(
                f'<div class="hist-card">'
                f'<span class="hist-sev s-{sev}">{sev}</span>'
                f'<div class="hist-text"><strong>Input:</strong> {text}</div>'
                f'<div class="hist-text"><strong>AI Response:</strong><br>{clean_preview}…</div>'
                f'<div class="hist-meta">'
                f'<span>🌐 {lang}</span>'
                f'{"<span>📍 " + city + "</span>" if city else ""}'
                f'{"<span>🩸 " + snap.get("blood_group","") + "</span>" if snap.get("blood_group") else ""}'
                f'{"<span>👤 Age " + str(snap.get("age","")) + "</span>" if snap.get("age") else ""}'
                f'</div></div>',
                unsafe_allow_html=True
            )
            col_dl, col_del, _ = st.columns([2, 2, 4])
            with col_dl:
                st.download_button(
                    "📄 Download",
                    data=rec.get("ai_result",""),
                    file_name=f"emergency_{rec['_id']}.txt",
                    mime="text/plain",
                    key=f"dl_{rec['_id']}"
                )
            with col_del:
                if st.button("🗑️ Delete", key=f"del_{rec['_id']}"):
                    if delete_emergency_record(rec["_id"], uid):
                        st.success("Deleted.")
                        st.rerun()


# ════════════════════════════════════════════════════════════════════
#  HOSPITAL SEARCH LOGS PAGE
# ════════════════════════════════════════════════════════════════════
def render_hospital_logs_page():
    st.markdown(AUTH_CSS, unsafe_allow_html=True)
    uid  = current_user()["user_id"]
    logs = get_hospital_search_logs(uid, limit=30)

    st.markdown('<p class="section-head">🏥 Hospital Search History</p>', unsafe_allow_html=True)

    if not logs:
        st.info("No hospital searches recorded yet.")
        return

    for log in logs:
        ts    = log.get("searched_at")
        ts_str = ts.strftime("%d %b %Y · %H:%M") if isinstance(ts, datetime) else str(ts)
        stype = log.get("search_type","").upper()
        query = log.get("query","—")
        count = log.get("results_count", 0)
        ctx   = log.get("severity_context","")
        lat   = log.get("lat")
        lon   = log.get("lon")

        maps_link = f"https://www.google.com/maps?q={lat},{lon}" if lat else ""
        maps_btn  = f'<a href="{maps_link}" target="_blank" style="color:#00d4ff;font-size:11px">📍 View on Maps</a>' if maps_link else ""

        st.markdown(
            f'<div class="hist-card">'
            f'<div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:8px">'
            f'<div>'
            f'<div style="font-size:13px;font-weight:600;color:#e8f2ff;margin-bottom:6px">🔍 {query}</div>'
            f'<div class="hist-meta">'
            f'<span>📡 {stype}</span>'
            f'<span>🏥 {count} results</span>'
            f'{"<span>⚠️ " + ctx + "</span>" if ctx else ""}'
            f'<span>🕐 {ts_str}</span>'
            f'</div>'
            f'</div>'
            f'{maps_btn}'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True
        )


# ════════════════════════════════════════════════════════════════════
#  ANALYTICS / DASHBOARD PAGE
# ════════════════════════════════════════════════════════════════════
def render_analytics_page():
    st.markdown(AUTH_CSS, unsafe_allow_html=True)
    uid   = current_user()["user_id"]

    st.markdown('<p class="section-head">📈 Your Analytics</p>', unsafe_allow_html=True)

    stats  = get_severity_stats(uid)
    gstats = get_global_stats()

    # Personal stats
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Your Analyses", stats["total"])
    with col2:
        st.metric("Critical Cases", stats["CRITICAL"],
                  delta="⚠️ urgent" if stats["CRITICAL"] > 0 else None,
                  delta_color="inverse")
    with col3:
        logs = get_hospital_search_logs(uid, limit=100)
        st.metric("Hospital Searches", len(logs))

    # Severity bar chart
    if stats["total"] > 0:
        st.markdown('<p class="section-head" style="margin-top:20px">Severity Breakdown</p>',
                    unsafe_allow_html=True)
        import pandas as pd
        df = pd.DataFrame({
            "Severity": ["LOW","MEDIUM","HIGH","CRITICAL"],
            "Count":    [stats["LOW"],stats["MEDIUM"],stats["HIGH"],stats["CRITICAL"]],
        })
        st.bar_chart(df.set_index("Severity"), color="#ff3348")

    # Platform totals
    st.markdown('<p class="section-head" style="margin-top:20px">🌐 Platform Stats</p>',
                unsafe_allow_html=True)
    pc1, pc2, pc3 = st.columns(3)
    with pc1:
        st.metric("Total Users", gstats["total_users"])
    with pc2:
        st.metric("All Analyses", gstats["total_analyses"])
    with pc3:
        st.metric("Hospital Searches", gstats["total_searches"])

    # Recent history preview
    st.markdown('<p class="section-head" style="margin-top:20px">🕐 Recent Activity</p>',
                unsafe_allow_html=True)
    recent = get_emergency_history(uid, limit=5)
    if recent:
        for rec in recent:
            sev  = rec.get("severity","LOW")
            ts   = rec.get("created_at")
            ts_s = ts.strftime("%d %b · %H:%M") if isinstance(ts, datetime) else ""
            inp  = rec.get("input_text","")[:80]
            st.markdown(
                f'<div style="display:flex;align-items:center;gap:12px;padding:10px 0;'
                f'border-bottom:1px solid #182235">'
                f'<span class="hist-sev s-{sev}" style="margin:0">{SEV_ICONS.get(sev,"")} {sev}</span>'
                f'<span style="font-size:13px;color:#7a90b8;flex:1">{inp}…</span>'
                f'<span style="font-size:11px;color:#3d526e;font-family:\'DM Mono\',monospace">{ts_s}</span>'
                f'</div>',
                unsafe_allow_html=True
            )
    else:
        st.info("No activity yet.")