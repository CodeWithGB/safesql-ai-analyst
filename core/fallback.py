import re

def rule_based_sql_fallback(user_query: str) -> tuple[str, str]:
    q = user_query.lower()

    if re.search(r"\b(region|area|territory)\b", q):
        return (
            "SELECT region, ROUND(SUM(sales), 2) AS total_sales, ROUND(SUM(profit), 2) AS total_profit "
            "FROM sales GROUP BY region ORDER BY total_sales DESC",
            "Rule-Based Fallback: Regional Sales & Profit"
        )
    if re.search(r"\b(sub-?category|loss|negative)\b", q):
        return (
            "SELECT sub_category, ROUND(SUM(sales), 2) AS total_sales, ROUND(SUM(profit), 2) AS total_profit "
            "FROM sales GROUP BY sub_category ORDER BY total_profit ASC",
            "Rule-Based Fallback: Profit by Sub-Category"
        )
    if re.search(r"\b(category|categories)\b", q):
        return (
            "SELECT category, ROUND(SUM(sales), 2) AS total_sales, ROUND(SUM(profit), 2) AS total_profit "
            "FROM sales GROUP BY category ORDER BY total_sales DESC",
            "Rule-Based Fallback: Category Performance"
        )
    if re.search(r"\b(ship|shipping|delivery|days)\b", q):
        return (
            "SELECT ship_mode, COUNT(DISTINCT order_id) AS orders, "
            "ROUND(AVG(date_diff('day', order_date, ship_date)), 2) AS avg_ship_days "
            "FROM sales GROUP BY ship_mode ORDER BY avg_ship_days ASC",
            "Rule-Based Fallback: Shipping Mode & Delivery Lead Time"
        )
    if re.search(r"\b(customer|client|buyer)\b", q):
        return (
            "SELECT customer_id, customer_name, ROUND(SUM(sales), 2) AS total_sales, "
            "ROUND(SUM(profit), 2) AS total_profit FROM sales "
            "GROUP BY customer_id, customer_name ORDER BY total_sales DESC LIMIT 10",
            "Rule-Based Fallback: Top 10 Customers by Sales"
        )
    if re.search(r"\b(segment)\b", q):
        return (
            "SELECT segment, COUNT(DISTINCT order_id) AS orders, ROUND(SUM(sales), 2) AS total_sales "
            "FROM sales GROUP BY segment ORDER BY total_sales DESC",
            "Rule-Based Fallback: Customer Segment Breakdown"
        )
    if re.search(r"\b(year|yearly|trend|annual)\b", q):
        return (
            "SELECT EXTRACT(YEAR FROM order_date)::INTEGER AS order_year, "
            "ROUND(SUM(sales), 2) AS total_sales, ROUND(SUM(profit), 2) AS total_profit "
            "FROM sales GROUP BY order_year ORDER BY order_year ASC",
            "Rule-Based Fallback: Yearly Sales & Profit Trend"
        )

    return (
        "SELECT COUNT(DISTINCT order_id) AS total_orders, ROUND(SUM(sales), 2) AS total_sales, "
        "ROUND(SUM(profit), 2) AS total_profit FROM sales",
        "Rule-Based Fallback: Overall Executive KPIs"
    )
