# Mumzworld Mom's Verdict

## What this is

Mom's Verdict is a bilingual AI pipeline that synthesizes customer reviews into a structured product verdict in English and Arabic for Mumzworld shoppers. It uses multilingual semantic retrieval, a schema-validated LLM call, and an uncertainty gate to ensure every output is grounded, honest, and appropriately flagged when evidence is thin.

---

## Setup (< 5 minutes)

```bash
# 1. Clone the repo
git clone https://github.com/your-username/mumzworld-verdict.git

# 2. Enter the project directory
cd mumzworld-verdict

# 3. Create a virtual environment
python -m venv .venv

# 4. Activate it
#    macOS / Linux:
source .venv/bin/activate
#    Windows:
.venv\Scripts\activate

# 5. Install dependencies
pip install -r requirements.txt

# 6. Set up your API key
cp .env.example .env
# → Open .env and replace "your_openrouter_key_here" with your real key
# Free key available at https://openrouter.ai — no credit card required

# 7. Generate the synthetic review dataset
python data/generate_reviews.py

# 8. Launch the app
streamlit run app.py
```

The app opens at **http://localhost:8501**.

---

## Demo walkthrough

Five inputs to try (mirrors the Loom recording):

| # | What to try | What to observe |
|---|-------------|-----------------|
| 1 | **Joie Litetrax 4 Stroller** with default settings | Full verdict, confidence > 0.7, EN + AR |
| 2 | Set chunk slider to **5**, pick any product | May trigger low-confidence truncation |
| 3 | Select **Arabic only** output mode | Pure Arabic verdict in Gulf dialect |
| 4 | **Aptamil Stage 1 Formula** (fewer review signals) | Watch confidence score drop |
| 5 | Expand **Raw JSON output** at the bottom | Full schema-validated JSON with Arabic text |

---

## Architecture

```
reviews.json
    │
    ▼
src/ingest.py  ──── chunk by sentence ────▶
src/embed.py   ──── multilingual embed ───▶  ChromaDB (in-memory)
                                                    │
                                      aspect-query retrieval
                                                    │
                                                    ▼
src/synthesize.py ── LLM call (OpenRouter) ──▶ raw JSON string
                                                    │
src/validate.py ──── Pydantic parse + uncertainty gate ──▶ MomsVerdict
                                                    │
app.py ─────────────── Streamlit UI ◀──────────────┘
```

**Key design choices:**
- **Multilingual embeddings** (`paraphrase-multilingual-mpnet-base-v2`) map English and Arabic into the same vector space, so Arabic reviews surface for English aspect queries.
- **Pydantic v2 schema** (`MomsVerdict`) acts as a contract — banned marketing words, rating snapping, and list-length limits are enforced at parse time.
- **Uncertainty gate** (`apply_uncertainty_gate`) overrides LLM output when review count is too low or confidence is suspect.

---

## Model and tooling

| Component | Choice |
|-----------|--------|
| LLM | `qwen/qwen-2.5-72b-instruct` via OpenRouter (free) |
| Embeddings | `paraphrase-multilingual-mpnet-base-v2` — handles EN + AR in same vector space |
| Vector store | ChromaDB in-memory |
| Schema validation | Pydantic v2 |
| UI | Streamlit |

---

## Running tests

```bash
pytest src/eval.py -v
```

---

## Known limitations

1. **Synthetic data only** — reviews are generated; real Mumzworld reviews would produce richer verdicts.
2. **In-memory vector store** — ChromaDB resets on every app restart; a `PersistentClient` would fix this.
3. **Arabic quality** — Qwen's Gulf dialect output is generally good but may occasionally slip into MSA phrasing.
4. **No streaming** — the LLM response is buffered; adding `stream=True` would improve perceived latency.
