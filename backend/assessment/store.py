"""Coleção AI Engineer no Qdrant: vetor denso com HNSW e vetor esparso."""

import hashlib
import math
import os
import re
import time
import urllib.error
from pathlib import Path

import urllib.request
import json

from qdrant_client import QdrantClient, models

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "qdrant_data"
COLLECTION = "ai-engineer"
COLLECTIONS = ("ai-engineer", "data", "fullstack")
DENSE = "dense"
SPARSE = "sparse"
DENSE_SIZE = 768


def client() -> QdrantClient:
    DATA.mkdir(parents=True, exist_ok=True)
    return QdrantClient(path=str(DATA))


def _token(text: str) -> list[str]:
    plain = text.lower()
    return [word for word in re.findall(r"[a-z0-9áàâãéêíóôõúç]+", plain) if len(word) > 2]


def sparse_of(text: str) -> models.SparseVector:
    weights: dict[int, float] = {}
    for word in _token(text):
        index = int(hashlib.sha256(word.encode()).hexdigest()[:8], 16) % 200_000
        weights[index] = weights.get(index, 0.0) + 1.0
    indices = list(weights)
    values = [1.0 + math.log(weight) for weight in weights.values()]
    return models.SparseVector(indices=indices, values=values)


def _api_key() -> str:
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"]
    env = ROOT.parent / ".env"
    for line in env.read_text(encoding="utf-8").splitlines():
        if line.startswith("GEMINI_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("GEMINI_API_KEY ausente")


def dense_of(text: str) -> list[float]:
    body = json.dumps(
        {
            "content": {"parts": [{"text": text}]},
            "outputDimensionality": DENSE_SIZE,
        }
    ).encode()
    request_body = body
    payload = None
    for attempt in range(5):
        request = urllib.request.Request(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-001:embedContent",
            data=request_body,
            headers={"Content-Type": "application/json", "x-goog-api-key": _api_key()},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                payload = json.load(response)
            break
        except urllib.error.HTTPError as error:
            if error.code not in (429, 503) or attempt == 4:
                raise
            time.sleep(2 * (attempt + 1))
    if payload is None:
        raise RuntimeError("Embedding sem resposta")
    values = payload["embedding"]["values"]
    if len(values) != DENSE_SIZE:
        raise RuntimeError(f"Embedding veio com {len(values)} dimensões")
    return values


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


def _upsert(db: QdrantClient, name: str, area: str, chunks: list[dict[str, str]], replace: bool = False) -> int:
    names = [item.name for item in db.get_collections().collections]
    if replace and name in names:
        db.delete_collection(name)
        names.remove(name)
    if name not in names:
        _create(db, name)
    points = []
    for number, chunk in enumerate(chunks, start=1):
        text = f"{chunk['title']}\n{chunk['text']}"
        points.append(
            models.PointStruct(
                id=number,
                vector={DENSE: dense_of(text), SPARSE: sparse_of(text)},
                payload={"title": chunk["title"], "text": chunk["text"], "area": area},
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


def _search(db: QdrantClient, query: str, limit: int, collection: str = COLLECTION) -> list[dict[str, str]]:
    hits = db.query_points(
        collection_name=collection,
        prefetch=[
            models.Prefetch(query=dense_of(query), using=DENSE, limit=limit),
            models.Prefetch(query=sparse_of(query), using=SPARSE, limit=limit),
        ],
        query=models.FusionQuery(fusion=models.Fusion.RRF),
        limit=limit,
        with_payload=True,
    )
    found = []
    for point in hits.points:
        payload = point.payload or {}
        found.append({"title": str(payload.get("title", "")), "text": str(payload.get("text", ""))})
    return found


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
