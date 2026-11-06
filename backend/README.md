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

## Retrieval (embeddings and search)

Set `EMBEDDING_MODEL` (for example `sentence-transformers/all-MiniLM-L6-v2`) to turn retrieval
on. After a document's text is stored, its chunks are embedded locally, the vectors are saved in
PostgreSQL (the source of truth) and the collection's FAISS index is rebuilt from them. A blank
`EMBEDDING_MODEL` switches embedding and search off; uploads still work.

- `POST /api/v1/collections/{id}/search` with `{"query": "...", "top_k": 5, "topic_id": null,
  "min_score": null}` returns passages with file name, page number, score and text.
- `GET /api/v1/collections/{id}/index`: chunks, vectors and indexed vectors, and `up_to_date`.
- `POST /api/v1/collections/{id}/reindex`: embeds missing chunks and rebuilds the index.
  Run it after changing `EMBEDDING_MODEL` (search answers 409 `index_model_mismatch` until then).

If embedding or indexing fails, the document becomes `partially_failed` (stage `embedding` or
`indexing`) with its text intact; use `POST /documents/{id}/reprocess` to retry.

## Grounded answers (phases 6 and 7)

`POST /api/v1/collections/{id}/answer` with `{"question": "...", "top_k": 5, "topic_id": null}`.
Needs `EMBEDDING_MODEL`, `LLM_API_KEY` and `LLM_MODEL`; otherwise it returns 503.

1. Search the collection. If fewer than `EVIDENCE_MIN_HITS` passages reach `EVIDENCE_MIN_SCORE`
   the status is `insufficient_evidence` and the LLM is **not** called.
2. The LLM gets only the passages above the threshold, numbered S1, S2, ..., and must cite them.
3. The reply is checked: every sentence needs a valid citation, quoted text must exist in the
   cited source, and each sentence's content words must be found in its cited sources
   (`FAITHFULNESS_MIN_SUPPORT`). Status is `answered` or `unverified` (with a report).

`POST /api/v1/collections/{id}/evaluation/retrieval` scores search against labelled queries
(hit@k, recall@k, precision@k, ndcg@k, MRR). Label relevant pages as `document_id` + `page_number`.

LLM calls use a timeout and at most `LLM_MAX_RETRIES` retries (timeouts, connection errors, 429
and 5xx only). Errors map to 429 `llm_rate_limited`, 504 `llm_timeout` or 503 `llm_unavailable`.
Prompts, answers and keys are never logged.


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
- The first embedding loads the model (and downloads it once). The first upload or search after a
  restart is slow.
- all-MiniLM-L6-v2 reads at most 256 word pieces. The default 1000-character chunk is about 250
  tokens, so keep `CHUNK_SIZE` near 1000 or lower; longer chunks are truncated by the model.
- The index of a collection is rebuilt from all its vectors after each document change, and
  reindex runs inside one request. This is fine for study collections but not for very large ones.
- The FAISS lock and the index cache assume one server process.
- The faithfulness check is lexical (it cannot judge meaning), its stop-word list is
English only, sentence splitting can mis-split abbreviations such as "e.g.", and answering is
synchronous with no per-user rate limit yet. Pick the evidence threshold with the evaluation
endpoint rather than trusting the 0.30 default.

## Document chat, quizzes and dashboard (ported from StudyMate AI)

Each PDF of a collection works like a StudyMate "session": one document, one saved conversation,
its own questions and statistics. Collections are unchanged.

Chat (needs `EMBEDDING_MODEL`, `LLM_API_KEY`, `LLM_MODEL`; the document must be `ready` or `partially_failed`):

- `POST /api/v1/documents/{id}/chat/ask` with `{"question": "...", "top_k": 5, "topic_id": null}`
  answers only from that document, with verified `[S1]` citations, and saves the exchange.
  The last messages are sent as context, so follow-ups work. A failed model call saves nothing.
- `GET /api/v1/documents/{id}/chat/history?limit=&offset=`: the saved conversation, oldest first.
- `PUT /api/v1/documents/{id}/chat/messages/{message_id}`: edit one of your questions; it and
  every later message are replaced by the new exchange.
- `DELETE /api/v1/documents/{id}/chat/messages`: clear the conversation.
- `POST /api/v1/collections/{id}/answer` also accepts `document_id` to answer from one document.

Quizzes:

- `POST /api/v1/documents/{id}/questions/generate` with `{"kind": "mcq" | "short_answer", "count": 5}`.
  MCQs replace StudyMate's MCQ endpoint; short-answer questions plus
  `GET /questions/{id}/answer` replace its question list and Q&A pairs. Attempts, grading and
  progress already existed.
- `DELETE /api/v1/documents/{id}/questions` removes a document's questions (and their attempts)
  so it can be quizzed afresh (StudyMate's "clear cache").
- New questions are checked against the last 200 questions of the collection with a
  word/phrase similarity score (StudyMate's DedupEngine), the model is told which questions
  already exist, and each question is linked to the topic of its page so per-topic progress works.

Dashboard: `GET /api/v1/documents/{id}/stats` and `GET /api/v1/collections/{id}/stats`
(messages, questions by kind, attempts, accuracy, per-document rows).

Run `uv run alembic upgrade head` to create the `chat_messages` table.

### Fixes in this version

- Section detection from a printed TOC: unnumbered dot-leader rows and "Chapter N" rows are read;
  a body line that only starts with a heading no longer counts as that heading; entries that
  were not found stay between their neighbours.
- Processing a document refreshes topics even when section detection failed (stale topics were left behind).
- Question generation samples chunks at random across the whole collection (it used to take the
  first 500 chunks only).
- `core/errors.py` had a stray backslash after `_HTTP_CODES`.

Not ported on purpose: StudyMate's own login (Clerk is used), MongoDB, bcrypt/JWT, the in-memory
caches and spaCy entity extraction.
