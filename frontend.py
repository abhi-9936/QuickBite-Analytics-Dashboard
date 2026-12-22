import os
import streamlit as st
import backend as bk

# ==========================================
# PAGE CONFIG & PURE BLACK NEON CSS
# ==========================================
st.set_page_config(
    page_title="QuickBite Neon Analytics",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
.stApp {
    background-color: #05050A;
    color: #F0F4F8;
}
.neon-header {
    font-size: 2.3rem;
    font-weight: 800;
    background: linear-gradient(90deg, #00F5D4, #9B5DE5, #FF007F);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin-bottom: 0.15rem;
}
.neon-sub {
    color: #94A3B8;
    font-size: 0.98rem;
    margin-bottom: 1.2rem;
}
div[data-testid="metric-container"] {
    background: linear-gradient(145deg, #0D0F18, #121626);
    border: 1px solid rgba(0, 245, 212, 0.25);
    border-left: 4px solid #00F5D4;
    border-radius: 14px;
    padding: 16px 20px;
    box-shadow: 0 0 18px rgba(0, 245, 212, 0.08);
    transition: transform 0.2s ease, box-shadow 0.2s ease;
}
div[data-testid="metric-container"]:hover {
    transform: translateY(-2px);
    box-shadow: 0 0 24px rgba(0, 245, 212, 0.22);
}
div[data-testid="stMetricValue"] {
    color: #FFFFFF;
    font-weight: 700;
}
div[data-testid="stMetricLabel"] {
    color: #00F5D4;
    font-weight: 600;
    letter-spacing: 0.5px;
}
.stTabs [data-baseweb="tab-list"] {
    gap: 8px;
    background-color: #0D0F18;
    padding: 6px;
    border-radius: 12px;
    border: 1px solid rgba(155, 93, 229, 0.25);
}
.stTabs [data-baseweb="tab"] {
    border-radius: 8px;
    color: #94A3B8;
    font-weight: 600;
    padding: 8px 16px;
}
.stTabs [aria-selected="true"] {
    background-color: rgba(0, 245, 212, 0.14) !important;
    color: #00F5D4 !important;
    border: 1px solid rgba(0, 245, 212, 0.45);
}
.insight-box {
    background: linear-gradient(90deg, rgba(0, 245, 212, 0.10), rgba(255, 0, 127, 0.10));
    border: 1px solid rgba(0, 245, 212, 0.35);
    border-radius: 12px;
    padding: 12px 18px;
    margin-bottom: 18px;
    font-size: 0.98rem;
}
section[data-testid="stSidebar"] {
    background-color: #0A0C14;
    border-right: 1px solid rgba(0, 245, 212, 0.15);
}
</style>
""", unsafe_allow_html=True)

# ==========================================
# HEADER
# ==========================================
st.markdown('<div class="neon-header">⚡ QuickBite — Neon Operations & Statistical Analytics</div>', unsafe_allow_html=True)
st.markdown('<div class="neon-sub">End-to-End Food Delivery Intelligence | Python • MySQL (quickbite_db) • Plotly • Streamlit</div>', unsafe_allow_html=True)

# ==========================================
# SIDEBAR: DB CONNECTION + FILTERS
# ==========================================
st.sidebar.markdown("### 🔌 Database Connection")
with st.sidebar.expander("MySQL `quickbite_db` Settings", expanded=False):
    db_host = st.text_input("Host", value=os.getenv("DB_HOST", "localhost"))
    db_port = st.text_input("Port", value=os.getenv("DB_PORT", "3306"))
    db_user = st.text_input("User", value=os.getenv("DB_USER", "root"))
    db_pass = st.text_input("Password", value=os.getenv("DB_PASSWORD", "1234"), type="password")
    db_name = st.text_input("Database", value=os.getenv("DB_NAME", "quickbite_db"))

try:
    engine, dialect = bk.get_engine(db_user, db_pass, db_host, db_port, db_name)
    if dialect == "mysql":
        st.sidebar.success("🟢 Connected: MySQL (`quickbite_db`)")
    else:
        st.sidebar.info("🟡 Connected: SQLite Fallback (`quickbite.db`)")
except Exception as e:
    st.error(str(e))
    st.stop()

cities, cuisines, min_date, max_date = bk.get_filter_options(engine)

st.sidebar.markdown("---")
st.sidebar.markdown("### 🎛️ Interactive Filters")
selected_cities = st.sidebar.multiselect("Select Cities", options=cities, default=cities)
selected_cuisines = st.sidebar.multiselect("Select Cuisines", options=cuisines, default=cuisines)
date_range = st.sidebar.date_input("Date Range", value=(min_date, max_date), min_value=min_date, max_value=max_date)

if not selected_cities or not selected_cuisines or len(date_range) != 2:
    st.warning("Please select at least one City, one Cuisine, and a valid Date Range.")
    st.stop()

start_d, end_d = str(date_range[0]), str(date_range[1])
where_clause = bk.build_where_clause(selected_cities, selected_cuisines, start_d, end_d)

# Live Executive Insight Banner
insight_text = bk.get_live_insight(engine, where_clause)
st.markdown(f'<div class="insight-box">⚡ <b>Live Insight:</b> {insight_text}</div>', unsafe_allow_html=True)

# ==========================================
# 5 MAIN NAVIGATION TABS
# ==========================================
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 Executive Overview",
    "🗺️ Geo & Drill-Down",
    "🚚 Operations & Simulator",
    "👥 RFM & Rankings",
    "🔬 Statistical EDA & Outliers",
])

# ------------------------------------------
# TAB 1: EXECUTIVE OVERVIEW
# ------------------------------------------
with tab1:
    kpi, q_kpi = bk.get_kpis(engine, where_clause)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Orders", f"{int(kpi['total_orders'] or 0):,}")
    c2.metric("Delivered Revenue", f"₹{float(kpi['delivered_rev'] or 0):,.0f}")
    c3.metric("Avg Order Value (AOV)", f"₹{float(kpi['aov'] or 0):,.2f}")
    c4.metric("Cancellation Rate", f"{float(kpi['cancel_rate'] or 0):.2f}%")

    st.markdown("<br>", unsafe_allow_html=True)
    col_a, col_b = st.columns(2)
    with col_a:
        fig_mom, _ = bk.chart_monthly_revenue_mom(engine, dialect, where_clause)
        st.plotly_chart(fig_mom, use_container_width=True)
    with col_b:
        fig_ml, _ = bk.chart_city_monthly_trend(engine, dialect, where_clause)
        st.plotly_chart(fig_ml, use_container_width=True)

    col_c, col_d = st.columns(2)
    with col_c:
        fig_cuis, _ = bk.chart_cuisine_revenue(engine, where_clause)
        st.plotly_chart(fig_cuis, use_container_width=True)
    with col_d:
        fig_city, _ = bk.chart_city_revenue(engine, where_clause)
        st.plotly_chart(fig_city, use_container_width=True)

    with st.expander("🔍 Inspect Live SQL Query (Executive KPIs)"):
        st.code(q_kpi, language="sql")

# ------------------------------------------
# TAB 2: GEO MAP & SUNBURST
# ------------------------------------------
with tab2:
    col_a, col_b = st.columns(2)
    with col_a:
        st.plotly_chart(bk.chart_delhi_ncr_map(engine, where_clause), use_container_width=True)
    with col_b:
        st.plotly_chart(bk.chart_sunburst_drilldown(engine, where_clause), use_container_width=True)

# ------------------------------------------
# TAB 3: OPERATIONS & WHAT-IF SIMULATOR
# ------------------------------------------
with tab3:
    fig_loss, total_loss = bk.chart_cancellation_loss(engine, where_clause)
    col_a, col_b = st.columns(2)
    with col_a:
        st.plotly_chart(fig_loss, use_container_width=True)
    with col_b:
        st.plotly_chart(bk.chart_delivery_speed(engine, where_clause), use_container_width=True)

    st.plotly_chart(bk.chart_discount_impact(engine, where_clause), use_container_width=True)

    st.markdown("---")
    st.subheader("🎯 Interactive 'What-If' Revenue Recovery Simulator")
    reduction_pct = st.slider("Target Cancellation Reduction (%)", min_value=5, max_value=50, value=20, step=5)
    recovered_rev = total_loss * (reduction_pct / 100.0)
    st.success(
        f"💡 **Projected Business Impact:** Cancellations ko **{reduction_pct}%** kam karne par QuickBite "
        f"seedha **₹{recovered_rev:,.0f}** extra revenue recover kar sakta hai (Total Cancellation Loss: ₹{total_loss:,.0f})."
    )

# ------------------------------------------
# TAB 4: RFM SEGMENTATION, INACTIVE & RESTAURANT RANKS
# ------------------------------------------
with tab4:
    col_r1, col_r2 = st.columns(2)
    with col_r1:
        df_rfm, fig_rfm = bk.get_rfm_analysis(engine, dialect, where_clause, end_d)
        st.plotly_chart(fig_rfm, use_container_width=True)
    with col_r2:
        fig_inact, q_inact = bk.chart_inactive_customers(engine)
        st.plotly_chart(fig_inact, use_container_width=True)

    if not df_rfm.empty:
        at_risk_df = df_rfm[df_rfm["segment"] == "At-Risk"][["customer_id", "customer_name", "city", "recency_days", "monetary"]]
        st.download_button(
            label="⬇️ Download At-Risk Customers CSV (Retention Campaign)",
            data=at_risk_df.to_csv(index=False).encode("utf-8"),
            file_name="quickbite_at_risk_customers.csv",
            mime="text/csv",
        )

    st.markdown("---")
    df_rank, fig_top10, q_rank = bk.get_restaurant_rankings(engine, where_clause)
    st.plotly_chart(fig_top10, use_container_width=True)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### 🌟 Top 10 Performing Restaurants")
        st.dataframe(df_rank.head(10), use_container_width=True)
    with c2:
        st.markdown("#### ⚠️ Bottom 5 Performing Restaurants")
        st.dataframe(df_rank.tail(5), use_container_width=True)

    with st.expander("🔍 Inspect Live SQL Queries (DENSE_RANK & Inactive LEFT JOIN)"):
        st.code(q_rank, language="sql")
        st.code(q_inact, language="sql")

# ------------------------------------------
# TAB 5: STATISTICAL EDA (DISTRIBUTION & OUTLIERS)
# ------------------------------------------
with tab5:
    st.markdown("### 🔬 Statistical EDA — Distribution & Outlier Detection")
    st.caption("Exploratory Data Analysis section covering skewness, spread, 1.5 × IQR outlier bounds, and feature correlations.")

    df_eda = bk.get_eda_dataset(engine, where_clause)
    if df_eda.empty:
        st.warning("No data available for EDA under current filters.")
    else:
        col_a, col_b = st.columns(2)
        with col_a:
            st.plotly_chart(
                bk.chart_eda_distribution(df_eda, "net_amount", "Net Order Amount Distribution (Histogram + Box)", "#00F5D4"),
                use_container_width=True,
            )
        with col_b:
            st.plotly_chart(
                bk.chart_eda_distribution(df_eda, "delivery_time_mins", "Delivery Time Distribution (Histogram + Box)", "#FF007F"),
                use_container_width=True,
            )

        col_c, col_d = st.columns(2)
        with col_c:
            st.plotly_chart(
                bk.chart_eda_outlier_boxplot(df_eda, "net_amount", "city", "Outlier Detection: Net Amount by City"),
                use_container_width=True,
            )
        with col_d:
            st.plotly_chart(
                bk.chart_eda_outlier_boxplot(df_eda, "delivery_time_mins", "city", "Outlier Detection: Delivery Time by City"),
                use_container_width=True,
            )

        st.markdown("#### 📐 IQR Outlier Detection Summary Table (1.5 × IQR Rule)")
        iqr_df = bk.compute_iqr_outlier_summary(df_eda)
        st.dataframe(iqr_df, use_container_width=True)

        st.plotly_chart(bk.chart_eda_correlation_heatmap(df_eda), use_container_width=True)
