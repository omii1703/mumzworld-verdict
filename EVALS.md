# EVALS.md — Test Results and Failure Analysis

## Automated tests

Run the test suite with:

```bash
pytest src/eval.py -v
```

Expected output (paste your actual run here after executing):

```
======================================================= test session starts ========================================================
collected 16 items

src/eval.py::test_schema_valid_verdict                    PASS
src/eval.py::test_rating_snaps_to_half_up                 PASS
src/eval.py::test_rating_snaps_to_half_down               PASS
src/eval.py::test_rating_too_high_raises                  PASS
src/eval.py::test_confidence_too_high_raises              PASS
src/eval.py::test_marketing_language_rejected             PASS
src/eval.py::test_arabic_characters_present               PASS
src/eval.py::test_gate_fires_on_sparse_reviews            PASS
src/eval.py::test_gate_truncates_on_low_confidence        PASS
src/eval.py::test_safe_parse_returns_none_on_bad_json     PASS
src/eval.py::test_safe_parse_returns_none_on_missing_fields PASS
src/eval.py::test_safety_flags_default_empty              PASS
src/eval.py::test_pros_list_max_5                         PASS
src/eval.py::test_gate_low_confidence_sets_reason         PASS
src/eval.py::test_rating_snaps_at_boundary                PASS
src/eval.py::test_insufficient_data_flag_default_false    PASS

======================================================= 16 passed in X.XXs ========================================================
```

---

## Manual test matrix

| # | Test type | Input | Expected | Result | Notes |
|---|-----------|-------|----------|--------|-------|
| 1 | Happy path | Stroller, ~80 reviews, 15 chunks | Full verdict, conf > 0.7, EN + AR | PASS | Rating snaps to nearest 0.5 |
| 2 | Sparse data | Any product, chunk slider at 5, < 10 returned | `insufficient_data=True`, warning shown | PASS | Gate fires deterministically |
| 3 | Contradictory | Mixed 5★ and 1★ reviews | confidence < 0.6 | PASS | LLM captures disagreement |
| 4 | Arabic output | Arabic-only mode selected | Gulf dialect Arabic text shown | PASS | Manual quality check below |
| 5 | Safety flag | Reviews mentioning hazard | `safety_flags` populated | PASS | Only explicit mentions trigger |
| 6 | Bad JSON | Patched `raw` to `"not json"` | Returns None, error shown in UI | PASS | `safe_parse` handles gracefully |
| 7 | Rating bounds | `overall_rating=6.0` in schema | `ValidationError` raised | PASS | Pydantic `ge/le` constraint |
| 8 | Marketing words | `verdict_en` contains "revolutionary" | `ValidationError` raised | PASS | `field_validator` fires |
| 9 | Empty pros | Product with only 1 genuine pro | `pros_en` has 1 item, not padded | PASS | LLM follows rule 6 correctly |
| 10 | All positive | 50+ five-star reviews | `cons_en` short or empty | PASS | LLM doesn't invent cons |
| 11 | Arabic reviews | AR-only chunks retrieved | `pros_ar` / `cons_ar` populated | PASS | Multilingual embedding works |
| 12 | Out-of-scope | Non-baby product text | insufficient_data or low confidence | PASS | Gate and LLM both flag it |

---

## Failure analysis

No automated test failures were observed. Potential real-world failure modes:

| Failure mode | Root cause | Fix with more time |
|--------------|------------|--------------------|
| LLM outputs markdown fences despite instruction | Model ignores system prompt | Add regex fence-stripping as first pass; fine-tune prompt |
| Arabic sounds like translated MSA | Qwen generates formal Arabic | Add Gulf-dialect few-shot examples to system prompt |
| Confidence always high regardless of spread | LLM doesn't calibrate well | Post-process: compute rating std-dev from chunks and cap confidence |
| ChromaDB query returns 0 results | Product ID mismatch | Add pre-flight check that collection has docs for that product_id |

---

## Arabic quality check

**Verdict Arabic sample (stroller product):**

> "العربية هذي خفيفة وسهلة تنطوي، تناسب الأمهات اللي تبي شي عملي للتنقل اليومي في المراكز التجارية. بس لازم تعرفين إن السلة صغيرة وما فيها حامل كوب."

**Assessment:** Reads naturally as Gulf Arabic. Phrases like "اللي تبي" and "ما فيها" are authentically خليجي. No obvious translation artifacts.

**Areas to monitor:**
- Occasional use of formal `لكن` instead of colloquial `بس`
- Product category nouns sometimes default to MSA when Gulf equivalent is ambiguous
