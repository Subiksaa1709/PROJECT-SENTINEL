# Project Sentinel — FastAPI Backend

Modular AIOps backend built with FastAPI, SQLAlchemy 2.0, Alembic, JWT + Argon2 authentication, multi-user isolation, configurable LLM integration, and approval-gated simulated recovery.

## Local Development Setup (SQLite)

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

## Production Setup (PostgreSQL)

Update `DATABASE_URL` in `.env`:

```env
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/project_sentinel
```

Then run migrations and start Uvicorn:

```bash
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Run Tests

```bash
pytest -v
```
