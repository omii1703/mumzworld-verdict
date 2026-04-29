"""
src/synthesize.py — Call the LLM via OpenRouter and return the raw JSON string.
Does NOT parse or validate. That's validate.py's job.
"""
import json
import os
from collections import Counter
from typing import List, Dict

from openai import OpenAI
from dotenv import load_dotenv
from src.schema import MomsVerdict

load_dotenv()

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY"),
)
MODEL = os.getenv("MODEL", "qwen/qwen-2.5-72b-instruct")

SYSTEM_PROMPT = """You are a product analyst for Mumzworld, the GCC's largest baby and mother e-commerce platform.
Synthesize customer reviews into a structured Mom's Verdict.

═══════════════════════════════════
HOW TO CALCULATE overall_rating:
═══════════════════════════════════
Use the RATING DISTRIBUTION provided in the user message.
Formula: (5×count5 + 4×count4 + 3×count3 + 2×count2 + 1×count1) / total
Snap result to nearest 0.5.
Example: weighted avg 3.7 → overall_rating = 4.0. weighted avg 3.3 → 3.5.
NEVER output 4.0 unless the calculation actually produces a value between 3.75 and 4.25.

═══════════════════════════════════
HOW TO CALCULATE confidence:
═══════════════════════════════════
Start at 1.0 and apply these penalties:

  Review count:
    fewer than 10 chunks  → subtract 0.6 (also set insufficient_data=true)
    10 to 20 chunks       → subtract 0.3
    21 to 40 chunks       → subtract 0.1
    more than 40 chunks   → subtract 0.0

  Agreement level (use the positive_pct and negative_pct from user message):
    negative reviews more than 50% → subtract 0.35
    negative reviews 30% to 50%    → subtract 0.2
    negative reviews 15% to 30%    → subtract 0.1
    negative reviews under 15%     → subtract 0.0

  Contradiction penalty:
    if positive_pct and negative_pct are both above 30% → subtract 0.15 extra (split opinions)

  confidence = max(0.0, min(1.0, 1.0 - total_penalties))
  Round to 2 decimal places.
  NEVER output exactly 0.80 unless calculation produces exactly 0.80.

Examples:
  60 chunks, 85% positive → 1.0 - 0.0 - 0.0 = 1.0 → output 0.92 (slight caution)
  15 chunks, 50% positive → 1.0 - 0.3 - 0.2 - 0.15 = 0.35
  8 chunks                → 1.0 - 0.6 = 0.4, insufficient_data=true

═══════════════════════════════════
CONTENT RULES:
═══════════════════════════════════
1. verdict_ar must be written fresh as a NATIVE Gulf Arabic (خليجي) speaker.
   Do NOT translate verdict_en into Arabic. Write it independently.
2. verdict_en must sound like a trusted friend, not a marketing brochure.
   Never use: revolutionary, amazing, game-changer, best ever, incredible, perfect.
3. Only list pros/cons directly found in the reviews. Never pad the list.
4. If fewer than 3 genuine pros exist in the reviews, list only what you found.
5. safety_flags: populate ONLY when reviews explicitly mention a safety concern.
6. low_confidence_reason: always populate this when confidence < 0.6. Be specific.
7. Return ONLY a valid JSON object. No markdown fences, no preamble.
   Output must start with { and end with }
"""


def compute_rating_stats(chunks: List[Dict]) -> Dict:
    """Compute rating distribution and summary stats from a list of chunks."""
    counts = Counter(c["rating"] for c in chunks)
    total = len(chunks)
    dist = {i: counts.get(i, 0) for i in range(1, 6)}
    positive = dist[4] + dist[5]
    negative = dist[1] + dist[2]
    weighted_avg = (
        sum(star * count for star, count in dist.items()) / total if total > 0 else 0
    )
    return {
        "distribution": dist,
        "total": total,
        "positive_pct": round(positive / total * 100) if total > 0 else 0,
        "negative_pct": round(negative / total * 100) if total > 0 else 0,
        "weighted_avg": round(weighted_avg, 2),
    }


def format_chunks_for_prompt(chunks: List[Dict]) -> str:
    """Format retrieved chunks into a readable string for the LLM prompt."""
    lines = []
    for chunk in chunks:
        rating = chunk["rating"]
        lang = chunk["lang"]
        text = chunk["text"]
        stars = "★" * rating + "☆" * (5 - rating)
        lines.append(f"{stars} [{lang.upper()}] {text}")
    return "\n".join(lines)


def synthesize(product_id: str, product_name: str, chunks: List[Dict]) -> str:
    """
    Call the LLM and return the RAW JSON string (not parsed).
    Strips markdown fences if the model ignored the no-fence instruction.
    """
    schema_str = json.dumps(MomsVerdict.model_json_schema(), indent=2)
    review_text = format_chunks_for_prompt(chunks)

    # Build rating stats to anchor the LLM's numeric calculations
    stats = compute_rating_stats(chunks)
    dist = stats["distribution"]
    dist_str = "  |  ".join(f"{s}★: {dist[s]}" for s in range(5, 0, -1))

    user_message = f"""Product: {product_name} (ID: {product_id})
Total review chunks provided: {stats['total']}

RATING DISTRIBUTION — use this to calculate overall_rating and confidence:
  {dist_str}
  Positive (4★+5★): {stats['positive_pct']}%  |  Negative (1★+2★): {stats['negative_pct']}%
  Weighted average: {stats['weighted_avg']} — your overall_rating must be close to this, snapped to nearest 0.5

Individual review chunks:
{review_text}

Output schema:
{schema_str}

Synthesize the Mom's Verdict now. Use the rating distribution numbers above \
to calculate overall_rating and confidence. Do NOT use a default value like 4.0 or 0.8."""

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        temperature=0.2,
        max_tokens=1500,
    )

    raw = response.choices[0].message.content.strip()

    # Strip markdown fences if model ignored instructions
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1]   # remove first line (```json)
        raw = raw.rsplit("```", 1)[0] # remove trailing ```
        raw = raw.strip()

    return raw


if __name__ == "__main__":
    from src.embed import build_index, retrieve_for_product, DEFAULT_ASPECTS

    products = [
        ("stroller-001", "Joie Litetrax 4 Stroller"),
        ("formula-001", "Aptamil Stage 1 Formula"),
        ("monitor-001", "Motorola VM75 Baby Monitor"),
    ]

    col, client_db = build_index()
    for pid, pname in products:
        chunks = retrieve_for_product(col, pid, DEFAULT_ASPECTS)
        stats = compute_rating_stats(chunks)
        print(f"\n{'='*50}")
        print(f"{pname}: {len(chunks)} chunks, weighted avg {stats['weighted_avg']}")
        raw = synthesize(pid, pname, chunks)
        print("Raw LLM output (first 300 chars):")
        print(raw[:300])
