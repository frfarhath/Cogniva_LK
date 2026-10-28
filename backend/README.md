<!-- backend/README.md -->
# Cogniva LK Backend

Topic-aware, document-grounded AI learning platform backend (FastAPI, PostgreSQL, FAISS, Clerk, Groq).

**Status:** Phase 2 (authentication). Implemented: configuration, logging, error envelope, DB layer,
models and migration, health endpoints, Clerk session-token verification, `GET /api/v1/me`.
Not yet implemented: collections, uploads, topics, retrieval, LLM, quizzes.

## Quick start (Windows PowerShell, from this folder)

    uv sync
    Copy-Item .env.example .env
    docker compose up -d db
    uv run alembic upgrade head
    uv run uvicorn app.main:app --reload

- Swagger UI: http://127.0.0.1:8000/docs
- Liveness: http://127.0.0.1:8000/health/live
- Readiness: http://127.0.0.1:8000/health/ready

After editing `.env`, stop and restart uvicorn (settings are read once at startup).

## Authentication (Clerk)

1. Create a Clerk application (development instance). Copy the **Publishable key** and **Secret key**
   from Dashboard > API keys.
2. In `.env` set `CLERK_SECRET_KEY` and `CLERK_AUTHORIZED_PARTIES=http://localhost:3000`.
3. Get a real session token with the dev helper:

       uv run python -m http.server 3000 --directory tools

   Open http://localhost:3000/get_clerk_token.html, paste the publishable key, click **Load Clerk**,
   sign in, and click **Copy token**. The page also shows the token's `azp` and `iss` claims.
4. Set `CLERK_ISSUER` in `.env` to the `iss` value shown, then restart uvicorn.
5. In Swagger UI click **Authorize**, paste the token (without `Bearer `), and call `GET /api/v1/me`.

Session tokens expire after about 60 seconds. Copy a fresh one when Swagger returns `token_expired`.

Security rules: only Bearer session tokens are accepted; the user identity comes only from verified
claims; if Clerk is not configured, protected routes return 503 instead of running unauthenticated.

## Tests

    uv run pytest -q

Tests are fully offline. Authentication tests run the real Clerk SDK verification against tokens
signed with a locally generated RSA key. Model tests run on in-memory SQLite to check declared
constraints; the authoritative schema is the Alembic migration on PostgreSQL.

Manual verification (not automated): signing in with a real Clerk account and using the token in
Swagger UI, as described above.

## Migrations

    uv run alembic revision --autogenerate -m "describe change"   # then review the generated file
    uv run alembic upgrade head

Never rely on `create_all()` outside tests.

## Notes

- Run all commands from the `backend` folder (paths like `data/storage` are relative to it).
- `.env` is git-ignored. Never commit real credentials.