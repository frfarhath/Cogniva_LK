# Cogniva LK — AI-Powered Document-Grounded Learning Platform

**Cogniva LK** is an AI-powered learning platform that helps Sri Lankan students study from their own educational materials. It combines hybrid Retrieval-Augmented Generation (RAG), source-grounded answer generation, AI-powered quizzes and topic-level learning analytics.

Students can upload educational PDFs, ask questions about their learning materials, receive answers with page-level citations, practise through generated questions and track their progress.

## Key Features

- **PDF Knowledge Base:** Upload and organise educational documents into subject-based collections.
- **Intelligent Document Processing:** Extract PDF text, split content into chunks, identify document sections, generate embeddings and build topic structures.
- **Hybrid RAG Retrieval:** Combine dense semantic retrieval using FAISS with lexical retrieval using BM25.
- **Reciprocal Rank Fusion:** Merge dense and lexical rankings to improve relevant passage retrieval.
- **Grounded AI Answers:** Generate structured responses using retrieved document evidence and an LLM.
- **Evidence Validation:** Apply evidence thresholds before generation, citation verification and faithfulness checks.
- **AI-Powered Practice:** Generate multiple-choice, short-answer and open-ended questions from uploaded learning materials.
- **Answer Assessment:** Evaluate student responses and provide learning feedback.
- **Learning Analytics:** Track topic-level accuracy, learning coverage, study activity and progress.
- **Topic Management:** Automatically identify document topics and support topic renaming and merging.
- **Secure User Access:** Verify Clerk authentication tokens and enforce user-scoped resource access.
- **LLM Observability:** Integrate LangSmith tracing to monitor answer-generation executions and inspect retrieval and verification metadata without recording raw student questions, generated answers or document content.

## System Architecture

```mermaid
flowchart TD
    U[Student] --> FE[React + TypeScript Frontend]
    FE -->|Bearer Token| API[FastAPI Backend]
    FE <--> CLERK[Clerk Authentication]
    API --> DB[(PostgreSQL)]
    API --> ING[PDF Ingestion Pipeline]
    ING --> EXT[Text Extraction and Chunking]
    EXT --> EMB[Sentence Transformers]
    EMB --> DB
    DB --> FAISS[FAISS Dense Index]
    DB --> BM25[BM25 Lexical Index]
    Q[Student Question] --> RET[Hybrid Retrieval]
    FAISS --> RET
    BM25 --> RET
    RET --> RRF[Reciprocal Rank Fusion]
    RRF --> EG[Evidence Gate]
    EG --> LLM[Groq LLM]
    LLM --> VERIFY[Citation and Faithfulness Checks]
    VERIFY --> API
    API --> FE
    API -. Safe execution metadata .-> LS[LangSmith Observability]
```

### Hybrid Retrieval Pipeline

Cogniva combines two complementary retrieval strategies:

1. **Dense retrieval:** Sentence Transformers generate semantic embeddings, and FAISS retrieves semantically similar document chunks.
2. **Lexical retrieval:** BM25 identifies passages containing relevant terms and keywords.
3. **Rank fusion:** Reciprocal Rank Fusion combines both ranked result lists.
4. **Filtering:** Document and topic constraints are applied to retrieval.
5. **Evidence selection:** Retrieved passages are evaluated before being passed to the answer-generation pipeline.

The database remains the source of truth for document content and embedding data. FAISS indexes are derived structures that can be rebuilt from persisted data. The lexical index is constructed from stored chunk text.

### Grounded Answer Generation

The answering pipeline follows an evidence-first approach:

1. Retrieve relevant passages using hybrid retrieval.
2. Evaluate whether sufficient evidence exists.
3. Return an insufficient-evidence response without invoking the LLM when evidence is weak.
4. Generate a structured response using retrieved passages as context.
5. Validate citations against the supplied sources.
6. Check whether answer statements are supported by the retrieved evidence.
7. Return an answered, unverified or insufficient-evidence result.

This approach is designed to reduce unsupported responses rather than treating every generated answer as reliable.

### Observability with LangSmith

Cogniva integrates **LangSmith** to trace executions of its document-grounded answer pipeline.

The `Cogniva Answer` trace captures:

- Answer-pipeline execution and status.
- Selected LLM model.
- Number of retrieved sources.
- Evidence sufficiency, usable hits and retrieval score.
- Citation validation status and invalid citation count.
- Faithfulness validation status and supported-answer ratio.
- Number of checked and unsupported statements.
- Request metadata such as question length, `top_k`, history count and active filters.

**Privacy-conscious tracing:** Raw student questions, generated answers, document contents, source excerpts and resource identifiers are excluded from the custom trace inputs and outputs. Only selected execution metadata and aggregate quality indicators are recorded.

LangSmith tracing is configured through backend environment variables:

```dotenv
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your_langsmith_api_key
LANGSMITH_ENDPOINT=https://api.smith.langchain.com
LANGSMITH_PROJECT=cogniva-ai
```

The integration reads LangSmith settings without injecting unrelated `.env` values into the global process environment. Automated tests also disable tracing to prevent test traffic from entering the LangSmith workspace.

LangSmith provides execution observability; it does not independently establish answer correctness. Citation and faithfulness checks remain separate application-level verification mechanisms.

## Retrieval Evaluation

A Grade 6 textbook retrieval benchmark was developed to evaluate the hybrid retrieval pipeline.

**Benchmark composition**

| Subject | Questions |
|---|---:|
| Science | 15 |
| Geography | 15 |
| History | 15 |
| **Total** | **45** |

The benchmark questions were checked against the relevant physical pages of the corresponding source textbooks. Relevant document pages were used as ground-truth labels.

### Reported Results

| Metric | Result |
|---|---:|
| MRR | 0.8667 |
| Hit@1 | 75.56% |
| Recall@1 | 73.33% |
| Hit@3 | 97.78% |
| Recall@3 | 97.78% |
| NDCG@3 | 0.8940 |
| Hit@5 | 97.78% |
| Recall@5 | 97.78% |

**Subject-level results**

| Subject | MRR | Hit@3 | NDCG@3 |
|---|---:|---:|---:|
| Science | 0.8667 | 100% | 0.9016 |
| Geography | 0.9000 | 100% | 0.9262 |
| History | 0.8333 | 93.33% | 0.8542 |

These results measure retrieval quality against the benchmark's relevant-page labels. They should not be interpreted as end-to-end answer accuracy, citation precision or factual correctness.

Benchmark artifacts are available in `backend/evaluation/`:

- `dataset/benchmark_dataset.json`
- `dataset/benchmark_dataset.csv`
- `dataset/benchmark_answer_key.md`
- `dataset/benchmark_dataset_report.md`
- `results/grade6_retrieval_results.json`
- `results/grade6_retrieval_results.csv`

## Technology Stack

| Layer | Technologies |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic |
| Agent/AI integration | Groq LLM, structured output |
| Retrieval | FAISS, BM25, Reciprocal Rank Fusion |
| Embeddings | Sentence Transformers |
| Database | PostgreSQL 16, SQLAlchemy, Alembic |
| Document processing | PyMuPDF |
| Authentication | Clerk |
| Observability | LangSmith, LangSmith Python SDK |
| Frontend | React 19, TypeScript, Vite |
| UI | Tailwind CSS, Framer Motion |
| Testing | Pytest, Vitest, Testing Library |
| Code quality | Ruff, ESLint, TypeScript |

## Project Structure

```text
Cogniva_LK/
├── backend/
│   ├── alembic/
│   ├── app/
│   │   ├── api/
│   │   ├── auth/
│   │   ├── core/
│   │   ├── db/
│   │   ├── embeddings/
│   │   ├── evaluation/
│   │   ├── grounding/
│   │   ├── ingestion/
│   │   ├── llm/
│   │   ├── models/
│   │   ├── observability/
│   │   ├── repositories/
│   │   ├── retrieval/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── storage/
│   ├── evaluation/
│   │   ├── dataset/
│   │   ├── results/
│   │   └── run_grade6_benchmark.py
│   └── tests/
│
└── frontend/
    └── src/
        ├── api/
        ├── auth/
        ├── components/
        ├── features/
        ├── hooks/
        ├── lib/
        ├── pages/
        ├── styles/
        └── theme/
```

## Getting Started

### Prerequisites

- Python 3.12+
- uv
- Node.js
- Docker
- PostgreSQL
- Clerk development credentials
- Groq API key
- LangSmith API key (for tracing and observability)

### Backend Setup

```powershell
cd backend
uv sync
Copy-Item .env.example .env
docker compose up -d db
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Configure the required environment variables in `backend/.env`, including database connection settings, Clerk authentication credentials, embedding model configuration and Groq API credentials.

For LangSmith tracing, also configure:

```dotenv
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your_langsmith_api_key
LANGSMITH_ENDPOINT=https://api.smith.langchain.com
LANGSMITH_PROJECT=cogniva-ai
```

### Frontend Setup

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Configure the Clerk publishable key in the frontend environment file. Never expose a Clerk secret key in a frontend environment variable.

## Testing and Quality Checks

### Backend

```powershell
cd backend
uv run pytest tests -q
uv run ruff check app tests evaluation
```

### Frontend

```powershell
cd frontend
npm run test
npm run lint
npx tsc --noEmit
npm run build
```

### Verified Backend Milestone

The latest backend regression run completed successfully:

- **545 backend tests passed.**
- LangSmith tracing tests: 3 passed.
- Missing-LLM configuration regression test passed.
- Ruff checks passed for the LangSmith integration and related changes.
- Live `Cogniva Answer` trace successfully appeared in the `cogniva-ai` LangSmith project.

The previously recorded frontend verification included 53 passing tests, successful ESLint and TypeScript checks, and a successful production build. These frontend checks have not been rerun as part of the latest LangSmith milestone.

## Engineering Decisions

- **Hybrid retrieval:** Combines semantic and lexical search to handle both conceptual questions and exact textbook terminology.
- **Reciprocal Rank Fusion:** Combines rankings without requiring dense and lexical scores to share the same scale.
- **Evidence-first generation:** Prevents unnecessary LLM calls when retrieval does not provide sufficient evidence.
- **Source-grounded responses:** Checks citations and answer support against retrieved passages.
- **Privacy-conscious observability:** Uses LangSmith to inspect pipeline execution and quality metadata without intentionally recording raw student content.
- **Database-backed indexing:** Keeps persisted document and embedding data independent of rebuildable search indexes.
- **User-scoped access:** Applies ownership checks to protect collections and their associated resources.
- **Automated evaluation:** Uses labelled textbook-page relevance data to measure retrieval performance.

## Current Limitations and Future Improvements

- OCR support for scanned and image-only PDFs.
- Improved multilingual embeddings for Sinhala and Tamil learning materials.
- Expanded retrieval and answer-generation benchmarks.
- End-to-end answer correctness and citation evaluation.
- Further investigation of citation-verification failures identified through LangSmith traces.
- Distributed background processing for larger deployments.
- Streaming AI responses and more advanced personalised learning recommendations.

## Acknowledgements

Educational source materials are provided by the Educational Publications Department of Sri Lanka. Cogniva LK does not claim ownership of third-party educational content. All rights remain with their respective owners.
