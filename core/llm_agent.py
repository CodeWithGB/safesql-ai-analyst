import os
from google import genai
from google.genai import types
from core.guardrails import validate_and_sanitize_sql
from core.fallback import rule_based_sql_fallback
from core.database import execute_safe_query

def _call_gemini(client: genai.Client, contents: str, system_instruction: str) -> str:
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.0,
        ),
    )
    return response.text or ""

def run_analysis_with_self_correction(user_question: str, schema: str) -> dict:
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        sql, source = rule_based_sql_fallback(user_question)
        df = execute_safe_query(sql)
        return {"sql": sql, "df": df, "source": f"{source} (No API Key)", "warning": None}

    system_instruction = (
        "You are an expert DuckDB SQL generator. Convert the user's business question into a single, "
        "valid DuckDB SELECT query using ONLY the provided schema. Return ONLY raw SQL—no markdown, "
        "no explanations, no trailing semicolons.\n\n"
        f"{schema}"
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
                "source": "Gemini 3.5 Flash-Lite (Validated)",
                "warning": None,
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
                "source": "Gemini 3.5 Flash-Lite (Self-Corrected)",
                "warning": f"Initial query failed (`{db_err}`), but Gemini automatically repaired it.",
            }

    except Exception as final_err:
        fallback_sql, fb_source = rule_based_sql_fallback(user_question)
        df = execute_safe_query(fallback_sql)
        return {
            "sql": fallback_sql,
            "df": df,
            "source": fb_source,
            "warning": f"LLM pipeline failed ({str(final_err)}). Switched to rule-based fallback.",
        }
