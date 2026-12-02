-- ====================== 数据库迁移脚本 ======================
-- 作用：更新两张表的CHECK约束，支持 rejected / issued 状态
-- 执行方式：sqlite3 smartcampus.db ".read db_migrate.sql"

-- 1. 更新 applications 申请表，增加 rejected 合法状态
ALTER TABLE applications RENAME TO applications_old;

CREATE TABLE applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reference TEXT,
    applicant_name TEXT,
    student_ref TEXT,
    document_type TEXT,
    delivery_method TEXT,
    email TEXT,
    remarks TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    status TEXT CHECK( status IN ( 'submitted', 'auto_approved', 'needs_review', 'issued', 'rejected' ) )
);

INSERT INTO applications
SELECT * FROM applications_old;

DROP TABLE applications_old;

-- 2. 更新 document_reviews 审核记录表，增加 issued、rejected
ALTER TABLE document_reviews RENAME TO document_reviews_old;

CREATE TABLE document_reviews (
    application_id INTEGER PRIMARY KEY,
    review_status TEXT CHECK( review_status IN ('auto_approved','needs_review','issued','rejected') ),
    review_reasons TEXT,
    FOREIGN KEY(application_id) REFERENCES applications(id)
);

INSERT INTO document_reviews
SELECT * FROM document_reviews_old;

DROP TABLE document_reviews_old;

-- 可选：回收数据库空闲空间
VACUUM;
