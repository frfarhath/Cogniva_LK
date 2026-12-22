"""In-memory BM25 keyword index, one per collection (derived data, like FAISS)."""
import heapq
import math
import threading
import uuid
from collections import Counter, OrderedDict, defaultdict
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass

from app.grounding.text import content_tokens

K1 = 1.5
B = 0.75
CACHE_SIZE = 8


@dataclass(frozen=True, slots=True)
class LexicalHit:
    chunk_id: uuid.UUID
    score: float


class Bm25Index:
    def __init__(self, chunk_ids: Sequence[uuid.UUID], texts: Sequence[str]) -> None:
        self._ids = list(chunk_ids)
        self._postings: dict[str, list[tuple[int, int]]] = defaultdict(list)
        self._lengths: list[int] = []
        for position, text in enumerate(texts):
            tokens = content_tokens(text)
            self._lengths.append(len(tokens))
            for term, tf in Counter(tokens).items():
                self._postings[term].append((position, tf))
        self._avg = sum(self._lengths) / len(self._lengths) if self._lengths else 0.0

    def search(
        self, query: str, *, top_k: int, allowed: Collection[uuid.UUID] | None = None
    ) -> list[LexicalHit]:
        terms = set(content_tokens(query))
        total = len(self._ids)
        if not terms or total == 0:
            return []
        scores: defaultdict[int, float] = defaultdict(float)
        for term in terms:
            posting = self._postings.get(term)
            if not posting:
                continue
            idf = math.log(1 + (total - len(posting) + 0.5) / (len(posting) + 0.5))
            for position, tf in posting:
                if allowed is not None and self._ids[position] not in allowed:
                    continue
                norm = 1 - B + B * self._lengths[position] / (self._avg or 1.0)
                scores[position] += idf * tf * (K1 + 1) / (tf + K1 * norm)
        best = heapq.nlargest(top_k, scores.items(), key=lambda item: item[1])
        return [LexicalHit(self._ids[position], score) for position, score in best]


class LexicalCache:
    """Keeps the BM25 index of recent collections. A new FAISS build_id means a rebuild."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._items: OrderedDict[uuid.UUID, tuple[str, Bm25Index]] = OrderedDict()

    def get(
        self, collection_id: uuid.UUID, build_id: str, loader: Callable[[], Bm25Index]
    ) -> Bm25Index:
        with self._lock:
            cached = self._items.get(collection_id)
            if cached is not None and cached[0] == build_id:
                self._items.move_to_end(collection_id)
                return cached[1]
        index = loader()  # built outside the lock: slow for big collections
        with self._lock:
            self._items[collection_id] = (build_id, index)
            self._items.move_to_end(collection_id)
            while len(self._items) > CACHE_SIZE:
                self._items.popitem(last=False)
        return index

    def drop(self, collection_id: uuid.UUID) -> None:
        with self._lock:
            self._items.pop(collection_id, None)