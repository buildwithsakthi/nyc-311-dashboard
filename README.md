# NYC 311 Service Requests — Interactive Dashboard

An interactive Streamlit dashboard exploring **3.9 million** complaints filed with New York City's non-emergency 311 line between July 2025 and June 2026 — what New Yorkers complain about, where, and on what rhythm.

**Live app:** _[link coming — deployed on Streamlit Community Cloud]_

![Dashboard screenshot](assets/screenshot.png)

## What's in the dashboard

- **KPI cards** — total requests, daily average, busiest day, and top complaint type, all reacting to the filters (with a period-over-period delta when the selected range allows one).
- **Daily requests by borough** — line chart with an optional 7-day rolling average to smooth the weekday/weekend cycle.
- **Most common complaints** — ranked bar chart of the top complaint types in the current selection.
- **When do New Yorkers complain?** — hour-of-week heatmap showing the weekday-morning filing peak and the late-evening noise pattern.
- **Seasonality by complaint type** — monthly lines that expose the winter heat-complaint surge and its summer mirror image, street noise.
- **Insights panel** — the four findings I'd lead with if this were a briefing, written in plain language.

Filters: date range, borough multiselect, and complaint-type multiselect (the top 15 types, ~two-thirds of all volume).

A few things the data shows: HEAT/HOT WATER complaints swing **27×** between August (~2,900) and January (~79,900), and the Bronx files 34% of them; street-noise complaints run on exactly the opposite calendar; and Illegal Parking is the #1 category (606k requests) with almost no seasonality at all.

## How it's built

```
├── app.py               # the Streamlit app (single file, ~250 lines)
├── prepare_data.py      # pulls pre-aggregated slices from the NYC Open Data API
├── data/                # three small committed CSVs (~120 KB total)
│   ├── daily_totals.csv.gz      # day x borough counts
│   ├── daily_by_type.csv.gz     # day x borough x complaint type (top 15)
│   └── hourly_profile.csv.gz    # weekday x hour x borough counts
├── assets/screenshot.png
├── .streamlit/config.toml       # light theme
└── requirements.txt             # streamlit, pandas, plotly
```

The design decision that keeps this deployable on the free tier: **aggregation happens server-side in the NYC Open Data API** (SoQL `$group` queries in `prepare_data.py`), so the repo carries ~120 KB of CSVs instead of ~3M raw rows, and the app never calls the API at runtime — it loads instantly and can't be rate-limited or broken by an API outage.

Data source: [311 Service Requests from 2010 to Present](https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2010-to-Present/erm2-nwe9), NYC Open Data.

## Run it locally

```bash
git clone https://github.com/buildwithsakthi/nyc-311-dashboard.git
cd nyc-311-dashboard
pip install -r requirements.txt
streamlit run app.py
```

To refresh the data window (e.g. a new month), edit the `START`/`END` dates in `prepare_data.py` and run `python prepare_data.py` — it rewrites the three CSVs in about a minute, no API key needed.

## Deploying to Streamlit Community Cloud

1. Push this repo to GitHub.
2. At [share.streamlit.io](https://share.streamlit.io), choose **New app**, pick the repo, branch `main`, main file `app.py`.
3. Deploy — the committed CSVs mean there are no secrets or data downloads to configure.
