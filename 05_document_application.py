import streamlit as st
import sqlite3
from pathlib import Path
import uuid
from email_validator import validate_email, EmailNotValidError

from core.auth import require_login
require_login()

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DB_PATH = DATA_DIR / "smartcampus.db"


def get_db_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_extra_tables():
    conn = get_db_conn()
    try:
        conn.execute("ALTER TABLE applications ADD COLUMN remarks TEXT")
    except sqlite3.OperationalError:
        pass
    try:
        conn.execute("ALTER TABLE applications ADD COLUMN cancelled_at TIMESTAMP NULL")
    except sqlite3.OperationalError:
        pass
    # 创建通知表
    conn.execute('''
    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_ref TEXT,
        message TEXT,
        is_read INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    conn.commit()
    conn.close()

init_extra_tables()
# =============================================================


def auto_check(document_type, applicant_name, email):
    errors = []
    allow_docs = ["transcript", "enrolment_certificate", "degree_certificate"]
    if document_type not in allow_docs:
        errors.append("Invalid document type")
    if len(applicant_name.strip()) < 2:
        errors.append("Applicant name cannot be empty")

    # RFC标准邮箱格式校验；check_deliverability=False 不做DNS网络查询，避免页面卡顿
    try:
        validate_email(email.strip(), check_deliverability=False)
    except EmailNotValidError as e:
        errors.append(f"Email format is invalid: {str(e)}")

    if len(errors) == 0:
        return True, "Auto‑check passed, waiting for administrator review"
    else:
        return False, "; ".join(errors)


def add_notification(student_ref: str, msg: str):
    """新增站内通知"""
    conn = get_db_conn()
    conn.execute("INSERT INTO notifications (student_ref, message) VALUES (?, ?)", (student_ref, msg))
    conn.commit()
    conn.close()


# ----------------页面主体----------------
st.title("Unified Document Application")
st.subheader("Administrative Service Module")

student_ref = st.session_state.get("student_ref", "stu_001")
applicant_name_default = st.session_state.get("user_fullname", "Demo Student")
email_default = st.session_state.get("user_email", "demo@university.edu")

# ========== 顶部：未读通知角标 ==========
conn_notify = get_db_conn()
unread_count = conn_notify.execute("SELECT count(*) cnt FROM notifications WHERE student_ref=? AND is_read=0",
                                   (student_ref,)).fetchone()["cnt"]
notify_rows = conn_notify.execute("SELECT * FROM notifications WHERE student_ref=? ORDER BY created_at DESC LIMIT 5",
                                  (student_ref,)).fetchall()
conn_notify.close()

with st.expander(f"🔔 Notifications (Unread: {unread_count})"):
    if not notify_rows:
        st.info("No notifications")
    else:
        for n in notify_rows:
            st.markdown(f"- {n['created_at']}: {n['message']}")
        if st.button("Mark all as read"):
            conn_m = get_db_conn()
            conn_m.execute("UPDATE notifications SET is_read=1 WHERE student_ref=?", (student_ref,))
            conn_m.commit()
            conn_m.close()
            st.rerun()

st.divider()

st.markdown("### 📝 Create New Application")

doc_map_display = {
    "transcript": "Academic Transcript",
    "enrolment_certificate": "Enrolment Certificate",
    "degree_certificate": "Degree Certificate"
}
show_list = list(doc_map_display.values())
select_show = st.selectbox("Select Document Type", show_list)
reverse_map = {v: k for k, v in doc_map_display.items()}
document_type = reverse_map[select_show]

delivery_method = st.radio("Delivery Method", ["digital", "printed"],
                           format_func=lambda x: "Digital" if x == "digital" else "Printed")
applicant_name = st.text_input("Applicant Name", value=applicant_name_default)
email = st.text_input("Contact Email", value=email_default)
remarks = st.text_area("Additional Remarks (Special requirements)", placeholder="Optional, enter your special request...")


if st.button("Submit Application"):
    ok, msg = auto_check(document_type, applicant_name, email)
    ref_id = f"APP-{uuid.uuid4().hex[:8].upper()}"

    conn = get_db_conn()
    if ok:
        app_status = "auto_approved"
        cur = conn.execute('''
        INSERT INTO applications
        (reference,applicant_name,student_ref,document_type,delivery_method,email,remarks,status)
        VALUES (?,?,?,?,?,?,?,?)
        ''', (ref_id, applicant_name, student_ref, document_type, delivery_method, email, remarks, app_status))
        app_id = cur.lastrowid
        conn.execute('''
        INSERT INTO document_reviews (application_id,review_status,review_reasons)
        VALUES (?,?,?)
        ''', (app_id, "auto_approved", msg))
        conn.commit()
        st.success(f"{msg}. Application Reference: {ref_id}")
        add_notification(student_ref, f"Your application {ref_id} has passed auto‑check, waiting admin review.")
    else:
        app_status = "needs_review"
        cur = conn.execute('''
        INSERT INTO applications
        (reference,applicant_name,student_ref,document_type,delivery_method,email,remarks,status)
        VALUES (?,?,?,?,?,?,?,?)
        ''', (ref_id, applicant_name, student_ref, document_type, delivery_method, email, remarks, app_status))
        app_id = cur.lastrowid
        conn.execute('''
        INSERT INTO document_reviews (application_id,review_status,review_reasons)
        VALUES (?,?,?)
        ''', (app_id, "needs_review", msg))
        conn.commit()
        st.error(f"Auto‑check failed: {msg}. Manual administrator review required. Application Reference: {ref_id}")
        add_notification(student_ref, f"Application {ref_id} submitted, requires manual administrator review.")
    conn.close()


st.divider()
st.markdown("### 📋 My Application Records")

# --------筛选器--------
status_options = ["All", "Submitted", "Auto‑approved, pending manual review", "Pending manual review", "Document issued", "Application cancelled by applicant"]
filter_status = st.selectbox("Filter by Status", status_options)

conn = get_db_conn()
all_rows = conn.execute("SELECT * FROM applications WHERE student_ref=? ORDER BY created_at DESC", (student_ref,)).fetchall()
conn.close()

status_cn = {
    "submitted": "Submitted",
    "auto_approved": "Auto‑approved, pending manual review",
    "needs_review": "Pending manual review",
    "issued": "Document issued",
    "cancelled": "Application cancelled by applicant"
}

# 过滤
display_rows = []
for r in all_rows:
    s_text = status_cn[r["status"]]
    if filter_status == "All" or filter_status == s_text:
        display_rows.append(r)

if not display_rows:
    st.info("No application records match your filter")
else:
    for r in display_rows:
        st.write(f"**Reference ID**: {r['reference']}")
        st.write(f"Document Type: {doc_map_display[r['document_type']]}")
        st.write(f"Delivery: {'Digital' if r['delivery_method']=='digital' else 'Printed'}")
        st.write(f"Status: {status_cn[r['status']]}")
        st.write(f"Submitted At: {r['created_at']}")
        if r["remarks"]:
            st.write(f"Remarks: {r['remarks']}")


        # 模拟电子证书下载：digital投递并且状态issued
        if r["status"] == "issued" and r["delivery_method"] == "digital":
            mock_file_bytes = b"-----SIMULATED OFFICIAL DOCUMENT CONTENT-----"
            st.download_button(
                label="📥 Download Simulated Digital Document",
                data=mock_file_bytes,
                file_name=f"{r['reference']}_document.txt",
                mime="text/plain",
                key=f"dl_{r['reference']}"
            )
        st.divider()
