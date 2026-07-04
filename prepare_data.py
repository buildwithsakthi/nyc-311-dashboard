"""Download and aggregate NYC 311 data for the dashboard.

Pulls pre-aggregated slices of the "311 Service Requests" dataset
(erm2-nwe9) from the NYC Open Data API and writes three small CSVs into
data/. The aggregation happens server-side via SoQL, so this downloads a
few hundred KB instead of the ~3M raw rows for the year.

The outputs are committed to the repo -- the Streamlit app reads only the
CSVs and never touches the API. Re-run this script to refresh the window.

Usage:  python prepare_data.py
"""

import csv
import gzip
import io
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://data.cityofnewyork.us/resource/erm2-nwe9.csv"

# 12 full months, ending with the most recent complete month
START = "2025-07-01T00:00:00"
END = "2026-07-01T00:00:00"
DATE_FILTER = f"created_date >= '{START}' AND created_date < '{END}'"

BOROUGHS = ["BRONX", "BROOKLYN", "MANHATTAN", "QUEENS", "STATEN ISLAND"]
BOROUGH_FILTER = "borough in (" + ", ".join(f"'{b}'" for b in BOROUGHS) + ")"

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)


def fetch(params: dict) -> list[dict]:
    url = API + "?" + urllib.parse.urlencode(params)
    print(f"  {params['$select'][:60]}...")
    with urllib.request.urlopen(url, timeout=300) as resp:
        text = resp.read().decode("utf-8")
    return list(csv.DictReader(io.StringIO(text)))


def write_gz(name: str, rows: list[dict]) -> None:
    path = DATA_DIR / name
    with gzip.open(path, "wt", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"  -> {name}: {len(rows):,} rows, {path.stat().st_size / 1024:.0f} KB")


def main():
    print("1/4 top 15 complaint types over the window")
    top = fetch({
        "$select": "complaint_type, count(unique_key) as n",
        "$where": f"{DATE_FILTER} AND {BOROUGH_FILTER}",
        "$group": "complaint_type",
        "$order": "n DESC",
        "$limit": "15",
    })
    top_types = [r["complaint_type"] for r in top]
    type_filter = "complaint_type in (" + ", ".join(
        "'" + t.replace("'", "''") + "'" for t in top_types) + ")"

    print("2/4 daily totals by borough (all complaint types)")
    daily_totals = fetch({
        "$select": "date_trunc_ymd(created_date) as day, borough, count(unique_key) as n",
        "$where": f"{DATE_FILTER} AND {BOROUGH_FILTER}",
        "$group": "day, borough",
        "$limit": "5000",
    })
    for r in daily_totals:
        r["day"] = r["day"][:10]            # keep yyyy-mm-dd only
    write_gz("daily_totals.csv.gz", sorted(daily_totals, key=lambda r: (r["day"], r["borough"])))

    print("3/4 daily counts by borough for the top 15 complaint types")
    daily_by_type = fetch({
        "$select": "date_trunc_ymd(created_date) as day, borough, complaint_type, count(unique_key) as n",
        "$where": f"{DATE_FILTER} AND {BOROUGH_FILTER} AND {type_filter}",
        "$group": "day, borough, complaint_type",
        "$limit": "50000",
    })
    for r in daily_by_type:
        r["day"] = r["day"][:10]
    write_gz("daily_by_type.csv.gz",
             sorted(daily_by_type, key=lambda r: (r["day"], r["borough"], r["complaint_type"])))

    print("4/4 hour-of-week profile by borough")
    hourly = fetch({
        "$select": ("date_extract_dow(created_date) as dow, "
                    "date_extract_hh(created_date) as hour, "
                    "borough, count(unique_key) as n"),
        "$where": f"{DATE_FILTER} AND {BOROUGH_FILTER}",
        "$group": "dow, hour, borough",
        "$limit": "2000",
    })
    write_gz("hourly_profile.csv.gz",
             sorted(hourly, key=lambda r: (r["borough"], int(r["dow"]), int(r["hour"]))))

    print("done")


if __name__ == "__main__":
    main()
