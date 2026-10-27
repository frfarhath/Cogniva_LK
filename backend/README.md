<!-- backend/README.md -->
# Cogniva LK Backend

Topic-aware, document-grounded AI learning platform backend (FastAPI, PostgreSQL, FAISS, Clerk, Groq).

**Status:** Phase 1 (foundation). Implemented: configuration, logging, error envelope, DB layer,
initial models and migration, health endpoints, tests. Not yet implemented: authentication, uploads,
topics, retrieval, LLM, quizzes.

## Quick start (Windows PowerShell, from this folder)

    uv sync
    Copy-Item .env.example .env
    docker compose up -d db
    uv run alembic upgrade head
    uv run uvicorn app.main:app --reload

- Swagger UI: http://127.0.0.1:8000/docs
- Liveness: http://127.0.0.1:8000/health/live
- Readiness: http://127.0.0.1:8000/health/ready

## Tests

    uv run pytest -q

Phase 1 tests are fully offline (no PostgreSQL server, Clerk, or LLM). Model tests run on in-memory
SQLite to check declared constraints; the authoritative schema is the Alembic migration on PostgreSQL.

## Migrations

    uv run alembic revision --autogenerate -m "describe change"   # then review the generated file
    uv run alembic upgrade head

Never rely on `create_all()` outside tests.

## Notes

- Run all commands from the `backend` folder (paths like `data/storage` are relative to it).
- `.env` is git-ignored. Never commit real credentials.