import duckdb
import pandas as pd
import os

CSV_PATH = "data/superstore.csv"
DB_PATH = "data/business.duckdb"

def ingest_data():
    if not os.path.exists(CSV_PATH):
        raise FileNotFoundError(f"Place your CSV at {CSV_PATH} first.")

    raw_df = pd.read_csv(CSV_PATH, encoding="latin1")
    con = duckdb.connect(DB_PATH)

    con.execute("""
        CREATE OR REPLACE TABLE sales AS
        SELECT 
            CAST("Row ID" AS INTEGER) AS row_id,
            "Order ID" AS order_id,
            strptime("Order Date", '%m/%d/%Y')::DATE AS order_date,
            strptime("Ship Date", '%m/%d/%Y')::DATE AS ship_date,
            "Ship Mode" AS ship_mode,
            "Customer ID" AS customer_id,
            "Customer Name" AS customer_name,
            "Segment" AS segment,
            "Country" AS country,
            "City" AS city,
            "State" AS state,
            LPAD(CAST("Postal Code" AS VARCHAR), 5, '0') AS postal_code,
            "Region" AS region,
            "Product ID" AS product_id,
            "Category" AS category,
            "Sub-Category" AS sub_category,
            "Product Name" AS product_name,
            CAST("Sales" AS DOUBLE) AS sales,
            CAST("Quantity" AS INTEGER) AS quantity,
            CAST("Discount" AS DOUBLE) AS discount,
            CAST("Profit" AS DOUBLE) AS profit
        FROM raw_df;
    """)

    count = con.execute("SELECT COUNT(*) FROM sales").fetchone()[0]
    date_bounds = con.execute("SELECT MIN(order_date), MAX(order_date) FROM sales").fetchone()
    print(f"Ingested {count} rows into {DB_PATH} (Order Dates: {date_bounds[0]} to {date_bounds[1]}).")
    con.close()

if __name__ == "__main__":
    ingest_data()
