import os
from urllib.parse import quote_plus
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv()

# ==========================================
# NEON COLOR PALETTE & PLOTLY THEME
# ==========================================
NEON_COLORS = [
    "#00F5D4",  # Neon Cyan
    "#FF007F",  # Neon Magenta
    "#FEE440",  # Electric Yellow
    "#9B5DE5",  # Neon Purple
    "#39FF14",  # Neon Green
    "#FF5E00",  # Neon Orange
    "#00BBF9",  # Cyber Blue
]

BG_COLOR = "rgba(5, 5, 10, 0)"
GRID_COLOR = "rgba(0, 245, 212, 0.12)"


def apply_neon_theme(fig, title=None, height=420):
    """Applies a sleek pure-black + neon aesthetic to any Plotly figure."""
    fig.update_layout(
        title=dict(text=title, font=dict(size=17, color="#00F5D4", family="sans-serif")) if title else fig.layout.title,
        paper_bgcolor=BG_COLOR,
        plot_bgcolor=BG_COLOR,
        font=dict(color="#E2E8F0", family="sans-serif"),
        height=height,
        margin=dict(l=20, r=20, t=55, b=25),
        legend=dict(bgcolor="rgba(13, 15, 24, 0.7)", bordercolor="rgba(0, 245, 212, 0.25)", borderwidth=1),
        xaxis=dict(gridcolor=GRID_COLOR, zerolinecolor=GRID_COLOR),
        yaxis=dict(gridcolor=GRID_COLOR, zerolinecolor=GRID_COLOR),
    )
    return fig


# ==========================================
# DATABASE CONNECTION (MySQL primary + SQLite fallback)
# ==========================================
def get_engine(db_user=None, db_password=None, db_host=None, db_port=None, db_name=None):
    """
    Connects to MySQL `quickbite_db` first.
    Falls back to local `quickbite.db` (SQLite) if MySQL is unavailable.
    Returns (engine, dialect_name).
    """
    user = db_user or os.getenv("DB_USER", "root")
    password = db_password if db_password is not None else os.getenv("DB_PASSWORD", "1234")
    host = db_host or os.getenv("DB_HOST", "localhost")
    port = db_port or os.getenv("DB_PORT", "3306")
    database = db_name or os.getenv("DB_NAME", "quickbite_db")

    encoded_pw = quote_plus(str(password))
    mysql_url = f"mysql+pymysql://{user}:{encoded_pw}@{host}:{port}/{database}"

    try:
        engine = create_engine(mysql_url, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return engine, "mysql"
    except Exception:
        sqlite_path = os.path.join(os.path.dirname(__file__), "quickbite.db")
        if os.path.exists(sqlite_path):
            engine = create_engine(f"sqlite:///{sqlite_path}")
            return engine, "sqlite"
        raise ConnectionError(
            "MySQL `quickbite_db` se connect nahi ho paya aur `quickbite.db` bhi nahi mili. "
            "Sidebar mein apna MySQL password check karein ya MySQL Server start karein."
        )


def run_query(engine, query):
    return pd.read_sql(text(query), con=engine)


def build_where_clause(cities, cuisines, start_date, end_date):
    city_str = "','".join([c.replace("'", "''") for c in cities])
    cuisine_str = "','".join([c.replace("'", "''") for c in cuisines])
    return (
        f"c.city IN ('{city_str}') "
        f"AND r.cuisine IN ('{cuisine_str}') "
        f"AND o.order_date BETWEEN '{start_date}' AND '{end_date}'"
    )


# ==========================================
# FILTER OPTIONS & EXECUTIVE KPIs
# ==========================================
def get_filter_options(engine):
    cities = run_query(engine, "SELECT DISTINCT city FROM customers WHERE city != 'Unknown' ORDER BY city;")["city"].tolist()
    cuisines = run_query(engine, "SELECT DISTINCT cuisine FROM restaurants ORDER BY cuisine;")["cuisine"].tolist()
    bounds = run_query(engine, "SELECT MIN(order_date) AS min_d, MAX(order_date) AS max_d FROM orders;").iloc[0]
    return cities, cuisines, pd.to_datetime(bounds["min_d"]).date(), pd.to_datetime(bounds["max_d"]).date()


def get_kpis(engine, where_clause):
    query = f"""
    SELECT 
        COUNT(o.order_id) AS total_orders,
        ROUND(SUM(CASE WHEN o.order_status = 'Delivered' THEN o.net_amount ELSE 0 END), 2) AS delivered_rev,
        ROUND(AVG(CASE WHEN o.order_status = 'Delivered' THEN o.net_amount END), 2) AS aov,
        SUM(CASE WHEN o.order_status = 'Cancelled' THEN 1 ELSE 0 END) AS cancelled_orders,
        ROUND(SUM(CASE WHEN o.order_status = 'Cancelled' THEN 1 ELSE 0 END) * 100.0 / NULLIF(COUNT(o.order_id), 0), 2) AS cancel_rate
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN restaurants r ON o.restaurant_id = r.restaurant_id
    WHERE {where_clause};
    """
    return run_query(engine, query).iloc[0], query


def get_live_insight(engine, where_clause):
    q_top = f"""
    SELECT c.city, ROUND(SUM(o.net_amount), 2) AS rev
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN restaurants r ON o.restaurant_id = r.restaurant_id
    WHERE o.order_status = 'Delivered' AND {where_clause}
    GROUP BY c.city ORDER BY rev DESC LIMIT 1;
    """
    df = run_query(engine, q_top)
    if df.empty:
        return "No delivered orders found for the current filter selection."
    return f"Top Performing Market: **{df.iloc[0]['city']}** with **₹{df.iloc[0]['rev']:,.0f}** in delivered revenue."


# ==========================================
# TAB 1: EXECUTIVE CHARTS (ALL FROM 01_data_pipeline)
# ==========================================
def chart_monthly_revenue_mom(engine, dialect, where_clause):
    month_expr = "DATE_FORMAT(o.order_date, '%Y-%m')" if dialect == "mysql" else "strftime('%Y-%m', o.order_date)"
    query = f"""
    SELECT {month_expr} AS order_month,
           COUNT(o.order_id) AS total_orders,
           ROUND(SUM(o.net_amount), 2) AS monthly_revenue
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN restaurants r ON o.restaurant_id = r.restaurant_id
    WHERE o.order_status = 'Delivered' AND {where_clause}
    GROUP BY order_month
    ORDER BY order_month;
    """
    df = run_query(engine, query)
    df["mom_growth_pct"] = df["monthly_revenue"].pct_change().mul(100).round(2).fillna(0)
    fig = px.line(
        df, x="order_month", y="monthly_revenue", markers=True,
        hover_data={"total_orders": True, "mom_growth_pct": ":.2f"},
        color_discrete_sequence=["#00F5D4"],
        labels={"order_month": "Month", "monthly_revenue": "Revenue (INR)", "mom_growth_pct": "MoM Growth (%)"},
    )
    fig.update_traces(line=dict(width=3.5), marker=dict(size=8, color="#FF007F"))
    return apply_neon_theme(fig, "Overall Monthly Revenue Trend & MoM Growth (2026)"), query


def chart_city_monthly_trend(engine, dialect, where_clause):
    month_expr = "DATE_FORMAT(o.order_date, '%Y-%m')" if dialect == "mysql" else "strftime('%Y-%m', o.order_date)"
    query = f"""
    SELECT {month_expr} AS order_month, c.city, ROUND(SUM(o.net_amount), 2) AS monthly_revenue
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN restaurants r ON o.restaurant_id = r.restaurant_id
    WHERE o.order_status = 'Delivered' AND {where_clause}
    GROUP BY order_month, c.city
    ORDER BY order_month;
    """
    df = run_query(engine, query)
    fig = px.line(
        df, x="order_month", y="monthly_revenue", color="city", markers=True,
        color_discrete_sequence=NEON_COLORS,
        labels={"order_month": "Month", "monthly_revenue": "Revenue (INR)", "city": "City"},
    )
    fig.update_traces(line=dict(width=3), marker=dict(size=7))
    fig.update_layout(hovermode="x unified")
    return apply_neon_theme(fig, "City-wise Monthly Revenue Trend"), query


def chart_cuisine_revenue(engine, where_clause):
    query = f"""
    SELECT r.cuisine, COUNT(o.order_id) AS total_orders, ROUND(SUM(o.net_amount), 2) AS revenue
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN restaurants r ON o.restaurant_id = r.restaurant_id
    WHERE o.order_status = 'Delivered' AND {where_clause}
    GROUP BY r.cuisine
    ORDER BY revenue DESC;
    """
    df = run_query(engine, query)
    fig = px.bar(
        df, x="cuisine", y="revenue", color="cuisine", text_auto=".2s",
        color_discrete_sequence=NEON_COLORS,
        hover_data=["total_orders"],
        labels={"cuisine": "Cuisine", "revenue": "Revenue (INR)"},
    )
    fig.update_traces(textfont_color="#FFFFFF", marker_line_width=0)
    return apply_neon_theme(fig, "Cuisine-wise Delivered Revenue (INR)"), query


def chart_city_revenue(engine, where_clause):
    query = f"""
    SELECT c.city, COUNT(o.order_id) AS total_orders, ROUND(SUM(o.net_amount), 2) AS revenue
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN restaurants r ON o.restaurant_id = r.restaurant_id
    WHERE o.order_status = 'Delivered' AND {where_clause}
    GROUP BY c.city
    ORDER BY revenue DESC;
    """
    df = run_query(engine, query)
    fig = px.bar(
        df, x="city", y="revenue", color="city", text_auto=".2s",
        color_discrete_sequence=NEON_COLORS,
        hover_data=["total_orders"],
        labels={"city": "City", "revenue": "Revenue (INR)"},
    )
    fig.update_traces(textfont_color="#FFFFFF", marker_line_width=0)
    return apply_neon_theme(fig, "City-wise Delivered Revenue (INR)"), query


# ==========================================
# TAB 2: GEO MAP & SUNBURST DRILL-DOWN
# ==========================================
def chart_delhi_ncr_map(engine, where_clause):
    query = f"""
    SELECT c.city, COUNT(o.order_id) AS total_orders,
           ROUND(SUM(o.net_amount), 2) AS revenue,
           ROUND(AVG(o.delivery_time_mins), 1) AS avg_delivery_mins
    FROM customers c
    JOIN orders o ON c.customer_id = o.customer_id
    JOIN restaurants r ON o.restaurant_id = r.restaurant_id
    WHERE o.order_status = 'Delivered' AND {where_clause}
    GROUP BY c.city;
    """
    df = run_query(engine, query)
    coords = {
        "Delhi": (28.6139, 77.2090),
        "Noida": (28.5355, 77.3910),
        "Gurgaon": (28.4595, 77.0266),
        "Ghaziabad": (28.6692, 77.4538),
    }
    df = df[df["city"].isin(coords.keys())].copy()
    df["lat"] = df["city"].map(lambda x: coords[x][0])
    df["lon"] = df["city"].map(lambda x: coords[x][1])

    fig = px.scatter_map(
        df, lat="lat", lon="lon", size="revenue", color="avg_delivery_mins",
        hover_name="city",
        hover_data={"total_orders": True, "revenue": ":,.0f", "avg_delivery_mins": True, "lat": False, "lon": False},
        size_max=42, zoom=9.2, center={"lat": 28.58, "lon": 77.25},
        map_style="carto-darkmatter",
        color_continuous_scale=["#00F5D4", "#FEE440", "#FF007F"],
    )
    fig = apply_neon_theme(fig, "Delhi NCR Geo-Analytics: Revenue (Size) & Speed (Color)", height=480)
    fig.update_layout(margin=dict(l=0, r=0, t=50, b=0))
    return fig


def chart_sunburst_drilldown(engine, where_clause):
    query = f"""
    SELECT c.city, r.cuisine, o.payment_mode, ROUND(SUM(o.net_amount), 2) AS revenue
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN restaurants r ON o.restaurant_id = r.restaurant_id
    WHERE o.order_status = 'Delivered' AND {where_clause}
    GROUP BY c.city, r.cuisine, o.payment_mode;
    """
    df = run_query(engine, query)
    fig = px.sunburst(
        df, path=["city", "cuisine", "payment_mode"], values="revenue",
        color="revenue", color_continuous_scale=["#1A1B41", "#9B5DE5", "#FF007F", "#00F5D4"],
    )
    return apply_neon_theme(fig, "Click-to-Zoom: City → Cuisine → Payment Mode", height=480)


# ==========================================
# TAB 3: OPERATIONS, CANCELLATIONS & SIMULATOR
# ==========================================
def chart_cancellation_loss(engine, where_clause):
    query = f"""
    SELECT c.city, o.payment_mode, COUNT(o.order_id) AS cancelled_orders,
           ROUND(SUM(o.net_amount), 2) AS revenue_lost
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN restaurants r ON o.restaurant_id = r.restaurant_id
    WHERE o.order_status = 'Cancelled' AND {where_clause}
    GROUP BY c.city, o.payment_mode
    ORDER BY revenue_lost DESC;
    """
    df = run_query(engine, query)
    total_loss = float(df["revenue_lost"].sum()) if not df.empty else 0.0
    fig = px.bar(
        df, x="city", y="revenue_lost", color="payment_mode", barmode="group", text_auto=".2s",
        color_discrete_sequence=NEON_COLORS,
        labels={"city": "City", "revenue_lost": "Revenue Lost (INR)", "payment_mode": "Payment Mode"},
    )
    return apply_neon_theme(fig, "Revenue Lost to Cancellations (City vs Payment Mode)"), total_loss


def chart_delivery_speed(engine, where_clause):
    query = f"""
    SELECT CASE 
               WHEN o.delivery_time_mins <= 30 THEN 'Fast (<=30 min)'
               WHEN o.delivery_time_mins <= 45 THEN 'Normal (31-45 min)'
               ELSE 'Late (>45 min)'
           END AS delivery_speed,
           COUNT(o.order_id) AS total_orders
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN restaurants r ON o.restaurant_id = r.restaurant_id
    WHERE o.order_status = 'Delivered' AND {where_clause}
    GROUP BY delivery_speed;
    """
    df = run_query(engine, query)
    fig = px.pie(
        df, names="delivery_speed", values="total_orders", hole=0.52,
        color_discrete_sequence=["#00F5D4", "#FEE440", "#FF007F"],
    )
    fig.update_traces(textposition="inside", textinfo="percent+label", textfont_color="#05050A")
    return apply_neon_theme(fig, "Delivery Speed SLA Distribution")


def chart_discount_impact(engine, where_clause):
    query = f"""
    SELECT ROUND(o.discount * 100) AS discount_pct,
           COUNT(o.order_id) AS total_orders,
           ROUND(AVG(o.net_amount), 2) AS avg_net_bill
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN restaurants r ON o.restaurant_id = r.restaurant_id
    WHERE o.order_status = 'Delivered' AND {where_clause}
    GROUP BY discount_pct
    ORDER BY discount_pct;
    """
    df = run_query(engine, query)
    df["discount_slab"] = df["discount_pct"].astype(int).astype(str) + "%"
    fig = px.bar(
        df, x="discount_slab", y="avg_net_bill", color="discount_slab", text_auto=True,
        color_discrete_sequence=NEON_COLORS,
        labels={"discount_slab": "Discount Slab", "avg_net_bill": "Avg Net Bill (INR)"},
    )
    return apply_neon_theme(fig, "Discount Slab vs Average Net Bill (AOV)")


# ==========================================
# TAB 4: RFM, INACTIVE CUSTOMERS & RESTAURANT RANKINGS
# ==========================================
def get_rfm_analysis(engine, dialect, where_clause, end_date):
    recency_expr = (
        f"DATEDIFF('{end_date}', MAX(o.order_date))"
        if dialect == "mysql"
        else f"CAST(julianday('{end_date}') - julianday(MAX(o.order_date)) AS INTEGER)"
    )
    query = f"""
    SELECT c.customer_id, c.customer_name, c.city,
           COUNT(o.order_id) AS frequency,
           ROUND(SUM(o.net_amount), 2) AS monetary,
           {recency_expr} AS recency_days
    FROM customers c
    JOIN orders o ON c.customer_id = o.customer_id
    JOIN restaurants r ON o.restaurant_id = r.restaurant_id
    WHERE o.order_status = 'Delivered' AND {where_clause}
    GROUP BY c.customer_id, c.customer_name, c.city;
    """
    df = run_query(engine, query)
    if df.empty:
        return df, go.Figure()

    def _segment(row):
        if row["monetary"] >= 8000 and row["frequency"] >= 10:
            return "VIP"
        elif row["recency_days"] > 60:
            return "At-Risk"
        elif row["frequency"] >= 6:
            return "Loyal"
        return "Regular"

    df["segment"] = df.apply(_segment, axis=1)
    seg_counts = df["segment"].value_counts().reset_index()
    seg_counts.columns = ["segment", "count"]
    fig = px.bar(
        seg_counts, x="segment", y="count", color="segment", text_auto=True,
        color_discrete_sequence=["#00F5D4", "#9B5DE5", "#FEE440", "#FF007F"],
        labels={"segment": "RFM Segment", "count": "Customer Count"},
    )
    return df, apply_neon_theme(fig, "Customer Segmentation (RFM Analysis)")


def chart_inactive_customers(engine):
    query = """
    SELECT c.city, COUNT(c.customer_id) AS inactive_customers
    FROM customers c
    LEFT JOIN orders o ON c.customer_id = o.customer_id
    WHERE o.order_id IS NULL
    GROUP BY c.city
    ORDER BY inactive_customers DESC;
    """
    df = run_query(engine, query)
    fig = px.bar(
        df, x="city", y="inactive_customers", color="city", text_auto=True,
        color_discrete_sequence=NEON_COLORS,
        labels={"city": "City", "inactive_customers": "Inactive Customers (Never Ordered)"},
    )
    return apply_neon_theme(fig, "City-wise Inactive Customers (LEFT JOIN + IS NULL)"), query


def get_restaurant_rankings(engine, where_clause):
    query = f"""
    WITH rest_sales AS (
        SELECT r.restaurant_name, r.city, r.cuisine, r.rating,
               COUNT(o.order_id) AS total_orders,
               ROUND(SUM(o.net_amount), 2) AS total_revenue
        FROM restaurants r
        JOIN orders o ON r.restaurant_id = o.restaurant_id
        JOIN customers c ON o.customer_id = c.customer_id
        WHERE o.order_status = 'Delivered' AND {where_clause}
        GROUP BY r.restaurant_name, r.city, r.cuisine, r.rating
    )
    SELECT *, DENSE_RANK() OVER (PARTITION BY city ORDER BY total_revenue DESC) AS city_rank
    FROM rest_sales
    ORDER BY total_revenue DESC;
    """
    df = run_query(engine, query)
    top10 = df.head(10)
    fig = px.bar(
        top10, x="total_revenue", y="restaurant_name", orientation="h",
        color="city", text_auto=".2s", hover_data=["cuisine", "rating", "city_rank"],
        color_discrete_sequence=NEON_COLORS,
        labels={"total_revenue": "Revenue (INR)", "restaurant_name": "Restaurant"},
    )
    fig.update_layout(yaxis={"categoryorder": "total ascending"})
    return df, apply_neon_theme(fig, "Top 10 Performing Restaurants (SQL DENSE_RANK)"), query


# ==========================================
# TAB 5: STATISTICAL EDA (DISTRIBUTION & OUTLIERS)
# ==========================================
def get_eda_dataset(engine, where_clause):
    query = f"""
    SELECT o.order_id, c.city, r.cuisine, o.order_status, o.payment_mode,
           o.order_amount, o.net_amount, o.delivery_time_mins, o.discount, r.rating
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN restaurants r ON o.restaurant_id = r.restaurant_id
    WHERE {where_clause};
    """
    return run_query(engine, query)


def compute_iqr_outlier_summary(df, numeric_cols=None):
    if numeric_cols is None:
        numeric_cols = ["order_amount", "net_amount", "delivery_time_mins", "discount", "rating"]
    rows = []
    for col in numeric_cols:
        if col not in df.columns:
            continue
        series = df[col].dropna()
        if series.empty:
            continue
        q1 = series.quantile(0.25)
        q3 = series.quantile(0.75)
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        outliers = series[(series < lower) | (series > upper)]
        rows.append({
            "Feature": col,
            "Mean": round(series.mean(), 2),
            "Median": round(series.median(), 2),
            "Std Dev": round(series.std(), 2),
            "Q1 (25%)": round(q1, 2),
            "Q3 (75%)": round(q3, 2),
            "IQR": round(iqr, 2),
            "Lower Bound": round(lower, 2),
            "Upper Bound": round(upper, 2),
            "Outlier Count": int(len(outliers)),
            "Outlier %": round((len(outliers) / len(series)) * 100, 2),
        })
    return pd.DataFrame(rows)


def chart_eda_distribution(df, col, title, color="#00F5D4"):
    fig = px.histogram(
        df, x=col, nbins=35, marginal="box",
        color_discrete_sequence=[color],
        opacity=0.85,
    )
    fig.update_traces(marker_line_color="#05050A", marker_line_width=1, selector=dict(type="histogram"))
    return apply_neon_theme(fig, title, height=400)


def chart_eda_outlier_boxplot(df, y_col, x_col, title):
    fig = px.box(
        df, x=x_col, y=y_col, color=x_col, points="outliers",
        color_discrete_sequence=NEON_COLORS,
    )
    return apply_neon_theme(fig, title, height=420)


def chart_eda_correlation_heatmap(df):
    num_cols = [c for c in ["order_amount", "net_amount", "delivery_time_mins", "discount", "rating"] if c in df.columns]
    corr = df[num_cols].corr().round(2)
    fig = px.imshow(
        corr, text_auto=True, aspect="auto",
        color_continuous_scale=["#FF007F", "#0D0F18", "#00F5D4"],
        zmin=-1, zmax=1,
    )
    return apply_neon_theme(fig, "Feature Correlation Matrix (Pearson r)", height=400)
