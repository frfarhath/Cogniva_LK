<!-- backend/README.md -->
# Cogniva LK Backend

Topic-aware, document-grounded AI learning platform backend (FastAPI, PostgreSQL, FAISS, Clerk, Groq).

## Topics

Each PDF's sections are detected after text extraction: the PDF outline (bookmarks) if it has at
least `TOPIC_OUTLINE_MIN_ENTRIES` usable entries, otherwise heading fonts. Sections with the same
normalized title (across documents in a collection) form one topic. Generic titles such as
"Introduction" or "References" are ignored (English list only).

- `GET /api/v1/collections/{id}/topics`, `GET /api/v1/topics/{id}`, `GET /api/v1/topics/{id}/sources`
- `PATCH /api/v1/topics/{id}` (rename), `POST /api/v1/topics/{id}/merge`
- `POST /api/v1/collections/{id}/topics/refresh`, `GET /api/v1/documents/{id}/topics`

Renamed and merged topics are kept by refresh. If topic detection fails, the document becomes
`partially_failed` with its text intact; use `POST /documents/{id}/reprocess` to retry.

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

1. Create a Clerk **development** instance. Copy the Publishable key and Secret key
   (Dashboard > API keys, scroll to the Secret keys section; do not copy the masked quick-copy text).
2. In `.env` set `CLERK_SECRET_KEY`, `CLERK_AUTHORIZED_PARTIES=http://localhost:3000` and
   `CLERK_ISSUER` (your Frontend API URL).
3. Serve the helper and sign in:

       uv run python -m http.server 3000 --directory tools

   Open http://localhost:3000/get_clerk_token.html, paste the publishable key, sign in, copy the token.
4. In Swagger UI click **Authorize**, paste the token (without `Bearer `), and call `GET /api/v1/me`.

Session tokens last about 60 seconds. Copy a fresh one when Swagger returns `token_expired`.

## Using uploads in Swagger UI

1. `POST /api/v1/collections` with `{"name": "Biology"}`. Copy the returned `id`.
2. `POST /api/v1/collections/{collection_id}/documents`: add one or more PDFs (use the add-item
   button for several files) and execute. Each file gets its own result (`accepted`, `duplicate`
   or `rejected`).
3. `GET /api/v1/documents/{document_id}/status` until `status` is `ready` (or `failed`, with an
   error code).
4. `GET /api/v1/documents/{document_id}/chunks` to inspect extracted text and its source pages.

Limits are configurable (see `.env.example`): file size, files per request, pages per PDF,
extraction time, chunk size and overlap. Uploads need a `Content-Length` header (browsers and
Swagger send one).

## Tests

    uv run pytest -q
    uv run ruff check app tests

Tests are fully offline. Authentication tests run the real Clerk SDK against locally signed
tokens. API tests use in-memory SQLite and an injected job runner; the authoritative schema is
the Alembic migration on PostgreSQL. Manual verification (not automated): signing in with a real
Clerk account and uploading through Swagger UI.

## Migrations

    uv run alembic revision --autogenerate -m "describe change"   # then review the generated file
    uv run alembic upgrade head

Never rely on `create_all()` outside tests. Phase 3 needs no new migration.

## Notes and limitations

- Run all commands from the `backend` folder (paths like `data/storage` are relative to it).
- PDF extraction runs one document at a time (PyMuPDF does not support threads), and the extraction
  timeout is checked between pages only. PyMuPDF is licensed AGPL-3.0 or commercially.
- Scanned (image-only) PDFs fail with `no_extractable_text`. OCR is not implemented.
- Topic detection is heuristic. A document title in a large font on page 1-2 is ignored, but
  running headers with page numbers or unusual layouts can still produce odd section names.
  Merge or rename topics to fix them. Generic-title filtering is English only.
- Sections that share a boundary page both include it (chunks are page-granular).
- Background processing and startup recovery assume a single server process.
- Deleting a user in Clerk does not delete their data here.
- `.env` is git-ignored. Never commit real credentials.