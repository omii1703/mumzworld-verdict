"""
src/validate.py — Parse raw LLM JSON into MomsVerdict and apply the uncertainty gate.
"""
import json
from pydantic import ValidationError
from typing import Optional
from src.schema import MomsVerdict

INSUFFICIENT_EN = "Not enough review data to form a reliable verdict on this product."
INSUFFICIENT_AR = "لا تتوفر مراجعات كافية لتقييم هذا المنتج بشكل موثوق."
MIN_REVIEWS_THRESHOLD = 10


def apply_uncertainty_gate(verdict: MomsVerdict) -> MomsVerdict:
    """
    Enforce post-processing rules that override LLM output.
    Applied in order; Rule 1 returns early.
    """
    # Rule 1 — Too few reviews
    if verdict.review_count_used < MIN_REVIEWS_THRESHOLD:
        verdict.insufficient_data = True
        verdict.verdict_en = INSUFFICIENT_EN
        verdict.verdict_ar = INSUFFICIENT_AR
        verdict.confidence = 0.0
        verdict.pros_en = []
        verdict.cons_en = []
        verdict.pros_ar = []
        verdict.cons_ar = []
        verdict.low_confidence_reason = (
            f"Only {verdict.review_count_used} review chunks available "
            f"(minimum {MIN_REVIEWS_THRESHOLD})"
        )
        return verdict

    # Rule 2 — Low confidence, truncate claims
    if verdict.confidence < 0.4 and not verdict.insufficient_data:
        verdict.pros_en = verdict.pros_en[:2]
        verdict.cons_en = verdict.cons_en[:2]
        verdict.pros_ar = verdict.pros_ar[:2]
        verdict.cons_ar = verdict.cons_ar[:2]
        if verdict.low_confidence_reason is None:
            verdict.low_confidence_reason = (
                "Reviews are contradictory or insufficient for high confidence"
            )

    # Rule 3 — LLM marked insufficient
    if verdict.insufficient_data:
        verdict.pros_en = []
        verdict.cons_en = []
        verdict.pros_ar = []
        verdict.cons_ar = []
        verdict.confidence = min(verdict.confidence, 0.3)

    return verdict


def safe_parse(
    raw_json: str, product_id: str, product_name: str
) -> Optional[MomsVerdict]:
    """
    Safely parse raw JSON string into MomsVerdict.
    Returns None on any failure, printing a descriptive error.
    """
    try:
        verdict = MomsVerdict.model_validate_json(raw_json)
        verdict = apply_uncertainty_gate(verdict)
        return verdict
    except ValidationError as e:
        print(f"[SCHEMA VALIDATION ERROR] {product_id}: {e}")
        return None
    except json.JSONDecodeError as e:
        print(f"[JSON PARSE ERROR] {product_id}: {e}")
        print(f"  First 200 chars of raw: {raw_json[:200]}")
        return None
    except Exception as e:
        print(f"[UNEXPECTED ERROR] {product_id}: {e}")
        return None


# ── Self-tests ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import json as _json

    # Test 1: Valid verdict round-trip
    valid_data = {
        "product_name": "Test Stroller",
        "product_id": "test-001",
        "verdict_en": "A solid choice for new moms who need a compact stroller.",
        "verdict_ar": "خيار جيد للأمهات الجدد اللي تحتاجون عربية خفيفة.",
        "overall_rating": 4.0,
        "confidence": 0.75,
        "pros_en": ["Lightweight", "Easy to fold"],
        "cons_en": ["No cup holder"],
        "pros_ar": ["خفيف الوزن"],
        "cons_ar": ["لا يوجد حامل كوب"],
        "review_count_used": 40,
        "insufficient_data": False,
    }
    result = safe_parse(_json.dumps(valid_data), "test-001", "Test Stroller")
    assert result is not None, "Test 1 FAILED: valid data returned None"
    print("Test 1 PASSED: valid verdict parsed correctly")

    # Test 2: Invalid JSON → None
    result2 = safe_parse("not json at all", "t-001", "Test")
    assert result2 is None, "Test 2 FAILED: bad JSON should return None"
    print("Test 2 PASSED: bad JSON returns None")

    # Test 3: Low review count → gate fires
    low_count_data = {**valid_data, "review_count_used": 3}
    v3 = MomsVerdict(**low_count_data)
    v3 = apply_uncertainty_gate(v3)
    assert v3.insufficient_data is True, "Test 3 FAILED: gate should fire"
    print("Test 3 PASSED: uncertainty gate fires on sparse reviews")

    # Test 4: Low confidence → pros/cons truncated to max 2
    low_conf_data = {
        **valid_data,
        "confidence": 0.3,
        "review_count_used": 50,
        "pros_en": ["a", "b", "c", "d"],
        "cons_en": ["x", "y", "z"],
        "pros_ar": ["أ", "ب", "ج"],
        "cons_ar": ["س", "ش"],
    }
    v4 = MomsVerdict(**low_conf_data)
    v4 = apply_uncertainty_gate(v4)
    assert len(v4.pros_en) <= 2, "Test 4 FAILED: pros_en should be ≤ 2"
    print("Test 4 PASSED: low confidence truncates pros/cons")

    print("\nAll validate.py tests passed")
