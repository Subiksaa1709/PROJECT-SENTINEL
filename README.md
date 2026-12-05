# Project Sentinel — Enterprise AIOps Platform

Full-stack AIOps platform connecting:
- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS, Shadcn UI, React Router DOM, Recharts, React Flow, Framer Motion, Lucide React (strict black-and-white design).
- **Backend (`backend/`)**: FastAPI, Uvicorn, SQLAlchemy 2.0, Alembic, JWT + Argon2 authentication, multi-user data isolation, configurable LLM API integration (`openai`, `anthropic`, `gemini`, `openai_compatible`, or clearly labeled `demonstration` fallback), and approval-gated simulated recovery.
- **Database**: SQLite for local development (`sqlite:///./sentinel_local.db`), PostgreSQL with `UUID`, timezone-aware timestamps, and `JSONB` for production.

## Quick Start

1. **Start Backend**
   ```bash
   cd backend
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   alembic upgrade head
   uvicorn app.main:app --reload --port 8000
   ```

2. **Start Frontend**
   ```bash
   cd frontend
   npm install
   copy .env.example .env
   npm run dev
   ```

3. **Run Backend Integration Tests**
   ```bash
   cd backend
   pytest -v
   ```
