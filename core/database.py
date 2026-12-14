import duckdb
import pandas as pd

DB_PATH = "data/business.duckdb"

def get_readonly_connection():
    return duckdb.connect(DB_PATH, read_only=True)

def get_schema_context() -> str:
    con = get_readonly_connection()
    try:
        cols = con.execute("DESCRIBE sales").fetchall()
        schema_lines = [f"- {col[0]} ({col[1]})" for col in cols]
        return "Table: sales\nColumns:\n" + "\n".join(schema_lines)
    finally:
        con.close()

def execute_safe_query(sql: str) -> pd.DataFrame:
    con = get_readonly_connection()
    try:
        return con.execute(sql).df()
    finally:
        con.close()
