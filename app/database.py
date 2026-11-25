
import sqlite3

DATABASE_NAME = "questions.db"


def get_connection():
    conn = sqlite3.connect(DATABASE_NAME)
    conn.row_factory = sqlite3.Row
    return conn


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


def get_all_questions():

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT * FROM questions
            ORDER BY created_at DESC
        """).fetchall()

        return [dict(row) for row in rows]


def update_question_status(question_id, status):

    allowed_statuses = ["pending", "approved", "rejected"]

    if status not in allowed_statuses:
        raise ValueError("Invalid question status")

    with get_connection() as conn:

        conn.execute("""
            UPDATE questions
            SET status = ?
            WHERE id = ?
        """, (status, question_id))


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
