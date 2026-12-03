"""Shared visual components for the SmartCampus Streamlit portal."""
from html import escape
import streamlit as st


STYLES = """
<style>
:root { --sc-ink:#172d50; --sc-blue:#275bd6; --sc-muted:#64748b; --sc-line:#dfe7f2; }
.stApp { background:#f5f7fb; color:var(--sc-ink); }
[data-testid="stHeader"] { background:rgba(245,247,251,.94); }
[data-testid="stMainBlockContainer"], .main .block-container { max-width:1240px; padding-top:4.5rem; padding-bottom:3rem; }
h1,h2,h3 { color:var(--sc-ink); letter-spacing:-.025em; }
h1 { font-size:2.15rem !important; font-weight:750 !important; }
h2 { font-size:1.5rem !important; }
h3 { font-size:1.14rem !important; }
p,li { line-height:1.65; }
[data-testid="stCaptionContainer"] { color:var(--sc-muted); }
[data-testid="stSidebar"] { background:#edf2f9; border-right:1px solid var(--sc-line); }
[data-testid="stSidebarNav"] { display:none; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a { padding:.6rem .8rem; border-radius:10px; margin:.08rem 0; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a:hover { background:#dde8fb; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a[aria-current="page"] { background:#dce7ff; color:#204da9; }
.sc-brand { display:flex; gap:12px; align-items:center; padding:.5rem 0 1.35rem; }
.sc-brand-mark { display:grid; place-items:center; background:#244fc1; color:white; width:42px; height:42px; border-radius:13px; font-size:16px; font-weight:800; letter-spacing:-1px; flex-shrink:0; }
.sc-brand strong { color:#152d53; font-size:1.15rem; }
.sc-brand small { display:block; font-size:.72rem; color:#667995; margin-top:2px; }
.sc-nav-label { color:#70819b; font-size:.66rem; font-weight:750; letter-spacing:.12em; margin:1.1rem .8rem .35rem; }
.sc-page-head { margin:0 0 1.5rem; padding:1.55rem 1.8rem; background:linear-gradient(115deg,#fff 30%,#edf3ff); border:1px solid var(--sc-line); border-radius:20px; border-left:4px solid var(--sc-blue); }
.sc-eyebrow { color:#4267a5; font-size:.68rem; font-weight:750; letter-spacing:.14em; text-transform:uppercase; margin-bottom:.5rem; }
.sc-page-head h1 { margin:0 !important; padding:0 0 .4rem !important; line-height:1.2; }
.sc-page-head p { color:#61718a; margin:0; font-size:.95rem; }
.sc-hero { padding:2.6rem 2.8rem; border:1px solid #203f7a; border-radius:24px; background:linear-gradient(115deg,#142d55,#244d99); margin-bottom:1.4rem; position:relative; overflow:hidden; }
.sc-hero:after { content:""; position:absolute; width:260px; height:260px; right:-70px; top:-95px; border:45px solid #ffffff08; border-radius:50%; pointer-events:none; }
.sc-hero .sc-eyebrow { color:#a9c9ff; }
.sc-hero h1 { color:#fff !important; font-size:clamp(2rem,4vw,3rem) !important; margin:.3rem 0 .6rem; padding:0; max-width:760px; }
.sc-hero p { color:#d6e4fb; max-width:660px; margin:0; }
.sc-tag { display:inline-block; color:#355d99; background:#edf3ff; border:1px solid #dbe6fc; padding:.3rem .65rem; font-size:.7rem; font-weight:650; border-radius:99px; margin:0 .4rem .3rem 0; }
.sc-section { margin:.4rem 0 1rem; }
.sc-section h2 { margin:0 0 .25rem; padding:0; }
.sc-section p { color:#64748b; font-size:.9rem; margin:0; }
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div[class*="st-key-sc_service_"]),
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div[class*="st-key-sc_surface_"]),
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > .st-key-sc_document_form) { background:white; }
.sc-card-icon { width:40px; height:40px; border-radius:12px; background:#edf3ff; color:#2d5bc5; display:grid; place-items:center; font-weight:750; font-size:1rem; margin-bottom:.8rem; }
.sc-service-description { color:#687890; min-height:54px; font-size:.9rem; margin-bottom:1rem; }
.sc-steps { display:flex; flex-wrap:wrap; gap:.7rem 1.5rem; padding:.7rem 0 1.2rem; color:#5e7089; font-size:.8rem; }
.sc-steps span { display:flex; align-items:center; gap:.5rem; }
.sc-steps b { display:grid; place-items:center; width:24px; height:24px; border-radius:8px; background:#e4edff; color:#2b5ac6; font-size:.72rem; }
[data-testid="stForm"], [data-testid="stVerticalBlockBorderWrapper"] > div { border-radius:16px !important; border-color:var(--sc-line) !important; }
[data-testid="stForm"] { background:white; padding:1.4rem !important; box-shadow:0 4px 20px #17386d04; }
[data-testid="stVerticalBlockBorderWrapper"]:not(:has([data-testid="stForm"])) > div[style*="border"] { background:white; }
[data-testid="stMetric"] { background:white; border:1px solid var(--sc-line); border-radius:14px; padding:1rem 1.15rem; }
[data-testid="stMetricValue"] { color:#204b9c; }
[data-testid="stTabs"] [data-baseweb="tab-list"] { gap:.5rem; background:#eaf0f8; padding:.35rem; border-radius:12px; margin-bottom:1rem; }
[data-testid="stTabs"] [data-baseweb="tab"] { border-radius:8px; padding:.45rem .9rem; height:auto; }
[data-testid="stTabs"] [aria-selected="true"] { background:white; color:#275bd6; box-shadow:0 2px 6px #17386d0a; }
[data-testid="stTabs"] [data-baseweb="tab-highlight"], [data-testid="stTabs"] [data-baseweb="tab-border"] { display:none; }
[data-testid="stButton"] button, [data-testid="stFormSubmitButton"] button, [data-testid="stDownloadButton"] button { border-radius:10px; min-height:42px; font-weight:600; transition:background .15s,border-color .15s; }
button[kind="primary"], button[kind="primaryFormSubmit"] { background:#275bd6 !important; border-color:#275bd6 !important; color:#fff !important; }
button[kind="primary"]:hover, button[kind="primaryFormSubmit"]:hover { background:#1d49b6 !important; border-color:#1d49b6 !important; }
button:focus-visible, a:focus-visible { outline:3px solid #92b6ff !important; outline-offset:3px; }
[data-testid="stExpander"] { background:white; border:1px solid var(--sc-line); border-radius:12px; }
[data-testid="stAlert"] { border-radius:12px; }
[data-testid="stDataFrame"], [data-testid="stTable"] { border-radius:12px; overflow:auto; }
[data-testid="stPageLink"] a { border-radius:10px; }
.sc-account { margin-top:.5rem; padding:.9rem; border-radius:12px; background:#fff9; border:1px solid #dbe4f1; }
.sc-account span { display:block; font-size:.68rem; color:#73839a; text-transform:uppercase; letter-spacing:.09em; }
.sc-account strong { display:block; font-size:.9rem; color:#213b60; margin:.2rem 0; }
.sc-account small { color:#657994; font-size:.75rem; }
.sc-login-copy { padding:1rem .5rem 1rem 0; }
.sc-login-copy h2 { font-size:1.7rem !important; margin-bottom:.8rem; }
.sc-login-copy p { color:#66758c; max-width:430px; }
.sc-login-feature { margin:1.2rem 0; padding-left:1rem; border-left:3px solid #9bb9f1; }
.sc-login-feature strong { display:block; font-size:.92rem; color:#29456d; }
.sc-login-feature span { color:#6b7a90; font-size:.84rem; }
@media(max-width:700px) {
 .sc-page-head { padding:1.15rem; border-radius:14px; }
 .sc-page-head h1 { font-size:1.65rem !important; }
 .sc-hero { padding:1.6rem 1.3rem; }
 [data-testid="stMainBlockContainer"], .main .block-container { padding:4rem 1rem 2.5rem; }
 .sc-service-description { min-height:0; }
 .sc-steps { gap:.5rem 1rem; }
}
@media(prefers-reduced-motion:reduce) { * { transition:none !important; } }
</style>
"""


def apply_theme():
    st.html(STYLES)


def page_header(title, description, section):
    st.html('<section class="sc-page-head"><div class="sc-eyebrow">' + escape(section)
            + '</div><h1>' + escape(title) + '</h1><p>' + escape(description) + '</p></section>')


def steps(*labels):
    st.html('<div class="sc-steps">' + ''.join('<span><b>' + str(i) + '</b>' + escape(label) + '</span>' for i, label in enumerate(labels, 1)) + '</div>')


def sidebar_navigation(user=None):
    with st.sidebar:
        st.html('<div class="sc-brand"><div class="sc-brand-mark">SC</div><div><strong>SmartCampus</strong><small>GLOBALCONNECT UNIVERSITY</small></div></div>')
        st.page_link('app.py', label='Overview', icon=':material/home:')
        if not user:
            return
        role = user['role']
        st.html('<div class="sc-nav-label">LEARNING SUPPORT</div>')
        st.page_link('pages/02_Campus_Assistant.py', label='Campus Assistant', icon=':material/chat_bubble_outline:')
        if role in ('staff', 'admin'):
            st.page_link('pages/01_early_warning.py', label='Academic Warning', icon=':material/monitoring:')
        st.html('<div class="sc-nav-label">FACILITIES</div>')
        st.page_link('pages/03_classroom_booking.py', label='Room Booking', icon=':material/meeting_room:')
        st.page_link('pages/04_fault_maintenance.py', label='Fault Reporting', icon=':material/build:')
        st.html('<div class="sc-nav-label">ADMINISTRATION</div>')
        st.page_link('pages/05_document_application.py', label='Document Application', icon=':material/description:')
        if role in ('staff', 'admin'):
            st.page_link('pages/06_document_review.py', label='Document Review', icon=':material/fact_check:')
        st.divider()
