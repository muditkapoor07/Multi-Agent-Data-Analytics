"""
streamlit_app.py — Multi-Agent Data Analytics UI
"""
from __future__ import annotations
import base64
import time
import pandas as pd
import streamlit as st
from orchestrator import Orchestrator
import config

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Multi-Agent Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS + Animations ──────────────────────────────────────────────────────────
st.markdown("""
<style>
/* ── Animated gradient background ── */
@keyframes gradientShift {
    0%   { background-position: 0% 50%; }
    50%  { background-position: 100% 50%; }
    100% { background-position: 0% 50%; }
}
.stApp {
    background: linear-gradient(-45deg, #0f0c29, #1a1a4e, #0f3460, #16213e, #0d1b2a);
    background-size: 400% 400%;
    animation: gradientShift 12s ease infinite;
}

/* ── Floating particles overlay ── */
@keyframes float {
    0%   { transform: translateY(0px) rotate(0deg); opacity: 0.6; }
    50%  { transform: translateY(-20px) rotate(180deg); opacity: 0.3; }
    100% { transform: translateY(0px) rotate(360deg); opacity: 0.6; }
}

/* ── Fade-in for result cards ── */
@keyframes fadeInUp {
    from { opacity: 0; transform: translateY(30px); }
    to   { opacity: 1; transform: translateY(0); }
}
.result-card {
    animation: fadeInUp 0.5s ease forwards;
    background: rgba(255,255,255,0.05);
    backdrop-filter: blur(10px);
    border: 1px solid rgba(255,255,255,0.1);
    border-radius: 16px;
    padding: 1.2rem 1.5rem;
    margin-bottom: 1rem;
}

/* ── Pulse animation for the analyse button ── */
@keyframes pulse {
    0%   { box-shadow: 0 0 0 0 rgba(46,134,171,0.7); }
    70%  { box-shadow: 0 0 0 10px rgba(46,134,171,0); }
    100% { box-shadow: 0 0 0 0 rgba(46,134,171,0); }
}

/* ── Glow on metric cards ── */
@keyframes glow {
    0%   { box-shadow: 0 0 5px rgba(46,134,171,0.3); }
    50%  { box-shadow: 0 0 20px rgba(46,134,171,0.7); }
    100% { box-shadow: 0 0 5px rgba(46,134,171,0.3); }
}
.metric-glow {
    animation: glow 3s ease-in-out infinite;
    border-radius: 12px;
    padding: 8px;
}

/* ── Stage progress pills ── */
.stage-active {
    display: inline-block;
    background: linear-gradient(90deg, #2E86AB, #A23B72);
    color: white;
    padding: 4px 16px;
    border-radius: 20px;
    font-size: 0.85rem;
    margin: 3px;
    animation: pulse 1.5s infinite;
}
.stage-done {
    display: inline-block;
    background: rgba(40,167,69,0.3);
    border: 1px solid #28A745;
    color: #28A745;
    padding: 4px 16px;
    border-radius: 20px;
    font-size: 0.85rem;
    margin: 3px;
}
.stage-waiting {
    display: inline-block;
    background: rgba(255,255,255,0.05);
    border: 1px solid rgba(255,255,255,0.15);
    color: rgba(255,255,255,0.4);
    padding: 4px 16px;
    border-radius: 20px;
    font-size: 0.85rem;
    margin: 3px;
}

/* ── Headline box ── */
.headline-box {
    background: linear-gradient(135deg, rgba(46,134,171,0.2), rgba(162,59,114,0.2));
    border-left: 4px solid #2E86AB;
    border-radius: 0 12px 12px 0;
    padding: 1rem 1.4rem;
    margin-bottom: 1rem;
    animation: fadeInUp 0.4s ease;
}

/* ── Confidence badges ── */
.badge-high   { background:#28A745; color:white; padding:3px 12px; border-radius:12px; font-size:0.8rem; font-weight:600; }
.badge-medium { background:#FFC107; color:#222;  padding:3px 12px; border-radius:12px; font-size:0.8rem; font-weight:600; }
.badge-low    { background:#DC3545; color:white; padding:3px 12px; border-radius:12px; font-size:0.8rem; font-weight:600; }

/* ── Sidebar styling ── */
[data-testid="stSidebar"] {
    background: rgba(10,10,30,0.85) !important;
    backdrop-filter: blur(10px);
    border-right: 1px solid rgba(255,255,255,0.08);
}
[data-testid="stSidebar"] button {
    background: rgba(46,134,171,0.15) !important;
    border: 1px solid rgba(46,134,171,0.4) !important;
    color: rgba(255,255,255,0.9) !important;
    border-radius: 8px !important;
}
[data-testid="stSidebar"] button:hover {
    background: rgba(46,134,171,0.35) !important;
    border-color: #2E86AB !important;
    color: white !important;
}
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] div {
    color: rgba(255,255,255,0.85) !important;
}

/* ── Input box ── */
[data-testid="stChatInput"] textarea {
    background: #1e2a3a !important;
    border: 1px solid rgba(46,134,171,0.6) !important;
    border-radius: 12px !important;
    color: #ffffff !important;
    font-size: 1rem !important;
    caret-color: #2E86AB !important;
}
[data-testid="stChatInput"] textarea::placeholder {
    color: rgba(255,255,255,0.4) !important;
}
[data-testid="stChatInputContainer"] {
    background: #1e2a3a !important;
    border: 1px solid rgba(46,134,171,0.4) !important;
    border-radius: 14px !important;
}
[data-testid="stChatInputContainer"] button {
    color: #2E86AB !important;
}

/* ── Tabs ── */
.stTabs [data-baseweb="tab"] {
    background: rgba(255,255,255,0.05);
    border-radius: 8px 8px 0 0;
    padding: 8px 20px;
    color: rgba(255,255,255,0.7);
}
.stTabs [aria-selected="true"] {
    background: linear-gradient(135deg, rgba(46,134,171,0.3), rgba(162,59,114,0.3)) !important;
    color: white !important;
}

/* ── General text ── */
h1, h2, h3, h4, p, label, .stMarkdown { color: rgba(255,255,255,0.9) !important; }
.stCaption { color: rgba(255,255,255,0.5) !important; }
footer { display: none; }
#MainMenu { display: none; }
</style>
""", unsafe_allow_html=True)


# ── Session state ──────────────────────────────────────────────────────────────
if "orchestrator" not in st.session_state:
    st.session_state.orchestrator = Orchestrator(use_memory=True)
if "current" not in st.session_state:
    st.session_state.current = None
if "messages" not in st.session_state:
    st.session_state.messages = []

orch: Orchestrator = st.session_state.orchestrator


# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 📊 Analytics Agent")
    st.caption("Multi-Agent System · Groq + Plotly + Neon")
    st.divider()

    # DB status
    db_ok = orch.test_db_connection()
    if db_ok:
        st.success("Database Connected", icon="✅")
    else:
        st.error("Database Offline", icon="❌")

    st.divider()
    st.markdown("### 💡 Sample Queries")
    for sq in config.DAILY_REPORT_QUERIES:
        if st.button(sq, key=f"sq_{sq[:20]}", use_container_width=True):
            st.session_state["_pending_query"] = sq
            st.rerun()

    st.divider()
    st.markdown("### 🕓 History")
    history = orch.get_history(8)
    if history:
        for h in history:
            q = (h.get("natural_query") or "")[:40]
            if st.button(f"↩ {q}", key=f"h_{h['id']}", use_container_width=True):
                st.session_state["_pending_query"] = h.get("natural_query", "")
                st.rerun()
    else:
        st.caption("No history yet.")

    st.divider()
    stats = orch.memory_stats()
    st.metric("Cached Queries", stats.get("total_queries", 0))
    if st.button("🗑 Clear Memory", use_container_width=True):
        if orch._memory:
            orch._memory.clear()
        st.toast("Memory cleared.")
        st.rerun()


# ── Header ─────────────────────────────────────────────────────────────────────
st.markdown("""
<div style='text-align:center; padding: 2rem 0 1rem 0;'>
  <h1 style='font-size:2.8rem; font-weight:800; background: linear-gradient(90deg, #2E86AB, #A23B72, #F18F01);
             -webkit-background-clip:text; -webkit-text-fill-color:transparent; margin:0;'>
    Multi-Agent Data Analytics
  </h1>
  <p style='color:rgba(255,255,255,0.55); margin-top:0.4rem; font-size:1rem;'>
    Ask anything about your data in plain English
  </p>
</div>
""", unsafe_allow_html=True)


if st.session_state.current is None:
    st.markdown("""
    <div style='text-align:center; color:rgba(255,255,255,0.35); padding: 3rem 0;'>
        <div style='font-size:3rem;'>💬</div>
        <div style='margin-top:0.5rem;'>Type a question below or pick one from the sidebar</div>
    </div>
    """, unsafe_allow_html=True)


# ── Pipeline runner ────────────────────────────────────────────────────────────
def run_pipeline(query: str, refresh: bool = False) -> None:
    query = query.strip()
    if not query:
        return

    # Stage display
    stage_placeholder = st.empty()
    stages = [
        "🔍 Data Fetcher",
        "📐 Analyst",
        "📈 Visualizer",
        "✍️ Insight Writer",
    ]

    def render_stages(active: int) -> None:
        html = "<div style='text-align:center; padding:0.5rem;'>"
        for i, s in enumerate(stages):
            if i < active:
                html += f"<span class='stage-done'>✓ {s}</span>"
            elif i == active:
                html += f"<span class='stage-active'>⏳ {s}</span>"
            else:
                html += f"<span class='stage-waiting'>{s}</span>"
        html += "</div>"
        stage_placeholder.markdown(html, unsafe_allow_html=True)

    render_stages(0); time.sleep(0.3)
    render_stages(1); time.sleep(0.3)
    render_stages(2); time.sleep(0.3)
    render_stages(3)

    result = orch.run(query, force_refresh=refresh)
    stage_placeholder.empty()

    st.session_state.current = result
    st.session_state.messages.append(query)

    if result.get("error") and result.get("row_count", 0) == 0:
        st.error(f"**Error:** {result['error']}")
    else:
        st.toast(
            f"Done in {result.get('execution_ms', 0)}ms" +
            (" · from cache" if result.get("from_cache") else ""),
            icon="✅"
        )


# ── Handle sidebar query click ─────────────────────────────────────────────────
pending = st.session_state.pop("_pending_query", None)
if pending:
    run_pipeline(pending)
    st.rerun()


# ── Results ────────────────────────────────────────────────────────────────────
result = st.session_state.current
if result:
    # Meta row
    m1, m2, m3 = st.columns(3)
    m1.metric("Rows Returned",  result.get("row_count", 0))
    m2.metric("Chart Type",     result.get("chart_type", "–").title())
    m3.metric("Time (ms)",      result.get("execution_ms", 0) if not result.get("from_cache") else "cached")

    if result.get("from_cache"):
        st.info("Showing cached result — click **Refresh** in the chat to re-run live.", icon="ℹ️")

    tab_chart, tab_insights, tab_sql, tab_data = st.tabs(
        ["📈  Chart", "💡  Insights", "🔍  SQL", "📋  Data"]
    )

    # ── Chart tab ──────────────────────────────────────────────────────────────
    with tab_chart:
        import plotly.graph_objects as go
        fig = result.get("figure")
        if fig is not None and isinstance(fig, go.Figure):
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": True})
        else:
            st.info("No chart available. Run a live query to generate one.")

    # ── Insights tab ───────────────────────────────────────────────────────────
    with tab_insights:
        headline = result.get("headline", "")
        if headline:
            st.markdown(
                f'<div class="headline-box"><span style="font-size:1.1rem; font-weight:700;">💡 {headline}</span></div>',
                unsafe_allow_html=True
            )

        conf = result.get("confidence", "medium").lower()
        st.markdown(
            f'Confidence: <span class="badge-{conf if conf in ("high","medium","low") else "medium"}">{conf.upper()}</span>',
            unsafe_allow_html=True
        )
        st.divider()

        col_l, col_r = st.columns(2)
        with col_l:
            st.markdown("#### 📌 Key Findings")
            for f in result.get("key_findings", []):
                st.markdown(f"- {f}")

            st.markdown("#### 📉 Trend Summary")
            trend = result.get("trend_summary", "")
            st.markdown(trend if trend else "_No trend data._")

        with col_r:
            st.markdown("#### ⚠️ Risks & Anomalies")
            risks = result.get("anomalies_risks", [])
            if risks:
                for r in risks:
                    st.markdown(f"⚠ {r}")
            else:
                st.success("No significant risks detected.", icon="✅")

            st.markdown("#### ✅ Recommendations")
            for i, rec in enumerate(result.get("recommendations", []), 1):
                st.markdown(f"**{i}.** {rec}")

        dqn = result.get("data_quality_notes", "")
        if dqn:
            st.info(f"**Data Notes:** {dqn}", icon="🗒️")

    # ── SQL tab ────────────────────────────────────────────────────────────────
    with tab_sql:
        sql = result.get("sql", "")
        if sql:
            st.code(sql, language="sql")
            st.download_button("⬇ Download SQL", data=sql, file_name="query.sql", mime="text/plain")
        else:
            st.info("No SQL available.")

    # ── Data tab ───────────────────────────────────────────────────────────────
    with tab_data:
        preview = result.get("data_preview", "")
        if preview and "cached" not in preview:
            st.code(preview)
        else:
            st.info("Live data preview not available for cached results.")
        st.caption(f"Total rows: **{result.get('row_count', 0)}**")


# ── Chat input (always at bottom) ─────────────────────────────────────────────
st.markdown("<br><br>", unsafe_allow_html=True)
col_input, col_refresh = st.columns([8, 1])

with col_input:
    query = st.chat_input("Ask anything about your data… e.g. Show attrition trend by department")

with col_refresh:
    refresh_btn = st.button("↻", help="Force refresh (bypass cache)", use_container_width=True)

if query:
    run_pipeline(query, refresh=False)
    st.rerun()

if refresh_btn and st.session_state.current:
    last_query = st.session_state.messages[-1] if st.session_state.messages else ""
    if last_query:
        run_pipeline(last_query, refresh=True)
        st.rerun()

# ── Footer ─────────────────────────────────────────────────────────────────────
st.markdown("""
<div style='text-align:center; color:rgba(255,255,255,0.25); font-size:0.75rem; padding:2rem 0 0.5rem;'>
    Multi-Agent Data Analytics · Groq LLaMA 3.3 · Plotly · Neon PostgreSQL · v1.0
</div>
""", unsafe_allow_html=True)
