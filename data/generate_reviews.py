"""
Generate synthetic product reviews in English and Arabic.
Each product has a DISTINCT rating personality to produce different confidence/rating outputs.
Run: python data/generate_reviews.py
Output: data/reviews.json
"""
import json
import random
import os

PRODUCTS = [
    {
        "id": "stroller-001",
        "name": "Joie Litetrax 4 Stroller",
        "category": "strollers",
        # Mostly loved — expected avg ~4.1, high confidence
        "rating_weights": [5, 5, 5, 5, 5, 5, 5, 4, 4, 4, 4, 3, 2, 1],
    },
    {
        "id": "formula-001",
        "name": "Aptamil Stage 1 Formula",
        "category": "feeding",
        # Controversial, split opinions — expected avg ~2.9, low confidence
        "rating_weights": [5, 5, 4, 3, 2, 2, 1, 1, 1],
    },
    {
        "id": "monitor-001",
        "name": "Motorola VM75 Baby Monitor",
        "category": "safety",
        # Mostly negative — expected avg ~2.4, moderate confidence
        "rating_weights": [5, 4, 3, 2, 2, 1, 1, 1, 1, 1],
    },
]

EN_POSITIVE_PHRASES = [
    "easy to fold",
    "lightweight and portable",
    "durable wheels",
    "great sun canopy",
    "fits in small car boot",
    "smooth ride on pavements",
    "very easy to assemble",
    "good value for the price",
    "sturdy build quality",
    "comfortable padding for baby",
]

EN_NEGATIVE_PHRASES = [
    "wheels wobbled after 2 months",
    "straps are very hard to adjust",
    "no cup holder included",
    "bulky and hard to store",
    "plastic parts feel cheap",
    "instructions were unclear",
    "too heavy for travel",
    "storage basket is very small",
]

AR_POSITIVE_PHRASES = [
    "سهل الطي جداً",
    "خفيف الوزن ومناسب",
    "مريح للطفل",
    "يناسب السيارات الصغيرة",
    "متين وذو جودة عالية",
    "سهل التنظيف",
    "مريح للأم أثناء التنقل",
    "يستحق السعر",
]

AR_NEGATIVE_PHRASES = [
    "العجلات تتذبذب بعد فترة",
    "الأحزمة صعبة التعديل",
    "لا يوجد حامل كوب",
    "ثقيل للسفر",
    "السلة صغيرة جداً",
    "التعليمات غير واضحة",
]


def _build_en_text(rating: int, product_name: str) -> str:
    if rating >= 4:
        phrases = random.sample(EN_POSITIVE_PHRASES, k=random.randint(2, 4))
        text = f"Really happy with the {product_name}. It is {phrases[0]} and {phrases[1]}."
        if len(phrases) > 2:
            text += f" Also, {phrases[2]}."
        if len(phrases) > 3:
            text += f" Overall, {phrases[3]}."
    elif rating == 3:
        pos = random.choice(EN_POSITIVE_PHRASES)
        neg = random.choice(EN_NEGATIVE_PHRASES)
        text = (
            f"The {product_name} is decent. On the plus side, it is {pos}. "
            f"However, {neg} which is a bit disappointing."
        )
    else:
        phrases = random.sample(EN_NEGATIVE_PHRASES, k=random.randint(2, 3))
        text = f"Not satisfied with the {product_name}. Main issues: {phrases[0]}, {phrases[1]}."
        if len(phrases) > 2:
            text += f" Also, {phrases[2]}."
    return text


def _build_ar_text(rating: int, product_name: str) -> str:
    if rating >= 4:
        phrases = random.sample(AR_POSITIVE_PHRASES, k=random.randint(2, 3))
        text = f"راضي جداً عن {product_name}. المنتج {phrases[0]} و{phrases[1]}."
        if len(phrases) > 2:
            text += f" كمان {phrases[2]}، أنصح فيه."
    elif rating == 3:
        pos = random.choice(AR_POSITIVE_PHRASES)
        neg = random.choice(AR_NEGATIVE_PHRASES)
        text = (
            f"المنتج {product_name} مقبول. إيجابياته: {pos}. "
            f"لكن {neg} وهذا يأثر على تجربة الاستخدام."
        )
    else:
        phrases = random.sample(AR_NEGATIVE_PHRASES, k=random.randint(2, 3))
        text = f"مو راضي عن {product_name}. المشكلة: {phrases[0]} و{phrases[1]}."
        if len(phrases) > 2:
            text += f" بالإضافة إلى {phrases[2]}."
    return text


def generate_reviews() -> list:
    reviews = []
    for product in PRODUCTS:
        count = random.randint(65, 85)
        for i in range(count):
            # Each product uses its own rating_weights for a distinct personality
            rating = random.choice(product["rating_weights"])
            lang = "ar" if (i % 4 == 3) else "en"

            if lang == "en":
                text = _build_en_text(rating, product["name"])
            else:
                text = _build_ar_text(rating, product["name"])

            reviews.append(
                {
                    "product_id": product["id"],
                    "product_name": product["name"],
                    "rating": rating,
                    "text": text,
                    "lang": lang,
                }
            )
    return reviews


if __name__ == "__main__":
    random.seed(42)
    reviews = generate_reviews()

    out_path = os.path.join(os.path.dirname(__file__), "reviews.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(reviews, f, ensure_ascii=False, indent=2)

    print(f"Generated {len(reviews)} reviews across {len(PRODUCTS)} products\n")

    # Per-product rating breakdown so you can verify distinct personalities
    from collections import Counter
    for product in PRODUCTS:
        pid = product["id"]
        prod_reviews = [r for r in reviews if r["product_id"] == pid]
        counts = Counter(r["rating"] for r in prod_reviews)
        total = len(prod_reviews)
        avg = sum(r["rating"] for r in prod_reviews) / total
        dist = "  ".join(f"{s}*:{counts.get(s,0)}" for s in range(5, 0, -1))
        print(f"{product['name']}")
        print(f"  Count: {total}  |  Avg: {avg:.2f}  |  {dist}")
        print()
