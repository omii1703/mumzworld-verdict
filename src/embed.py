"""
src/embed.py — Embed review chunks with a multilingual model and store in ChromaDB.
"""
import random
import chromadb
from sentence_transformers import SentenceTransformer
from src.ingest import load_and_chunk
from typing import List, Dict, Tuple

# Multilingual model trained on 50+ languages including Arabic.
# Maps EN and AR text into the same vector space (~420 MB download on first run).
MODEL_NAME = "paraphrase-multilingual-mpnet-base-v2"

COLLECTION_NAME = "mumzworld_reviews"

# Module-level model cache — loaded once, reused by both build_index and
# retrieve_for_product so query vectors use the SAME space as stored vectors.
_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    """Return the cached model, loading it on first call."""
    global _model
    if _model is None:
        print(f"Loading embedding model: {MODEL_NAME}")
        _model = SentenceTransformer(MODEL_NAME)
    return _model

DEFAULT_ASPECTS = [
    "ease of use and setup",
    "build quality and durability",
    "value for money",
    "safety concerns",
    "size and weight portability",
    "baby comfort",
    "long term reliability",
    "customer service and returns",
]


def build_index(
    reviews_path: str = "data/reviews.json",
) -> Tuple[chromadb.Collection, chromadb.Client]:
    """
    Embed all review chunks and store in an in-memory ChromaDB.
    Returns (collection, client). Keep client alive — if it goes out of scope
    the in-memory DB disappears.
    """
    chunks = load_and_chunk(reviews_path)

    model = _get_model()

    # In-memory client — fast, resets on restart.
    # For persistence across restarts use: chromadb.PersistentClient(path="./chroma_db")
    client = chromadb.Client()

    # Delete existing collection if called more than once
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass

    collection = client.create_collection(COLLECTION_NAME)

    texts = [c["text"] for c in chunks]

    print("Embedding chunks…")
    embeddings = model.encode(texts, show_progress_bar=True).tolist()

    metadatas = [
        {
            "product_id": c["product_id"],
            "product_name": c["product_name"],
            "rating": c["rating"],
            "lang": c["lang"],
        }
        for c in chunks
    ]
    ids = [f"chunk-{i}" for i in range(len(chunks))]

    collection.add(
        documents=texts,
        embeddings=embeddings,
        metadatas=metadatas,
        ids=ids,
    )

    print(f"Index built: {len(texts)} chunks embedded")
    return collection, client


def retrieve_for_product(
    collection: chromadb.Collection,
    product_id: str,
    aspect_queries: List[str],
    top_k: int = 8,
) -> List[Dict]:
    """
    For each aspect query, retrieve top_k chunks for the given product.
    Uses query_embeddings (not query_texts) so ChromaDB uses our multilingual
    model instead of its built-in all-MiniLM-L6-v2 ONNX embedder.
    Deduplicates across queries and returns a flat list.
    """
    model = _get_model()
    results = []
    seen = set()

    for query in aspect_queries:
        # Embed the query with OUR model — must match the stored vector space
        query_vec = model.encode([query]).tolist()
        r = collection.query(
            query_embeddings=query_vec,  # ← was query_texts; caused wrong embedder
            n_results=top_k,
            where={"product_id": product_id},
        )
        for doc, meta in zip(r["documents"][0], r["metadatas"][0]):
            if doc not in seen:
                seen.add(doc)
                results.append(
                    {
                        "text": doc,
                        "rating": meta["rating"],
                        "lang": meta["lang"],
                    }
                )

    # Shuffle so repeated calls don't always return identical order
    random.shuffle(results)
    return results


if __name__ == "__main__":
    col, client = build_index()
    chunks = retrieve_for_product(col, "stroller-001", DEFAULT_ASPECTS, top_k=5)
    print(f"\nRetrieved {len(chunks)} chunks for stroller-001")
    for c in chunks[:3]:
        print(f"  [{c['rating']}★] {c['text'][:80]}")
