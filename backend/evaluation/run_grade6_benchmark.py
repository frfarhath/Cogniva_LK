import csv
import json
from collections import defaultdict
from pathlib import Path
from uuid import UUID

from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import create_db_engine, create_session_factory
from app.embeddings.factory import build_embedder
from app.evaluation.metrics import mean_metrics
from app.models.collection import Collection
from app.retrieval.faiss_store import CollectionIndexStore
from app.services import evaluation as evaluation_service

COLLECTION_ID = UUID("0c142937-0e14-45c1-8e29-7e44cdaf1fe9")
DOCUMENT_IDS = {
    "science": UUID("727fcb60-ee84-4c18-826e-74296ef1cb53"),
    "geography": UUID("fa6f9f3e-a9cc-4fe8-9ca1-aba91dcabbef"),
    "history": UUID("c80342b7-b640-4400-8720-381ac1a1805f"),
}

dataset_path = Path("evaluation/dataset/benchmark_dataset.json")
if not dataset_path.exists():
    raise FileNotFoundError(f"Dataset not found: {dataset_path}")

dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
if len(dataset) != 45:
    raise ValueError(f"Expected 45 cases, found {len(dataset)}")

counts = defaultdict(int)
cases = []

for item in dataset:
    key = item["document_key"]
    if key not in DOCUMENT_IDS:
        raise ValueError(f"Unknown document key: {key}")

    counts[item["subject"]] += 1
    relevant = frozenset((DOCUMENT_IDS[key], int(page["page_number"])) for page in item["relevant"])
    if not relevant:
        raise ValueError(f"No relevant pages: {item['case_id']}")

    cases.append(
        evaluation_service.EvalCase(
            query=item["query"],
            relevant=relevant,
        )
    )

if dict(counts) != {"Science": 15, "Geography": 15, "History": 15}:
    raise ValueError(f"Unexpected distribution: {dict(counts)}")

print("Dataset validated: 45 cases.")

settings = get_settings()
embedder = build_embedder(settings)
if embedder is None:
    raise RuntimeError("No embedding model configured.")

index_store = CollectionIndexStore(settings.faiss_dir)
engine = create_db_engine(settings)
session_factory = create_session_factory(engine)

try:
    with session_factory() as db:
        collection = db.scalar(select(Collection).where(Collection.id == COLLECTION_ID))
        if collection is None:
            raise RuntimeError("Grade 6 Benchmark collection not found.")

        print(f"Collection: {collection.name}")
        print(f"Embedding model: {settings.embedding_model}")
        print("Retrieval: hybrid (FAISS + BM25 + RRF)")
        print("Running 45 queries...")

        results, aggregate = evaluation_service.evaluate_retrieval(
            db,
            collection.owner,
            COLLECTION_ID,
            cases=cases,
            ks=[1, 3, 5],
            embedder=embedder,
            index_store=index_store,
        )

        if len(results) != 45:
            raise RuntimeError(f"Expected 45 results, got {len(results)}")

        subject_metrics = defaultdict(list)
        output_cases = []

        for item, result in zip(dataset, results, strict=True):
            subject_metrics[item["subject"]].append(result.metrics)
            output_cases.append(
                {
                    "case_id": item["case_id"],
                    "subject": item["subject"],
                    "document_key": item["document_key"],
                    "query": result.query,
                    "relevant_pages": [page["page_number"] for page in item["relevant"]],
                    "retrieved": [
                        {"document_id": str(doc_id), "page_number": page}
                        for doc_id, page in result.retrieved
                    ],
                    "metrics": result.metrics,
                }
            )

        by_subject = {
            subject: mean_metrics(metrics) for subject, metrics in subject_metrics.items()
        }

        output = {
            "benchmark": "Cogniva Grade 6 Retrieval Benchmark",
            "collection": collection.name,
            "collection_id": str(COLLECTION_ID),
            "retrieval_mode": "hybrid (FAISS + BM25 + RRF)",
            "embedding_model": settings.embedding_model,
            "total_cases": len(results),
            "ks": [1, 3, 5],
            "aggregate": aggregate,
            "by_subject": by_subject,
            "cases": output_cases,
        }

        results_dir = Path("evaluation/results")
        results_dir.mkdir(parents=True, exist_ok=True)

        json_path = results_dir / "grade6_retrieval_results.json"
        csv_path = results_dir / "grade6_retrieval_results.csv"

        json_path.write_text(
            json.dumps(output, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        fields = sorted(aggregate.keys())
        with csv_path.open("w", newline="", encoding="utf-8-sig") as file:
            writer = csv.DictWriter(
                file,
                fieldnames=[
                    "case_id",
                    "subject",
                    "document_key",
                    "query",
                    "relevant_pages",
                    "retrieved_pages",
                    *fields,
                ],
            )
            writer.writeheader()
            for row in output_cases:
                writer.writerow(
                    {
                        "case_id": row["case_id"],
                        "subject": row["subject"],
                        "document_key": row["document_key"],
                        "query": row["query"],
                        "relevant_pages": ";".join(map(str, row["relevant_pages"])),
                        "retrieved_pages": ";".join(
                            str(hit["page_number"]) for hit in row["retrieved"]
                        ),
                        **row["metrics"],
                    }
                )

        print("\n========== OVERALL ==========")
        for metric, value in aggregate.items():
            print(f"{metric}: {value:.4f}")

        print("\n========== BY SUBJECT ==========")
        for subject, metrics in by_subject.items():
            print(f"\n{subject}")
            for metric, value in metrics.items():
                print(f"  {metric}: {value:.4f}")

        print("\nSaved:", json_path.resolve())
        print("Saved:", csv_path.resolve())
        print("BENCHMARK COMPLETED: 45/45")

finally:
    engine.dispose()
