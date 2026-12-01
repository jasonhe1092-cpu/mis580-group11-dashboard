"""Builds the compact files app.py reads. Run once: python prep_data.py"""
import pandas as pd, numpy as np, zipcodes, os, sys
# folder with the raw Zillow downloads (kept out of git): python prep_data.py path/to/raw
SRC = sys.argv[1] if len(sys.argv) > 1 else "raw"
meta = ["RegionID","RegionName","State","City","Metro","CountyName"]
hv = pd.read_csv(f"{SRC}/New_Zillow_Dataset_csv.gz")      # monthly ZHVI, home value
rt = pd.read_csv(f"{SRC}/Zillow_Rental_Data.csv")         # monthly ZORI, rent
hq = pd.read_csv(f"{SRC}/Zillow_quarterly_plus_latest_csv.gz")  # quarterly ZHVI, long history

hcols = [c for c in hv.columns[9:]]; rcols = [c for c in rt.columns[9:]]
# ZIPs with rent, joined to their home values
base = rt[meta].merge(hv[["RegionID"]+hcols], on="RegionID", how="inner")
rent = rt.set_index("RegionID")[rcols]
val = hv.set_index("RegionID")[hcols].loc[base.RegionID]
rent = rent.loc[base.RegionID]
base = base.set_index("RegionID")
base["zip"] = base.RegionName.astype(str).str.zfill(5)

# lat/lon offline
ll = {}
for z in base.zip:
    m = zipcodes.matching(z)
    if m: ll[z] = (float(m[0]["lat"]), float(m[0]["long"]))
base["lat"] = base.zip.map(lambda z: ll.get(z,(np.nan,np.nan))[0])
base["lon"] = base.zip.map(lambda z: ll.get(z,(np.nan,np.nan))[1])

# ---- 1) ZIP snapshots: every October 2019-2026
rows=[]
for y in range(2019, 2027):
    c = f"{y}-10-31"
    d = base[["zip","City","State","Metro","CountyName","lat","lon"]].copy()
    d["year"]=y; d["value"]=val[c].values; d["rent"]=rent[c].values
    rows.append(d.dropna(subset=["value","rent"]))
snap = pd.concat(rows)
snap = snap[(snap.rent<8000)]            # drop 17 extreme rent outliers
snap["value"]=snap.value.round(0).astype(int); snap["rent"]=snap.rent.round(0).astype(int)
snap["lat"]=snap.lat.round(3); snap["lon"]=snap.lon.round(3)
snap.rename(columns={"CountyName":"County"}, inplace=True)
snap.to_csv("data/zip_snapshots.csv.gz", index=False, compression="gzip")

# ---- 2) State-month: median YoY % growth of home value and rent (same ZIP vs 12 months earlier)
vy = (val / val.shift(12, axis=1) - 1) * 100
ry = (rent / rent.shift(12, axis=1) - 1) * 100
out=[]
for c in [c for c in rcols if c >= "2019-10-31"]:
    t = pd.DataFrame({"State":base.State,"vy":vy[c],"ry":ry[c]}).dropna()
    g = t.groupby("State").agg(home_yoy=("vy","median"), rent_yoy=("ry","median"), n=("vy","size")).reset_index()
    us = pd.DataFrame({"State":["US"],"home_yoy":[t.vy.median()],"rent_yoy":[t.ry.median()],"n":[len(t)]})
    g = pd.concat([g,us]); g["date"]=c; out.append(g)
sm = pd.concat(out); sm[["home_yoy","rent_yoy"]]=sm[["home_yoy","rent_yoy"]].round(2)
sm.to_csv("data/state_yoy.csv.gz", index=False, compression="gzip")

# ---- 3) Long history (quarterly file): median ZIP home value by state, 2000-2026
qc = list(hq.columns[9:])
st = hq.groupby("State")[qc].median().T
st["US"] = hq[qc].median()
hist = st.round(0).reset_index().melt(id_vars="index", var_name="State", value_name="value").rename(columns={"index":"date"})
hist.dropna().to_csv("data/home_value_history.csv.gz", index=False, compression="gzip")

for f in os.listdir("data"): print(f, round(os.path.getsize("data/"+f)/1e6,2),"MB")
print(snap.groupby("year").size().to_dict(), snap.lat.isna().sum())

# ======================================================================
# Home-value page data: ALL 27,996 ZIPs, every October 2000-2026
# ======================================================================
hm = hv.set_index("RegionID")
hmeta = hv.set_index("RegionID")[["State","Metro"]]
octs = {y: f"{y}-10-31" for y in range(2000, 2027)}
V = pd.DataFrame({y: hm[c] for y, c in octs.items()})
frames = []
for y in V.columns:
    t = pd.DataFrame({"State": hmeta.State, "value": V[y]})
    t["yoy"] = (V[y] / V[y-1] - 1) * 100 if y-1 in V.columns else np.nan
    t["g5"] = (V[y] / V[y-5] - 1) * 100 if y-5 in V.columns else np.nan
    t["year"] = y
    frames.append(t)
A = pd.concat(frames)
def summarize(g):
    return pd.Series({"value": g.value.median(), "n": g.value.notna().sum(),
                      "yoy": g.yoy.median(), "g5": g.g5.median()})
st = A.groupby(["year","State"]).apply(summarize, include_groups=False).reset_index()
us_ = A.groupby("year").apply(summarize, include_groups=False).reset_index(); us_["State"] = "US"
hv_state = pd.concat([st, us_], ignore_index=True)
hv_state[["value","yoy","g5"]] = hv_state[["value","yoy","g5"]].round(2)
hv_state["n"] = hv_state.n.astype(int)
hv_state.to_csv("data/hv_state_year.csv.gz", index=False, compression="gzip")

M = A.join(hmeta[["Metro"]]).dropna(subset=["Metro","value"])
m1 = M.groupby(["year","State","Metro"]).value.agg(["median","size"]).reset_index()
m2 = M.groupby(["year","Metro"]).value.agg(["median","size"]).reset_index(); m2["State"] = "US"
hv_metro = pd.concat([m1, m2], ignore_index=True).rename(columns={"median":"value","size":"n"})
hv_metro["value"] = hv_metro.value.round(0).astype(int)
hv_metro.to_csv("data/hv_metro_year.csv.gz", index=False, compression="gzip")
for f in os.listdir("data"): print(f, round(os.path.getsize("data/"+f)/1e6,2),"MB")
print("Now run: python check_size.py   (data must stay under 20 MB)")
