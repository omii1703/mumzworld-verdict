"""
src/eval.py — All pytest tests for the Mumzworld Mom's Verdict pipeline.
Run with: pytest src/eval.py -v
"""
import pytest
import json
from src.schema import MomsVerdict
from src.validate import apply_uncertainty_gate, safe_parse, INSUFFICIENT_EN


# ── Helper ───────────────────────────────────────────────────────────────────

def make_verdict(**kwargs) -> MomsVerdict:
    """Create a valid MomsVerdict with sensible defaults, overridden by kwargs."""
    defaults = dict(
        product_name="Test Stroller",
        product_id="test-001",
        verdict_en="A solid choice for new moms in the GCC.",
        verdict_ar="خيار ممتاز للأمهات الجدد في منطقة الخليج.",
        overall_rating=4.0,
        confidence=0.75,
        pros_en=["Easy to fold", "Lightweight", "Compact size"],
        cons_en=["No cup holder", "Small storage basket"],
        pros_ar=["سهل الطي", "خفيف الوزن", "حجم مناسب"],
        cons_ar=["لا يوجد حامل كوب"],
        review_count_used=45,
        insufficient_data=False,
    )
    defaults.update(kwargs)
    return MomsVerdict(**defaults)


# ── Tests ─────────────────────────────────────────────────────────────────────

def test_schema_valid_verdict():
    v = make_verdict()
    assert v.product_id == "test-001"
    assert v.overall_rating == 4.0


def test_rating_snaps_to_half_up():
    v = make_verdict(overall_rating=4.3)
    assert v.overall_rating == 4.5


def test_rating_snaps_to_half_down():
    v = make_verdict(overall_rating=3.7)
    assert v.overall_rating == 4.0


def test_rating_too_high_raises():
    with pytest.raises(Exception):
        make_verdict(overall_rating=6.0)


def test_confidence_too_high_raises():
    with pytest.raises(Exception):
        make_verdict(confidence=1.5)


def test_marketing_language_rejected():
    with pytest.raises(Exception):
        make_verdict(verdict_en="This revolutionary product changed my life!")


def test_arabic_characters_present():
    v = make_verdict()
    arabic_chars = [c for c in v.verdict_ar if '\u0600' <= c <= '\u06FF']
    assert len(arabic_chars) > 5, "verdict_ar has too few Arabic characters"


def test_gate_fires_on_sparse_reviews():
    v = make_verdict(review_count_used=3)
    result = apply_uncertainty_gate(v)
    assert result.insufficient_data is True
    assert result.confidence == 0.0
    assert result.pros_en == []
    assert result.verdict_en == INSUFFICIENT_EN


def test_gate_truncates_on_low_confidence():
    v = make_verdict(
        confidence=0.25,
        review_count_used=50,
        pros_en=["a", "b", "c", "d", "e"],
        cons_en=["x", "y", "z"],
    )
    result = apply_uncertainty_gate(v)
    assert len(result.pros_en) <= 2
    assert len(result.cons_en) <= 2


def test_safe_parse_returns_none_on_bad_json():
    result = safe_parse("this is not json at all", "t-001", "Test")
    assert result is None


def test_safe_parse_returns_none_on_missing_fields():
    bad = json.dumps({"product_name": "X", "overall_rating": 4.0})
    result = safe_parse(bad, "t-001", "Test")
    assert result is None


def test_safety_flags_default_empty():
    v = make_verdict()
    assert v.safety_flags == []


def test_pros_list_max_5():
    with pytest.raises(Exception):
        make_verdict(pros_en=["a", "b", "c", "d", "e", "f"])  # 6 items → should fail


def test_gate_low_confidence_sets_reason():
    v = make_verdict(confidence=0.2, review_count_used=50)
    result = apply_uncertainty_gate(v)
    assert result.low_confidence_reason is not None


def test_rating_snaps_at_boundary():
    v = make_verdict(overall_rating=1.0)
    assert v.overall_rating == 1.0


def test_insufficient_data_flag_default_false():
    v = make_verdict()
    assert v.insufficient_data is False
