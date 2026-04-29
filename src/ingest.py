"""
src/ingest.py — Load reviews.json and chunk reviews by sentence.
"""
import json
import re
from pathlib import Path
from typing import List, Dict, Any


def load_reviews(path: str = "data/reviews.json") -> List[Dict]:
    """Load reviews from JSON file and return as list of dicts."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def chunk_review(review: Dict) -> List[Dict]:
    """
    Split one review into sentence-level chunks.
    Each chunk inherits the review's metadata.
    """
    text = review["text"]
    # Split on sentence-ending punctuation (including Arabic ؟ and ،)
    sentences = re.split(r'(?<=[.!?؟،])\s+', text)
    # Filter out very short fragments
    sentences = [s.strip() for s in sentences if len(s.strip()) >= 8]

    if not sentences:
        return [review]

    chunks = []
    for sentence in sentences:
        chunks.append(
            {
                "text": sentence,
                "product_id": review["product_id"],
                "product_name": review["product_name"],
                "rating": review["rating"],
                "lang": review["lang"],
            }
        )
    return chunks


def load_and_chunk(path: str = "data/reviews.json") -> List[Dict]:
    """Load all reviews and return all chunks as a flat list."""
    reviews = load_reviews(path)
    chunks = []
    for review in reviews:
        chunks.extend(chunk_review(review))
    print(f"Loaded {len(reviews)} reviews → {len(chunks)} chunks")
    return chunks


if __name__ == "__main__":
    chunks = load_and_chunk()

    print("\nFirst 3 chunks:")
    for c in chunks[:3]:
        print(f"  [{c['rating']}★] {c['text'][:80]}")

    ar_chunks = [c for c in chunks if c["lang"] == "ar"]
    en_chunks = [c for c in chunks if c["lang"] == "en"]
    print(f"\nArabic chunks: {len(ar_chunks)}")
    print(f"English chunks: {len(en_chunks)}")
