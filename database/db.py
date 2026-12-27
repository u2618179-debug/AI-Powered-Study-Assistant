import sqlite3
from pathlib import Path
from contextlib import contextmanager

# Database file location
DB_PATH = Path(__file__).resolve().parent / "study_assistant.db"


# Connect to the database
@contextmanager
def get_connection():

    connection = sqlite3.connect(DB_PATH)

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")

    try:
        yield connection
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# Create database tables
def init_db():

    with get_connection() as conn:

        # Users table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS Users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT
            )
        """)

        # Add password_hash to existing databases without deleting user data.
        user_columns = [row["name"] for row in conn.execute("PRAGMA table_info(Users)")]
        if "password_hash" not in user_columns:
            conn.execute("ALTER TABLE Users ADD COLUMN password_hash TEXT")

        # Notes table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS Notes (
                note_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                subject TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (user_id)
                REFERENCES Users(user_id)
                ON DELETE CASCADE
            )
        """)

        # Study Sessions table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS Study_Sessions (
                session_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                note_id INTEGER,
                session_type TEXT NOT NULL,
                user_input TEXT NOT NULL,
                ai_response TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (user_id)
                REFERENCES Users(user_id),

                FOREIGN KEY (note_id)
                REFERENCES Notes(note_id)
                ON DELETE SET NULL
            )
        """)
        # Quizzes table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS Quizzes (
                quiz_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                topic TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (user_id)
                REFERENCES Users(user_id)
                ON DELETE CASCADE
            )
        """)

        # Quiz Questions table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS Quiz_Questions (
                question_id INTEGER PRIMARY KEY AUTOINCREMENT,
                quiz_id INTEGER NOT NULL,
                question_order INTEGER NOT NULL,
                question_text TEXT NOT NULL,
                option_a TEXT NOT NULL,
                option_b TEXT NOT NULL,
                option_c TEXT NOT NULL,
                option_d TEXT NOT NULL,
                correct_option TEXT NOT NULL
                    CHECK (correct_option IN ('A', 'B', 'C', 'D')),
                explanation TEXT,

                FOREIGN KEY (quiz_id)
                REFERENCES Quizzes(quiz_id)
                ON DELETE CASCADE,

                UNIQUE (quiz_id, question_order)
            )
        """)

        # Quiz Attempts table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS Quiz_Attempts (
                attempt_id INTEGER PRIMARY KEY AUTOINCREMENT,
                quiz_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                score INTEGER NOT NULL DEFAULT 0,
                total_questions INTEGER NOT NULL,
                submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (quiz_id)
                REFERENCES Quizzes(quiz_id)
                ON DELETE CASCADE,

                FOREIGN KEY (user_id)
                REFERENCES Users(user_id)
                ON DELETE CASCADE,

                CHECK (score >= 0),
                CHECK (total_questions > 0),
                CHECK (score <= total_questions)
            )
        """)

        # Quiz Answers table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS Quiz_Answers (
                answer_id INTEGER PRIMARY KEY AUTOINCREMENT,
                attempt_id INTEGER NOT NULL,
                question_id INTEGER NOT NULL,
                selected_option TEXT
                    CHECK (
                        selected_option IN ('A', 'B', 'C', 'D')
                        OR selected_option IS NULL
                    ),
                is_correct INTEGER NOT NULL DEFAULT 0
                    CHECK (is_correct IN (0, 1)),

                FOREIGN KEY (attempt_id)
                REFERENCES Quiz_Attempts(attempt_id)
                ON DELETE CASCADE,

                FOREIGN KEY (question_id)
                REFERENCES Quiz_Questions(question_id)
                ON DELETE CASCADE,

                UNIQUE (attempt_id, question_id)
            )
        """)
        # Create the initial sample account only for a brand-new database.
        user = conn.execute("""
            SELECT user_id FROM Users
            WHERE email = ?
        """, ("student@example.com",)).fetchone()

        if user is not None:
            user_id = user["user_id"]
        else:
            total_users = conn.execute(
                "SELECT COUNT(*) FROM Users"
            ).fetchone()[0]

            if total_users == 0:
                cursor = conn.execute("""
                    INSERT INTO Users (name, email)
                    VALUES (?, ?)
                """, ("Student", "student@example.com"))
                user_id = cursor.lastrowid
            else:
                user_id = None

        # Add sample notes once for the initial sample account.
        count = conn.execute(
            "SELECT COUNT(*) FROM Notes"
        ).fetchone()[0]

        if count == 0 and user_id is not None:

            sample_notes = [
                ("Introduction to AI", "Artificial Intelligence",
                 "AI enables computers to perform tasks that normally require human intelligence."),

                ("Python Variables", "Programming",
                 "Variables store data values in a program."),

                ("C Loops", "Programming",
                 "Loops repeat instructions while a condition is satisfied."),

                ("Database Basics", "Database",
                 "A database stores organized information for easy access and management."),

                ("Primary Keys", "Database",
                 "A primary key uniquely identifies each record in a database table."),

                ("Computer Networks", "Networking",
                 "Computer networks allow devices to communicate and exchange information."),

                ("Boolean Logic", "Digital Logic",
                 "Boolean logic uses TRUE and FALSE values to make logical decisions."),

                ("Number Systems", "Computing",
                 "Binary, decimal, octal and hexadecimal are commonly used number systems."),

                ("HTML Basics", "Web Development",
                 "HTML defines the structure and content of web pages."),

                ("Computer Hardware", "Computer Fundamentals",
                 "CPU processes instructions while RAM temporarily stores active data.")
            ]

            conn.executemany("""
                INSERT INTO Notes
                (user_id, title, subject, content)
                VALUES (?, ?, ?, ?)
            """, [
                (user_id, title, subject, content)
                for title, subject, content in sample_notes
            ])


if __name__ == "__main__":
    init_db()
    print("Database initialized successfully!")