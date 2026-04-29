# TRADEOFFS.md — Design Decisions and Engineering Judgment

## Problem selection

Mom's Verdict was chosen over simpler alternatives (price tracker, search filter) because it exercises the full RAG stack — retrieval, multilingual embeddings, schema-validated generation, and uncertainty quantification — in a single coherent product. It also maps directly to a real Mumzworld use case: helping Arabic-speaking shoppers trust AI-generated summaries over raw star counts.

---

## Model choice

**Chosen: `qwen/qwen-2.5-72b-instruct` via OpenRouter (free tier)**

| Model | Arabic quality | JSON reliability | Cost |
|-------|---------------|-----------------|------|
| Qwen 2.5 72B | ★★★★★ | ★★★★ | Free |
| Claude Haiku | ★★★ | ★★★★★ | Paid |
| GPT-4o-mini | ★★★ | ★★★★★ | Paid |
| Llama 3.3 70B | ★★★★ | ★★★ | Free |

Qwen was chosen because Arabic — especially Gulf dialect — is a first-class training language for it. Claude Haiku produces more reliable JSON but costs money and its Gulf Arabic is noticeably weaker. Llama 3.3 is a solid fallback model set in `.env`.

---

## Architecture decisions

### Decision 1: In-memory ChromaDB vs. PersistentClient

**Chosen:** `chromadb.Client()` (in-memory)  
**Alternative:** `chromadb.PersistentClient(path="./chroma_db")`  
**Why:** For a demo with synthetic data that regenerates every run, persistence adds complexity without benefit. The cold-start embedding time (~8s) is acceptable. A production system with real product catalogs would flip to `PersistentClient`.

---

### Decision 2: Single multilingual embedding model vs. separate EN/AR models

**Chosen:** `paraphrase-multilingual-mpnet-base-v2` (one model, 50+ languages)  
**Alternative:** `all-MiniLM-L6-v2` for EN + `CAMeL-Lab/bert-base-arabic-camelbert-mix` for AR, then merge results  
**Why:** A single model maps both languages into the same vector space, so an English aspect query ("ease of use") retrieves semantically relevant Arabic chunks without any language detection or routing logic. The dual-model approach would require language detection, separate query paths, and result merging — complexity with no accuracy gain for this dataset size.

---

### Decision 3: Pydantic validation vs. manual JSON checking

**Chosen:** Pydantic v2 `MomsVerdict` with field validators  
**Alternative:** `json.loads()` + manual key checks + `isinstance()` guards  
**Why:** Pydantic gives free type coercion, constraint checking (`ge`, `le`), and custom validators (banned words, list length) in a single class that also generates the JSON schema we pass to the LLM. Manual checking would be 3x more code with worse error messages and no schema export.

---

### Decision 4: Retrieve by aspect queries vs. retrieve randomly

**Chosen:** 8 aspect queries (`ease of use`, `durability`, `quality`, etc.)  
**Alternative:** Random sampling of N reviews per product  
**Why:** Aspect-based retrieval surfaces the most semantically relevant review sentences for each quality dimension, giving the LLM balanced evidence even when reviews are skewed (e.g. 80% about ease of use, 20% about durability). Random sampling would over-represent the dominant topic and under-represent rare but important ones (safety flags, age suitability).

---

### Decision 5: LLM temperature 0.2

**Chosen:** `temperature=0.2`  
**Alternative:** `temperature=0` (deterministic) or `temperature=0.7` (creative)  
**Why:** `temperature=0` can make the model "stuck" on a phrasing pattern across all products. `temperature=0.7` risks hallucinating claims not in the reviews. `0.2` preserves slight variability in phrasing (so verdicts don't feel copy-pasted) while keeping the model grounded in the retrieved evidence.

---

## What was cut

| Feature | Reason not built |
|---------|-----------------|
| Real Mumzworld product data | Not permitted to scrape; would require API access |
| Fine-tuned safety flag classifier | Requires labelled safety-mention data; overkill for a demo |
| Batch processing across all products | Single-product flow is cleaner for demo; batch mode is a 30-min add |
| Human review UI for editors to approve verdicts | Out of scope; would need a database and auth layer |
| Streaming LLM output to UI | `stream=True` in the OpenAI client + Streamlit `write_stream` — cut for simplicity |

---

## What I'd build next

1. **Feedback loop** — editors mark good/bad verdicts; accumulate 20–30 examples as few-shot prompts to improve Arabic quality and JSON reliability without fine-tuning.
2. **Confidence calibration** — compute empirical rating standard deviation from retrieved chunks and use it to cap/adjust the LLM's self-reported confidence score.
3. **Multi-product batch mode** — add a CLI (`python app.py --batch`) that generates verdicts for all products and writes to `verdicts.json`.
4. **Persistent ChromaDB + real catalog** — swap to `PersistentClient`, load real Mumzworld product IDs, and embed once; the retrieval layer is already production-ready.
