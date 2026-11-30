from core.campus_qa import DOCUMENT_CLARIFICATION, DOCUMENT_CHOICES
import json
from uuid import uuid4

import streamlit as st

from core.campus_qa import (
    answer_question, delete_conversation, get_api_key, init_chat_sessions, list_sessions, load_messages, save_turn,
)
from core.database import init_db

from core.auth import require_login
user = require_login()
username = user["username"]

SESSION_KEY = "campus_qa_session_id"
PENDING_KEY = "campus_qa_pending_question"
WELCOME_INPUT = "campus_qa_welcome_input"
CHAT_INPUT = "campus_qa_chat_input"
STARTERS = (
    ("Course information", "Explore the demo course catalogue.", "What is the assessment for GCU101?"),
    ("Enrolment", "Find out how to confirm your place.", "How do I know if my enrolment was successful?"),
    ("Learning resources", "Find course materials and recordings.", "Where can I find lecture recordings?"),
    ("Room booking", "Plan a study session or meeting.", "How do I book a classroom?"),
    ("Report a fault", "Get help with a maintenance issue.", "How do I report broken equipment?"),
    ("Documents", "Find application steps and status.", "How do I apply for a transcript?"),
    ("Study advice", "Build a revision strategy.", "How can I prepare for an exam?"),
    ("Plan your week", "Balance tasks and deadlines.", "I have three deadlines this week. How should I plan?"),
    ("Academic writing", "Plan and develop your ideas.", "How do I structure an essay?"),
    ("Course options", "Check prerequisites for your next course.", "I have completed GCU101. I am interested in data analysis. Which courses can I take next?"),
)

PAGE_STYLES = """
<style>
  .st-key-campus_qa_welcome, .st-key-campus_qa_header,
  .st-key-campus_qa_messages {
    max-width: 960px;
    margin-inline: auto;
  }
  .campus-qa-hero {
    color: #172e54;
    padding: clamp(1.5rem, 5vw, 4rem) 1rem 1.5rem;
    text-align: center;
  }
  .campus-qa-mark {
    display: grid;
    place-items: center;
    width: 58px;
    height: 58px;
    margin: 0 auto 1.5rem;
    border-radius: 18px;
    background: #e8efff;
    color: #2859c5;
    font-size: 28px;
  }
  .campus-qa-hero h1 {
    color: #172e54;
    font-size: clamp(2rem, 4vw, 3.3rem);
    font-weight: 650;
    line-height: 1.15;
    letter-spacing: -.035em;
    padding: .6rem 0;
  }
  .campus-qa-hero p {
    color: #52627a;
    margin: .5rem auto;
    max-width: 35rem;
    line-height: 1.7;
  }
  .campus-qa-eyebrow {
    color: #52627a;
    font-size: .8rem;
    letter-spacing: .08em;
  }
  .st-key-campus_qa_welcome [data-testid="stChatInput"],
  [data-testid="stBottom"]:has(.st-key-campus_qa_chat_input) [data-testid="stChatInput"] {
    border: 1px solid #b9cae8;
    border-radius: 18px;
    background: #f8faff;
    box-shadow: 0 8px 28px #234c8a0d;
  }
  .st-key-campus_qa_welcome [data-testid="stChatInput"]:focus-within,
  .st-key-campus_qa_chat_input [data-testid="stChatInput"]:focus-within {
    border-color: #3263d6;
    box-shadow: 0 0 0 3px #3263d61a;
  }
  .st-key-campus_qa_welcome [data-testid="stVerticalBlockBorderWrapper"] > div {
    border-color: #dce5f2 !important;
    border-radius: 18px !important;
  }
  .st-key-campus_qa_welcome button,
  .st-key-campus_qa_history button,
  .st-key-campus_qa_header button {
    border: 1px solid #dce5f2;
    border-radius: 12px;
    color: #244a8f;
    background: #f8faff;
    transition: background .15s, border-color .15s;
  }
  .st-key-campus_qa_welcome button:hover,
  .st-key-campus_qa_history button:hover,
  .st-key-campus_qa_header button:hover {
    border-color: #9ab5e6;
    background: #eaf1ff;
  }
  .st-key-campus_qa_header h1 {
    font-size: clamp(1.5rem, 3vw, 2rem);
    letter-spacing: -.025em;
    padding-top: 0;
  }
  .st-key-campus_qa_messages [data-testid="stChatMessage"] {
    background: #f5f8fd;
    border: 1px solid #e6edf6;
    border-radius: 18px;
    padding: 1.2rem;
    margin-bottom: 1rem;
  }
  .st-key-campus_qa_messages [data-testid="stChatMessage"]:has(
    [data-testid="stChatMessageAvatarUser"]
  ) {
    background: #eaf1ff;
    border-color: #d8e5ff;
    margin-left: clamp(0px, 6vw, 80px);
  }
  .st-key-campus_qa_messages [data-testid="stChatMessageContent"] p,
  .st-key-campus_qa_messages [data-testid="stChatMessageContent"] li {
    line-height: 1.75;
  }
  .st-key-campus_qa_messages [data-testid="stExpander"] {
    border: 1px solid #dce5f2;
    border-radius: 12px;
    background: transparent;
  }
  .st-key-campus_qa_messages [data-testid="stVerticalBlockBorderWrapper"]:has(
    [data-testid="stPageLink"]
  ) > div {
    background: #edf4ff;
    border-color: #b8cdee !important;
    border-radius: 14px !important;
  }
  .st-key-campus_qa_messages [data-testid="stPageLink"] a {
    display: flex;
    justify-content: center;
    padding: .85rem 1.1rem;
    min-height: 48px;
    border: 1px solid #2455bf;
    border-radius: 10px;
    background: #2455bf;
    color: #fff !important;
    font-weight: 650;
    text-decoration: none;
    transition: background .15s;
  }
  .st-key-campus_qa_messages [data-testid="stPageLink"] a p,
  .st-key-campus_qa_messages [data-testid="stPageLink"] a span {
    color: #fff !important;
  }
  .st-key-campus_qa_messages [data-testid="stPageLink"] a:hover {
    background: #183f94;
    border-color: #183f94;
  }
  .st-key-campus_qa_messages [data-testid="stPageLink"] a:focus-visible {
    outline: 3px solid #6396ec;
    outline-offset: 3px;
  }
  .st-key-campus_qa_history button { text-align: left; }
  @media (prefers-color-scheme: dark) {
    .st-key-campus_qa_messages [data-testid="stChatMessage"],
    .st-key-campus_qa_messages [data-testid="stChatMessage"]:has(
      [data-testid="stChatMessageAvatarUser"]
    ) { background: transparent; }
  }
  @media (max-width: 640px) {
    .campus-qa-hero { padding-top: 1rem; }
    .st-key-campus_qa_messages [data-testid="stChatMessage"] { padding: .8rem; }
  }
</style>
"""

WELCOME = """
<section class="campus-qa-hero" aria-labelledby="campus-qa-welcome-title">
  <div class="campus-qa-mark" aria-hidden="true">✦</div>
  <div class="campus-qa-eyebrow">GLOBALCONNECT UNIVERSITY</div>
  <h1 id="campus-qa-welcome-title">Your campus. Your questions.</h1>
  <p>Explore courses, plan your studies and find your way around campus services.</p>
</section>
"""


def queue_question(question):
    question = question.strip()
    if question:
        st.session_state[PENDING_KEY] = question


def submit_input(widget_key):
    queue_question(st.session_state.get(widget_key) or "")


def start_new_chat():
    st.session_state[SESSION_KEY] = uuid4().hex
    st.session_state.pop(PENDING_KEY, None)
    st.session_state.pop("campus_qa_notice", None)
    st.session_state.pop("campus_qa_delete_target", None)


def open_chat(session_id):
    st.session_state[SESSION_KEY] = session_id
    st.session_state.pop(PENDING_KEY, None)
    st.session_state.pop("campus_qa_notice", None)
    st.session_state.pop("campus_qa_delete_target", None)


def show_message(role, content, sources="", mode="fallback", notice=""):
    with st.chat_message(role):
        if role == "assistant":
            st.caption("DeepSeek response" if mode == "ai" else "Local response")
        if notice:
            st.warning(notice + " Using the local knowledge base for this response.")
        comparison_refs = sources
        if isinstance(sources, str):
            try:
                comparison_refs = json.loads(sources)["references"]
            except (ValueError, KeyError, TypeError):
                comparison_refs = []
        comparison = comparison_refs[0].get("course_comparison") if comparison_refs and isinstance(comparison_refs, list) else None
        if comparison:
            st.markdown("**Compare demo courses**")
            st.table({row["Course"]: {key: value for key, value in row.items() if key != "Course"} for row in comparison})
            st.caption("Fictional GCU demo data. Official availability and enrolment approval are not checked.")
        else:
            st.write(content)
        if sources:
            references = sources
            if isinstance(sources, str):
                try:
                    references = json.loads(sources)["references"]
                except (ValueError, KeyError, TypeError):
                    st.caption("Reference materials: " + sources.replace("、", ", "))
                    references = []
            if references:
                with st.expander("View reference materials"):
                    st.caption("Reference material saved with this answer. GCU course data is fictional. General study guidance provides learning suggestions.")
                    for reference in references:
                        st.markdown(f"**{reference['title']}**")
                        st.caption(reference["topic"])
                        st.write(reference["content"])
                prerequisite_check = references[0].get("prerequisite_check")
                if prerequisite_check:
                    with st.expander("Why these course options?", expanded=True):
                        completed = prerequisite_check["completed_courses"]
                        st.caption(
                            "Your reported completed courses: " + (", ".join(completed) or "None")
                        )
                        interests = prerequisite_check.get("interest_areas", [])
                        if interests:
                            st.caption("Selected interests: " + ", ".join(interests))
                        for check in prerequisite_check["checks"]:
                            relation = (
                                check["Required courses"] + " → " + check["Course"]
                                + " · " + check["Result"]
                            )
                            if check["Result"] == "Prerequisites met":
                                st.success(relation)
                            elif check["Result"] == "Already completed":
                                st.info(relation)
                            else:
                                st.warning(relation)
                        st.caption(
                            "Other listed options have no demo prerequisites. "
                            "This snapshot uses self-reported completion and fictional GCU rules."
                        )
                service_pages = {
                    "pages/03_classroom_booking.py": ("Open Room Booking", "Choose a room and time, then submit your booking."),
                    "pages/04_fault_maintenance.py": ("Open Fault Reporting", "Describe the issue and submit a maintenance report."),
                    "pages/05_document_application.py": ("Open Document Application", "Choose a document and submit or check an application."),
                }
                linked_pages = set()
                for reference in references:
                    page = reference.get("page")
                    if page in service_pages and page not in linked_pages:
                        label, description = service_pages[page]
                        with st.container(border=True):
                            st.markdown("**Continue to the service page**")
                            st.caption(description)
                            st.page_link(
                                page,
                                label=label,
                                icon=":material/arrow_forward:",
                                use_container_width=True,
                            )
                        linked_pages.add(page)



def show_welcome(mode_label):
    with st.container(key="campus_qa_welcome"):
        st.html(WELCOME)
        st.chat_input(
            "Ask a campus question",
            key=WELCOME_INPUT,
            max_chars=500,
            on_submit=submit_input,
            args=(WELCOME_INPUT,),
        )
        st.caption(f"{mode_label} · Fictional GCU demonstration data")
        st.markdown("**Try asking**")
        featured = (STARTERS[9], STARTERS[6], STARTERS[3])
        for column, (title, description, question) in zip(st.columns(3), featured):
            with column:
                with st.container(border=True):
                    st.markdown(f"**{title}**")
                    st.button(question, on_click=queue_question, args=(question,), use_container_width=True)
        with st.expander("More example questions"):
            for title, description, question in STARTERS:
                if (title, description, question) in featured:
                    continue
                st.button(question, on_click=queue_question, args=(question,), use_container_width=True)


def show_chat(mode_label, session_id, messages, question, api_key):
    with st.container(key="campus_qa_header"):
        title, actions = st.columns([3, 2])
        with title:
            st.title("Campus Assistant")
            st.caption(f"{mode_label} · GCU demonstration data")
        with actions:
            st.button("New chat", on_click=start_new_chat, use_container_width=True)
            if messages and st.button("Delete conversation", use_container_width=True):
                st.session_state["campus_qa_delete_target"] = session_id
        st.divider()

    if st.session_state.get("campus_qa_delete_target") == session_id:
        st.warning("Delete this conversation and its saved reference materials? This cannot be undone.")
        confirm, cancel = st.columns(2)
        with confirm:
            if st.button("Confirm deletion", type="primary"):
                delete_conversation(session_id, username)
                start_new_chat()
                st.rerun()
        with cancel:
            if st.button("Cancel"):
                st.session_state.pop("campus_qa_delete_target", None)
                st.rerun()

    notice = st.session_state.pop("campus_qa_notice", "")
    if notice:
        st.warning(notice + " Using the local knowledge base for this response.")
    with st.container(key="campus_qa_messages"):
        for row in messages:
            show_message(row["role"], row["content"], row["sources"], row["mode"])

    if messages and messages[-1]["role"] == "assistant":
        try:
            saved_references = json.loads(messages[-1]["sources"])["references"]
        except (ValueError, KeyError, TypeError):
            saved_references = []
        if messages[-1]["content"] == DOCUMENT_CLARIFICATION and not question:
            st.markdown("**Choose the document you need**")
            for column, (label, prompt) in zip(st.columns(3), DOCUMENT_CHOICES):
                with column:
                    st.button(
                        label,
                        key="campus_qa_document_" + label,
                        on_click=queue_question,
                        args=(prompt,),
                        use_container_width=True,
                    )
        course_options = saved_references[0].get("course_options", []) if saved_references else []
        if course_options:
            with st.container(border=True):
                st.markdown("**Explore your course options**")
                course = st.selectbox(
                    "Choose a course to explore",
                    course_options,
                    key="campus_qa_course_option_" + session_id,
                )
                details, enrolment = st.columns(2)
                with details:
                    st.button(
                        "View " + course + " details",
                        on_click=queue_question,
                        args=("Tell me about " + course + ", including its prerequisites and assessment.",),
                        use_container_width=True,
                    )
                with enrolment:
                    st.button(
                        "How to enrol",
                        on_click=queue_question,
                        args=("How do I enrol in a course?",),
                        use_container_width=True,
                    )

    if question:
        show_message("user", question)
        with st.spinner("Looking up campus information…"):
            answer, mode, sources, notice = answer_question(question, messages, api_key, include_reference_details=True)
            save_turn(session_id, question, answer, sources, mode, username=username)
        if notice:
            st.session_state["campus_qa_notice"] = notice
        st.rerun()

    st.chat_input(
        "Ask a follow-up question",
        key=CHAT_INPUT,
        max_chars=500,
        on_submit=submit_input,
        args=(CHAT_INPUT,),
    )


init_db()
init_chat_sessions()
if st.session_state.get("campus_qa_account") != username:
    start_new_chat()
    st.session_state["campus_qa_account"] = username

sessions = list_sessions(username)
with st.sidebar, st.container(key="campus_qa_history"):
    st.subheader("Your conversations")
    st.button("Start a new chat", on_click=start_new_chat, use_container_width=True)
    if not sessions:
        st.caption("Your saved conversations will appear here.")
    for saved in sessions:
        st.button(
            saved["title"],
            key="campus_qa_history_" + saved["session_id"],
            help="Last updated " + saved["updated_at"] + " UTC",
            on_click=open_chat,
            args=(saved["session_id"],),
            use_container_width=True,
        )

session_id = st.session_state[SESSION_KEY]
messages = load_messages(session_id, username=username)
question = st.session_state.pop(PENDING_KEY, "")
api_key = get_api_key()
mode_label = "DeepSeek mode" if api_key else "Local mode"
st.html(PAGE_STYLES)

if messages or question:
    show_chat(mode_label, session_id, messages, question, api_key)
else:
    show_welcome(mode_label)
