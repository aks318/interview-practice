"""
Ingest one release file into Qdrant, release by release.

Usage:
    python index.py releases/release-1.0.0.md
    python index.py releases/release-1.1.0.md
"""
import hashlib
import sys
import uuid
from pathlib import Path

from fastembed import TextEmbedding
from qdrant_client import QdrantClient, models

QDRANT_URL = "http://localhost:6333"
COLLECTION = "shift_scheduler_docs"
MODEL_NAME = "BAAI/bge-small-en-v1.5"      # small local embedding model, 384 dimensions
VECTOR_SIZE = 384

client = QdrantClient(url=QDRANT_URL)
embedder = TextEmbedding(MODEL_NAME)       # downloads the model once (~130 MB), then cached


# ---------------------------------------------------------------------------
# 1. Read the file: front matter (metadata) + body
# ---------------------------------------------------------------------------
def parse_front_matter(text: str) -> tuple[dict, str]:
    """Split '---\\nkey: value\\n---\\nbody' into ({key: value}, body)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("file must start with a '---' front matter block")
    end = lines.index("---", 1)                         # closing '---'
    meta = {}
    for line in lines[1:end]:
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip()
    body = "\n".join(lines[end + 1:])
    return meta, body


# ---------------------------------------------------------------------------
# 2. Chunk by heading: every '## Feature' + the text under it = one chunk
# ---------------------------------------------------------------------------
def split_by_heading(body: str) -> list[dict]:
    chunks, feature, content = [], None, []
    for line in body.splitlines():
        if line.startswith("## "):                      # a new feature starts
            if feature:
                chunks.append({"feature": feature, "content": "\n".join(content).strip()})
            feature, content = line[3:].strip(), []
        elif feature:                                   # lines before the first '##' (title) are skipped
            content.append(line)
    if feature:
        chunks.append({"feature": feature, "content": "\n".join(content).strip()})
    return chunks


# ---------------------------------------------------------------------------
# 3. Qdrant helpers
# ---------------------------------------------------------------------------
def ensure_collection():
    if client.collection_exists(COLLECTION):
        return
    client.create_collection(
        collection_name=COLLECTION,
        vectors_config=models.VectorParams(size=VECTOR_SIZE, distance=models.Distance.COSINE),
    )
    # Indexes on the fields we filter by (makes filtered search fast)
    for field in ["doc_id", "feature", "release"]:
        client.create_payload_index(COLLECTION, f"metadata.{field}", models.PayloadSchemaType.KEYWORD)
    client.create_payload_index(COLLECTION, "metadata.is_active", models.PayloadSchemaType.BOOL)
    print(f"created collection '{COLLECTION}'")


def point_id(doc_id: str, release: str, feature: str) -> str:
    """Same doc + release + feature -> same ID, so re-running a file overwrites instead of duplicating."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{doc_id}/{release}/{feature}"))


def active_filter(doc_id: str, feature: str) -> models.Filter:
    return models.Filter(must=[
        models.FieldCondition(key="metadata.doc_id", match=models.MatchValue(value=doc_id)),
        models.FieldCondition(key="metadata.feature", match=models.MatchValue(value=feature)),
        models.FieldCondition(key="metadata.is_active", match=models.MatchValue(value=True)),
    ])


def find_active(doc_id: str, feature: str):
    points, _ = client.scroll(COLLECTION, scroll_filter=active_filter(doc_id, feature),
                              limit=1, with_payload=True)
    return points[0] if points else None


# ---------------------------------------------------------------------------
# 4. Ingest one release file
# ---------------------------------------------------------------------------
def ingest(path: Path):
    meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
    doc_id, release = meta["doc_id"], meta["release"]
    chunks = split_by_heading(body)
    print(f"{path.name}: doc_id={doc_id} release={release} features={len(chunks)}")

    ensure_collection()

    to_upsert, to_deactivate = [], []
    for chunk in chunks:
        text = f"{chunk['feature']}\n{chunk['content']}"             # heading + content = what we embed
        content_hash = hashlib.sha256(text.encode()).hexdigest()
        current = find_active(doc_id, chunk["feature"])

        if current and current.payload["metadata"]["content_hash"] == content_hash:
            print(f"  skip      {chunk['feature']}  (unchanged)")
            continue

        if current and current.payload["metadata"]["release"] != release:
            # an older release of this feature is active -> deactivate it AFTER the new one is saved
            to_deactivate.append(current.id)
            print(f"  update    {chunk['feature']}  ({current.payload['metadata']['release']} -> {release})")
        else:
            print(f"  insert    {chunk['feature']}")

        to_upsert.append({
            "id": point_id(doc_id, release, chunk["feature"]),
            "text": text,
            "payload": {
                "page_content": text,                   # LangChain reads the text from here
                "metadata": {                           # ... and the metadata from here
                    "doc_id": doc_id,
                    "release": release,
                    "release_date": meta.get("release_date"),
                    "feature": chunk["feature"],
                    "content_hash": content_hash,
                    "is_active": True,
                    "source_file": path.name,
                },
            },
        })

    if not to_upsert:
        print("nothing to ingest")
        return

    vectors = list(embedder.embed([item["text"] for item in to_upsert]))   # one batch call
    client.upsert(COLLECTION, points=[
        models.PointStruct(id=item["id"], vector=vec.tolist(), payload=item["payload"])
        for item, vec in zip(to_upsert, vectors)
    ])
    print(f"upserted {len(to_upsert)} point(s)")

    if to_deactivate:                                   # only now: new versions are safely stored
        client.set_payload(COLLECTION, payload={"is_active": False}, key="metadata", points=to_deactivate)
        print(f"deactivated {len(to_deactivate)} old point(s)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python index.py <release-file.md>")
    ingest(Path(sys.argv[1]))