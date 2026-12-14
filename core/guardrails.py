import sqlglot
from sqlglot import exp

FORBIDDEN_EXPRESSIONS = (
    exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create,
    exp.Alter, exp.Command, exp.Copy, exp.Attach, exp.Detach
)

FORBIDDEN_FUNCTIONS = {"read_csv", "read_csv_auto", "read_parquet", "read_json", "getenv"}

def validate_and_sanitize_sql(raw_sql: str, max_rows: int = 100) -> tuple[bool, str]:
    cleaned = raw_sql.strip().removeprefix("```sql").removeprefix("```").removesuffix("```").strip()
    
    try:
        parsed = sqlglot.parse(cleaned, read="duckdb")
    except sqlglot.errors.ParseError as e:
        return False, f"SQL Syntax Error: {e}"

    if len(parsed) != 1 or parsed[0] is None:
        return False, "Guardrail Blocked: Only a single SQL statement is permitted."

    statement = parsed[0]

    if not isinstance(statement, exp.Select):
        return False, "Guardrail Blocked: Only SELECT queries are allowed."

    for node in statement.walk():
        if isinstance(node, FORBIDDEN_EXPRESSIONS):
            return False, f"Guardrail Blocked: Forbidden operation ({type(node).__name__})."
        if isinstance(node, exp.Anonymous) and node.name.lower() in FORBIDDEN_FUNCTIONS:
            return False, f"Guardrail Blocked: Forbidden function ({node.name})."
        if isinstance(node, exp.Func) and node.sql_name().lower() in FORBIDDEN_FUNCTIONS:
            return False, f"Guardrail Blocked: Forbidden function ({node.sql_name()})."

    if statement.args.get("limit") is None:
        statement = statement.limit(max_rows)

    return True, statement.sql(dialect="duckdb")
