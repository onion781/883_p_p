from html import escape
import streamlit as st

from core.auth import (
    ROLE_LABELS, ensure_seed_users, current_user, render_login_form, render_user_panel,
)
from core.database import init_db
from core.ui import apply_theme, sidebar_navigation

st.set_page_config(page_title="SmartCampus", page_icon=":material/school:", layout="wide")
apply_theme()
init_db()
ensure_seed_users()
user = current_user()

if user is None:
    sidebar_navigation()
    st.html('<section class="sc-hero"><div class="sc-eyebrow">GLOBALCONNECT UNIVERSITY</div><h1>Your campus, connected.</h1><p>One place for learning support, campus spaces and student services.</p></section>')
    introduction, login = st.columns([1.15, 1], gap="large")
    with introduction:
        st.html("""<div class="sc-login-copy"><h2>A simpler way through campus life.</h2><p>Find answers, organise your day and access the services you need.</p>
        <div class="sc-login-feature"><strong>Learn with support</strong><span>Course questions, study guidance and academic support.</span></div>
        <div class="sc-login-feature"><strong>Make space for your work</strong><span>Book a room or report an issue around campus.</span></div>
        <div class="sc-login-feature"><strong>Keep your requests together</strong><span>Apply for documents and follow their review status.</span></div></div>""")
    with login:
        with st.container(border=True, key="sc_surface_login"):
            render_login_form()
    st.stop()

render_user_panel()
name = escape(user['display_name'])
role = user['role']
st.html('<section class="sc-hero"><div class="sc-eyebrow">YOUR CAMPUS WORKSPACE</div><h1>Welcome back, ' + name + '.</h1><p>Get learning support, find a space and manage your campus requests.</p></section>')
st.html('<div class="sc-section"><h2>What would you like to do?</h2><p>Choose a service to get started.</p></div>')

services = [
    ("Learning support", "01", "Campus Assistant", "Ask course questions, explore your options and get study advice.", "pages/02_Campus_Assistant.py", ":material/chat_bubble_outline:"),
    ("Facilities", "02", "Room Booking", "Reserve a classroom, laboratory or meeting room for your next session.", "pages/03_classroom_booking.py", ":material/meeting_room:"),
    ("Administration", "03", "Document Application", "Request a transcript or certificate and follow your application.", "pages/05_document_application.py", ":material/description:"),
    ("Facilities", "04", "Fault Reporting", "Report broken equipment or a campus maintenance issue.", "pages/04_fault_maintenance.py", ":material/build:"),
]
if role in ('staff', 'admin'):
    services.extend([
        ("Learning support", "05", "Academic Warning", "Review academic indicators and assess students individually or in batches.", "pages/01_early_warning.py", ":material/monitoring:"),
        ("Administration", "06", "Document Review", "Review submitted applications and record decisions for students.", "pages/06_document_review.py", ":material/fact_check:"),
    ])
columns_per_row = 3 if len(services) == 6 else 2
for start in range(0, len(services), columns_per_row):
    for column, (section, number, title, description, page, icon) in zip(st.columns(columns_per_row, gap="medium"), services[start:start+columns_per_row]):
        with column, st.container(border=True, key="sc_service_" + number):
            st.html('<div class="sc-card-icon">' + number + '</div><div class="sc-eyebrow">' + escape(section) + '</div>')
            st.subheader(title)
            st.html('<div class="sc-service-description">' + escape(description) + '</div>')
            st.page_link(page, label="Open " + title, icon=icon, use_container_width=True)

st.caption("SmartCampus · GlobalConnect University · CSIT883 / Group G17")
