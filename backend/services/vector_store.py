import hashlib
import re
import uuid

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

from config import QDRANT_URL, QDRANT_API_KEY

client = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY or None)

EMBEDDING_DIM = 768  # dimension of Gemini's text-embedding-004


def collection_name_for_repo(github_url: str) -> str:
    """Turns a GitHub URL into a safe, unique Qdrant collection name."""
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", github_url.lower()).strip("_")
    short_hash = hashlib.md5(github_url.encode()).hexdigest()[:8]
    return f"repo_{slug[-40:]}_{short_hash}"


def collection_exists(name: str) -> bool:
    collections = client.get_collections().collections
    return any(c.name == name for c in collections)


def create_collection(name: str):
    client.recreate_collection(
        collection_name=name,
        vectors_config=VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE),
    )


def upsert_chunks(collection: str, chunks: list[dict], vectors: list[list[float]]):
    points = []
    for chunk, vector in zip(chunks, vectors):
        points.append(PointStruct(
            id=str(uuid.uuid4()),
            vector=vector,
            payload={
                "text": chunk["text"],
                **chunk["metadata"],
            },
        ))
    # batch upsert in chunks of 100 to keep requests light
    for i in range(0, len(points), 100):
        client.upsert(collection_name=collection, points=points[i:i + 100])



def search(collection: str, query_vector: list[float], top_k: int = 8) -> list[dict]:
    results = client.query_points(
        collection_name=collection,
        query=query_vector,
        limit=top_k,
    ).points
    return [
        {
            "text": r.payload.get("text", ""),
            "file_path": r.payload.get("file_path", ""),
            "score": r.score,
        }
        for r in results
    ]


def list_indexed_files(collection: str) -> list[str]:
    """Returns every distinct file path stored in this collection."""
    file_paths = set()
    next_offset = None
    while True:
        points, next_offset = client.scroll(
            collection_name=collection,
            with_payload=["file_path"],
            with_vectors=False,
            limit=200,
            offset=next_offset,
        )
        for p in points:
            fp = p.payload.get("file_path")
            if fp:
                file_paths.add(fp)
        if next_offset is None:
            break
    return sorted(file_paths)


def get_chunks_for_files(collection: str, file_paths: list[str]) -> list[dict]:
    """Fetches ALL chunks belonging to specific file(s), ordered by file path.
    Used when a question names a specific file, instead of relying on similarity search."""
    from qdrant_client.models import Filter, FieldCondition, MatchAny

    points, _ = client.scroll(
        collection_name=collection,
        scroll_filter=Filter(
            must=[FieldCondition(key="file_path", match=MatchAny(any=file_paths))]
        ),
        with_payload=True,
        with_vectors=False,
        limit=500,
    )
    chunks = [
        {
            "text": p.payload.get("text", ""),
            "file_path": p.payload.get("file_path", ""),
            "score": 1.0,
        }
        for p in points
    ]
    chunks.sort(key=lambda c: c["file_path"])
    return chunks