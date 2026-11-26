
import os
import sqlite3
from pathlib import Path


# ==========================================
# DATABASE CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent

if os.getenv("VERCEL") == "1":
    DATABASE_NAME = "/tmp/questions.db"
else:
    DATABASE_NAME = str(PROJECT_DIR / "questions.db")


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_connection():

    conn = sqlite3.connect(DATABASE_NAME)
    conn.row_factory = sqlite3.Row

    return conn


# ==========================================
# CREATE DATABASE TABLE
# ==========================================

def create_table():

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question TEXT NOT NULL UNIQUE,
                category TEXT,
                source TEXT,
                source_url TEXT,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                image_path TEXT,
                bill_pdf_path TEXT,
                ai_summary TEXT,
                ai_draft TEXT,
                ai_processed_at TIMESTAMP
            )
        """)

        columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(questions)"
            ).fetchall()
        }

        migrations = {
            "image_path": "TEXT",
            "bill_pdf_path": "TEXT",
            "source_url": "TEXT",
            "collected_at": "TIMESTAMP",
            "ai_summary": "TEXT",
            "ai_draft": "TEXT",
            "ai_processed_at": "TIMESTAMP"
        }

        for column, column_type in migrations.items():

            if column not in columns:

                conn.execute(
                    f"ALTER TABLE questions ADD COLUMN {column} {column_type}"
                )

        conn.execute("""
            UPDATE questions
            SET collected_at = CURRENT_TIMESTAMP
            WHERE collected_at IS NULL
        """)


# ==========================================
# ADD QUESTION
# ==========================================

def add_question(
    question,
    category,
    source,
    image_path=None,
    bill_pdf_path=None,
    source_url=None
):

    with get_connection() as conn:

        cursor = conn.execute("""
            INSERT OR IGNORE INTO questions
            (
                question,
                category,
                source,
                image_path,
                bill_pdf_path,
                source_url
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            question.strip(),
            category,
            source,
            image_path,
            bill_pdf_path,
            source_url
        ))

        return cursor.lastrowid if cursor.rowcount else None


# ==========================================
# GET ALL QUESTIONS
# ==========================================

def get_all_questions():

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT * FROM questions
            ORDER BY created_at DESC
        """).fetchall()

        return [dict(row) for row in rows]


# ==========================================
# UPDATE QUESTION STATUS
# ==========================================

def update_question_status(question_id, status):

    allowed_statuses = [
        "pending",
        "approved",
        "rejected"
    ]

    if status not in allowed_statuses:
        raise ValueError("Invalid question status")

    with get_connection() as conn:

        conn.execute("""
            UPDATE questions
            SET status = ?
            WHERE id = ?
        """, (status, question_id))


# ==========================================
# UPDATE AI PROCESSING DATA
# ==========================================

def update_question_ai_data(
    question_id,
    category,
    ai_summary,
    ai_draft
):

    with get_connection() as conn:

        conn.execute("""
            UPDATE questions
            SET
                category = ?,
                ai_summary = ?,
                ai_draft = ?,
                ai_processed_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (
            category,
            ai_summary,
            ai_draft,
            question_id
        ))
