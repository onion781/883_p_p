import streamlit as st
import sqlite3
from pathlib import Path

from core.auth import require_roles
require_roles("staff", "admin")

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DB_PATH = DATA_DIR / "smartcampus.db"


def get_db_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def add_student_notification(student_ref: str, message: str):
    """给学生添加站内通知，复用 notifications 表"""
    conn = get_db_conn()
    conn.execute("INSERT INTO notifications (student_ref, message) VALUES (?, ?)", (student_ref, message))
    conn.commit()
    conn.close()


st.title("Document Review Admin Panel")
st.subheader("Administrative Service Subsystem — Staff Work Dashboard")

st.divider()

# ============顶部简易统计看板============
conn_stat = get_db_conn()
stat_all = conn_stat.execute("SELECT COUNT(*) total FROM applications").fetchone()
stat_pending = conn_stat.execute("""
SELECT COUNT(*) cnt FROM applications
WHERE status = 'auto_approved'
""").fetchone()
stat_issued = conn_stat.execute("SELECT COUNT(*) cnt FROM applications WHERE status='issued'").fetchone()
stat_rejected = conn_stat.execute("SELECT COUNT(*) cnt FROM applications WHERE status='rejected'").fetchone()
conn_stat.close()

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Applications", stat_all["total"])
col2.metric("Pending For Review", stat_pending["cnt"])
col3.metric("Documents Issued", stat_issued["cnt"])
col4.metric("Rejected Applications", stat_rejected["cnt"])

st.divider()

# ============筛选与搜索============
col_a, col_b = st.columns(2)
status_filter = col_a.selectbox("Filter by application status", [
    "All",
    "auto_approved",
    "issued",
    "rejected"
])
search_ref = col_b.text_input("Search by Reference ID", placeholder="e.g. APP-XXXXXXX")

# 查询数据
conn = get_db_conn()
base_sql = '''
SELECT a.*, r.review_reasons, r.review_status, r.reviewed_at
FROM applications a
LEFT JOIN document_reviews r ON a.id = r.application_id
'''
where_parts = []
params = []

if status_filter != "All":
    where_parts.append("a.status = ?")
    params.append(status_filter)
if search_ref.strip():
    where_parts.append("a.reference LIKE ?")
    params.append(f"%{search_ref.strip()}%")

if where_parts:
    final_sql = base_sql + " WHERE " + " AND ".join(where_parts) + " ORDER BY a.created_at DESC"
else:
    final_sql = base_sql + " ORDER BY a.created_at DESC"

all_records = conn.execute(final_sql, params).fetchall()
conn.close()


doc_map_display = {
    "transcript": "Academic Transcript",
    "enrolment_certificate": "Enrolment Certificate",
    "degree_certificate": "Degree Certificate"
}

status_cn = {
    "auto_approved": "Auto‑approved, pending manual review",
    "issued": "Approve and Release Document",
    "rejected": "Deny Application"
}


if not all_records:
    st.info("No matching application records. Please adjust filter or search keyword.")
else:
    for idx, item in enumerate(all_records):
        with st.container(border=True):
            st.markdown(f"""
**Reference ID**: {item['reference']}
**Applicant Name**: {item['applicant_name']}｜Student Ref: {item['student_ref']}
**Contact Email**: {item['email']}
**Document Type**: {doc_map_display[item['document_type']]}
**Delivery Method**: {"Digital" if item["delivery_method"]=="digital" else "Printed"}
**Current Status**: {status_cn[item['status']]}
**Student Remarks**: {item['remarks'] if item['remarks'] else "No special remarks"}
**Previous Review Note**: {item['review_reasons'] or 'None'}
**Submitted At**: {item['created_at']}
""")
            unique_key = f"rad_{item['id']}_{idx}"
            new_status = st.radio(
                "Admin Review Operation",
                options=[
                    "issued (Approve and Release Document)",
                    "rejected (Deny Application)"
                ],
                key=unique_key
            )
            admin_note = st.text_area("Admin Review Note (Optional)", key=f"note_{item['id']}_{idx}", height=80)

            if st.button("💾 Save Review Decision", key=f"btn_{item['id']}_{idx}"):
                if new_status.startswith("issued"):
                    target_status = "issued"
                else:
                    target_status = "rejected"

                conn2 = get_db_conn()
                conn2.execute('''
                UPDATE applications SET status=?, updated_at=CURRENT_TIMESTAMP WHERE id=?
                ''', (target_status, item["id"]))

                conn2.execute('''
                INSERT OR REPLACE INTO document_reviews (application_id, review_status, review_reasons)
                VALUES (?,?,?)
                ''', (item["id"], target_status, admin_note.strip()))

                conn2.commit()
                conn2.close()

                if target_status != item["status"]:
                    note_msg = admin_note.strip() if admin_note.strip() else "No admin note"
                    msg_text = f"Application {item['reference']} status updated to: {status_cn[target_status]}. Admin note: {note_msg}"
                    add_student_notification(item["student_ref"], msg_text)

                st.success(f"Successfully saved review for {item['reference']}!")
                st.rerun()

