"""Compacts Zillow's geography-level ZHVI downloads into the small files the dashboard reads.

Put these Zillow Research files (ZHVI All Homes, Smoothed, Seasonally Adjusted, monthly) in data/ and run:
    python prep_zillow_geo.py
    Metro_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv         (includes the United States row)
    State_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv
    County_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv
    City_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv          (optional)
    Neighborhood_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv  (optional)

Writes:
    data/zhvi_geo_monthly.csv.gz   U.S., states, metros and counties: one row per area, one column per month
    data/zhvi_places.csv.gz        cities and neighborhoods: October values 2000-2026
Re-run whenever you download newer Zillow files; the app picks them up on restart.
"""
import os, warnings
import pandas as pd
warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)

HERE = os.path.dirname(os.path.abspath(__file__))
D = lambda f: os.path.join(HERE, "data", f)
F = lambda g: D(f"{g}_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv")
ABBR = {"Alabama":"AL","Alaska":"AK","Arizona":"AZ","Arkansas":"AR","California":"CA","Colorado":"CO","Connecticut":"CT",
 "Delaware":"DE","District of Columbia":"DC","Florida":"FL","Georgia":"GA","Hawaii":"HI","Idaho":"ID","Illinois":"IL",
 "Indiana":"IN","Iowa":"IA","Kansas":"KS","Kentucky":"KY","Louisiana":"LA","Maine":"ME","Maryland":"MD","Massachusetts":"MA",
 "Michigan":"MI","Minnesota":"MN","Mississippi":"MS","Missouri":"MO","Montana":"MT","Nebraska":"NE","Nevada":"NV",
 "New Hampshire":"NH","New Jersey":"NJ","New Mexico":"NM","New York":"NY","North Carolina":"NC","North Dakota":"ND",
 "Ohio":"OH","Oklahoma":"OK","Oregon":"OR","Pennsylvania":"PA","Rhode Island":"RI","South Carolina":"SC","South Dakota":"SD",
 "Tennessee":"TN","Texas":"TX","Utah":"UT","Vermont":"VT","Virginia":"VA","Washington":"WA","West Virginia":"WV",
 "Wisconsin":"WI","Wyoming":"WY"}

def months(df): return [c for c in df.columns if c[:2].isdigit()]

# ---- U.S. + metros
m = pd.read_csv(F("Metro")); mc = months(m)
us = m[m.RegionType == "country"].assign(level="us", key="US", name="United States", State="US", size=0)
met = m[m.RegionType == "msa"].assign(level="metro", key=lambda d: d.RegionName, name=lambda d: d.RegionName,
                                      State=lambda d: d.StateName, size=lambda d: d.SizeRank)
# ---- states
s = pd.read_csv(F("State"))
st = s.assign(level="state", key=s.RegionName.map(ABBR), name=s.RegionName, State=s.RegionName.map(ABBR), size=s.SizeRank)
st = st[st.key.notna()]
# ---- counties (5-digit FIPS = the county shapes' ids)
c = pd.read_csv(F("County"))
fips = c.StateCodeFIPS.astype(int).astype(str).str.zfill(2) + c.MunicipalCodeFIPS.astype(int).astype(str).str.zfill(3)
co = c.assign(level="county", key=fips, name=c.RegionName, State=c.State, size=c.SizeRank)

cols = ["level", "key", "name", "State", "size"]
geo = pd.concat([x[cols + mc] for x in (us, met, st, co)], ignore_index=True)
geo[mc] = geo[mc].round(0)
geo.to_csv(D("zhvi_geo_monthly.csv.gz"), index=False, compression={"method": "gzip", "compresslevel": 9}, float_format="%.0f")
print("zhvi_geo_monthly:", geo.groupby("level").size().to_dict())

# ---- cities and neighborhoods: October of each year (keeps the file small)
frames = []
for g, lvl in (("City", "city"), ("Neighborhood", "neighborhood")):
    if not os.path.exists(F(g)): continue
    p = pd.read_csv(F(g)); pc = months(p)
    octs = [x for x in pc if x[5:7] == "10"]
    out = pd.DataFrame({"level": lvl, "name": p.RegionName, "City": p.get("City", p.RegionName), "County": p.CountyName,
                        "State": p.State, "size": p.SizeRank})
    for x in octs: out[x[:4]] = p[x].round(0)
    frames.append(out)
if frames:
    places = pd.concat(frames, ignore_index=True)
    places.to_csv(D("zhvi_places.csv.gz"), index=False, compression={"method": "gzip", "compresslevel": 9}, float_format="%.0f")
    print("zhvi_places:", places.groupby("level").size().to_dict())
for f in ("zhvi_geo_monthly.csv.gz", "zhvi_places.csv.gz"):
    if os.path.exists(D(f)): print(f, round(os.path.getsize(D(f)) / 1e6, 2), "MB")
print("Now run: python check_size.py   (data must stay under 20 MB)")
