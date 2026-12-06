# Personalized Learning OS (Foundational Algebra MVP)

An adaptive learning platform implementing the core educational loop from [prd.md](prd.md):
**Diagnose → Identify gaps → Recommend → Learn → Track progress**.

## Implemented Features

- **Student Assessment System (FR-01, FR-02, FR-03)**: Full-subject or topic-scoped diagnostic quizzes in **Mathematics: Foundational Algebra** (4 ordered topics, 8 learning outcomes, 16 diagnostic + 16 follow-up questions).
- **Knowledge Gap Detection (FR-04)**: Categorizes each learning outcome into **Strong understanding** (≥ 80%), **Needs improvement** (40–79%), or **Not yet understood** (< 40%).
- **Traceable Resource Recommendations (FR-05, FR-06)**: Recommends teacher-approved videos, tutorials, articles, and study notes with source, difficulty level, estimated minutes, and an explicit explanation of why each resource was recommended.
- **Personalized Learning Path**: Sequences gaps foundational-first according to topic and prerequisite order, tracks resource completion, and unlocks targeted **Follow-Up Reassessments (FR-09)**.
- **Student Progress Dashboard (FR-07, FR-10)**: Overall mastery percentage, concept-level breakdown, revision highlights, completed resources count, and assessment score trajectory over time.
- **Teacher Review System (FR-08)**: Inspect student difficulties by learning outcome, approve/reject pending resources, and review/flag/reassign question-to-outcome mappings.

## Tech Stack

- **Backend**: Python 3.13, FastAPI, SQLAlchemy 2, Pydantic v2
- **Database**: SQLite by default (`learning_os.db`, PostgreSQL-compatible via `DATABASE_URL`)
- **Frontend**: React 18 + HTM (`frontend/`) served directly by FastAPI (no Node.js build step required)
- **Testing**: Pytest + FastAPI `TestClient`

## Running Locally

```powershell
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

Open `http://127.0.0.1:8000` in your browser.

### Demo Pilot Credentials

- **Student**: `student@personalos.edu` / `student123`
- **Teacher**: `teacher@personalos.edu` / `teacher123`

## Running Tests

```powershell
.venv\Scripts\python.exe -m pytest -v
```
