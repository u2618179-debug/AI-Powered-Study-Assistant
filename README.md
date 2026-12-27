# AI-Powered Study Assistant

## 1. Project Introduction

The AI-Powered Study Assistant is a web-based application developed to help students organize their study materials and use AI-powered tools for learning.

The application provides a centralized platform for managing notes, asking questions, summarizing PDF documents, generating quizzes, and reviewing study history.

## 2. Main Features

- **Dashboard:** Provides access to the application's main features.
- **User Authentication:** Allows users to register, log in, and log out.
- **My Notes:** Create, view, edit, delete, and search personal notes.
- **Ask AI:** Ask educational questions and receive AI-generated responses.
- **PDF Summarizer:** Extracts text from PDF documents and generates summaries.
- **Quiz Generator:** Generates text-based quizzes from entered topics.
- **Study History:** Stores and displays previous study activities.

## 3. Technology Stack

### Frontend
- HTML
- CSS
- JavaScript

### Backend
- Python
- Flask

### Database
- SQLite

### AI Integration
- Ollama
- Qwen2.5 0.5B Instruct
- Requests

### PDF Processing
- pypdf

### Development Tools
- Visual Studio Code
- Git
- DB Browser for SQLite

## 4. Project Structure

```text
ITC Project/
│
├── app.py
├── requirements.txt
├── .gitignore
│
├── database/
│   ├── db.py
│   └── study_assistant.db
│
├── ai_module/
│
├── templates/
│
├── static/
│   ├── css/
│   ├── js/
│   └── images/
│
├── documentation/
│
└── tests/
```

The SQLite database file is created and maintained locally.

## 5. Installation Requirements

Before running the application, install:

- Python
- Flask and the required Python packages
- Ollama
- Qwen2.5 0.5B Instruct model

## 6. Installation Instructions

### Step 1: Clone the Repository

```bash
git clone https://github.com/u2618179-debug/AI-Powered-Study-Assistant
```

### Step 2: Open the Project Folder

```bash
cd AI-Powered-Study-Assistant
```

### Step 3: Create a Virtual Environment

```bash
python -m venv .venv
```

### Step 4: Activate the Virtual Environment

For Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

### Step 5: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 6: Start the AI Model

Make sure Ollama is installed and the required Qwen model is available.

### Step 7: Run the Flask Application

```bash
python app.py
```

### Step 8: Open the Application

Open this address in your browser:

```text
http://127.0.0.1:5000
```

Register a new account to start using the application.

## 7. Database Information

The project uses SQLite for storing application data.

Main tables include:

- Users
- Notes
- Study_Sessions

The database uses primary keys and foreign keys to maintain relationships between records.

Each registered user has separate notes and study history.

## 8. Security Features

The application includes:

- Password hashing.
- Parameterized SQL queries.
- SQLite foreign key enforcement.
- File upload size limitation.
- Session-based authentication.
- Separate user data access.

## 9. Current Limitations

- The application currently runs locally.
- Quiz generation produces text-based quizzes without interactive scoring.
- AI-generated responses may sometimes be inaccurate or incomplete.
- Production deployment security features such as HTTPS, CSRF protection, rate limiting, and password reset are not implemented.

## 10. Future Improvements

- Interactive quizzes with automatic scoring.
- Improved AI response accuracy.
- Cloud deployment.
- Additional user account management features.
- Enhanced production-level security.

## 11. Project Purpose

This project demonstrates the integration of computing fundamentals, web development, database management, networking, and artificial intelligence in a practical student application.