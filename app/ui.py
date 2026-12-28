"""Shared look-and-feel and profile rendering for all pages."""
import html
import re

import pandas as pd
import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
:root {--brand:#2563eb; --brand-dark:#1e3a8a; --violet:#7c3aed; --ink:#0f172a; --muted:#64748b; --line:#e2e8f0;
       --grad:linear-gradient(135deg,#1e3a8a 0%,#2563eb 55%,#7c3aed 100%);}
html, body, .stApp, p, label, li, td, th, input, textarea, button, h1, h2, h3, h4, h5, h6 {font-family:'Inter','Segoe UI',system-ui,sans-serif;}
.stApp {background:#f6f8fc;}
.block-container {padding-top: 2rem; max-width: 1150px;}
#MainMenu, footer, .stAppDeployButton {visibility:hidden;}
h1 {font-weight:800 !important; letter-spacing:-.02em; color:var(--ink);}
h2, h3, h4 {color:var(--ink); letter-spacing:-.01em;}

/* ---------- shared bits ---------- */
.brand {display:flex; align-items:center; gap:10px; font-size:1.15rem; font-weight:700; color:var(--ink); margin-bottom:.6rem;}
.brand span {color:var(--brand);}
.logo {display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:9px;
       background:var(--grad); color:#fff; font-size:.8rem; font-weight:800; letter-spacing:.02em;}
.logo-light {background:#fff; color:var(--brand);}
.eyebrow {font-size:.75rem; font-weight:700; letter-spacing:.14em; color:var(--brand); margin:0;}
.lead {font-size:1.1rem; color:#475569; max-width:640px;}
.chip {display:inline-block; padding:2px 10px; margin:2px 6px 2px 0; border-radius:999px;
       background:#eff6ff; color:#1d4ed8; font-size:.8rem; font-weight:500;}
.chip-muted {background:#f1f5f9; color:#475569;}
.chip-green {background:#dcfce7; color:#166534;}
.chip-amber {background:#fef3c7; color:#92400e;}
.chip-red {background:#fee2e2; color:#991b1b;}
.chip-violet {background:#ede9fe; color:#5b21b6;}
.cat {font-size:.78rem; font-weight:600; color:#6b7280; text-transform:uppercase; letter-spacing:.06em; margin-top:.6rem;}
.tbl {width:100%; border-collapse:collapse;}
.tbl th {text-align:left; color:#6b7280; font-weight:600; font-size:.85rem; padding:10px 8px; border-bottom:1px solid #e5e7eb;}
.tbl td {padding:12px 8px; border-bottom:1px solid #f1f2f6; vertical-align:middle;}
div[data-testid="stMetric"] {background:#fff; border:1px solid var(--line); border-radius:14px; padding:14px 18px;
       box-shadow:0 1px 2px rgba(15,23,42,.04);}
div[data-testid="stMetricLabel"] p {color:var(--muted); font-weight:500;}
div[data-testid="stVerticalBlockBorderWrapper"] {border-radius:14px;}
button[kind="primary"], [data-testid="stBaseButton-primary"], [data-testid="stFormSubmitButton"] button
  {border-radius:10px; font-weight:600;}
[data-testid="stBaseButton-secondary"] {border-radius:10px; font-weight:500;}
section[data-testid="stSidebar"] {
    background: #ffffff !important;
    border-right: 1px solid #e5e7eb !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
    background: #ffffff !important;
}
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"],
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] *,
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] *,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] p {
    color: #1f2937 !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a {
    border-radius: 8px;
}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a:hover,
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a[aria-current="page"] {
    background: #eff6ff !important;
    color: #1d4ed8 !important;
}
section[data-testid="stSidebar"] .side-user {
    background: #f8fafc !important;
    border-color: #e5e7eb !important;
}
section[data-testid="stSidebar"] .side-user b,
section[data-testid="stSidebar"] .side-user small {
    color: #1f2937 !important;
}
.side-user {border:1px solid var(--line); border-radius:12px; padding:12px 14px; background:#f8fafc; margin-bottom:.6rem;}
.side-user b {color:var(--ink);} .side-user small {color:var(--muted); display:block;}
.role-badge {display:inline-block; margin-top:6px; padding:1px 9px; border-radius:999px; font-size:.7rem; font-weight:700;
             letter-spacing:.06em; text-transform:uppercase; background:#dbeafe; color:#1d4ed8;}
.role-badge.admin {background:#ede9fe; color:#5b21b6;}
.page-head {margin-bottom:1rem;}
.page-head h1 {margin:.15rem 0 .2rem; font-size:2rem;}
.page-head p {color:var(--muted); margin:0;}
.danger-note {border:1px solid #fecaca; background:#fef2f2; color:#991b1b; border-radius:12px; padding:10px 14px; font-size:.9rem;}
.pill-row {display:flex; flex-wrap:wrap; gap:8px; margin:.2rem 0 .8rem;}
.insight {flex:1 1 200px; background:#fff; border:1px solid var(--line); border-radius:12px; padding:12px 14px;}
.insight b {font-size:1.35rem; color:var(--ink);} .insight span {display:block; color:var(--muted); font-size:.85rem;}

/* ---------- landing page ---------- */
.nav-brand {display:flex; align-items:center; gap:10px; font-size:1.2rem; font-weight:700; color:var(--ink); padding-top:6px;}
.st-key-hero {background:var(--grad); border-radius:26px; padding:3.2rem 3rem 3rem; position:relative; overflow:hidden;
              box-shadow:0 24px 48px -24px rgba(37,99,235,.55);}
.st-key-hero::before {content:""; position:absolute; right:-120px; top:-140px; width:460px; height:460px; border-radius:50%;
                      background:radial-gradient(circle, rgba(255,255,255,.18), rgba(255,255,255,0) 68%);}
.hero-tag {display:inline-block; padding:5px 14px; border-radius:999px; background:rgba(255,255,255,.14);
           border:1px solid rgba(255,255,255,.28); color:#fff; font-size:.78rem; font-weight:600; letter-spacing:.04em;}
.hero-title {font-size:3rem; line-height:1.08; font-weight:800; letter-spacing:-.03em; color:#fff; margin:1.1rem 0 1rem;}
.hero-title em {font-style:normal; color:#bfdbfe;}
.hero-lead {font-size:1.12rem; line-height:1.6; color:#dbeafe; max-width:520px; margin-bottom:1.4rem;}
.hero-points {list-style:none; padding:0; margin:0 0 .4rem; color:#e0e7ff; font-size:.95rem;}
.hero-points li {display:flex; align-items:center; gap:9px; margin:7px 0;}
.hero-points svg {flex:none; stroke:#86efac;}
.st-key-hero [data-testid="stBaseButton-primary"] {background:#fff; border:none; color:var(--brand-dark); padding:.55rem 1.4rem;}
.st-key-hero [data-testid="stBaseButton-primary"] p {color:var(--brand-dark); font-weight:700;}
.st-key-hero [data-testid="stBaseButton-secondary"] {background:rgba(255,255,255,.12); border:1px solid rgba(255,255,255,.5); padding:.55rem 1.4rem;}
.st-key-hero [data-testid="stBaseButton-secondary"] p {color:#fff; font-weight:600;}
.st-key-hero [data-testid="stBaseButton-secondary"]:hover {background:rgba(255,255,255,.22); border-color:#fff;}
.mock {background:#fff; border-radius:20px; padding:20px 22px; box-shadow:0 30px 60px -20px rgba(15,23,42,.45); position:relative;}
.mock-top {display:flex; align-items:center; justify-content:space-between; color:var(--muted); font-size:.75rem; font-weight:600;
           letter-spacing:.06em; text-transform:uppercase; margin-bottom:14px;}
.mock-dots span {display:inline-block; width:9px; height:9px; border-radius:50%; background:#e2e8f0; margin-right:5px;}
.mock-person {display:flex; align-items:center; gap:12px;}
.avatar {width:44px; height:44px; border-radius:50%; background:var(--grad); color:#fff; display:flex; align-items:center;
         justify-content:center; font-weight:700;}
.mock-person b {display:block; color:var(--ink);} .mock-person small {color:var(--muted);}
.mock-score {margin-left:auto; text-align:right; font-size:2rem; font-weight:800; color:var(--brand); line-height:1;}
.mock-score small {font-size:.8rem; color:var(--muted); font-weight:500;}
.mock-bar {height:8px; border-radius:99px; background:#e2e8f0; margin:14px 0 4px; overflow:hidden;}
.mock-bar span {display:block; height:100%; border-radius:99px; background:linear-gradient(90deg,#2563eb,#7c3aed);}
.mock-label {font-size:.7rem; font-weight:700; letter-spacing:.08em; text-transform:uppercase; color:#94a3b8; margin:14px 0 4px;}
.mock-path {display:flex; align-items:center; gap:10px; background:#f8fafc; border:1px solid var(--line); border-radius:12px;
            padding:9px 12px; margin-top:6px; font-size:.85rem; color:#334155;}
.mock-path b {color:var(--ink);} .mock-path span {margin-left:auto; color:var(--muted);}
.mock-note {text-align:center; color:#94a3b8; font-size:.7rem; margin-top:10px;}
.stat-strip {display:grid; grid-template-columns:repeat(4,1fr); gap:14px; margin:1.6rem 0 .4rem;}
.stat {background:#fff; border:1px solid var(--line); border-radius:16px; padding:16px 18px;}
.stat b {display:block; font-size:1.05rem; color:var(--ink);} .stat span {color:var(--muted); font-size:.86rem;}
.section-head {text-align:center; margin:3.2rem auto 1.4rem; max-width:680px;}
.section-head h2 {font-size:2rem; font-weight:800; letter-spacing:-.02em; margin:.3rem 0 .5rem;}
.section-head p {color:var(--muted); font-size:1.02rem; margin:0;}
.fcard {background:#fff; border:1px solid var(--line); border-radius:18px; padding:22px; height:100%; min-height:186px;
        transition:box-shadow .2s, transform .2s, border-color .2s;}
.fcard:hover {box-shadow:0 18px 36px -18px rgba(37,99,235,.35); transform:translateY(-2px); border-color:#bfdbfe;}
.fcard h4 {margin:14px 0 6px; font-size:1.05rem; font-weight:700;}
.fcard p {margin:0; color:var(--muted); font-size:.93rem; line-height:1.55;}
.ico {width:44px; height:44px; border-radius:12px; display:flex; align-items:center; justify-content:center;
      background:#eff6ff; color:var(--brand);}
.ico.violet {background:#f5f3ff; color:var(--violet);}
.ico svg {width:22px; height:22px; stroke:currentColor; fill:none; stroke-width:1.8; stroke-linecap:round; stroke-linejoin:round;}
.step {background:#fff; border:1px solid var(--line); border-radius:18px; padding:22px; height:100%; min-height:170px;}
.step .num {width:34px; height:34px; border-radius:50%; background:var(--grad); color:#fff; font-weight:700;
            display:flex; align-items:center; justify-content:center; margin-bottom:12px;}
.step h4 {margin:0 0 6px; font-size:1.05rem;} .step p {margin:0; color:var(--muted); font-size:.93rem; line-height:1.55;}
.pcard {background:#fff; border:1px solid var(--line); border-radius:18px; padding:24px 24px 14px; min-height:250px;}
.pcard ul {padding-left:1.1rem; color:#475569; font-size:.93rem; line-height:1.75; margin:.6rem 0 0;}
.pcard h4 {margin:12px 0 0; font-size:1.15rem;}
.pcard small {color:var(--muted);}
.site-foot {margin-top:3.2rem; padding:1.6rem 0 .6rem; border-top:1px solid var(--line); display:flex; flex-wrap:wrap;
            gap:10px; justify-content:space-between; color:var(--muted); font-size:.88rem;}

/* ---------- sign-in page ---------- */
.st-key-auth_left {background:var(--grad); border-radius:26px; padding:2.6rem 2.4rem; min-height:640px; position:relative; overflow:hidden;}
.st-key-auth_left::after {content:""; position:absolute; left:-90px; bottom:-120px; width:380px; height:380px; border-radius:50%;
                          background:radial-gradient(circle, rgba(255,255,255,.16), rgba(255,255,255,0) 70%);}
.auth-brand {display:flex; align-items:center; gap:10px; color:#fff; font-size:1.2rem; font-weight:700;}
.auth-title {color:#fff; font-size:2.3rem; line-height:1.12; font-weight:800; letter-spacing:-.02em; margin:3.2rem 0 .9rem;}
.auth-lead {color:#dbeafe; font-size:1.02rem; line-height:1.6; max-width:420px;}
.auth-points {list-style:none; padding:0; margin:2rem 0 0; color:#e0e7ff;}
.auth-points li {display:flex; align-items:center; gap:10px; margin:12px 0; font-size:.97rem;}
.auth-points svg {flex:none; stroke:#fff; opacity:.9;}
.st-key-auth_card {background:#fff; border:1px solid var(--line); border-radius:22px; padding:2rem 2rem 1.4rem;
                   box-shadow:0 20px 40px -24px rgba(15,23,42,.25);}
.auth-card-title {font-size:1.7rem; font-weight:800; letter-spacing:-.02em; color:var(--ink); margin:0;}
.auth-card-sub {color:var(--muted); margin:.15rem 0 1rem;}
.portal-desc {color:var(--muted); font-size:.9rem; margin:.5rem 0 1rem;}
.secure-note {display:flex; align-items:center; gap:8px; color:var(--muted); font-size:.8rem; margin-top:.8rem;}
.secure-note svg {stroke:var(--muted);}
</style>
"""


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


def brand():
    st.markdown(html_block(f'<div class="brand"><span class="logo">RC</span><div><span>Recruitment</span> Copilot</div></div>'),
                unsafe_allow_html=True)


_ICONS = {
    "file": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>',
    "users": '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "chart": '<line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>',
    "target": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
    "briefcase": '<rect x="2" y="7" width="20" height="14" rx="2" ry="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/>',
    "user": '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    "trend": '<polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/>',
    "book": '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>',
    "upload": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/>',
    "check": '<polyline points="20 6 9 17 4 12"/>',
    "search": '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>',
    "layers": '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
    "lock": '<rect x="3" y="11" width="18" height="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
}


def html_block(markup):
    """Collapse indented multi-line HTML so Streamlit's markdown never turns it into a code block."""
    return " ".join(line.strip() for line in markup.splitlines() if line.strip())


def icon(name, size=18, tile=None):
    """Inline SVG icon. tile='blue'|'violet' wraps it in a rounded tile (used on feature cards)."""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
           f'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{_ICONS[name]}</svg>')
    if tile:
        return f'<div class="ico {"violet" if tile == "violet" else ""}">{svg}</div>'
    return svg


def role_label(role):
    return {"admin": "Administrator", "recruiter": "Recruiter", "candidate": "Candidate"}.get(role, str(role).title())


def page_header(title, subtitle="", eyebrow=""):
    """Consistent page heading used by the administration pages."""
    eb = f'<p class="eyebrow">{html.escape(eyebrow)}</p>' if eyebrow else ""
    sub = f"<p>{html.escape(subtitle)}</p>" if subtitle else ""
    st.markdown(html_block(f'<div class="page-head">{eb}<h1>{html.escape(title)}</h1>{sub}</div>'),
                unsafe_allow_html=True)


def flash(message, kind="success"):
    """Queue a message that is shown after the next rerun (e.g. after a delete)."""
    st.session_state["_flash"] = (kind, message)


def show_flash():
    item = st.session_state.pop("_flash", None)
    if item:
        kind, message = item
        {"success": st.success, "error": st.error, "warning": st.warning}.get(kind, st.info)(message)


def chips(items, cls=""):
    return "".join(f'<span class="chip {cls}">{html.escape(str(i))}</span>' for i in items)


def esc(text):
    """Escape characters that Streamlit markdown would otherwise interpret ($ -> LaTeX, * _ ` ...)."""
    return re.sub(r"([\\`*_{}\[\]<>#$~|])", r"\\\1", str(text)) if text else ""


def years_label(years):
    if years is None or years <= 0:
        return "Not specified"

    return f"{years:g} year" + ("" if years == 1 else "s")


def _line(*parts):
    return " · ".join(esc(p) for p in parts if p)


def render_profile(profile, key, editable=True):
    """Show a CandidateProfile. With editable=True the contact fields can be corrected."""
    c1, c2, c3 = st.columns(3)
    c1.metric("Profile completeness", f"{profile.completeness:.0%}")
    c2.metric("Skills found", len(profile.skills))
    c3.metric("Experience", years_label(profile.total_experience_years))

    for w in profile.warnings:
        st.warning(w)

    with st.container(border=True):
        st.markdown("##### Contact")
        if editable:
            a, b = st.columns(2)
            profile.name = a.text_input("Name", profile.name or "", key=f"{key}_name") or None
            profile.email = b.text_input("Email", profile.email or "", key=f"{key}_email") or None
            profile.phone = a.text_input("Phone", profile.phone or "", key=f"{key}_phone") or None
            b.text_input("LinkedIn", profile.linkedin or "", key=f"{key}_li", disabled=True)
            a.text_input("GitHub", profile.github or "", key=f"{key}_gh", disabled=True)
        else:
            st.markdown(f"**{esc(profile.name) or '—'}**  \n{esc(profile.email) or '—'} · {esc(profile.phone) or '—'}")
            links = [u for u in (profile.linkedin, profile.github) if u]
            if links:
                st.markdown("  \n".join(f"[{u}]({u})" for u in links))

    if profile.summary:
        with st.container(border=True):
            st.markdown("##### Summary")
            st.write(profile.summary)

    with st.container(border=True):
        st.markdown("##### Skills")
        if profile.skill_categories:
            for category, items in profile.skill_categories.items():
                st.markdown(f'<div class="cat">{html.escape(category.replace("_", " "))}</div>{chips(items)}',
                            unsafe_allow_html=True)
            if profile.additional_skills:
                st.markdown(f'<div class="cat">other listed</div>{chips(profile.additional_skills, "chip-muted")}',
                            unsafe_allow_html=True)
        else:
            st.caption("No skills detected.")

    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.markdown("##### Education")
            for e in profile.education:
                st.markdown(f"**{esc(e.degree) or '—'}**  \n{_line(e.institution, e.year, e.score)}")
            if not profile.education:
                st.caption("None detected.")
        with st.container(border=True):
            st.markdown("##### Certifications")
            for c in profile.certifications:
                st.markdown(f"- {esc(c)}")
            if not profile.certifications:
                st.caption("None detected.")
    with right:
        with st.container(border=True):
            st.markdown("##### Experience")
            for e in profile.experience:
                st.markdown(f"**{esc(e.title) or '—'}**  \n{_line(e.company, e.duration)}")
                for line in e.description:
                    st.markdown(f"- {esc(line)}")
            if not profile.experience:
                st.caption("None detected.")
        with st.container(border=True):
            st.markdown("##### Projects")
            for p in profile.projects:
                st.markdown(f"**{esc(p.name)}**")
                if p.description:
                    st.caption(p.description)
                if p.technologies:
                    st.markdown(chips(p.technologies), unsafe_allow_html=True)
            if not profile.projects:
                st.caption("None detected.")


# ----------------------------------------------------------------- session / access
def current_user():
    return st.session_state.get("user")


def login(user):
    st.session_state.clear()
    st.session_state["user"] = user.to_session()


def logout():
    st.session_state.clear()


def require_role(role):
    """Stop the page unless a user with this role is signed in. Returns the user dict."""
    user = current_user()
    if not user or user.get("role") != role:
        st.error("Please sign in with the correct account type to view this page.")
        st.stop()
    return user


# ----------------------------------------------------------------- match display
_LABEL_CLASS = {"Strong match": "chip-green", "Good match": "", "Partial match": "chip-amber", "Low match": "chip-red"}


def match_chip(label):
    return chips([label], _LABEL_CLASS.get(label, ""))


def skill_groups(result):
    """Chips for matched / related / missing skills of a MatchResult."""
    def block(title, items, cls):
        if items:
            st.markdown(f'<div class="cat">{html.escape(title)}</div>{chips(items, cls)}', unsafe_allow_html=True)
    block("Required – you have", result.matched_required, "chip-green")
    block("Required – related skill (partial credit)", [f"{r} â‰ˆ {v}" for r, v in result.related_required], "chip-amber")
    block("Required – missing", result.missing_required, "chip-red")
    block("Preferred – you have", result.matched_preferred, "chip-green")
    block("Preferred – related", [f"{r} â‰ˆ {v}" for r, v in result.related_preferred], "chip-amber")
    block("Preferred – missing", result.missing_preferred, "chip-muted")


def render_match(result):
    """Score, recommendation, explainable breakdown and skill chips."""
    c1, c2 = st.columns([1, 3])
    c1.metric("Match score", f"{result.score:.0f}/100")
    c2.markdown(f"{match_chip(result.label)} {esc(result.recommendation)}", unsafe_allow_html=True)
    c2.progress(min(max(result.score / 100, 0.0), 1.0))
    table = pd.DataFrame([{
        "Criterion": c.label,
        "Score": f"{c.score:.0%}" if c.applicable else "n/a",
        "Weight": f"{c.weight:.0%}" if c.applicable else "–",
        "Details": c.detail,
    } for c in result.components])
    st.dataframe(table, width="stretch", hide_index=True)
    skill_groups(result)


def render_learning_plan(plan):
    if not plan.items and not plan.other_advice:
        st.success("No skill gaps found – this profile meets the listed skill requirements.")
        return
    if plan.items:
        st.markdown(f"**Estimated effort:** about {plan.total_hours} hours "
                    f"(~{plan.weeks:g} weeks at 10 hours/week)")
    for n, item in enumerate(plan.items, 1):
        with st.expander(f"{n}. {item.skill} · {item.priority} · ~{item.hours} h"):
            if item.note:
                st.caption(item.note)
            for step in item.steps:
                st.markdown(f"- {esc(step)}")
            for r in item.resources:
                st.markdown(f"- ðŸ“˜ [{r['title']}]({r['url']})" if r.get("url") else f"- ðŸ“˜ {esc(r['title'])}")
    for advice in plan.other_advice:
        st.info(advice)


# ----------------------------------------------------------------- admin helpers
def selectable_table(df, key):
    """Show a table whose rows can be ticked. Returns the selected row positions (0-based)."""
    version = st.session_state.get(f"{key}_ver", 0)
    event = st.dataframe(df, hide_index=True, width="stretch", on_select="rerun",
                         selection_mode="multi-row", key=f"{key}_{version}")
    return list(event.selection.rows)


def reset_selection(key):
    """Clear the ticked rows (call after an action changed the data)."""
    st.session_state[f"{key}_ver"] = st.session_state.get(f"{key}_ver", 0) + 1


@st.dialog("Confirm permanent deletion")
def _delete_dialog(summary, names, note, on_confirm):
    st.markdown(f'<div class="danger-note">{html.escape(summary)}</div>', unsafe_allow_html=True)
    if note:
        st.caption(note)
    for name in names[:8]:
        st.markdown(f"- {esc(name)}")
    if len(names) > 8:
        st.caption(f"…and {len(names) - 8} more")
    st.write("")
    c1, c2 = st.columns(2)
    if c1.button("Delete permanently", type="primary", width="stretch"):
        try:
            flash(on_confirm())
            st.rerun()
        except Exception as exc:  # AdminError and unexpected failures are both shown inside the dialog
            st.error(str(exc))
    if c2.button("Cancel", width="stretch"):
        st.rerun()


def confirm_delete(summary, names, on_confirm, note=""):
    """Open a confirmation dialog. on_confirm() must perform the delete and return a success message."""
    _delete_dialog(summary, names, note, on_confirm)


