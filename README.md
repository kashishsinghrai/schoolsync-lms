# SchoolSync LMS

Multi-tenant School Learning Management System (Classes 1–12) built with strict school-level data isolation, role-based access control, parent transparency, and a modular FastAPI backend.

> **Status:** In active development (Phase 1 FastAPI foundation & SQLAlchemy/Alembic setup complete on branch; React Admin web & Flutter mobile phases follow on the roadmap).

## Planned Tech Stack
- **Backend (`apps/api`):** Python 3.13, FastAPI, Pydantic Settings, SQLAlchemy 2, Alembic, PostgreSQL, Redis, pytest, Ruff
- **Admin Web (`apps/web`):** React, Vite, TypeScript (migrated to TypeScript before admin screens)
- **Mobile App (`apps/mobile`, later):** Flutter (single app serving Teacher, Parent, and Student roles)
- **Infrastructure & Quality:** Docker, GitHub Actions CI, OpenAPI/Swagger

## Repository Structure
```text
schoolsync-lms/
├── apps/
│   ├── web/        # React + Vite admin web portal
│   ├── api/        # Python FastAPI backend (SQLAlchemy 2 + Alembic)
│   └── mobile/     # Flutter mobile app (planned for Teacher, Parent, Student)
├── docs/           # Architecture diagrams, ER diagram, ADRs
└── docker-compose.yml
```

## Planned User Roles (v1)
- `SUPER_ADMIN` (Platform level — reviews & approves pending school registrations)
- `SCHOOL_ADMIN` (School level administration via Web portal)
- `TEACHER` (Attendance, syllabus, assignments, grading, doubts)
- `PARENT` (Child attendance, homework/quiz tracking, report card, fees/receipts, concerns & consents)
- `STUDENT` (Today view, submissions, daily quizzes, doubts, resources, results; includes unique student card code)

## Running the Backend Locally (Phase 1)

1. Start PostgreSQL with Docker Compose from the repository root:
   ```powershell
   docker compose up -d
   ```
2. Set up the Python virtual environment inside `apps/api`:
   ```powershell
   cd apps\api
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements-dev.txt
   copy .env.example .env
   ```
3. Verify Alembic connectivity and start the API server:
   ```powershell
   alembic current
   uvicorn app.main:app --reload --port 4000
   ```
4. Check `http://localhost:4000/api/v1/health` (returns `{"ok":true}`) and run checks:
   ```powershell
   ruff check .
   pytest
   ```
