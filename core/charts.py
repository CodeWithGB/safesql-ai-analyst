import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def build_smart_chart(df: pd.DataFrame) -> go.Figure | None:
    """Automatically selects and builds an interactive Plotly chart based on DataFrame structure."""
    if df is None or df.empty or len(df) < 2 or len(df.columns) < 2:
        return None

    # Identify column types
    date_cols = [
        c for c in df.columns
        if pd.api.types.is_datetime64_any_dtype(df[c])
        or any(k in c.lower() for k in ("date", "month", "year", "quarter"))
    ]
    numeric_cols = [
        c for c in df.select_dtypes(include="number").columns
        if c not in date_cols
    ]
    cat_cols = [
        c for c in df.columns
        if c not in numeric_cols and c not in date_cols
    ]

    # 1. Time-series / Trend -> Line Chart
    if date_cols and numeric_cols:
        x_col = date_cols[0]
        y_col = numeric_cols[0]
        fig = px.line(
            df.sort_values(x_col),
            x=x_col,
            y=y_col,
            markers=True,
            title=f"{y_col.replace('_', ' ').title()} Over {x_col.replace('_', ' ').title()}",
            template="plotly_dark",
        )
        fig.update_layout(hovermode="x unified", margin=dict(l=20, r=20, t=50, b=20))
        return fig

    # 2. Categorical + Numeric -> Sorted Horizontal Bar Chart (with profit color scale if present)
    if cat_cols and numeric_cols:
        x_col = cat_cols[0]
        y_col = numeric_cols[0]
        plot_df = df.head(20).copy()
        color_col = next((c for c in numeric_cols if "profit" in c.lower()), y_col)

        fig = px.bar(
            plot_df,
            x=y_col,
            y=x_col,
            orientation="h",
            color=color_col,
            color_continuous_scale="RdYlGn" if "profit" in color_col.lower() else "Blues",
            title=f"{y_col.replace('_', ' ').title()} by {x_col.replace('_', ' ').title()}",
            template="plotly_dark",
        )
        fig.update_layout(
            yaxis={"categoryorder": "total ascending"},
            margin=dict(l=20, r=20, t=50, b=20),
        )
        return fig

    # 3. Two Numeric Columns -> Scatter Plot
    if len(numeric_cols) >= 2:
        fig = px.scatter(
            df,
            x=numeric_cols[0],
            y=numeric_cols[1],
            title=f"{numeric_cols[1].replace('_', ' ').title()} vs {numeric_cols[0].replace('_', ' ').title()}",
            template="plotly_dark",
        )
        fig.update_layout(margin=dict(l=20, r=20, t=50, b=20))
        return fig

    return None