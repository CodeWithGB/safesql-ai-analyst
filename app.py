import os
import streamlit as st
from dotenv import load_dotenv
from ingest import ingest_data, DB_PATH
from core.database import get_schema_context, execute_safe_query
from core.llm_agent import run_analysis_with_self_correction, get_api_key
from core.charts import build_smart_chart

load_dotenv()

st.set_page_config(
    page_title="SafeSQL AI Business Analyst",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Ensure DuckDB exists on first boot (local or Streamlit Cloud)
if not os.path.exists(DB_PATH):
    with st.spinner("Initializing read-only DuckDB database from superstore.csv..."):
        ingest_data()


@st.cache_data(ttl=600)
def load_kpis() -> dict:
    df = execute_safe_query("""
        SELECT
            ROUND(SUM(sales), 2) AS total_sales,
            ROUND(SUM(profit), 2) AS total_profit,
            ROUND(SUM(profit) * 100.0 / NULLIF(SUM(sales), 0), 2) AS profit_margin,
            COUNT(DISTINCT order_id) AS total_orders
        FROM sales
    """)
    return df.iloc[0].to_dict()


@st.cache_data(ttl=600)
def load_schema() -> str:
    return get_schema_context()


# --- Sidebar ---
with st.sidebar:
    st.title("🛡️ SafeSQL Controls")

    api_key = get_api_key()
    if api_key:
        st.success(f"Gemini API Configured (`{api_key[:4]}...`, {len(api_key)} chars)")
    else:
        st.warning("No API Key Detected — Rule-Based Fallback Mode")

    if st.button("🗑️ Clear Chat History", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    st.divider()
    with st.expander("📂 Read-Only Schema (`sales`)", expanded=True):
        schema_text = load_schema()
        st.code(schema_text, language="text")

    with st.expander("🔒 Active Security Guardrails"):
        st.markdown(
            "- **Engine:** DuckDB `read_only=True`\n"
            "- **AST Parser:** `sqlglot` single-`SELECT` enforcement\n"
            "- **Blocked:** `DROP`, `DELETE`, `INSERT`, `UPDATE`, `COPY`, `read_csv`\n"
            "- **Row Cap:** Auto-injected `LIMIT 100`"
        )

# --- Main Header & Executive KPI Ribbon ---
st.title("SafeSQL AI Business Analyst")
st.caption("Natural Language Analytics • Read-Only DuckDB • sqlglot AST Guardrails • Self-Correcting Gemini SQL")

kpis = load_kpis()
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Revenue", f"${kpis['total_sales']:,.0f}")
c2.metric("Total Profit", f"${kpis['total_profit']:,.0f}")
c3.metric("Profit Margin", f"{kpis['profit_margin']:.1f}%")
c4.metric("Unique Orders", f"{int(kpis['total_orders']):,}")

st.divider()

# --- One-Click Smart Prompt Chips ---
st.markdown("**Quick Insights:**")
quick_prompts = [
    ("📉 Loss-Making Sub-Categories", "Which sub-categories have negative profit and what are their total sales?"),
    ("🌎 Regional Margin", "Show total sales, profit, and profit margin percentage by region"),
    ("🚚 Shipping Speed", "What is the average shipping days and order count by ship mode?"),
    ("📈 Yearly Growth", "Show yearly sales and profit trend from 2014 to 2017"),
]

prompt_cols = st.columns(len(quick_prompts))
selected_prompt = None
for col, (label, query_text) in zip(prompt_cols, quick_prompts):
    if col.button(label, use_container_width=True):
        selected_prompt = query_text

# --- Chat State Initialization ---
if "messages" not in st.session_state:
    st.session_state.messages = []


def render_assistant_message(msg: dict, idx: int):
    if msg.get("warning"):
        st.warning(msg["warning"])

    # Executive Takeaway Banner
    st.markdown(f"**Executive Insight:** {msg['insight']}")

    # Telemetry Pills
    st.caption(
        f"⚙️ **Engine:** {msg['source']}  •  "
        f"⏱️ **Latency:** {msg['elapsed_ms']} ms  •  "
        f"📊 **Rows:** {len(msg['df'])}  •  "
        f"🛡️ **AST Guardrail:** Verified Read-Only SELECT"
    )

    tab_chart, tab_data, tab_sql = st.tabs(["📊 Visualization", "📋 Data Table", "🔍 SQL & Audit"])

    with tab_chart:
        fig = build_smart_chart(msg["df"])
        if fig is not None:
            st.plotly_chart(fig, use_container_width=True, key=f"chart_{idx}")
        else:
            st.info("Single-row or non-chartable result — view the metrics in the Data Table tab.")

    with tab_data:
        st.dataframe(msg["df"], use_container_width=True)
        csv_bytes = msg["df"].to_csv(index=False).encode("utf-8")
        st.download_button(
            label="⬇️ Download CSV",
            data=csv_bytes,
            file_name=f"safesql_result_{idx + 1}.csv",
            mime="text/csv",
            key=f"dl_{idx}",
        )

    with tab_sql:
        st.code(msg["sql"], language="sql")


# Render previous conversation turns
for idx, msg in enumerate(st.session_state.messages):
    with st.chat_message("user"):
        st.markdown(msg["question"])
    with st.chat_message("assistant"):
        render_assistant_message(msg, idx)

# Handle new input (either from chat bar or quick-insight button)
chat_input = st.chat_input("Ask a question about sales, profit, customers, shipping, or trends...")
active_question = selected_prompt or chat_input

if active_question:
    with st.chat_message("user"):
        st.markdown(active_question)

    with st.chat_message("assistant"):
        with st.spinner("Generating SQL, verifying AST guardrails, and querying DuckDB..."):
            result = run_analysis_with_self_correction(
                active_question,
                schema_text,
                chat_history=st.session_state.messages,
            )
        record = {"question": active_question, **result}
        st.session_state.messages.append(record)
        render_assistant_message(record, len(st.session_state.messages) - 1)