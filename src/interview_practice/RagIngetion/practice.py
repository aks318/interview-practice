from qdrant_client import QdrantClient, models
from fastembed import TextEmbedding

client = QdrantClient(url="http://localhost:6333")
embedder = TextEmbedding("BAAI/bge-small-en-v1.5")
C = "shift_scheduler_docs"


def vec(question: str) -> list[float]:
    """Question -> vector (query_embed is tuned for search queries)."""
    return list(embedder.query_embed(question))[0].tolist()


def eq(key, value):
    """Shortcut: payload field == value."""
    return models.FieldCondition(key=key, match=models.MatchValue(value=value))


def show(points):
    for p in points:
        print(f"{p.score:.3f}  {p.payload['feature']:<20} {p.payload['release']}  active={p.payload['is_active']}")


ACTIVE = eq("is_active", True)

print(client.count(C, count_filter=models.Filter(must=[
    models.FieldCondition(key="is_active", match=models.MatchValue(value=True))
])))