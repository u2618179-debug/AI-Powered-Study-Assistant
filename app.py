from flask import Flask, render_template, request, redirect, url_for, abort, session, flash
from database.db import init_db, get_connection
import requests
import json
import os
import secrets
from pathlib import Path
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from io import BytesIO
from pypdf import PdfReader
app = Flask(__name__)

# Keep the session secret stable on this computer. Never upload this file to Git.
secret_key_file = Path(__file__).resolve().parent / ".flask_secret"
if os.environ.get("SECRET_KEY"):
    app.secret_key = os.environ["SECRET_KEY"]
else:
    if not secret_key_file.exists():
        secret_key_file.write_text(secrets.token_hex(32), encoding="utf-8")
    app.secret_key = secret_key_file.read_text(encoding="utf-8").strip()

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
# Maximum PDF upload size: 5 MB
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
init_db()


def login_required(view_function):
    """Redirect visitors to login before opening a protected page."""
    @wraps(view_function)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view_function(*args, **kwargs)
    return wrapped_view


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("home"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not email or not password or not confirm_password:
            flash("Please fill in all fields.", "error")
        elif "@" not in email or "." not in email.split("@")[-1]:
            flash("Please enter a valid email address.", "error")
        elif len(password) < 8:
            flash("Password must contain at least 8 characters.", "error")
        elif password != confirm_password:
            flash("Passwords do not match.", "error")
        else:
            password_hash = generate_password_hash(password)
            with get_connection() as conn:
                existing_user = conn.execute(
                    "SELECT user_id, password_hash FROM Users WHERE email = ?",
                    (email,)
                ).fetchone()

                if existing_user and existing_user["password_hash"]:
                    flash("An account with this email already exists. Please log in.", "error")
                else:
                    if existing_user:
                        user_id = existing_user["user_id"]
                        conn.execute("""
                            UPDATE Users
                            SET name = ?, password_hash = ?
                            WHERE user_id = ?
                        """, (name, password_hash, user_id))
                    else:
                        # The first real account takes over the old sample account.
                        # Its notes and study history remain attached to the same user ID.
                        legacy_user = conn.execute("""
                            SELECT user_id FROM Users
                            WHERE password_hash IS NULL
                            ORDER BY user_id
                            LIMIT 1
                        """).fetchone()

                        if legacy_user:
                            user_id = legacy_user["user_id"]
                            conn.execute("""
                                UPDATE Users
                                SET name = ?, email = ?, password_hash = ?
                                WHERE user_id = ?
                            """, (name, email, password_hash, user_id))
                        else:
                            cursor = conn.execute("""
                                INSERT INTO Users (name, email, password_hash)
                                VALUES (?, ?, ?)
                            """, (name, email, password_hash))
                            user_id = cursor.lastrowid

                    session.clear()
                    session["user_id"] = user_id
                    session["user_name"] = name
                    flash("Your account has been created successfully.", "success")
                    return redirect(url_for("home"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("home"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with get_connection() as conn:
            user = conn.execute("""
                SELECT user_id, name, password_hash
                FROM Users WHERE email = ?
            """, (email,)).fetchone()

        if user is None or not user["password_hash"] or not check_password_hash(user["password_hash"], password):
            flash("Incorrect email or password. Please try again.", "error")
        else:
            session.clear()
            session["user_id"] = user["user_id"]
            session["user_name"] = user["name"]
            return redirect(url_for("home"))

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    if "user_id" not in session:
        return redirect(url_for("login"))
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/")
@login_required
def home():

    with get_connection() as conn:

        user_id = session["user_id"]


        # Total saved notes
        total_notes = conn.execute("""
            SELECT COUNT(*)
            FROM Notes
            WHERE user_id = ?
        """, (user_id,)).fetchone()[0]

        # Total questions asked
        questions_asked = conn.execute("""
            SELECT COUNT(*)
            FROM Study_Sessions
            WHERE user_id = ? AND session_type = 'question'
        """, (user_id,)).fetchone()[0]

        # Total summaries generated
        summaries_generated = conn.execute("""
            SELECT COUNT(*)
            FROM Study_Sessions
            WHERE user_id = ? AND session_type = 'summary'
        """, (user_id,)).fetchone()[0]

        # Total quizzes completed
        quizzes_completed = conn.execute("""
            SELECT COUNT(*)
            FROM Study_Sessions
            WHERE user_id = ? AND session_type = 'quiz'
        """, (user_id,)).fetchone()[0]

        # Recent learning activities
        recent_activity = conn.execute("""

            SELECT
                'Note Created' AS activity_type,
                title AS activity_title,
                subject AS activity_detail,
                created_at
            FROM Notes
            WHERE user_id = ?

            UNION ALL

            SELECT
                session_type AS activity_type,
                user_input AS activity_title,
                ai_response AS activity_detail,
                created_at
            FROM Study_Sessions
            WHERE user_id = ?

            ORDER BY created_at DESC
            LIMIT 6

        """, (user_id, user_id)).fetchall()

    stats = {
        "total_notes": total_notes,
        "questions_asked": questions_asked,
        "summaries_generated": summaries_generated,
        "quizzes_completed": quizzes_completed
    }

    return render_template(
        "index.html",
        stats=stats,
        recent_activity=recent_activity
    )


@app.route("/notes")
@login_required
def notes():

    search_query = request.args.get("q", "").strip()

    with get_connection() as conn:

        user_id = session["user_id"]


        if search_query:

            notes_list = conn.execute("""
                SELECT note_id, title, subject, content, created_at
                FROM Notes
                WHERE user_id = ?
                AND (
                    title LIKE ?
                    OR subject LIKE ?
                    OR content LIKE ?
                )
                ORDER BY created_at DESC
            """, (
                user_id,
                f"%{search_query}%",
                f"%{search_query}%",
                f"%{search_query}%"
            )).fetchall()

        else:

            notes_list = conn.execute("""
                SELECT note_id, title, subject, content, created_at
                FROM Notes
                WHERE user_id = ?
                ORDER BY created_at DESC
            """, (user_id,)).fetchall()

    return render_template(
        "notes.html",
        notes=notes_list,
        search_query=search_query
    )


@app.route("/notes/add", methods=["POST"])
@login_required
def add_note():

    title = request.form.get("title", "").strip()
    subject = request.form.get("subject", "").strip()
    content = request.form.get("content", "").strip()

    if not title or not subject or not content:
        return "Please fill in all fields.", 400

    with get_connection() as conn:

        user_id = session["user_id"]

        conn.execute("""
            INSERT INTO Notes (user_id, title, subject, content)
            VALUES (?, ?, ?, ?)
        """, (session["user_id"], title, subject, content))

    return redirect(url_for("notes"))


# Edit an existing note
@app.route("/notes/edit/<int:note_id>", methods=["GET", "POST"])
@login_required
def edit_note(note_id):

    with get_connection() as conn:

        user_id = session["user_id"]


        if request.method == "POST":

            title = request.form.get("title", "").strip()
            subject = request.form.get("subject", "").strip()
            content = request.form.get("content", "").strip()

            if not title or not subject or not content:
                return "Please fill in all fields.", 400

            conn.execute("""
                UPDATE Notes
                SET title = ?, subject = ?, content = ?
                WHERE note_id = ? AND user_id = ?
            """, (title, subject, content, note_id, user_id))

            return redirect(url_for("notes"))

        note = conn.execute("""
            SELECT * FROM Notes
            WHERE note_id = ? AND user_id = ?
        """, (note_id, user_id)).fetchone()

        if note is None:
            abort(404)

    return render_template("edit_note.html", note=note)
# Delete an existing note
@app.route("/notes/delete/<int:note_id>", methods=["POST"])
@login_required
def delete_note(note_id):

    with get_connection() as conn:

        user_id = session["user_id"]


        result = conn.execute("""
            DELETE FROM Notes
            WHERE note_id = ? AND user_id = ?
        """, (note_id, user_id))

        if result.rowcount == 0:
            abort(404)

    return redirect(url_for("notes"))
@app.route("/history")
@login_required
def history():

    with get_connection() as conn:

        user_id = session["user_id"]

        sessions = conn.execute("""
            SELECT session_id, session_type,
                   user_input, ai_response, created_at
            FROM Study_Sessions
            WHERE user_id = ?
            ORDER BY created_at DESC
        """, (session["user_id"],)).fetchall()

    return render_template("history.html", sessions=sessions)
@app.route("/ask-ai", methods=["GET", "POST"])
@login_required
def ask_ai():

    question = ""
    answer = ""
    error = ""

    if request.method == "POST":

        question = request.form.get("question", "").strip()

        if not question:
            error = "Please enter a question."

        else:

            try:
                # Send question to Ollama AI
                response = requests.post(
                    "http://localhost:11434/api/chat",

                    json={
                        "model": "qwen2.5:0.5b-instruct",

                        "messages": [
                            {
                                "role": "user",
                                "content": question
                            }
                        ],

                        "stream": False
                    },

                    timeout=120
                )

                response.raise_for_status()

                result = response.json()

                answer = result["message"]["content"].strip()

                # Save question and answer in database
                with get_connection() as conn:

                    user_id = session["user_id"]

                    conn.execute("""
                        INSERT INTO Study_Sessions
                        (user_id, session_type, user_input, ai_response)
                        VALUES (?, ?, ?, ?)
                    """, (
                        session["user_id"],
                        "question",
                        question,
                        answer
                    ))

            except requests.exceptions.ConnectionError:
                error = "Cannot connect to Ollama. Please check whether Ollama is running."

            except requests.exceptions.Timeout:
                error = "AI response took too long. Please try again."

            except requests.exceptions.RequestException:
                error = "Something went wrong while contacting the AI model."

            except (KeyError, ValueError, TypeError):
                error = "Could not process the AI response."

    return render_template(
        "ask_ai.html",
        question=question,
        answer=answer,
        error=error
    )
# PDF Summarizer
@app.route("/summarize-pdf", methods=["GET", "POST"])
@login_required
def summarize_pdf():

    summary = ""
    error = ""
    filename = ""

    if request.method == "POST":

        uploaded_file = request.files.get("pdf_file")

        if not uploaded_file or not uploaded_file.filename:
            error = "Please select a PDF file."

        elif not uploaded_file.filename.lower().endswith(".pdf"):
            error = "Only PDF files are allowed."

        else:

            filename = uploaded_file.filename

            try:
                # Read uploaded PDF
                pdf_data = uploaded_file.read()

                pdf_reader = PdfReader(BytesIO(pdf_data))

                if pdf_reader.is_encrypted:
                    raise ValueError(
                        "Password-protected PDFs are not supported."
                    )

                # Extract text from PDF
                extracted_text = ""

                for page in pdf_reader.pages:

                    page_text = page.extract_text() or ""

                    remaining = 10000 - len(extracted_text)

                    if remaining <= 0:
                        break

                    extracted_text += page_text[:remaining] + "\n"

                if not extracted_text.strip():
                    raise ValueError(
                        "No readable text found in this PDF."
                    )

                # Send extracted text to Qwen AI
                response = requests.post(
                    "http://localhost:11434/api/chat",

                    json={
                        "model": "qwen2.5:0.5b-instruct",

                        "messages": [
                            {
                                "role": "system",
                                "content": (
                                    "You are a helpful study assistant. "
                                    "Summarize the provided study material "
                                    "in simple English using headings and "
                                    "bullet points. Do not invent facts."
                                )
                            },
                            {
                                "role": "user",
                                "content": (
                                    "Summarize this study material:\n\n"
                                    + extracted_text
                                )
                            }
                        ],

                        "stream": False,

                        "options": {
                            "num_predict": 500
                        }
                    },

                    timeout=180
                )

                response.raise_for_status()

                result = response.json()

                summary = result["message"]["content"].strip()

                # Save summary in database
                with get_connection() as conn:

                    user_id = session["user_id"]

                    conn.execute("""
                        INSERT INTO Study_Sessions
                        (user_id, session_type, user_input, ai_response)
                        VALUES (?, ?, ?, ?)
                    """, (
                        session["user_id"],
                        "summary",
                        "PDF: " + filename,
                        summary
                    ))

            except ValueError as e:
                error = str(e)

            except requests.exceptions.ConnectionError:
                error = "Cannot connect to Ollama. Please check Ollama."

            except requests.exceptions.Timeout:
                error = "PDF summarization took too long. Try a smaller PDF."

            except requests.exceptions.RequestException:
                error = "AI service encountered a connection error."

            except Exception:
                error = "Could not process this PDF. Please try another file."

    return render_template(
        "summarize.html",
        summary=summary,
        error=error,
        filename=filename
    )
# AI Quiz Generator
@app.route("/generate-quiz", methods=["GET", "POST"])
@login_required
def generate_quiz():

    quiz = ""
    error = ""

    if request.method == "POST":

        topic = request.form.get("topic", "").strip()

        if not topic:
            error = "Please enter a quiz topic."

        else:

            try:
                response = requests.post(
                    "http://localhost:11434/api/chat",

                    json={
                        "model": "qwen2.5:0.5b-instruct",

                        "messages": [
                            {
                                "role": "system",
                                "content": (
                                    "You are an educational quiz generator. "
                                    "Create exactly 5 multiple-choice questions "
                                    "about the given topic. "
                                    "Each question must have 4 options: A, B, C and D. "
                                    "After all questions, provide an answer key "
                                    "with correct answers and short explanations. "
                                    "Use simple English and clear formatting."
                                )
                            },
                            {
                                "role": "user",
                                "content": f"Generate a quiz about: {topic}"
                            }
                        ],

                        "stream": False,

                        "options": {
                            "temperature": 0.3,
                            "num_predict": 1200
                        }
                    },

                    timeout=180
                )

                response.raise_for_status()

                result = response.json()

                quiz = result["message"]["content"].strip()

                if not quiz:
                    raise ValueError("Empty AI response.")

                # Save quiz in Study History
                with get_connection() as conn:

                    user_id = session["user_id"]

                    conn.execute("""
                        INSERT INTO Study_Sessions
                        (user_id, session_type, user_input, ai_response)
                        VALUES (?, ?, ?, ?)
                    """, (
                        session["user_id"],
                        "quiz",
                        topic,
                        quiz
                    ))

            except requests.exceptions.ConnectionError:
                error = "Cannot connect to Ollama."

            except requests.exceptions.Timeout:
                error = "Quiz generation took too long."

            except requests.exceptions.RequestException:
                error = "AI service connection error."

            except (KeyError, ValueError, TypeError):
                error = "Could not process the AI response."

    return render_template(
        "quiz.html",
        quiz=quiz,
        error=error
    )

if __name__ == "__main__":
    app.run(debug=True)