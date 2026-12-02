from pathlib import Path
import sqlite3
import re
from datetime import datetime
from contextlib import closing


ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DB_PATH = DATA_DIR / "smartcampus.db"


SCHEMA = """
CREATE TABLE IF NOT EXISTS academic_alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_ref TEXT NOT NULL,
    attendance_rate REAL NOT NULL,
    avg_score REAL NOT NULL,
    submission_rate REAL NOT NULL,
    total_clicks INTEGER NOT NULL,
    active_days INTEGER NOT NULL,
    quiz_clicks INTEGER NOT NULL,
    model_probability REAL NOT NULL,
    attendance_penalty REAL NOT NULL DEFAULT 0,
    risk_score REAL NOT NULL,
    risk_band TEXT NOT NULL CHECK (
        risk_band IN ('low', 'medium', 'high')
    ),
    recommendation TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    sources TEXT NOT NULL DEFAULT '',
    mode TEXT NOT NULL DEFAULT 'fallback' CHECK (
        mode IN ('ai', 'fallback')
    ),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS rooms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    building TEXT NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    equipment TEXT NOT NULL DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    room_id INTEGER NOT NULL,
    requester_name TEXT NOT NULL,
    requester_email TEXT NOT NULL,
    booking_date TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    purpose TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'confirmed' CHECK (
        status IN ('confirmed', 'cancelled')
    ),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (room_id) REFERENCES rooms(id)
);

CREATE TABLE IF NOT EXISTS fault_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reference TEXT NOT NULL UNIQUE,
    reporter_name TEXT NOT NULL,
    location TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'medium' CHECK (
        priority IN ('low', 'medium', 'high')
    ),
    status TEXT NOT NULL DEFAULT 'submitted' CHECK (
        status IN ('submitted', 'in_progress', 'resolved')
    ),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reference TEXT NOT NULL UNIQUE,
    applicant_name TEXT NOT NULL,
    student_ref TEXT NOT NULL,
    document_type TEXT NOT NULL CHECK (
        document_type IN (
            'transcript',
            'enrolment_certificate',
            'degree_certificate'
        )
    ),
    delivery_method TEXT NOT NULL CHECK (
        delivery_method IN ('digital', 'printed')
    ),
    email TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'submitted' CHECK (
        status IN (
            'submitted',
            'auto_approved',
            'needs_review',
            'issued',
            'rejected',
            'cancelled'
        )
    ),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS document_reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL UNIQUE,
    review_status TEXT NOT NULL CHECK (
        review_status IN ('auto_approved', 'needs_review', 'issued', 'rejected')
    ),
    review_reasons TEXT NOT NULL,
    reviewed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    issued_at TEXT,
    FOREIGN KEY (application_id) REFERENCES applications(id)
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (
        role IN ('student', 'staff', 'admin')
    ),
    display_name TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT OR IGNORE INTO rooms
    (code, name, building, capacity, equipment)
VALUES
    ('A101', 'A101 Lecture Room', 'Building A', 60, 'Projector'),
    ('A102', 'A102 Seminar Room', 'Building A', 30, 'Display screen'),
    ('B201', 'B201 Computer Lab', 'Building B', 45, 'Computers'),
    ('B202', 'B202 Classroom', 'Building B', 50, 'Projector'),
    ('C301', 'C301 Meeting Room', 'Building C', 20, 'Video conference'),
    ('C302', 'C302 Lecture Room', 'Building C', 80, 'Projector');
"""


def get_connection():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def migrate_document_statuses(connection):
    """Rebuild old CHECK constraints transactionally, preserving rows and columns."""
    allowed = {
        "applications": ("status", "'submitted', 'auto_approved', 'needs_review', 'issued', 'rejected', 'cancelled'"),
        "document_reviews": ("review_status", "'auto_approved', 'needs_review', 'issued', 'rejected'"),
    }
    connection.commit()
    connection.execute("PRAGMA foreign_keys = OFF")
    try:
        connection.execute("BEGIN IMMEDIATE")
        changes = []
        for table, (column, values) in allowed.items():
            sql = connection.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()[0]
            pattern = r"\b" + column + r"\s+IN\s*\([^)]*\)"
            match = re.search(pattern, sql, re.IGNORECASE)
            if not match:
                raise RuntimeError("Unrecognized document status constraint: " + table)
            if all(value in match.group() for value in values.split(", ")):
                continue
            changes.append((table, re.sub(pattern, column + " IN (" + values + ")", sql, count=1, flags=re.IGNORECASE)))
        if changes:
            if DB_PATH.exists():
                backup_dir = DATA_DIR / "backups"
                backup_dir.mkdir(parents=True, exist_ok=True)
                backup_path = backup_dir / ("smartcampus-before-document-status-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".db")
                # A separate read connection can back up the committed snapshot while
                # this connection holds the migration's write reservation.
                with closing(sqlite3.connect(DB_PATH)) as source, closing(sqlite3.connect(backup_path)) as target:
                    source.backup(target)
            for table, sql in changes:
                temp = table + "_status_migration"
                columns = [row[1] for row in connection.execute('PRAGMA table_info("' + table + '")')]
                quoted = ", ".join('"' + name.replace('"', '""') + '"' for name in columns)
                objects = connection.execute("SELECT sql FROM sqlite_master WHERE tbl_name=? AND type IN ('index','trigger') AND sql IS NOT NULL", (table,)).fetchall()
                sequence = connection.execute("SELECT seq FROM sqlite_sequence WHERE name=?", (table,)).fetchone()
                new_sql = re.sub(r"^(CREATE TABLE\s+)(?:IF NOT EXISTS\s+)?[\w\"`\[\]]+", lambda m: m.group(1) + temp, sql, count=1, flags=re.IGNORECASE)
                connection.execute(new_sql)
                connection.execute('INSERT INTO "' + temp + '" (' + quoted + ') SELECT ' + quoted + ' FROM "' + table + '"')
                connection.execute('DROP TABLE "' + table + '"')
                connection.execute('ALTER TABLE "' + temp + '" RENAME TO "' + table + '"')
                if sequence:
                    connection.execute("UPDATE sqlite_sequence SET seq=max(seq, ?) WHERE name=?", (sequence[0], table))
                for obj in objects:
                    connection.execute(obj[0])
            if connection.execute("PRAGMA foreign_key_check").fetchone():
                raise RuntimeError("Foreign-key check failed during document migration")
        # Shared setup means reviewers may open their page before any student does.
        columns = {row[1] for row in connection.execute("PRAGMA table_info(applications)")}
        if "remarks" not in columns:
            connection.execute("ALTER TABLE applications ADD COLUMN remarks TEXT")
        if "cancelled_at" not in columns:
            connection.execute("ALTER TABLE applications ADD COLUMN cancelled_at TIMESTAMP NULL")
        connection.execute("CREATE TABLE IF NOT EXISTS notifications (id INTEGER PRIMARY KEY AUTOINCREMENT, student_ref TEXT, message TEXT, is_read INTEGER DEFAULT 0, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.execute("PRAGMA foreign_keys = ON")


def save_document_review(application_id, target_status, note):
    if target_status not in {"issued", "rejected"}:
        raise ValueError("Invalid review decision")
    connection = get_connection()
    try:
        with connection:
            item = connection.execute("SELECT reference, student_ref, status FROM applications WHERE id=?", (application_id,)).fetchone()
            if item is None:
                raise ValueError("Application no longer exists")
            connection.execute("UPDATE applications SET status=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (target_status, application_id))
            connection.execute("""INSERT INTO document_reviews (application_id, review_status, review_reasons, issued_at)
                VALUES (?, ?, ?, CASE WHEN ?='issued' THEN CURRENT_TIMESTAMP ELSE NULL END)
                ON CONFLICT(application_id) DO UPDATE SET review_status=excluded.review_status,
                review_reasons=excluded.review_reasons, reviewed_at=CURRENT_TIMESTAMP, issued_at=excluded.issued_at""",
                (application_id, target_status, note.strip(), target_status))
            if target_status != item["status"]:
                message = "Application " + item["reference"] + " status updated to: " + target_status + ". Admin note: " + (note.strip() or "No admin note")
                connection.execute("INSERT INTO notifications (student_ref, message) VALUES (?, ?)", (item["student_ref"], message))
    finally:
        connection.close()


def init_db():
    connection = get_connection()
    try:
        connection.executescript(SCHEMA)
        connection.commit()
        migrate_document_statuses(connection)
    finally:
        connection.close()


if __name__ == "__main__":
    init_db()
    print(f"Database initialized: {DB_PATH}")