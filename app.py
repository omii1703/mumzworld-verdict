"""
app.py — Streamlit UI for Mumzworld Mom's Verdict.
Run with: streamlit run app.py
"""
import logging
import streamlit as st
from src.embed import build_index, retrieve_for_product, DEFAULT_ASPECTS
from src.synthesize import synthesize, compute_rating_stats
from src.validate import safe_parse

logging.getLogger("transformers").setLevel(logging.ERROR)
logging.getLogger("huggingface_hub").setLevel(logging.ERROR)

# ── Page config (must be first Streamlit call) ────────────────────────────────
st.set_page_config(
    page_title="Mumzworld Mom's Verdict",
    page_icon="👶",
    layout="centered",
)

# ── Product catalogue ─────────────────────────────────────────────────────────
PRODUCTS = {
    "Joie Litetrax 4 Stroller": "stroller-001",
    "Aptamil Stage 1 Formula": "formula-001",
    "Motorola VM75 Baby Monitor": "monitor-001",
}


# ── Cached index build (once per session) ─────────────────────────────────────
@st.cache_resource
def load_index():
    """Build ChromaDB index once and cache across rerenders."""
    collection, client = build_index()
    return collection, client


# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap');

    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

    .verdict-box {
        background: linear-gradient(135deg, #f8f4ff 0%, #fff0f6 100%);
        border-left: 4px solid #9b59b6;
        border-radius: 8px;
        padding: 16px 20px;
        margin: 12px 0;
        color: #000000;
        font-size: 15px;
        line-height: 1.6;
    }

    .verdict-box-ar {
        background: linear-gradient(135deg, #f0f8ff 0%, #e8f5e9 100%);
        border-left: 4px solid #2980b9;
        border-radius: 8px;
        padding: 16px 20px;
        margin: 12px 0;
        direction: rtl;
        text-align: right;
        color: #111111;
        font-size: 15px;
        line-height: 1.8;
    }

    .stButton>button {
        background: linear-gradient(90deg, #9b59b6, #e74c8b);
        color: white;
        font-weight: 600;
        border: none;
        border-radius: 8px;
        padding: 0.5rem 2rem;
        transition: opacity 0.2s;
    }
    .stButton>button:hover { opacity: 0.88; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ── Header ────────────────────────────────────────────────────────────────────
st.title("🤱 Mumzworld — Mom's Verdict")
st.caption("AI-synthesized product verdicts · English and Arabic")
st.divider()

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("⚙️ Settings")
    lang_mode = st.radio(
        "Output language",
        ["Both EN + AR", "English only", "Arabic only"],
    )
    top_k = st.slider(
        "Review chunks to retrieve",
        min_value=5,
        max_value=30,
        value=15,
        step=5,
    )
    st.caption("More chunks = slower but more thorough")
    st.divider()
    st.markdown("**Model:** `qwen/qwen-2.5-72b-instruct`")
    st.markdown("**Embeddings:** multilingual-mpnet-base-v2")
    st.markdown("**Vector store:** ChromaDB (in-memory)")

# ── Main area ─────────────────────────────────────────────────────────────────
product_name = st.selectbox("Choose a product", list(PRODUCTS.keys()))
product_id = PRODUCTS[product_name]

generate = st.button("🔍 Generate Mom's Verdict", use_container_width=True)

if generate:
    # Step A — Retrieve
    with st.spinner("Retrieving relevant reviews…"):
        col, _ = load_index()
        chunks = retrieve_for_product(col, product_id, DEFAULT_ASPECTS, top_k=top_k)
    st.info(f"📚 Retrieved **{len(chunks)}** review chunks")

    # Compute rating stats from chunks (simpler than returning from synthesize)
    stats = compute_rating_stats(chunks)

    # Step B — Synthesize
    with st.spinner("Synthesizing verdict via LLM…"):
        raw = synthesize(product_id, product_name, chunks)

    # Step C — Parse + validate
    verdict = safe_parse(raw, product_id, product_name)
    if verdict is None:
        st.error("❌ Failed to parse LLM output. Try again or switch model in .env")
        st.code(raw, language="json")
        st.stop()

    # Step D — Confidence / data-quality warnings (IMPROVEMENT 3)
    if verdict.insufficient_data:
        st.warning(
            f"⚠️ Insufficient data — {verdict.low_confidence_reason or 'too few reviews'}"
        )
        st.info("Showing partial information only. Verdict reliability is low.")
    elif verdict.confidence < 0.5:
        st.warning(
            f"⚠️ Low confidence ({verdict.confidence:.0%}) — "
            f"{verdict.low_confidence_reason or 'mixed reviews'}"
        )

    # Metrics row
    c1, c2, c3 = st.columns(3)
    c1.metric("⭐ Rating", f"{verdict.overall_rating} / 5")
    c2.metric("🎯 Confidence", f"{verdict.confidence:.0%}")
    c3.metric("📝 Reviews used", verdict.review_count_used)

    # Rating breakdown bar chart (IMPROVEMENT 2)
    with st.expander("📊 Rating breakdown"):
        for star in range(5, 0, -1):
            count = stats["distribution"][star]
            pct = count / stats["total"] if stats["total"] > 0 else 0
            col_star, col_bar, col_count = st.columns([1, 6, 1])
            col_star.write(f"{star}★")
            col_bar.progress(pct)
            col_count.write(str(count))
        st.caption(
            f"Weighted avg: **{stats['weighted_avg']}** · "
            f"Positive: **{stats['positive_pct']}%** · "
            f"Negative: **{stats['negative_pct']}%**"
        )

    st.divider()

    # English verdict
    if lang_mode in ("Both EN + AR", "English only"):
        st.subheader("🇬🇧 Mom's Verdict (English)")
        st.markdown(
            f'<div class="verdict-box">{verdict.verdict_en}</div>',
            unsafe_allow_html=True,
        )
        if verdict.pros_en:
            st.markdown("**✅ Pros:** " + "  ·  ".join(verdict.pros_en))
        if verdict.cons_en:
            st.markdown("**❌ Cons:** " + "  ·  ".join(verdict.cons_en))
        if verdict.age_suitability:
            st.caption(f"👶 Age suitability: {verdict.age_suitability}")

    # Arabic verdict
    if lang_mode in ("Both EN + AR", "Arabic only"):
        st.subheader("🇦🇪 رأي الأمهات (عربي)")
        st.markdown(
            f'<div class="verdict-box-ar">{verdict.verdict_ar}</div>',
            unsafe_allow_html=True,
        )
        if verdict.pros_ar:
            st.markdown("**✅ المميزات:** " + "  ·  ".join(verdict.pros_ar))
        if verdict.cons_ar:
            st.markdown("**❌ العيوب:** " + "  ·  ".join(verdict.cons_ar))

    # Safety flags
    if verdict.safety_flags:
        st.error("🚨 Safety flags: " + ", ".join(verdict.safety_flags))

    # Raw JSON expander
    with st.expander("🔧 Raw JSON output"):
        st.json(verdict.model_dump())
