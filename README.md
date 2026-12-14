# SafeSQL AI Business Analyst

An AI-powered natural language to SQL business analytics application built with **Streamlit**, **DuckDB (Read-Only)**, **Google Gemini**, and **sqlglot** AST guardrails.

Ask plain-English questions about sales data and get validated SQL, interactive tables, and automatic charts—with strict security guardrails and deterministic rule-based fallbacks.

---

## Architecture & Safety Layers

```text
User Question
      │
      ▼
Gemini 3.5 Flash-Lite (Text-to-SQL)
      │
      ▼
sqlglot AST Guardrail ──► Blocks DROP, INSERT, UPDATE, DELETE, multi-statements, read_csv()
      │                   Injects LIMIT 100 automatically
      ▼
Read-Only DuckDB Execution
      │
      ├──► DuckDB Error? ──► 1x Self-Correction Retry (feeds error back to Gemini + re-validates)
      │
      └──► Still Fails / No API Key? ──► Deterministic Rule-Based SQL Fallback
```

### Key Engineering Features
- **OS/Engine-Level Read-Only Database:** Queries execute against `data/business.duckdb` mounted strictly with `read_only=True`.
- **AST-Based SQL Guardrails (`sqlglot`):** Parses every LLM-generated query into an Abstract Syntax Tree to enforce single `SELECT` statements, block destructive operations or external file-reading functions, and inject a `LIMIT` clause.
- **Self-Correction Loop:** If DuckDB raises a column or syntax error on a valid `SELECT` query, the exact error is fed back to Gemini once to repair and re-validate before falling back.
- **Zero-Downtime Rule-Based Fallback:** If the Gemini API is unavailable, rate-limited, or missing a key, regex-matched business queries still return instant results.

---

## Project Structure

```text
safesql-ai-analyst/
├── data/
│   └── superstore.csv       # Sample Superstore dataset (9,994 rows, 21 columns)
├── core/
│   ├── __init__.py
│   ├── database.py          # Read-only DuckDB connection & schema inspector
│   ├── guardrails.py        # sqlglot AST validation & LIMIT injection
│   ├── fallback.py          # Deterministic rule-based SQL fallback
│   └── llm_agent.py         # Gemini orchestration + self-correction loop
├── ingest.py                # Converts superstore.csv into typed DuckDB table
├── app.py                   # Streamlit UI (auto-ingests on first run)
└── requirements.txt
```

---

## Local Setup

1. **Clone the repository**
   ```bash
   git clone https://github.com/CodeWithGB/safesql-ai-analyst.git
   cd safesql-ai-analyst
   ```

2. **Create a virtual environment and install dependencies**
   ```bash
   python -m venv venv
   # Windows:
   .\venv\Scripts\Activate.ps1
   # macOS/Linux:
   source venv/bin/activate

   pip install -r requirements.txt
   ```

3. **Configure your API key**
   Create a `.env` file in the project root:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   ```

4. **Run the application**
   ```bash
   streamlit run app.py
   ```
   *(The app automatically builds `data/business.duckdb` from `data/superstore.csv` on first launch.)*

---

## Sample Questions to Try
- *"Show total sales and profit by region"*
- *"Which sub-categories are losing money?"*
- *"Average shipping days by ship mode"*
- *"Top 10 customers by profit in the West region"*
- *"Monthly sales trend in 2017"*