import os
import streamlit as st
from dotenv import load_dotenv
from ingest import ingest_data, DB_PATH
from core.database import get_schema_context
from core.llm_agent import run_analysis_with_self_correction

load_dotenv()

# Ensure DuckDB file exists on Streamlit Cloud first boot
if not os.path.exists(DB_PATH):
    with st.spinner("Initializing DuckDB database from superstore.csv..."):
        ingest_data()

st.set_page_config(page_title="SafeSQL AI Business Analyst", layout="wide")
st.title("SafeSQL AI Business Analyst")
st.caption("Read-Only DuckDB • Gemini Self-Correcting SQL • sqlglot AST Guardrails • Rule-Based Fallback")

with st.sidebar:
    st.subheader("Database Schema (Read-Only)")
    try:
        schema_text = get_schema_context()
        st.code(schema_text, language="text")
    except Exception as e:
        st.error(f"Database initialization failed.\n\n{e}")
        st.stop()

    st.subheader("Sample Questions")
    st.markdown(
        "- *Show total sales and profit by region*\n"
        "- *Which sub-categories are losing money?*\n"
        "- *Average shipping days by ship mode*\n"
        "- *Monthly sales trend in 2017*"
    )

user_question = st.text_input(
    "Ask a business question about your sales data:",
    placeholder="e.g., Which sub-categories have negative profit?"
)

if st.button("Run Analysis", type="primary") and user_question:
    with st.spinner("Generating, validating, and executing SQL..."):
        result = run_analysis_with_self_correction(user_question, schema_text)

    if result["warning"]:
        st.warning(result["warning"])

    st.info(f"**Execution Engine:** {result['source']}")
    st.code(result["sql"], language="sql")

    df = result["df"]
    st.dataframe(df, use_container_width=True)

    if len(df) > 1 and len(df.columns) >= 2:
        non_numeric = df.select_dtypes(exclude="number").columns.tolist()
        numeric = df.select_dtypes(include="number").columns.tolist()
        if non_numeric and numeric:
            st.bar_chart(df.set_index(non_numeric[0])[numeric[0]])
