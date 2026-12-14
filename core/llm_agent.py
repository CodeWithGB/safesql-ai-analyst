import os
import time
import pandas as pd
import streamlit as st
from google import genai
from google.genai import types
from core.guardrails import validate_and_sanitize_sql
from core.fallback import rule_based_sql_fallback
from core.database import execute_safe_query

MODEL_NAME = "gemini-3.5-flash-lite"


def get_api_key() -> str | None:
    """Reads GEMINI_API_KEY from Streamlit Secrets first, then .env / environment variables."""
    try:
        secret_key = st.secrets.get("GEMINI_API_KEY")
        if secret_key:
            return str(secret_key).strip()
    except Exception:
        pass

    env_key = os.getenv("GEMINI_API_KEY")
    return env_key.strip() if env_key else None


def _call_gemini(client: genai.Client, contents: str, system_instruction: str) -> str:
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.0,
        ),
    )
    return response.text or ""


def _generate_insight(client: genai.Client | None, question: str, df: pd.DataFrame) -> str:
    """Produces a crisp 2-sentence business takeaway from the query results."""
    if df.empty:
        return "The query returned no matching records."

    preview = df.head(15).to_string(index=False)
    if client is not None:
        try:
            prompt = (
                f"Business Question: {question}\n\n"
                f"Query Results (top rows):\n{preview}\n\n"
                "Write a concise 2-sentence executive takeaway highlighting the top finding and any notable outlier. "
                "Use specific numbers from the table. No markdown headers."
            )
            return _call_gemini(
                client,
                prompt,
                "You are a senior business analyst writing concise executive summaries.",
            ).strip()
        except Exception:
            pass

    # Deterministic fallback summary
    num_cols = df.select_dtypes(include="number").columns.tolist()
    if num_cols:
        top_col = num_cols[0]
        return (
            f"Returned **{len(df)} rows**. Across `{top_col}`, values range from "
            f"**{df[top_col].min():,.2f}** to **{df[top_col].max():,.2f}** "
            f"(total: **{df[top_col].sum():,.2f}**)."
        )
    return f"Returned **{len(df)} rows** across {len(df.columns)} columns."


def run_analysis_with_self_correction(
    user_question: str,
    schema: str,
    chat_history: list[dict] | None = None,
) -> dict:
    start_time = time.perf_counter()
    api_key = get_api_key()

    if not api_key:
        sql, source = rule_based_sql_fallback(user_question)
        df = execute_safe_query(sql)
        return {
            "sql": sql,
            "df": df,
            "insight": _generate_insight(None, user_question, df),
            "source": f"{source} (No API Key)",
            "warning": None,
            "elapsed_ms": round((time.perf_counter() - start_time) * 1000, 1),
        }

    # Include last 3 turns for follow-up question awareness
    history_context = ""
    if chat_history:
        recent = chat_history[-3:]
        lines = [f"- Q: {m['question']} -> SQL: {m['sql']}" for m in recent if "sql" in m]
        if lines:
            history_context = "\n\nRecent Conversation Context:\n" + "\n".join(lines)

    system_instruction = (
        "You are an expert DuckDB SQL generator. Convert the user's business question into a single, "
        "valid DuckDB SELECT query using ONLY the provided schema. Return ONLY raw SQLâ€”no markdown, "
        "no explanations, no trailing semicolons.\n\n"
        f"{schema}{history_context}"
    )

    client = genai.Client(api_key=api_key)

    try:
        raw_sql = _call_gemini(client, user_question, system_instruction)
        is_safe, sanitized_sql = validate_and_sanitize_sql(raw_sql)

        if not is_safe:
            raise ValueError(f"Guardrail rejected initial SQL: {sanitized_sql}")

        try:
            df = execute_safe_query(sanitized_sql)
            return {
                "sql": sanitized_sql,
                "df": df,
                "insight": _generate_insight(client, user_question, df),
                "source": "Gemini 3.5 Flash-Lite (Validated)",
                "warning": None,
                "elapsed_ms": round((time.perf_counter() - start_time) * 1000, 1),
            }
        except Exception as db_err:
            repair_prompt = (
                f"Original Question: {user_question}\n\n"
                f"Failed DuckDB SQL:\n{sanitized_sql}\n\n"
                f"DuckDB Error Message:\n{str(db_err)}\n\n"
                "Fix the SQL query so it runs cleanly in DuckDB using ONLY the columns in the schema. "
                "Return ONLY the corrected raw SQL."
            )
            repaired_raw_sql = _call_gemini(client, repair_prompt, system_instruction)
            is_repaired_safe, repaired_sql = validate_and_sanitize_sql(repaired_raw_sql)

            if not is_repaired_safe:
                raise ValueError(f"Guardrail rejected self-corrected SQL: {repaired_sql}")

            df = execute_safe_query(repaired_sql)
            return {
                "sql": repaired_sql,
                "df": df,
                "insight": _generate_insight(client, user_question, df),
                "source": "Gemini 3.5 Flash-Lite (Self-Corrected)",
                "warning": f"Initial query failed (`{db_err}`), but Gemini automatically repaired it.",
                "elapsed_ms": round((time.perf_counter() - start_time) * 1000, 1),
            }

    except Exception as final_err:
        fallback_sql, fb_source = rule_based_sql_fallback(user_question)
        df = execute_safe_query(fallback_sql)
        return {
            "sql": fallback_sql,
            "df": df,
            "insight": _generate_insight(None, user_question, df),
            "source": fb_source,
            "warning": f"LLM pipeline failed ({str(final_err)}). Switched to rule-based fallback.",
            "elapsed_ms": round((time.perf_counter() - start_time) * 1000, 1),
        }
