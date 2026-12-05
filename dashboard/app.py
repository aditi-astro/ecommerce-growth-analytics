"""E-Commerce Business Intelligence Dashboard (Olist, 2016-2018).

Reads the pre-computed CSV files in /outputs, so no database is needed.
Run locally:  streamlit run dashboard/app.py
"""

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
OUTPUTS = ROOT / "outputs"

# Figures that come from the notebook / SQL analysis but are not in the CSVs.
# Update these if you re-export the CSVs with the extra columns.
NOTEBOOK_INSIGHTS = {
    "repeat_avg_spend": 308.53,
    "onetime_avg_spend": 160.73,
    "repeat_revenue_share": 5.6,
    "late_review_score": 2.57,
    "ontime_review_score": 4.29,
}

st.set_page_config(
    page_title="E-Commerce Business Intelligence",
    page_icon="📊",
    layout="wide",
)


# ---------------------------------------------------------------- data
@st.cache_data
def load_data():
    monthly = pd.read_csv(OUTPUTS / "monthly_revenue.csv")
    categories = pd.read_csv(OUTPUTS / "sql_category_analysis.csv")
    customers = pd.read_csv(OUTPUTS / "customer_summary.csv")
    delivery = pd.read_csv(OUTPUTS / "sql_delivery_analysis.csv")

    # 2016 has only 3 tiny months (and a gap), which makes growth % meaningless.
    monthly = monthly.drop(columns=["mom_growth_pct"], errors="ignore")
    monthly["month_dt"] = pd.to_datetime(monthly["month"] + "-01")
    return monthly, categories, customers, delivery


def fmt_money(value: float) -> str:
    """Format Brazilian reais compactly: R$15.42M / R$420K."""
    if value >= 1_000_000:
        return f"R${value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"R${value / 1_000:.0f}K"
    return f"R${value:,.0f}"


try:
    monthly, categories, customers, delivery = load_data()
except FileNotFoundError as err:
    st.error("A required CSV file is missing from the `outputs/` folder.")
    st.code(str(err))
    st.stop()

# ------------------------------------------------------------- sidebar
st.sidebar.header("Filters")

# Default window starts in Jan 2017, when order volume becomes meaningful.
full = monthly[monthly["month_dt"] >= "2017-01-01"]["month"].tolist()
start, end = st.sidebar.select_slider(
    "Month range",
    options=full,
    value=(full[0], full[-1]),
)
top_n = st.sidebar.slider("Categories to show", 5, len(categories), 10)

st.sidebar.caption(
    "Month filter applies to the Revenue tab and the KPIs. Customer and "
    "delivery figures cover the whole dataset."
)

view = monthly[(monthly["month"] >= start) & (monthly["month"] <= end)].copy()
view["mom_growth_pct"] = view["total_revenue"].pct_change() * 100

# ---------------------------------------------------------------- title
st.title("📊 E-Commerce Business Intelligence")
st.caption(
    "Olist Brazilian E-Commerce Public Dataset (2016-2018) | "
    "GMV = product price + freight on delivered orders. It is not profit."
)

# ----------------------------------------------------------------- KPIs
total_gmv = view["total_revenue"].sum()
total_orders = int(view["total_orders"].sum())
aov = total_gmv / total_orders if total_orders else 0

repeat_pct = float(
    customers.loc[customers["Customer Type"].str.startswith("Repeat"), "Percentage"].iloc[0]
)
late = int(delivery.loc[delivery["delivery_status"] == "Late", "total_orders"].iloc[0])
delivered_total = int(delivery["total_orders"].sum())
late_pct = late / delivered_total * 100

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Total GMV", fmt_money(total_gmv), help="Selected month range")
k2.metric("Delivered orders", f"{total_orders:,}", help="Selected month range")
k3.metric("Avg order value", f"R${aov:,.0f}", help="GMV / orders, selected range")
k4.metric("Repeat customers", f"{repeat_pct:.1f}%", help="Whole dataset")
k5.metric("Late deliveries", f"{late_pct:.2f}%", help="Whole dataset")

st.divider()

tab_rev, tab_cat, tab_cust, tab_del = st.tabs(
    ["📈 Revenue", "🛍️ Categories", "👥 Customers", "🚚 Delivery"]
)

# -------------------------------------------------------------- revenue
with tab_rev:
    st.subheader("Monthly GMV and orders")
    c1, c2 = st.columns(2)

    fig = px.area(
        view, x="month_dt", y="total_revenue",
        labels={"month_dt": "Month", "total_revenue": "GMV (R$)"},
        title="Monthly GMV",
    )
    c1.plotly_chart(fig, width="stretch")

    fig = px.bar(
        view, x="month_dt", y="total_orders",
        labels={"month_dt": "Month", "total_orders": "Orders"},
        title="Monthly delivered orders",
    )
    c2.plotly_chart(fig, width="stretch")

    growth = view.dropna(subset=["mom_growth_pct"])
    if not growth.empty:
        fig = px.bar(
            growth, x="month_dt", y="mom_growth_pct",
            labels={"month_dt": "Month", "mom_growth_pct": "MoM growth (%)"},
            title="Month-over-month GMV growth",
            color=growth["mom_growth_pct"] >= 0,
            color_discrete_map={True: "#2e9e6b", False: "#d9534f"},
        )
        fig.update_layout(showlegend=False)
        st.plotly_chart(fig, width="stretch")

    peak = view.loc[view["total_revenue"].idxmax()]
    st.info(
        f"**Peak month:** {peak['month']} with {fmt_money(peak['total_revenue'])} GMV "
        f"and {int(peak['total_orders']):,} orders (Nov 2017 is the Black Friday month). "
        "After early 2018, GMV is broadly flat rather than still growing."
    )
    with st.expander("Show monthly data"):
        st.dataframe(
            view.drop(columns=["month_dt"]).round(2),
            width="stretch", hide_index=True,
        )

# ----------------------------------------------------------- categories
with tab_cat:
    st.subheader(f"Top {top_n} product categories")
    top = categories.sort_values("product_sales", ascending=False).head(top_n)

    c1, c2 = st.columns(2)
    fig = px.bar(
        top.sort_values("product_sales"),
        x="product_sales", y="category", orientation="h",
        labels={"product_sales": "Product sales (R$)", "category": ""},
        title="By product sales",
    )
    c1.plotly_chart(fig, width="stretch")

    fig = px.scatter(
        top, x="total_orders", y="average_item_price",
        size="product_sales", text="category",
        labels={"total_orders": "Orders", "average_item_price": "Avg item price (R$)"},
        title="Volume vs price (bubble = sales)",
    )
    fig.update_traces(textposition="top center")
    c2.plotly_chart(fig, width="stretch")

    best = categories.loc[categories["product_sales"].idxmax()]
    busiest = categories.loc[categories["total_orders"].idxmax()]
    st.info(
        f"**{best['category'].replace('_', ' ').title()}** earns the most "
        f"({fmt_money(best['product_sales'])}), while "
        f"**{busiest['category'].replace('_', ' ').title()}** gets the most orders "
        f"({int(busiest['total_orders']):,}) at a low average price "
        f"(R${busiest['average_item_price']:.0f})."
    )

# ------------------------------------------------------------ customers
with tab_cust:
    st.subheader("One-time vs repeat customers")
    c1, c2 = st.columns([1, 1])

    fig = px.pie(
        customers, names="Customer Type", values="Customers", hole=0.5,
        title="Customer split",
    )
    c1.plotly_chart(fig, width="stretch")

    spend = pd.DataFrame({
        "Customer Type": ["One-time", "Repeat"],
        "Avg spend (R$)": [
            NOTEBOOK_INSIGHTS["onetime_avg_spend"],
            NOTEBOOK_INSIGHTS["repeat_avg_spend"],
        ],
    })
    fig = px.bar(
        spend, x="Customer Type", y="Avg spend (R$)", text="Avg spend (R$)",
        title="Average spend per customer",
    )
    c2.plotly_chart(fig, width="stretch")

    st.info(
        f"Only **{repeat_pct:.1f}%** of customers ordered more than once, and they "
        f"bring about **{NOTEBOOK_INSIGHTS['repeat_revenue_share']}%** of revenue. "
        "Repeat customers spend roughly twice as much each, so even a small lift "
        "in repeat purchases is valuable: this is the main growth opportunity."
    )
    st.caption("Spend and revenue-share figures come from the analysis notebook.")

# ------------------------------------------------------------- delivery
with tab_del:
    st.subheader("Delivery performance")
    c1, c2 = st.columns(2)

    fig = px.pie(
        delivery, names="delivery_status", values="total_orders", hole=0.5,
        title="Late vs on-time deliveries",
        color="delivery_status",
        color_discrete_map={"On Time": "#2e9e6b", "Late": "#d9534f"},
    )
    c1.plotly_chart(fig, width="stretch")

    reviews = pd.DataFrame({
        "Delivery": ["On Time", "Late"],
        "Avg review score": [
            NOTEBOOK_INSIGHTS["ontime_review_score"],
            NOTEBOOK_INSIGHTS["late_review_score"],
        ],
    })
    fig = px.bar(
        reviews, x="Delivery", y="Avg review score", text="Avg review score",
        range_y=[0, 5], title="Average review score (1-5)",
        color="Delivery",
        color_discrete_map={"On Time": "#2e9e6b", "Late": "#d9534f"},
    )
    fig.update_layout(showlegend=False)
    c2.plotly_chart(fig, width="stretch")

    st.info(
        f"**{late_pct:.2f}%** of delivered orders arrived after the estimated date. "
        f"Late orders score {NOTEBOOK_INSIGHTS['late_review_score']} vs "
        f"{NOTEBOOK_INSIGHTS['ontime_review_score']} for on-time orders. "
        "This is an association, not proof that lateness alone causes low scores."
    )

st.divider()
st.caption(
    "Historical, anonymised public data. Does not represent current company "
    "performance. Built with Python, Pandas, SQL, Plotly and Streamlit."
)
