"""Qdrant com dois vetores: denso 384 em HNSW e esparso, fundidos na busca."""

import hashlib
import json
import logging
import re
import threading
import time
import unicodedata
import zlib
from collections import Counter
from pathlib import Path

from qdrant_client import QdrantClient, models

ROOT = Path(__file__).resolve().parents[1]
logger = logging.getLogger(__name__)
DATA = ROOT / "qdrant_data"
COLLECTION = "ai-engineer"
COLLECTIONS = ("ai-engineer", "data", "fullstack")
DENSE = "dense"
SPARSE = "sparse"
DENSE_SIZE = 384
EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
STOPWORDS = {
    "a", "as", "o", "os", "um", "uma", "uns", "umas", "de", "do", "da", "dos", "das",
    "em", "no", "na", "nos", "nas", "por", "para", "com", "sem", "sob", "sobre",
    "e", "ou", "que", "se", "ao", "aos", "à", "às", "é", "ser", "foi", "são", "como",
    "mais", "menos", "muito", "muita", "já", "também", "entre", "quando", "onde",
}


_EMBEDDING_MODEL_INSTANCE = None
_EMBEDDING_MODEL_LOCK = threading.Lock()
_EMBEDDING_WARMUP_RUNNING = False


def _embedding_model():
    global _EMBEDDING_MODEL_INSTANCE
    if _EMBEDDING_MODEL_INSTANCE is not None:
        return _EMBEDDING_MODEL_INSTANCE

    with _EMBEDDING_MODEL_LOCK:
        if _EMBEDDING_MODEL_INSTANCE is not None:
            return _EMBEDDING_MODEL_INSTANCE
        started = time.perf_counter()
        print(f"[embedder] iniciando carregamento do modelo {EMBEDDING_MODEL}", flush=True)
        logger.info("embedding_model_load_started model=%s", EMBEDDING_MODEL)
        try:
            from sentence_transformers import SentenceTransformer

            _EMBEDDING_MODEL_INSTANCE = SentenceTransformer(EMBEDDING_MODEL)
        except Exception as error:
            print(
                f"[embedder] falha ao carregar {EMBEDDING_MODEL}: {type(error).__name__}: {str(error)[:200]}",
                flush=True,
            )
            logger.exception(
                "embedding_model_load_failed model=%s ms=%s",
                EMBEDDING_MODEL,
                int((time.perf_counter() - started) * 1000),
            )
            raise
        logger.info(
            "embedding_model_loaded model=%s ms=%s",
            EMBEDDING_MODEL,
            int((time.perf_counter() - started) * 1000),
        )
        print(
            f"[embedder] modelo carregado {EMBEDDING_MODEL} em {int((time.perf_counter() - started) * 1000)} ms",
            flush=True,
        )
        return _EMBEDDING_MODEL_INSTANCE


def _embedding_warmup_worker() -> None:
    global _EMBEDDING_WARMUP_RUNNING
    started = time.perf_counter()
    try:
        embed_many(["warmup"], is_query=True)
        logger.info(
            "embedding_model_warmup_complete model=%s ms=%s",
            EMBEDDING_MODEL,
            int((time.perf_counter() - started) * 1000),
        )
        print(
            f"[embedder] aquecimento concluído {EMBEDDING_MODEL} em {int((time.perf_counter() - started) * 1000)} ms",
            flush=True,
        )
    except Exception:
        # _embedding_model logs the exception and a later request can retry.
        pass
    finally:
        with _EMBEDDING_MODEL_LOCK:
            _EMBEDDING_WARMUP_RUNNING = False


def schedule_embedding_model_warmup() -> str:
    global _EMBEDDING_WARMUP_RUNNING
    with _EMBEDDING_MODEL_LOCK:
        if _EMBEDDING_MODEL_INSTANCE is not None:
            logger.info("embedding_model_warmup_skipped model=%s status=already_loaded", EMBEDDING_MODEL)
            print(f"[embedder] já estava carregado: {EMBEDDING_MODEL}", flush=True)
            return "ready"
        if _EMBEDDING_WARMUP_RUNNING:
            print(f"[embedder] aquecimento já está em andamento: {EMBEDDING_MODEL}", flush=True)
            return "loading"
        _EMBEDDING_WARMUP_RUNNING = True
    print(f"[embedder] iniciando processo de warmup: {EMBEDDING_MODEL}", flush=True)
    try:
        threading.Thread(
            target=_embedding_warmup_worker,
            name="embedding-model-warmup",
            daemon=True,
        ).start()
    except Exception as error:
        with _EMBEDDING_MODEL_LOCK:
            _EMBEDDING_WARMUP_RUNNING = False
        print(
            f"[embedder] não foi possível iniciar warmup: {type(error).__name__}: {str(error)[:200]}",
            flush=True,
        )
        logger.exception("embedding_model_warmup_schedule_failed model=%s", EMBEDDING_MODEL)
        return "failed"
    logger.info("embedding_model_warmup_scheduled model=%s", EMBEDDING_MODEL)
    return "loading"


def client() -> QdrantClient:
    DATA.mkdir(parents=True, exist_ok=True)
    return QdrantClient(path=str(DATA))


def _token(text: str) -> list[str]:
    plain = unicodedata.normalize("NFKD", text.lower())
    plain = "".join(char for char in plain if not unicodedata.combining(char))
    tokens = re.findall(r"[a-z0-9#+.-]+", plain)
    normalized = []
    for token in tokens:
        if len(token) <= 2 or token in STOPWORDS:
            continue
        # Small deterministic Portuguese suffix normalizer; avoids adding a stemmer dependency.
        for suffix in ("amentos", "imento", "imentos", "amento", "acoes", "acao", "mente", "idades", "idade", "ando", "endo", "indo", "ados", "adas", "idos", "idas", "ar", "er", "ir", "es", "s"):
            if token.endswith(suffix) and len(token) - len(suffix) >= 4:
                token = token[:-len(suffix)]
                break
        normalized.append(token)
    return normalized


def sparse_of(text: str) -> models.SparseVector:
    counts = Counter(_token(text))
    hashed_counts: dict[int, int] = {}
    for word, count in counts.items():
        index = zlib.crc32(word.encode("utf-8")) & 0x7FFFFFFF
        hashed_counts[index] = hashed_counts.get(index, 0) + count
    indices = list(hashed_counts)
    # BM25-style term-frequency saturation; Qdrant applies corpus IDF at query time.
    values = [2.2 * count / (count + 1.2) for count in hashed_counts.values()]
    return models.SparseVector(indices=indices, values=values)


def dense_of(text: str) -> list[float]:
    return embed_many([text], is_query=False)[0]


def embed_many(texts: list[str], *, is_query: bool) -> list[list[float]]:
    prefix = "query: " if is_query else "passage: "
    vectors = _embedding_model().encode(
        [prefix + text for text in texts],
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
        batch_size=32,
    )
    return vectors.tolist()


def _create(db: QdrantClient, name: str) -> None:
    db.create_collection(
        collection_name=name,
        vectors_config={
            DENSE: models.VectorParams(
                size=DENSE_SIZE,
                distance=models.Distance.COSINE,
                hnsw_config=models.HnswConfigDiff(m=16, ef_construct=128),
            )
        },
        sparse_vectors_config={SPARSE: models.SparseVectorParams(modifier=models.Modifier.IDF)},
    )


def ensure_area(area: str) -> None:
    from knowledge import CATALOG, LABELS

    chunks = CATALOG[area]
    corpus_hash = hashlib.sha256(
        json.dumps(chunks, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()
    db = client()
    try:
        names = [item.name for item in db.get_collections().collections]
        stale = False
        if area in names:
            info = db.get_collection(area)
            dense = info.config.params.vectors.get(DENSE)
            count = db.count(area, exact=True).count
            points, _ = db.scroll(area, limit=1, with_payload=True, with_vectors=False)
            old_hash = (points[0].payload or {}).get("corpus_hash") if points else None
            old_model = (points[0].payload or {}).get("embedding_model") if points else None
            stale = (
                dense is None
                or dense.size != DENSE_SIZE
                or count != len(chunks)
                or old_hash != corpus_hash
                or old_model != EMBEDDING_MODEL
            )
        if area not in names or stale:
            _upsert(db, area, LABELS.get(area, area), chunks, replace=True, corpus_hash=corpus_hash)
    finally:
        db.close()


def upsert_knowledge(chunks: list[dict[str, str]], name: str = COLLECTION, area: str = "AI Engineer") -> int:
    db = client()
    try:
        return _upsert(db, name, area, chunks)
    finally:
        db.close()


def seed_catalog(catalog: dict[str, list[dict[str, str]]], labels: dict[str, str]) -> dict[str, int]:
    db = client()
    try:
        totals = {}
        for name, chunks in catalog.items():
            totals[name] = _upsert(db, name, labels.get(name, name), chunks, replace=True)
        return totals
    finally:
        db.close()


def _upsert(
    db: QdrantClient,
    name: str,
    area: str,
    chunks: list[dict[str, str]],
    replace: bool = False,
    corpus_hash: str = "",
) -> int:
    if not corpus_hash:
        corpus_hash = hashlib.sha256(
            json.dumps(chunks, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()
    names = [item.name for item in db.get_collections().collections]
    if replace and name in names:
        db.delete_collection(name)
        names.remove(name)
    if name not in names:
        _create(db, name)
    points = []
    texts = [f"{chunk['title']}: {chunk['text']}" for chunk in chunks]
    dense_vectors = embed_many(texts, is_query=False)
    for number, (chunk, text, dense_vector) in enumerate(zip(chunks, texts, dense_vectors), start=1):
        points.append(
            models.PointStruct(
                id=number,
                vector={DENSE: dense_vector, SPARSE: sparse_of(text)},
                payload={
                    "title": chunk["title"],
                    "text": chunk["text"],
                    "area": area,
                    "section": chunk.get("section", chunk["title"]),
                    "keywords": chunk.get("keywords", []),
                    "corpus_hash": corpus_hash,
                    "embedding_model": EMBEDDING_MODEL,
                },
            )
        )
    db.upsert(name, points)
    return db.count(name, exact=True).count


def search(query: str, limit: int = 6, collection: str = COLLECTION) -> list[dict[str, str]]:
    db = client()
    try:
        return _search(db, query, limit, collection)
    finally:
        db.close()


def search_many(queries: list[str], limit: int = 2, collection: str = COLLECTION) -> list[list[dict[str, str]]]:
    """Busca vários temas reutilizando uma única conexão local do Qdrant."""
    db = client()
    try:
        return [_search(db, query, limit, collection) for query in queries]
    finally:
        db.close()


def _search(db: QdrantClient, query: str, limit: int, collection: str = COLLECTION) -> list[dict[str, str]]:
    candidate_limit = max(20, limit)
    hits = db.query_points(
        collection_name=collection,
        prefetch=[
            models.Prefetch(query=embed_many([query], is_query=True)[0], using=DENSE, limit=candidate_limit),
            models.Prefetch(query=sparse_of(query), using=SPARSE, limit=candidate_limit),
        ],
        query=models.FusionQuery(fusion=models.Fusion.RRF),
        limit=candidate_limit,
        with_payload=True,
        with_vectors=True,
    )
    candidates = []
    for point in hits.points:
        payload = point.payload or {}
        vectors = point.vector or {}
        dense_vector = vectors.get(DENSE) if isinstance(vectors, dict) else None
        candidates.append(
            {
                "title": str(payload.get("title", "")),
                "text": str(payload.get("text", "")),
                "section": str(payload.get("section", payload.get("title", ""))),
                "keywords": payload.get("keywords") or [],
                "_score": float(point.score or 0.0),
                "_vector": dense_vector,
            }
        )
    return _mmr(candidates, limit)


def _cosine(left: list[float] | None, right: list[float] | None) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    return sum(a * b for a, b in zip(left, right))


def _mmr(candidates: list[dict], limit: int, relevance_weight: float = 0.72) -> list[dict[str, str]]:
    """Greedy maximal marginal relevance over the oversampled dense candidates."""
    remaining = list(candidates)
    selected = []
    max_score = max((item["_score"] for item in remaining), default=0.0) or 1.0
    while remaining and len(selected) < limit:
        best = None
        best_value = float("-inf")
        for item in remaining:
            relevance = item["_score"] / max_score
            redundancy = max((_cosine(item["_vector"], chosen["_vector"]) for chosen in selected), default=0.0)
            value = relevance_weight * relevance - (1.0 - relevance_weight) * redundancy
            if value > best_value:
                best, best_value = item, value
        selected.append(best)
        remaining.remove(best)
        remaining = [
            item
            for item in remaining
            if _cosine(item["_vector"], best["_vector"]) < 0.92
        ]
    return [
        {key: item[key] for key in ("title", "text", "section", "keywords")}
        for item in selected
    ]


def collection_info() -> dict:
    db = client()
    try:
        return {"areas": [_info(db, name) for name in COLLECTIONS]}
    finally:
        db.close()


def _info(db: QdrantClient, name: str) -> dict:
    from knowledge import LABELS

    info = db.get_collection(name)
    dense = info.config.params.vectors[DENSE]
    return {
        "collection": name,
        "label": LABELS.get(name, name),
        "count": db.count(name, exact=True).count,
        "dense_size": dense.size,
        "hnsw_m": dense.hnsw_config.m if dense.hnsw_config else None,
        "sparse": SPARSE in (info.config.params.sparse_vectors or {}),
    }
