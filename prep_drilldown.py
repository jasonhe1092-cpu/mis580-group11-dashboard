"""Builds the county / ZIP drill-down files for the Home Values page from the raw Zillow downloads.

Usage (from the dash_app folder):
    pip install zipcodes
    python prep_drilldown.py "C:/path/to/folder/with/raw/zillow/files"

Expects these files in that folder (same ones prep_data.py uses):
    New_Zillow_Dataset_csv.gz              monthly ZHVI by ZIP
    Zillow_quarterly_plus_latest_csv.gz    quarterly ZHVI by ZIP (long history)

Writes:
    data/hv_zip_year.csv.gz          every ZIP, October of each year 2000-2026 (value, county, lat/lon)
    data/hv_county_quarterly.csv.gz  median ZIP home value by county, quarterly

Restart the app afterwards; the Home Values page picks these files up automatically.
"""
import os, sys
import numpy as np
import pandas as pd
import zipcodes

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

hv = pd.read_csv(os.path.join(SRC, "New_Zillow_Dataset_csv.gz"))
hq = pd.read_csv(os.path.join(SRC, "Zillow_quarterly_plus_latest_csv.gz"))

# ---- ZIP x October-year home values
hv["zip"] = hv.RegionName.astype(str).str.zfill(5)
octs = [c for c in hv.columns if c.endswith("-10-31") and "2000" <= c[:4] <= "2026"]
long = hv.melt(id_vars=["zip", "City", "State", "Metro", "CountyName"], value_vars=octs,
               var_name="date", value_name="value").dropna(subset=["value"])
long["year"] = long.date.str[:4].astype(int)
long = long.rename(columns={"CountyName": "County"}).drop(columns="date")

ll = {}
for z in long.zip.unique():
    m = zipcodes.matching(z)
    if m: ll[z] = (round(float(m[0]["lat"]), 3), round(float(m[0]["long"]), 3))
long["lat"] = long.zip.map(lambda z: ll.get(z, (np.nan, np.nan))[0])
long["lon"] = long.zip.map(lambda z: ll.get(z, (np.nan, np.nan))[1])
long["value"] = long.value.round(0).astype(int)
long = long[["zip", "City", "State", "Metro", "County", "lat", "lon", "year", "value"]]
long.to_csv(os.path.join(OUT, "hv_zip_year.csv.gz"), index=False, compression="gzip")
print("hv_zip_year:", len(long), "rows,", long.zip.nunique(), "ZIPs,", long.lat.isna().sum(), "rows without lat/lon")

# ---- county x quarter medians
qc = [c for c in hq.columns[9:]]
cq = hq.groupby(["State", "CountyName"])[qc].median().round(0)
cq = (cq.reset_index().melt(id_vars=["State", "CountyName"], var_name="date", value_name="value")
        .dropna().rename(columns={"CountyName": "County"}))
cq.to_csv(os.path.join(OUT, "hv_county_quarterly.csv.gz"), index=False, compression="gzip")
print("hv_county_quarterly:", len(cq), "rows,", cq.groupby(["State", "County"]).ngroups, "counties")
print("\nNote: this adds ZIP-level history to data/. Run `python check_size.py` to confirm the data is still under 20 MB.")
print("ZIP boundary shapes in data/zcta only cover the ZIPs that were in the data before; new ZIPs show as dots on the map.")
