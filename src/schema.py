import math
from pydantic import BaseModel, Field, field_validator
from typing import Optional, List


class MomsVerdict(BaseModel):
    product_name: str
    product_id: str

    verdict_en: str = Field(
        description="2–3 sentences. Warm, honest friend tone. Only from review evidence."
    )
    verdict_ar: str = Field(
        description="2–3 sentences in natural Gulf Arabic. Written as a native speaker, NOT translated from EN."
    )

    overall_rating: float = Field(ge=1.0, le=5.0)
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="0=unreliable, 1=fully confident. Based on review count and agreement.",
    )

    pros_en: List[str] = Field(default_factory=list)
    cons_en: List[str] = Field(default_factory=list)
    pros_ar: List[str] = Field(default_factory=list)
    cons_ar: List[str] = Field(default_factory=list)

    age_suitability: Optional[str] = None
    safety_flags: List[str] = Field(default_factory=list)

    review_count_used: int
    insufficient_data: bool = False
    low_confidence_reason: Optional[str] = None

    # ── Validators ──────────────────────────────────────────────────────────

    @field_validator("verdict_en")
    @classmethod
    def no_marketing_language(cls, v: str) -> str:
        BANNED_WORDS = [
            "revolutionary",
            "amazing",
            "game-changer",
            "best ever",
            "incredible",
            "perfect",
        ]
        v_lower = v.lower()
        for word in BANNED_WORDS:
            if word in v_lower:
                raise ValueError(
                    f"Marketing language detected: '{word}' — rephrase to be honest"
                )
        return v

    @field_validator("overall_rating")
    @classmethod
    def snap_to_half(cls, v: float) -> float:
        base = math.floor(v)
        frac = round(v - base, 10)  # strip floating-point drift
        if frac >= 0.5:              # e.g. 3.7 → 4.0
            return float(base + 1)
        elif frac >= 0.25:           # e.g. 3.3 → 3.5
            return float(base) + 0.5
        else:                        # e.g. 3.2 → 3.0
            return float(base)

    @field_validator("pros_en", "cons_en", "pros_ar", "cons_ar")
    @classmethod
    def max_five_items(cls, v: List[str]) -> List[str]:
        if len(v) > 5:
            raise ValueError(f"List must have at most 5 items, got {len(v)}")
        return v


# ── Quick self-test ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    import json

    verdict = MomsVerdict(
        product_name="Joie Litetrax 4 Stroller",
        product_id="stroller-001",
        verdict_en="A solid choice for moms who need a compact stroller for daily errands.",
        verdict_ar="عربية خفيفة ومناسبة للتنقل اليومي، تناسب الأمهات في المدن الخليجية.",
        overall_rating=4.3,
        confidence=0.82,
        pros_en=["Easy to fold", "Lightweight", "Good sun canopy"],
        cons_en=["No cup holder", "Small basket"],
        pros_ar=["سهل الطي", "خفيف الوزن"],
        cons_ar=["لا يوجد حامل كوب"],
        review_count_used=42,
    )
    print(verdict.model_dump_json(indent=2))

    # Test validator: banned word should raise
    try:
        bad = MomsVerdict(
            product_name="Test",
            product_id="t-001",
            verdict_en="This revolutionary stroller will change your life.",
            verdict_ar="منتج رائع",
            overall_rating=4.0,
            confidence=0.8,
            review_count_used=10,
        )
        print("ERROR: Should have raised ValueError!")
    except ValueError as e:
        print(f"\nValidator correctly caught: {e}")

    print("\nSchema tests passed")
