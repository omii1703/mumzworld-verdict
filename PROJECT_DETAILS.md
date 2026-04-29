# Mumzworld Mom's Verdict — Project Documentation

## Project Overview
**Mumzworld Mom's Verdict** is a bilingual (English and Arabic) AI pipeline designed to synthesize customer reviews into structured, honest, and easy-to-read "verdicts" for parents. It addresses the problem of "flat" or misleading ratings by using a retrieval-augmented generation (RAG) approach that weighs review distribution and semantic content.

---

## Technical Stack
- **Frontend:** Streamlit
- **LLM Orchestration:** OpenAI API (via OpenRouter)
- **Vector Database:** ChromaDB (In-memory)
- **Embeddings:** `paraphrase-multilingual-mpnet-base-v2` (Sentence-Transformers)
- **Validation:** Pydantic v2
- **Testing:** Pytest

---

## File Structure & Module Responsibilities

### 📂 Root Directory
- `app.py`: The main Streamlit application. Handles the UI, product selection, and coordinates the retrieval-synthesis-validation flow.
- `requirements.txt`: Python dependencies.
- `.env`: API keys and model configuration (Gitignored).
- `README.md`, `EVALS.md`, `TRADEOFFS.md`: Project documentation and evaluation logs.

### 📂 `src/` (Core Logic)
- `schema.py`: Defines the `MomsVerdict` Pydantic model. Includes custom validators:
    - **Marketing Language Check:** Rejects words like "revolutionary" or "amazing".
    - **Rating Snapping:** Snaps ratings to the nearest 0.5 based on fractional thresholds.
    - **List Limits:** Ensures pros/cons lists don't exceed 5 items.
- `ingest.py`: Handles loading `reviews.json` and splitting reviews into sentence-level chunks using regex (supporting Arabic punctuation).
- `embed.py`: 
    - Loads the multilingual transformer model.
    - Builds the ChromaDB index.
    - Implements semantic retrieval based on "aspect queries" (e.g., "safety", "comfort").
- `synthesize.py`: 
    - **Rating Distribution:** Computes weighted averages and sentiment percentages from chunks.
    - **Prompt Engineering:** Uses a detailed system prompt that enforces strict calculation rules for `overall_rating` and `confidence`.
    - **LLM Call:** Communicates with OpenRouter.
- `validate.py`: 
    - Parses the raw LLM JSON.
    - **Uncertainty Gate:** Applies rules to override LLM output if data is sparse or too contradictory.
- `eval.py`: Automated test suite covering 16 test cases including edge cases for ratings and confidence.

### 📂 `data/`
- `generate_reviews.py`: Script to generate synthetic reviews. Each product has a distinct "personality" (e.g., the Stroller is mostly positive, the Monitor is mostly negative) to test the pipeline's sensitivity.
- `reviews.json`: The generated dataset (Gitignored).

---

## Key Features

### 1. Bilingual Synthesis
The pipeline retrieves reviews in both English and Arabic. The LLM is instructed to write the Arabic verdict fresh in **Gulf Arabic (خليجي)**, avoiding "translation-ese".

### 2. Honest Rating System
Instead of simple averages, the system provides a weighted rating and a **Confidence Score**. Confidence is penalized for:
- Low review counts.
- High levels of negative reviews.
- Contradictory opinions (high positive AND high negative).

### 3. Uncertainty Gate
A post-processing layer that acts as a "safety check". If the retrieved data is insufficient, it clears the claims and warns the user, preventing the AI from hallucinating a verdict on 2 or 3 reviews.

---

## Running the Project
1. **Generate Data:** `python data/generate_reviews.py`
2. **Run Tests:** `python -m pytest src/eval.py -v`
3. **Launch App:** `streamlit run app.py`
