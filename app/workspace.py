"""Moderator-workspace look & feel: dark navy sidebar, breadcrumb top bar, list rows with avatar + status pill.

Used only by the administrator pages. Shared helpers (flash messages, dialogs, tables) stay in ui.py.
"""
from __future__ import annotations

import html

import streamlit as st

import ui

CSS = """
<style>
/* ---- dark sidebar (matches the moderator design) ---- */
section[data-testid="stSidebar"] {background:#0b2a4a; border-right:none;}
section[data-testid="stSidebar"] * {color:#cbd5e1;}
section[data-testid="stSidebar"] [data-testid="stSidebarNavSeparator"] {display:none;}
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"] {border-radius:10px; padding:.35rem .6rem;}
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"]:hover {background:rgba(255,255,255,.07);}
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"][aria-current="page"] {background:rgba(255,255,255,.12);}
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"][aria-current="page"] * {color:#fff; font-weight:600;}
section[data-testid="stSidebar"] [data-testid="stNavSectionHeader"] span, section[data-testid="stSidebar"] .ws-section
  {font-size:.68rem; letter-spacing:.14em; font-weight:700; color:#7f97b2 !important; text-transform:uppercase;}
section[data-testid="stSidebar"] .side-user {background:rgba(255,255,255,.06); border-color:rgba(255,255,255,.12);}
section[data-testid="stSidebar"] .side-user b {color:#fff;}
section[data-testid="stSidebar"] .side-user small {color:#9fb3c8;}
section[data-testid="stSidebar"] .role-badge {background:rgba(255,255,255,.14); color:#fff;}
section[data-testid="stSidebar"] button {background:transparent; border:1px solid rgba(255,255,255,.25);}
.ws-brand {display:flex; align-items:center; gap:10px; font-weight:700; font-size:1.05rem; color:#fff; padding:.2rem 0 .8rem;}
.ws-brand .logo {background:rgba(255,255,255,.14); color:#fff;}

/* ---- top bar ---- */
.ws-top {display:flex; align-items:center; justify-content:space-between; padding:.2rem 0 1.1rem; margin-bottom:.4rem;
         border-bottom:1px solid var(--line);}
.ws-crumbs {color:var(--muted); font-size:.95rem;} .ws-crumbs b {color:var(--ink); font-weight:600;}
.ws-crumbs i {font-style:normal; margin:0 .5rem; color:#cbd5e1;}
.ws-right {display:flex; align-items:center; gap:14px; font-size:.88rem; color:var(--muted);}
.ws-dot {display:inline-block; width:8px; height:8px; border-radius:50%; background:#94a3b8; margin-right:6px;}
.ws-dot.on {background:#16a34a;} .ws-dot.bad {background:#dc2626;}
.ws-avatar {width:36px; height:36px; border-radius:50%; background:#fde9b8; color:#7a4b00; display:flex;
            align-items:center; justify-content:center; font-weight:700; font-size:.82rem;}

/* ---- list rows ---- */
.ws-card {background:#fff; border:1px solid var(--line); border-radius:16px; padding:0 8px; box-shadow:0 1px 2px rgba(15,23,42,.04);}
.ws-row {display:flex; align-items:center; gap:14px; padding:14px 10px; border-bottom:1px solid #eef2f7;}
.ws-row:last-child {border-bottom:none;}
.ws-av {flex:none; width:38px; height:38px; border-radius:10px; background:#e8eef9; color:#3b4a66; display:flex;
        align-items:center; justify-content:center; font-weight:700; font-size:.85rem;}
.ws-av.warn {background:#fff4e0; color:#b45309;}
.ws-main {flex:1; min-width:0;} .ws-main b {display:block; color:var(--ink); font-size:.98rem;}
.ws-main small {color:var(--muted); font-size:.82rem;}
.pill {display:inline-block; padding:3px 12px; border-radius:999px; font-size:.78rem; font-weight:600; white-space:nowrap;}
.pill.pending {background:#f6ecd2; color:#8a6516;} .pill.approved {background:#dcfce7; color:#166534;}
.pill.rejected {background:#fee2e2; color:#991b1b;} .pill.changes_requested {background:#e0e7ff; color:#3730a3;}
.pill.open {background:#dcfce7; color:#166534;} .pill.closed {background:#f1f5f9; color:#475569;}
.pill.scheduled {background:#e0e7ff; color:#3730a3;} .pill.completed {background:#dcfce7; color:#166534;}
.pill.cancelled, .pill.no_show {background:#fee2e2; color:#991b1b;}
.ws-empty {text-align:center; color:var(--muted); padding:2.2rem 0;}
</style>
"""

BADGE = {"jobs_pending": "Approval queue", "interviews_scheduled": "Interview studio"}


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def sidebar_header(counts: dict):
    st.markdown(ui.html_block('<div class="ws-brand"><span class="logo">RC</span>Recruitment Copilot</div>'),
                unsafe_allow_html=True)


def nav_title(label: str, count: int = 0) -> str:
    """Sidebar label with a count, e.g. 'Approval queue  (1)'."""
    return f"{label}  ({count})" if count else label


def topbar(section: str, ats_state: str = "off", ats_label: str = "ATS not connected"):
    """Breadcrumb + ATS status dot + user avatar (the design's 'Moderator / Candidate reviews' bar)."""
    user = ui.current_user() or {"name": "?"}
    ini = "".join(p[0] for p in user["name"].split()[:2]).upper() or "?"
    dot = {"on": "on", "bad": "bad"}.get(ats_state, "")
    st.markdown(ui.html_block(f"""
        <div class="ws-top">
          <div class="ws-crumbs">Moderator<i>/</i><b>{html.escape(section)}</b></div>
          <div class="ws-right"><span><span class="ws-dot {dot}"></span>{html.escape(ats_label)}</span>
            <span class="ws-avatar">{html.escape(ini)}</span></div>
        </div>"""), unsafe_allow_html=True)


def pill(status: str, label: str) -> str:
    return f'<span class="pill {html.escape(status)}">{html.escape(label)}</span>'


def avatar(initials: str, warn: bool = False) -> str:
    return f'<div class="ws-av {"warn" if warn else ""}">{html.escape(initials)}</div>'


def row_html(avatar_html: str, title: str, subtitle: str, pill_html: str) -> str:
    return ui.html_block(f'<div class="ws-row">{avatar_html}<div class="ws-main"><b>{html.escape(title)}</b>'
                         f'<small>{html.escape(subtitle)}</small></div>{pill_html}</div>')
