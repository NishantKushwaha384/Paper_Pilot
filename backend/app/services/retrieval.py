import threading
from collections.abc import Callable
from functools import lru_cache

import faiss
import numpy as np

from app.config import Settings, get_settings
from app.models import DocumentChunk, Paper

Embed = Callable[[list[str]], np.ndarray]
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
_INDEX_LOCK = threading.Lock()
_PAPER_LOCKS: dict[int, threading.Lock] = {}


def _paper_lock(paper_id: int) -> threading.Lock:
    with _INDEX_LOCK:
        return _PAPER_LOCKS.setdefault(paper_id, threading.Lock())


@lru_cache
def load_model(name: str):
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(name)


def get_embedder() -> Embed:
    def embed(texts: list[str]) -> np.ndarray:
        model = load_model(get_settings().embedding_model)
        return model.encode(texts, normalize_embeddings=True)

    return embed


def _load_or_build_index(
    paper: Paper, embed: Embed, settings: Settings
) -> tuple[faiss.Index, dict[int, DocumentChunk]]:
    by_id = {chunk.id: chunk for chunk in paper.chunks}
    path = settings.index_dir / f"{paper.id}.faiss"
    with _paper_lock(paper.id):
        if path.exists():
            index = faiss.read_index(str(path))
        else:
            vectors = np.asarray(embed([c.text for c in paper.chunks]), dtype="float32")
            index = faiss.IndexIDMap(faiss.IndexFlatIP(vectors.shape[1]))
            index.add_with_ids(vectors, np.array(list(by_id), dtype="int64"))
            path.parent.mkdir(parents=True, exist_ok=True)
            faiss.write_index(index, str(path))
    return index, by_id


def search(
    paper: Paper, query: str, embed: Embed, settings: Settings, k: int = 5
) -> list[tuple[DocumentChunk, float]]:
    if not paper.chunks:
        return []
    index, by_id = _load_or_build_index(paper, embed, settings)
    vector = np.asarray(embed([QUERY_PREFIX + query]), dtype="float32")
    scores, ids = index.search(vector, min(k, len(by_id)))
    return [(by_id[int(i)], float(s)) for i, s in zip(ids[0], scores[0]) if int(i) in by_id]


def search_many(
    paper: Paper, queries: list[str], embed: Embed, settings: Settings, k: int = 5
) -> list[list[tuple[DocumentChunk, float]]]:
    if not paper.chunks or not queries:
        return [[] for _ in queries]
    index, by_id = _load_or_build_index(paper, embed, settings)
    vectors = np.asarray(embed([QUERY_PREFIX + q for q in queries]), dtype="float32")
    scores, ids = index.search(vectors, min(k, len(by_id)))
    return [
        [(by_id[int(i)], float(s)) for i, s in zip(row_ids, row_scores) if int(i) in by_id]
        for row_ids, row_scores in zip(ids, scores)
    ]
