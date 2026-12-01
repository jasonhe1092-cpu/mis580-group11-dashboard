# Zillow Housing Dashboard

A multi-page [Dash](https://dash.plotly.com) app on Zillow's Home Value Index (ZHVI) and Observed Rent Index (ZORI):
**Home Values**, **Rentals** and **Rent vs. Buy**, each drilling from the U.S. down to a state, county and ZIP code,
with search, maps, rankings and a drag-to-measure history chart.

## Run locally
```bash
pip install -r requirements.txt
python app.py            # http://127.0.0.1:8050
```

## Deploy on Render
Push this repo to GitHub, then in Render choose **New + → Blueprint** and pick the repo (settings are in `render.yaml`),
or create a **Web Service** with:
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:server --workers 1 --threads 4 --timeout 120`

One worker uses about 240 MB at start and ~320 MB at peak, inside the free plan's 512 MB.

## Data (kept under 20 MB)
Everything the app reads is in `data/` as compressed files (about 12 MB in total):

| File | What it holds |
|---|---|
| `zip_snapshots.csv.gz` | ZIP-level home value + rent, every October 2019–2026 |
| `zhvi_geo_monthly.csv.gz` | Zillow's official U.S., state, metro and county values, monthly 2000–2026 |
| `zhvi_places.csv.gz` | Zillow city and neighborhood values, every October 2000–2026 |
| `hv_state_year.csv.gz`, `hv_metro_year.csv.gz`, `home_value_history.csv.gz`, `state_yoy.csv.gz` | ZIP-based summaries |
| `us_counties.geojson.gz`, `zcta/*.json.gz` | County and ZIP boundary shapes (U.S. Census) |

The raw Zillow downloads (hundreds of MB) are **not** committed (see `.gitignore`); the `prep_*.py` scripts turn them
into the files above. After re-running any of them, check the budget:
```bash
python check_size.py     # data shipped with the app vs. the 20 MB limit, and GitHub's file-size limits
```
