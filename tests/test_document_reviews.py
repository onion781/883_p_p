import sqlite3
import pytest
from core import database as db


@pytest.fixture
def legacy_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "smartcampus.db")
    old = db.SCHEMA.replace("'issued',\n            'rejected',\n            'cancelled'", "'issued'").replace("'auto_approved', 'needs_review', 'issued', 'rejected'", "'auto_approved', 'needs_review'")
    with db.get_connection() as conn:
        conn.executescript(old)
        conn.execute("ALTER TABLE applications ADD COLUMN remarks TEXT")
        conn.execute("INSERT INTO applications (reference, applicant_name, student_ref, document_type, delivery_method, email, status, remarks) VALUES ('APP-TEST', 'Demo', 'stu_001', 'transcript', 'digital', 'demo@university.edu', 'auto_approved', 'Keep this')")
        conn.execute("INSERT INTO document_reviews (application_id, review_status, review_reasons) VALUES (1, 'auto_approved', 'Original note')")
        conn.execute("CREATE INDEX test_reference_index ON applications(student_ref)")
    return tmp_path


def test_old_database_migrates_without_losing_records(legacy_db):
    db.init_db()
    db.init_db()
    with db.get_connection() as conn:
        assert conn.execute("SELECT remarks FROM applications WHERE id=1").fetchone()[0] == "Keep this"
        assert conn.execute("SELECT review_reasons FROM document_reviews").fetchone()[0] == "Original note"
        assert conn.execute("SELECT name FROM sqlite_master WHERE name='test_reference_index'").fetchone()
        assert not conn.execute("PRAGMA foreign_key_check").fetchall()
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE applications SET status='invalid'")
    assert len(list((legacy_db / "backups").glob("*.db"))) == 1


@pytest.mark.parametrize("decision", ["issued", "rejected"])
def test_decisions_update_application_review_and_notification(legacy_db, decision):
    db.init_db()
    db.save_document_review(1, decision, "Reviewed")
    with db.get_connection() as conn:
        assert conn.execute("SELECT status FROM applications").fetchone()[0] == decision
        review = conn.execute("SELECT * FROM document_reviews").fetchone()
        assert review["id"] == 1 and review["review_status"] == decision
        assert bool(review["issued_at"]) == (decision == "issued")
        assert conn.execute("SELECT count(*) FROM notifications").fetchone()[0] == 1


def test_failure_rolls_back_all_review_changes(legacy_db):
    db.init_db()
    with db.get_connection() as conn:
        conn.execute("CREATE TRIGGER reject_notice BEFORE INSERT ON notifications BEGIN SELECT RAISE(ABORT, 'test failure'); END")
    with pytest.raises(sqlite3.IntegrityError):
        db.save_document_review(1, "issued", "Changed")
    with db.get_connection() as conn:
        assert conn.execute("SELECT status FROM applications").fetchone()[0] == "auto_approved"
        assert conn.execute("SELECT review_reasons FROM document_reviews").fetchone()[0] == "Original note"


def test_fresh_database_accepts_both_decisions(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "fresh.db")
    db.init_db()
    with db.get_connection() as conn:
        assert "rejected" in conn.execute("SELECT sql FROM sqlite_master WHERE name='document_reviews'").fetchone()[0]
        assert "remarks" in {row[1] for row in conn.execute("PRAGMA table_info(applications)")}
        assert conn.execute("SELECT name FROM sqlite_master WHERE name='notifications'").fetchone()
