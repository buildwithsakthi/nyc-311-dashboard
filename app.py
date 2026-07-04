"""NYC 311 Service Requests -- interactive dashboard.

Reads the pre-aggregated CSVs produced by prepare_data.py (committed in
data/), so the app starts fast and never calls the NYC Open Data API at
runtime. Data window: July 2025 through June 2026.

Run locally:  streamlit run app.py
"""

from datetime import timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="NYC 311 Dashboard", page_icon="📞", layout="wide")

# ---------------------------------------------------------------- styling
# one fixed palette used everywhere; borough colors never change when the
# filter selection changes
SERIES = ["#2a78d6", "#1baf7a", "#eda100", "#008300", "#4a3aa7",
          "#e34948", "#e87ba4", "#eb6834"]
BLUES = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
GRID, MUTED = "#e1e0d9", "#52514e"

BOROUGH_ORDER = ["BRONX", "BROOKLYN", "MANHATTAN", "QUEENS", "STATEN ISLAND"]
BOROUGH_COLORS = {b: SERIES[i] for i, b in enumerate(BOROUGH_ORDER)}
DOW_LABELS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]   # Socrata: 0 = Sunday


def style(fig, height=380):
    """Shared chart chrome so every figure looks like part of one system."""
    fig.update_layout(
        height=height,
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(color=MUTED, size=13),
        margin=dict(l=10, r=10, t=30, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        hovermode="x unified",
    )
    fig.update_xaxes(gridcolor=GRID, linecolor=GRID, title_font_color=MUTED)
    fig.update_yaxes(gridcolor=GRID, linecolor=GRID, title_font_color=MUTED)
    return fig


# ---------------------------------------------------------------- data
@st.cache_data
def load_data():
    daily = pd.read_csv("data/daily_totals.csv.gz", parse_dates=["day"])
    by_type = pd.read_csv("data/daily_by_type.csv.gz", parse_dates=["day"])
    hourly = pd.read_csv("data/hourly_profile.csv.gz")
    return daily, by_type, hourly


daily, by_type, hourly = load_data()
DATA_MIN, DATA_MAX = daily["day"].min().date(), daily["day"].max().date()
ALL_TYPES = sorted(by_type["complaint_type"].unique())

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("Filters")

    date_range = st.date_input(
        "Date range",
        value=(DATA_MIN, DATA_MAX),
        min_value=DATA_MIN,
        max_value=DATA_MAX,
        help="The dataset covers the 12 months through June 2026.",
    )
    boroughs = st.multiselect("Boroughs", BOROUGH_ORDER, default=BOROUGH_ORDER)
    types = st.multiselect(
        "Complaint types (top 15 shown)",
        ALL_TYPES,
        default=ALL_TYPES,
        help="These 15 types account for about two-thirds of all 311 requests. "
             "KPI totals always count every request, regardless of this filter.",
    )
    st.caption("Source: [NYC Open Data — 311 Service Requests]"
               "(https://data.cityofnewyork.us/Social-Services/311-Service-Requests-"
               "from-2010-to-Present/erm2-nwe9). Refresh with `python prepare_data.py`.")

# a half-picked date range (user mid-click) or empty selections would crash
# the charts below, so bail out politely instead
if len(date_range) != 2:
    st.info("Pick both ends of the date range to continue.")
    st.stop()
if not boroughs or not types:
    st.warning("Select at least one borough and one complaint type.")
    st.stop()

start, end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])

f_daily = daily[daily["day"].between(start, end) & daily["borough"].isin(boroughs)]
f_types = by_type[by_type["day"].between(start, end)
                  & by_type["borough"].isin(boroughs)
                  & by_type["complaint_type"].isin(types)]
f_hourly = hourly[hourly["borough"].isin(boroughs)]

# ---------------------------------------------------------------- header
st.title("NYC 311 Service Requests")
st.caption(f"Every complaint filed with NYC's non-emergency line, "
           f"{DATA_MIN:%B %Y} – {DATA_MAX:%B %Y}. Use the sidebar to filter.")

# ---------------------------------------------------------------- KPI row
total = int(f_daily["n"].sum())
n_days = (end - start).days + 1
daily_avg = total / n_days if n_days else 0

# compare against the equally-long window immediately before the selection,
# when the data reaches back that far
prev_start, prev_end = start - timedelta(days=n_days), start - timedelta(days=1)
delta_pct = None
if prev_start.date() >= DATA_MIN:
    prev_total = daily[daily["day"].between(prev_start, prev_end)
                       & daily["borough"].isin(boroughs)]["n"].sum()
    if prev_total:
        delta_pct = 100 * (total - prev_total) / prev_total

per_day = f_daily.groupby("day")["n"].sum()
busiest_day = per_day.idxmax() if not per_day.empty else None
top_type = (f_types.groupby("complaint_type")["n"].sum().idxmax()
            if not f_types.empty else "—")

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total requests", f"{total:,}",
          delta=f"{delta_pct:+.1f}% vs prior {n_days} days" if delta_pct is not None else None,
          delta_color="inverse")   # more complaints = worse
k2.metric("Per day", f"{daily_avg:,.0f}")
k3.metric("Busiest day",
          f"{busiest_day:%b %d, %Y}" if busiest_day is not None else "—",
          delta=f"{per_day.max():,} requests" if busiest_day is not None else None,
          delta_color="off")
k4.metric("Top complaint", top_type)

st.divider()

# ---------------------------------------------------------------- charts
left, right = st.columns((3, 2))

with left:
    st.subheader("Daily requests by borough")
    smooth = st.toggle("7-day rolling average", value=True,
                       help="Smooths out the strong weekday/weekend cycle.")
    trend = (f_daily.groupby(["day", "borough"], as_index=False)["n"].sum()
             .sort_values("day"))
    if smooth:
        trend["n"] = (trend.groupby("borough")["n"]
                      .transform(lambda s: s.rolling(7, min_periods=1).mean()))
    fig = px.line(trend, x="day", y="n", color="borough",
                  category_orders={"borough": BOROUGH_ORDER},
                  color_discrete_map=BOROUGH_COLORS)
    fig.update_traces(line_width=2)
    fig.update_layout(xaxis_title=None, yaxis_title="Requests per day",
                      legend_title_text=None)
    st.plotly_chart(style(fig), width="stretch")

with right:
    st.subheader("Most common complaints")
    ranking = (f_types.groupby("complaint_type")["n"].sum()
               .sort_values().tail(10).reset_index())
    fig = px.bar(ranking, x="n", y="complaint_type", orientation="h",
                 color_discrete_sequence=[SERIES[0]])
    fig.update_traces(marker_line_width=0)
    fig.update_layout(xaxis_title="Requests", yaxis_title=None)
    st.plotly_chart(style(fig), width="stretch")

left2, right2 = st.columns((2, 3))

with left2:
    st.subheader("When do New Yorkers complain?")
    grid = (f_hourly.groupby(["dow", "hour"])["n"].sum()
            .reindex(pd.MultiIndex.from_product([range(7), range(24)],
                                                names=["dow", "hour"]), fill_value=0)
            .reset_index()
            .pivot(index="dow", columns="hour", values="n"))
    fig = go.Figure(go.Heatmap(
        z=grid.values,
        x=list(range(24)),
        y=DOW_LABELS,
        colorscale=[[i / (len(BLUES) - 1), c] for i, c in enumerate(BLUES)],
        hovertemplate="%{y} %{x}:00 — %{z:,} requests<extra></extra>",
        colorbar=dict(thickness=12, outlinewidth=0),
    ))
    fig.update_layout(xaxis_title="Hour of day", yaxis_title=None,
                      yaxis_autorange="reversed")
    st.plotly_chart(style(fig, height=340), width="stretch")
    st.caption("Hour-of-week profile is aggregated over the full 12 months "
               "(borough filter applies; date filter does not).")

with right2:
    st.subheader("Seasonality by complaint type")
    # more than ~6 lines becomes spaghetti, so chart the biggest of the
    # selected types and say so
    top6 = (f_types.groupby("complaint_type")["n"].sum()
            .sort_values(ascending=False).head(6).index.tolist())
    monthly = (f_types[f_types["complaint_type"].isin(top6)]
               .assign(month=lambda d: d["day"].dt.to_period("M").dt.to_timestamp())
               .groupby(["month", "complaint_type"], as_index=False)["n"].sum())
    fig = px.line(monthly, x="month", y="n", color="complaint_type",
                  category_orders={"complaint_type": top6},
                  color_discrete_sequence=SERIES)
    fig.update_traces(line_width=2)
    fig.update_layout(xaxis_title=None, yaxis_title="Requests per month",
                      legend_title_text=None)
    st.plotly_chart(style(fig), width="stretch")
    if len(types) > 6:
        st.caption(f"Showing the 6 largest of the {len(types)} selected types.")

# ---------------------------------------------------------------- insights
st.divider()
st.subheader("What the data says")
st.markdown(
    """
Findings below are for the full 12-month window, all boroughs.

- **Heat is the winter story.** HEAT/HOT WATER complaints swing from ~2,900 in
  August to ~79,900 in January — a 27× seasonal surge — and peak exactly when
  the city's heating-season rules kick in. The Bronx files 34% of them while
  producing only ~22% of complaints overall, a signal about the age and
  condition of its housing stock.
- **Noise runs on the opposite clock.** Street/sidewalk noise complaints peak in
  August (~25,000/month) and drop to ~4,100 in February. Watch the heatmap:
  noise-heavy periods light up late evenings and weekends, while the overall
  peak filing window is weekday mornings (9 am–1 pm).
- **Illegal parking is the constant.** The single largest category (606,000
  requests, ~16% of everything) barely moves month to month — a capacity
  problem, not a seasonal one, and the Tuesday-morning enforcement backlog
  shows up as the busiest weekday in the heatmap.
- **Cold snaps break records.** The busiest day of the year, February 24, 2026
  (22,800 requests), landed in a winter stretch where heat complaints were
  running at 4× their summer baseline.
    """
)

st.caption("Built with Streamlit, Plotly, and pandas · Data: NYC Open Data, "
           "311 Service Requests (updated via prepare_data.py)")
