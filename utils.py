"""Shared data, styling and layout helpers for every page."""
import os
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import html, dcc, Input, Output, State, ctx, no_update, callback, ALL
import difflib
import time

HERE = os.path.dirname(os.path.abspath(__file__))
D = lambda f: os.path.join(HERE, "data", f)


def DZ(f):
    """Data file path, preferring the compressed .gz copy shipped in the repo."""
    return D(f + ".gz") if os.path.exists(D(f + ".gz")) else D(f)

# ------------------------------------------------------------------ data
snap = pd.read_csv(DZ("zip_snapshots.csv"), dtype={"zip": str})        # rental ZIPs: value + rent, Oct 2019-2026
snap["ptr"] = snap.value / (12 * snap.rent)


def add_change(df, col, out, k=1):
    """Per-ZIP % change of `col` vs k years earlier (same ZIP)."""
    prev = df[["zip", "year", col]].assign(year=df.year + k).rename(columns={col: "_p"})
    df = df.merge(prev, on=["zip", "year"], how="left")
    df[out] = (df[col] / df._p - 1) * 100
    return df.drop(columns="_p")


snap = add_change(add_change(snap, "value", "vyoy"), "rent", "ryoy")
yoy = pd.read_csv(DZ("state_yoy.csv"), parse_dates=["date"])           # monthly median YoY, rental ZIPs
hist = pd.read_csv(DZ("home_value_history.csv"), parse_dates=["date"]) # quarterly ZHVI by state, 2000-2026
hvs = pd.read_csv(DZ("hv_state_year.csv"))                              # all ZIPs: state x Oct year
hvm = pd.read_csv(DZ("hv_metro_year.csv"))                              # all ZIPs: metro x Oct year
# ZIP-level home values for county / ZIP drill-down. Built by prep_drilldown.py from the raw Zillow files;
# until then, fall back to the ZIPs in zip_snapshots.csv (Oct 2019-2026, ZIPs that also have rent data).
HV_FULL = os.path.exists(D("hv_zip_year.csv.gz"))
if HV_FULL:
    hvz = pd.read_csv(D("hv_zip_year.csv.gz"), dtype={"zip": str})
else:
    hvz = snap[["zip", "City", "State", "Metro", "County", "lat", "lon", "year", "value"]].copy()
hvz = add_change(add_change(hvz, "value", "yoy"), "value", "g5", 5)
hvc_q = (pd.read_csv(D("hv_county_quarterly.csv.gz"), parse_dates=["date"])
         if os.path.exists(D("hv_county_quarterly.csv.gz")) else None)       # quarterly county medians (optional)

# Zillow's official geography-level ZHVI (all homes, smoothed, seasonally adjusted), built by prep_zillow_geo.py.
# U.S., states, metros and counties monthly; cities and neighborhoods every October.
GEO_OK = os.path.exists(D("zhvi_geo_monthly.csv.gz"))
if GEO_OK:
    _geo = pd.read_csv(D("zhvi_geo_monthly.csv.gz"), dtype={"key": str})
    _MC = [c for c in _geo.columns if c[:2].isdigit()]
    GEO_M = _geo.set_index(["level", "key"])[_MC]                     # monthly values
    GEO_M.columns = pd.to_datetime(GEO_M.columns)
    GEO_META = _geo[["level", "key", "name", "State", "size"]].copy()
    _oc = [c for c in _MC if c[5:7] == "10"]
    _o = _geo[["level", "key"] + _oc].melt(id_vars=["level", "key"], var_name="date", value_name="value")
    _o["year"] = _o.date.str[:4].astype(int)
    _o = _o.drop(columns="date").dropna(subset=["value"]).sort_values(["level", "key", "year"])
    _g = _o.groupby(["level", "key"]).value
    _o["yoy"] = (_o.value / _g.shift(1) - 1) * 100
    _o["g5"] = (_o.value / _g.shift(5) - 1) * 100
    GEO_OCT = _o.merge(GEO_META, on=["level", "key"], how="left")      # level, key, year, value, yoy, g5, name, State, size
else:
    GEO_M = GEO_META = GEO_OCT = None
PLACES = (pd.read_csv(D("zhvi_places.csv.gz")) if os.path.exists(D("zhvi_places.csv.gz")) else None)
if PLACES is not None:                                   # repeated text as categories, values as float32: ~half the memory
    for _c in ("level", "City", "County", "State"): PLACES[_c] = PLACES[_c].astype("category")
    _yc = [c for c in PLACES.columns if c.isdigit()]
    PLACES[_yc] = PLACES[_yc].astype("float32")
if GEO_OCT is not None:
    for _c in ("level", "name", "State"): GEO_OCT[_c] = GEO_OCT[_c].astype("category")

MIN_N = 5
STATE_NAMES = {"AL":"Alabama","AK":"Alaska","AZ":"Arizona","AR":"Arkansas","CA":"California","CO":"Colorado",
 "CT":"Connecticut","DE":"Delaware","DC":"District of Columbia","FL":"Florida","GA":"Georgia","HI":"Hawaii",
 "ID":"Idaho","IL":"Illinois","IN":"Indiana","IA":"Iowa","KS":"Kansas","KY":"Kentucky","LA":"Louisiana",
 "ME":"Maine","MD":"Maryland","MA":"Massachusetts","MI":"Michigan","MN":"Minnesota","MS":"Mississippi",
 "MO":"Missouri","MT":"Montana","NE":"Nebraska","NV":"Nevada","NH":"New Hampshire","NJ":"New Jersey",
 "NM":"New Mexico","NY":"New York","NC":"North Carolina","ND":"North Dakota","OH":"Ohio","OK":"Oklahoma",
 "OR":"Oregon","PA":"Pennsylvania","RI":"Rhode Island","SC":"South Carolina","SD":"South Dakota",
 "TN":"Tennessee","TX":"Texas","UT":"Utah","VT":"Vermont","VA":"Virginia","WA":"Washington",
 "WV":"West Virginia","WI":"Wisconsin","WY":"Wyoming"}
STATE_NAMES = {k: v for k, v in STATE_NAMES.items() if k in set(hvs.State)}
STATE_NAMES["US"] = "All U.S."
STATE_OPTIONS = [{"label": v, "value": k} for k, v in
                 sorted(STATE_NAMES.items(), key=lambda kv: (kv[0] != "US", kv[1]))]

# ------------------------------------------------------------------ style
INK, MUTED, BUY, RENT, SAND = "#1F2A44", "#6B7488", "#12877A", "#CC3F26", "#F2C14E"
PTR_SCALE = [[0, "#12877A"], [0.25, "#A8DCCB"], [0.5, "#F6EBD3"], [0.75, "#F3A683"], [1, "#CC3F26"]]
HV_SCALE = [[0, "#CFE9E3"], [0.5, "#2FA394"], [1, "#1D5F8F"]]          # home value: teal -> navy
RENT_SCALE = [[0, "#FFF3D1"], [0.5, "#F2B134"], [1, "#B8431C"]]         # rent: cream -> amber -> rust
FONT = dict(family="Inter, system-ui, sans-serif", color=INK, size=12)

def base_layout(**kw):
    lay = dict(font=FONT, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
               margin=dict(l=10, r=10, t=10, b=10),
               hoverlabel=dict(bgcolor="white", font_size=12, font_family="Inter, system-ui, sans-serif"))
    lay.update(kw)
    return lay

def money(x):
    if x is None or pd.isna(x): return "n/a"
    return f"${x/1e6:.2f}M" if x >= 1e6 else f"${x/1e3:,.0f}K" if x >= 1e4 else f"${x:,.0f}"

def verdict(p):
    if p < 15: return "Buying favored", BUY
    if p <= 20: return "Toss-up", "#B8860B"
    return "Renting favored", RENT

def empty_fig(msg, h=340):
    f = go.Figure()
    f.add_annotation(text=msg, showarrow=False, font=dict(size=14, color=MUTED))
    f.update_layout(**base_layout(xaxis=dict(visible=False), yaxis=dict(visible=False), height=h))
    return f

def short_metro(m):
    """'Houston-The Woodlands-Sugar Land, TX' -> 'Houston, TX'"""
    name, _, st = m.partition(",")
    return f"{name.split('-')[0]}, {st.strip().split('-')[0]}" if st else name.split("-")[0]

def arrow(x):
    if x is None or pd.isna(x): return "n/a"
    cls = "up" if x > 0 else "down"
    return html.Span([html.Span(f"{'▲' if x>0 else '▼'} {abs(x):.1f}%", className=cls)])

# ------------------------------------------------------------------ layout helpers
def hero(prefix, theme, title, blurb, years, marks, interval_ms, fixed_year=None, play=True):
    """Page header with the shared State dropdown, Year slider and Play button.
    fixed_year: hide the slider and Play button and always use that year (shown as a 'Latest data' label)."""
    hidden = {"display": "none"}
    year_ctl = html.Div([html.Label("As of October of"),
                         dcc.Slider(id=f"{prefix}-year", min=years[0], max=years[-1], step=1,
                                    value=fixed_year or years[-1],
                                    marks={int(y): {"label": str(y), "style": {"color": "#fff"}} for y in marks},
                                    tooltip={"placement": "bottom"})],
                        className="ctl slider", style=hidden if fixed_year else None)
    # play=False: the page puts its own Play button and timer somewhere else (e.g. on the map)
    play_btn = ([html.Button("▶ Play", id=f"{prefix}-play", className="playbtn", n_clicks=0,
                             style=hidden if fixed_year else None)] if play else [])
    timer = [dcc.Interval(id=f"{prefix}-tick", interval=interval_ms, disabled=True)] if play else []
    latest = ([html.Div([html.Label("Data"), html.Div(f"Latest: October {fixed_year}", className="latest")],
                        className="ctl")] if fixed_year else [])
    return html.Div([
        html.Div([html.H1(title), html.P(blurb)]),
        html.Div([
            html.Div([html.Label("State"),
                      dcc.Dropdown(id=f"{prefix}-state", value="US", clearable=False, options=STATE_OPTIONS)],
                     className="ctl"),
            *drill_ctls(prefix),
            year_ctl, *latest, *play_btn,
        ], className="controls"),
        *timer,
    ], className=f"hero {theme}")

# Plain-English definitions shown by the (i) icons
INFO_HOME = ("Zillow Home Value Index (ZHVI): the average estimated value of homes in the middle third of the market "
             "(35th to 65th percentile), smoothed and seasonally adjusted. It is not a median or an average sale price.")
INFO_RENT = ("Zillow Observed Rent Index (ZORI): the average asking rent of homes and apartments in the middle third of "
             "the market (35th to 65th percentile). For a state, county or the U.S. this dashboard shows the median "
             "across their ZIP codes: the middle ZIP when all are lined up from lowest to highest rent.")
INFO_HOME_ZIPMED = ("Median across ZIP codes of Zillow's typical home value. Each ZIP's value is the average estimated "
                    "value of its mid-priced homes (35th to 65th percentile), not a median or a sale price.")


def info(text):
    """Small (i) icon that shows a definition on hover / tap."""
    return html.Span("i", className="info", **{"data-tip": text}, tabIndex=0)


def ban_label(label, tip=None):
    return [label, info(tip)] if tip else label


def ban(prefix, id_, label, accent, tip=None):
    """KPI card. Its title has id {prefix}-{id_}-lab so a callback can reword it per level."""
    return html.Div([html.Div(ban_label(label, tip), id=f"{prefix}-{id_}-lab", className="lab"),
                     html.Div(id=f"{prefix}-{id_}-val", className="val"),
                     html.Div(id=f"{prefix}-{id_}-sub", className="sub")], className="ban",
                    style={"--accent": accent})


# ------------------------------------------------------------------ county shapes (U.S. Census, via us-atlas)
import json, re, unicodedata, gzip
_cg = DZ("us_counties.geojson")
with (gzip.open(_cg, "rt") if _cg.endswith(".gz") else open(_cg)) as _fh:
    COUNTY_GJ = json.load(_fh)
ST_FIPS = {"AL":"01","AK":"02","AZ":"04","AR":"05","CA":"06","CO":"08","CT":"09","DE":"10","DC":"11","FL":"12","GA":"13","HI":"15",
 "ID":"16","IL":"17","IN":"18","IA":"19","KS":"20","KY":"21","LA":"22","ME":"23","MD":"24","MA":"25","MI":"26","MN":"27","MS":"28",
 "MO":"29","MT":"30","NE":"31","NV":"32","NH":"33","NJ":"34","NM":"35","NY":"36","NC":"37","ND":"38","OH":"39","OK":"40","OR":"41",
 "PA":"42","RI":"44","SC":"45","SD":"46","TN":"47","TX":"48","UT":"49","VT":"50","VA":"51","WA":"53","WV":"54","WI":"55","WY":"56"}
_SUFFIX = r"( county| parish| borough| census area| municipality| city and borough| planning region)$"


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().strip()
    s = re.sub(r"\bsaint\b", "st", s).replace("st.", "st").replace("ste.", "ste").replace("'", "").replace("-", " ")
    return re.sub(_SUFFIX, "", s).strip()


_GJ_IDX = {}
for _f in COUNTY_GJ["features"]:
    _GJ_IDX.setdefault((_f["id"][:2], _norm(_f["properties"]["name"]).replace(" ", "")), []).append(_f["id"])


def county_fips(state, county):
    """Zillow county name -> 5-digit FIPS code used by the county shapes (independent cities handled)."""
    sf = ST_FIPS.get(state)
    if not sf: return None
    n = _norm(county)
    is_city = n.endswith(" city") and (sf, n.replace(" ", "")) not in _GJ_IDX
    if is_city: n = n[:-5]
    c = sorted(_GJ_IDX.get((sf, n.replace(" ", "")), []), key=lambda x: int(x[2:]))
    if not c: return None
    return c[-1] if (is_city and len(c) > 1) else c[0]


def add_fips(df):
    pairs = df[["State", "County"]].drop_duplicates()
    pairs["fips"] = [county_fips(a, b) for a, b in zip(pairs.State, pairs.County)]
    return df.merge(pairs, on=["State", "County"], how="left")


def shapes(prefix=None, ids=None):
    """GeoJSON subset: all counties in a state (prefix = state FIPS) or specific county ids."""
    feats = [f for f in COUNTY_GJ["features"]
             if (prefix and f["id"].startswith(prefix)) or (ids and f["id"] in ids)]
    return {"type": "FeatureCollection", "features": feats}


snap = add_fips(snap)
hvz = add_fips(hvz)


def _ring_area_centroid(r):
    r = np.asarray(r, dtype=float)
    x, y = r[:, 0], r[:, 1]
    cross = x[:-1] * y[1:] - x[1:] * y[:-1]
    a = cross.sum() / 2
    if abs(a) < 1e-12: return 0.0, x.mean(), y.mean()
    return abs(a), ((x[:-1] + x[1:]) * cross).sum() / (6 * a), ((y[:-1] + y[1:]) * cross).sum() / (6 * a)


def _inside(px, py, r):
    r = np.asarray(r, dtype=float); x, y = r[:, 0], r[:, 1]
    x2, y2 = np.roll(x, -1), np.roll(y, -1)
    hit = ((y > py) != (y2 > py)) & (px < (x2 - x) * (py - y) / np.where(y2 - y == 0, 1e-12, y2 - y) + x)
    return hit.sum() % 2 == 1


def label_point(geom):
    """(lon, lat, area) for placing a label inside the shape's largest piece."""
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    best = max(polys, key=lambda p: _ring_area_centroid(p[0])[0])
    area, cx, cy = _ring_area_centroid(best[0])
    if not _inside(cx, cy, best[0]):                  # concave shape: scan across the middle for an inside point
        ring = np.asarray(best[0]); ys = np.linspace(ring[:, 1].min(), ring[:, 1].max(), 9)[1:-1]
        for yy in sorted(ys, key=lambda v: abs(v - cy)):
            xs = np.linspace(ring[:, 0].min(), ring[:, 0].max(), 40)
            ins = [xx for xx in xs if _inside(xx, yy, ring)]
            if ins: cx, cy = ins[len(ins) // 2], yy; break
    total = sum(_ring_area_centroid(p[0])[0] for p in polys)
    return cx, cy, total


COUNTY_LP = {f["id"]: label_point(f["geometry"]) for f in COUNTY_GJ["features"]}


def add_labels(fig, keys, texts, lp, values, cmin, cmax, lon_r, lat_r, selected=None, min_frac=0.0012, size=9,
               plot_px=(640, 400)):
    """Text labels inside shapes. Largest shapes are labelled first; a label is skipped when its shape is too small
    for this zoom or it would overlap a label already placed (the selected shape is always labelled)."""
    view_area = (lon_r[1] - lon_r[0]) * (lat_r[1] - lat_r[0])
    rows = [(lp[k], t, v, k) for k, t, v in zip(keys, texts, values) if k in lp]
    rows = [r for r in rows if r[0][2] >= view_area * min_frac or r[3] == selected]
    if not rows: return
    # degrees -> pixels (mercator: latitude stretched by 1/cos)
    mid = np.radians(sum(lat_r) / 2)
    pxdeg = min(plot_px[0] / (lon_r[1] - lon_r[0]), plot_px[1] * np.cos(mid) / (lat_r[1] - lat_r[0]))
    placed, keep = [], []
    for r in sorted(rows, key=lambda r: (r[3] != selected, -r[0][2])):
        (x, y, _), t = r[0], r[1]
        w = len(str(t)) * size * 0.62 / pxdeg / 2 + 0.6 / pxdeg       # half-width / half-height in degrees
        h = size * 0.75 / (pxdeg / np.cos(mid)) + 0.6 / pxdeg
        if any(abs(x - px) < w + pw and abs(y - py) < h + ph for px, py, pw, ph in placed): continue
        placed.append((x, y, w, h)); keep.append(r)
    span = (cmax - cmin) or 1
    col = ["white" if (v is not None and not pd.isna(v) and (v - cmin) / span > 0.55) else INK for _, _, v, _ in keep]
    fig.add_trace(go.Scattergeo(
        lon=[r[0][0] for r in keep], lat=[r[0][1] for r in keep], text=[r[1] for r in keep], mode="text",
        textfont=dict(size=size, color=col, family="Inter, system-ui, sans-serif"),
        hoverinfo="skip", showlegend=False))


import gzip
from functools import lru_cache


@lru_cache(maxsize=6)
def zip_shapes(state):
    """ZIP-code (ZCTA) boundaries for one state, loaded on first use: {zip: feature}."""
    p = D(os.path.join("zcta", f"{state}.json.gz"))
    if not os.path.exists(p): return {}
    with gzip.open(p, "rt") as fh:
        return {f["id"]: f for f in json.load(fh)["features"]}


@lru_cache(maxsize=6)
def zip_label_points(state):
    return {k: label_point(f["geometry"]) for k, f in zip_shapes(state).items()}


def outline(gj):
    """Boundary rings of a GeoJSON collection as lon/lat lists (None-separated) for a line trace."""
    lons, lats = [], []
    for f in gj["features"]:
        g = f["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        for poly in polys:
            for ring in poly:
                lons += [p[0] for p in ring] + [None]; lats += [p[1] for p in ring] + [None]
    return lons, lats


# ------------------------------------------------------------------ drill-down: U.S. -> state -> county -> ZIP
LEVEL_CHILD = {"us": "State", "state": "County", "county": "zip", "zip": "zip"}
LEVEL_WORD = {"us": "state", "state": "county", "county": "ZIP code", "zip": "ZIP code"}
LEVEL_WORDS = {"us": "states", "state": "counties", "county": "ZIP codes", "zip": "ZIP codes"}


def level(state, county, zipc):
    if state == "US" or not state: return "us"
    if not county: return "state"
    return "county" if not zipc else "zip"


def place(state, county=None, zipc=None, Z=None):
    """Human name for the current selection."""
    if zipc:
        city = ""
        if Z is not None:
            m = Z[Z.zip == zipc]
            city = f" ({m.City.iloc[0]})" if len(m) else ""
        return f"ZIP {zipc}{city}, {county}, {state}"
    if county: return f"{county}, {STATE_NAMES.get(state, state)}"
    return STATE_NAMES.get(state, state)


def parent_of(state, county, zipc):
    """(state, county, zip) one level up, and its display name."""
    lv = level(state, county, zipc)
    if lv == "zip": return (state, county, None), place(state, county)
    if lv == "county": return (state, None, None), STATE_NAMES[state]
    if lv == "state": return ("US", None, None), "All U.S."
    return None, None


def rows_in(Z, state, county=None, zipc=None, year=None, context=False):
    """ZIP rows inside the selection. context=True at ZIP level returns the whole county (for neighbours)."""
    d = Z if year is None else Z[Z.year == year]
    if state and state != "US": d = d[d.State == state]
    if county: d = d[d.County == county]
    if zipc and not context: d = d[d.zip == zipc]
    return d


def children(Z, state, county, zipc, year, aggs):
    """Aggregate the selection one level down (states, counties or ZIPs). Adds key, label, n, lat, lon."""
    lv = level(state, county, zipc)
    d = rows_in(Z, state, county, zipc, year, context=True)
    if d.empty: return pd.DataFrame(columns=["key", "label", "n", "lat", "lon", "City", "fips", "State", *aggs])
    key = LEVEL_CHILD[lv]
    extra = {} if key == "State" else {"State": ("State", "first")}      # State is already the key at U.S. level
    g = d.groupby(key).agg(n=("zip", "size"), lat=("lat", "mean"), lon=("lon", "mean"),
                           City=("City", "first"), fips=("fips", "first"), **extra, **aggs).reset_index().rename(columns={key: "key"})
    if key == "State": g["State"] = g.key
    if key == "State":
        g["label"] = g.key.map(lambda k: STATE_NAMES.get(k, k))
    elif key == "County":
        g["label"] = g.key.str.replace(" County", "", regex=False).str.replace(" Parish", "", regex=False)
    else:
        g["label"] = g.key + " " + g.City
    return g


def drill_ctls(prefix):
    return [
        html.Div([html.Label("County"),
                  dcc.Dropdown(id=f"{prefix}-county", options=[], value=None, placeholder="All counties",
                               clearable=True, disabled=True)], className="ctl ctl-sm"),
        html.Div([html.Label("ZIP code"),
                  dcc.Dropdown(id=f"{prefix}-zip", options=[], value=None, placeholder="All ZIP codes",
                               clearable=True, disabled=True)], className="ctl ctl-sm"),
    ]


def crumbs(prefix):
    return html.Div([html.Div(id=f"{prefix}-crumbs", className="crumbs"),
                     html.Button("← Up a level", id=f"{prefix}-up", className="upbtn", n_clicks=0,
                                 style={"display": "none"})], className="crumbbar")


def register_drill(prefix, Z, graphs, extra_counties=None):
    """Cascading State -> County -> ZIP dropdowns, click-to-drill on `graphs`, and an Up button.
    extra_counties: {state: {county names}} that can be opened even without ZIP rows (official county data)."""
    P = prefix
    zl = Z.drop_duplicates("zip")
    _cs = {s: set(g.County.unique()) for s, g in zl.groupby("State")}
    for st, names in (extra_counties or {}).items():
        if st in STATE_NAMES: _cs.setdefault(st, set()).update(names)
    COUNTIES = {s: sorted(v) for s, v in _cs.items()}
    ZIPS = {k: sorted(zip(g.zip, g.City)) for k, g in zl.groupby(["State", "County"])}

    @callback(Output(f"{P}-county", "options"), Output(f"{P}-county", "disabled"),
              Output(f"{P}-county", "value", allow_duplicate=True),
              Input(f"{P}-state", "value"), State(f"{P}-county", "value"), State(f"{P}-pending", "data"),
              prevent_initial_call=True)
    def county_opts(state, county, pend):
        if state == "US": return [], True, None
        opts = COUNTIES.get(state, [])
        if pend and time.time() - pend["t"] < 3 and pend["state"] == state: county = pend["county"]
        return [{"label": c, "value": c} for c in opts], False, (county if county in opts else None)

    @callback(Output(f"{P}-zip", "options"), Output(f"{P}-zip", "disabled"),
              Output(f"{P}-zip", "value", allow_duplicate=True),
              Input(f"{P}-county", "value"), State(f"{P}-state", "value"), State(f"{P}-zip", "value"),
              State(f"{P}-pending", "data"), prevent_initial_call=True)
    def zip_opts(county, state, zipc, pend):
        if not county: return [], True, None
        zs = ZIPS.get((state, county), [])
        if pend and time.time() - pend["t"] < 3 and (pend["state"], pend["county"]) == (state, county): zipc = pend["zip"]
        return ([{"label": f"{z} · {c}", "value": z} for z, c in zs], False,
                (zipc if zipc in {z for z, _ in zs} else None))

    register_search(P, zl, COUNTIES)

    @callback(Output(f"{P}-crumbs", "children"), Output(f"{P}-up", "style"),
              Input(f"{P}-state", "value"), Input(f"{P}-county", "value"), Input(f"{P}-zip", "value"))
    def show_crumbs(state, county, zipc):
        parts = ["All U.S."]
        if state != "US": parts.append(STATE_NAMES[state])
        if county: parts.append(county)
        if zipc: parts.append(f"ZIP {zipc}")
        out = []
        for i, p in enumerate(parts):
            if i: out.append(html.Span("›", className="sep"))
            out.append(html.Span(p, className="crumb cur" if i == len(parts) - 1 else "crumb"))
        lv = level(state, county, zipc)
        hint = {"us": "Click a state on the map or chart to drill in.",
                "state": "Click a county to see its ZIP codes.",
                "county": "Click a ZIP code to focus on it.", "zip": ""}[lv]
        if hint: out.append(html.Span(hint, className="hint"))
        return out, ({"display": "none"} if lv == "us" else {})

    @callback(Output(f"{P}-state", "value", allow_duplicate=True),
              Output(f"{P}-county", "value", allow_duplicate=True),
              Output(f"{P}-zip", "value", allow_duplicate=True),
              *[Input(g, "clickData") for g in graphs], Input(f"{P}-up", "n_clicks"),
              State(f"{P}-state", "value"), State(f"{P}-county", "value"), State(f"{P}-zip", "value"),
              prevent_initial_call=True)
    def drill(*args):
        state, county, zipc = args[-3:]
        trig = ctx.triggered_id
        if trig == f"{P}-up":
            up, _ = parent_of(state, county, zipc)
            if not up: return (no_update,) * 3
            # only send values that change; re-sending the state would reset the county dropdown
            return tuple(new if new != old else no_update for new, old in zip(up, (state, county, zipc)))
        cd = ctx.triggered[0]["value"] if ctx.triggered else None
        if not cd or not cd.get("points"): return (no_update,) * 3
        pt = cd["points"][0]
        cdata = pt.get("customdata")
        key = (cdata[0] if isinstance(cdata, (list, tuple)) and cdata else cdata) or pt.get("location")
        lv = level(state, county, zipc)
        if lv == "us" and key in STATE_NAMES and key != "US": return key, None, None
        if lv == "state" and key in COUNTIES.get(state, []): return no_update, key, None
        if lv in ("county", "zip") and key in {z for z, _ in ZIPS.get((state, county), [])}:
            return no_update, no_update, (None if key == zipc else key)
        return (no_update,) * 3


def bbox(gj, pts=None, pad=0.06):
    """[lon_min, lon_max], [lat_min, lat_max] around the shapes (and any extra points), with a little padding."""
    lons, lats = [], []
    def walk(c):
        if isinstance(c[0], (int, float)): lons.append(c[0]); lats.append(c[1])
        else:
            for x in c: walk(x)
    for f in gj["features"]: walk(f["geometry"]["coordinates"])
    if pts is not None and len(pts): lons += list(pts.lon); lats += list(pts.lat)
    lons, lats = np.array(lons), np.array(lats)
    if lons.max() - lons.min() > 180: lons = np.where(lons > 0, lons - 360, lons)   # Aleutians cross 180°
    lo = [lons.min(), lons.max()]; la = [lats.min(), lats.max()]
    dx, dy = (lo[1] - lo[0]) * pad, (la[1] - la[0]) * pad
    return [lo[0] - dx, lo[1] + dx], [la[0] - dy, la[1] + dy]


def point_map(d, color, scale, cmin, cmax, custom, hover, colorbar, lv, selected=None):
    """State level: county shapes with borders, filled by value (like the state map).
    County / ZIP level: the county's outline with one dot per ZIP code (ZIP shapes are too large to ship)."""
    if d.empty: return empty_fig("No mapped locations for this selection", 400)
    fig = go.Figure()
    colorbar = dict(colorbar, x=0.9, xanchor="left", len=0.8)
    gj, pts, lab_args = None, None, ("none", [])
    if lv == "state":
        sf = d.fips.dropna().str[:2].mode()
        gj = shapes(prefix=sf.iloc[0]) if len(sf) else shapes(ids=set(d.fips.dropna()))
        allids = [f["id"] for f in gj["features"]]
        fig.add_trace(go.Choropleth(                       # every county in the state, grey = no data
            geojson=gj, locations=allids, featureidkey="id", z=[0] * len(allids),
            colorscale=[[0, "#E3E7EF"], [1, "#E3E7EF"]], showscale=False,
            marker_line_color="white", marker_line_width=0.8, hoverinfo="skip"))
        m = d.dropna(subset=["fips"])
        mask = d.fips.notna().values
        fig.add_trace(go.Choropleth(
            geojson=gj, locations=m.fips, featureidkey="id", z=np.asarray(color)[mask],
            colorscale=scale, zmin=cmin, zmax=cmax, colorbar=colorbar,
            marker_line_color="white", marker_line_width=0.8,
            customdata=np.asarray(custom)[mask], hovertemplate=hover))
        lab_args = ("county", m.fips.tolist(), m.label.tolist(), np.asarray(color)[mask].tolist())
    else:
        # ZIP shapes filled by value, inside the county outline; ZIPs without a shape fall back to a dot
        state = d.State.iloc[0] if "State" in d else None
        zs = zip_shapes(state) if state else {}
        color, custom = np.asarray(color), np.asarray(custom)
        has = d.key.isin(zs.keys()).values
        cf = d.fips.dropna()
        cgj = shapes(ids={cf.iloc[0]}) if len(cf) else {"type": "FeatureCollection", "features": []}
        zgj = {"type": "FeatureCollection", "features": [zs[k] for k in d.key[has]]}
        if has.any():
            fig.add_trace(go.Choropleth(
                geojson=zgj, locations=d.key[has], featureidkey="id", z=color[has],
                colorscale=scale, zmin=cmin, zmax=cmax, colorbar=colorbar,
                marker_line_color="white", marker_line_width=0.8,
                customdata=custom[has], hovertemplate=hover))
        if selected and selected in zs and (d.key == selected).any():   # outline the selected ZIP
            k = (d.key == selected).values
            fig.add_trace(go.Choropleth(
                geojson={"type": "FeatureCollection", "features": [zs[selected]]}, locations=[selected],
                featureidkey="id", z=[0], colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]], showscale=False,
                marker_line_color=INK, marker_line_width=3.5, customdata=custom[k], hovertemplate=hover))
        dm = (~has) & d.lat.notna().values & d.lon.notna().values
        dots = d[dm]
        if len(dots):
            fig.add_trace(go.Scattergeo(
                lat=dots.lat, lon=dots.lon, mode="markers", showlegend=False,
                marker=dict(size=11, color=color[dm], colorscale=scale, cmin=cmin, cmax=cmax,
                            line=dict(color=[INK if k == selected else "white" for k in dots.key], width=2),
                            showscale=not has.any(), colorbar=colorbar),
                customdata=custom[dm], hovertemplate=hover))
        # zoom to the ZIP shapes themselves (no county outline or background at this level)
        gj = zgj if zgj["features"] else cgj
        pts = dots if len(dots) else None
        lab_args = ("zip", d.key[has].tolist(), d.key[has].tolist(), color[has].tolist(), state)
    if gj is not None and gj["features"]:
        lon_r, lat_r = bbox(gj, pts)
    else:
        q = d.dropna(subset=["lat", "lon"])
        lon_r, lat_r = [q.lon.min() - .2, q.lon.max() + .2], [q.lat.min() - .2, q.lat.max() + .2]
    if lab_args[0] == "county":
        add_labels(fig, lab_args[1], lab_args[2], COUNTY_LP, lab_args[3], cmin, cmax, lon_r, lat_r, min_frac=0.0008, size=8)
    elif lab_args[1]:
        add_labels(fig, lab_args[1], lab_args[2], zip_label_points(lab_args[4]), lab_args[3], cmin, cmax, lon_r, lat_r,
                   selected=selected, min_frac=0.002, size=9)
    # explicit ranges (not fitbounds) so the shape is zoomed to fill the card and never keeps an old zoom
    fig.update_geos(projection_type="mercator", fitbounds=False, visible=False, bgcolor="rgba(0,0,0,0)",
                    lonaxis_range=lon_r, lataxis_range=lat_r,
                    center=dict(lon=sum(lon_r) / 2, lat=sum(lat_r) / 2), domain=dict(x=[0, 0.88], y=[0, 1]))
    fig.update_layout(**base_layout(margin=dict(l=0, r=0, t=0, b=0)),
                      uirevision=f"{lv}-{round(lon_r[0], 2)}-{round(lat_r[0], 2)}")
    return fig


def hbar(g, x, text, color, scale, cmin, cmax, hover, custom, selected=None, maxn=16, fmt_axis=None):
    """Horizontal bar of children, top and bottom 8 when there are many; selected child outlined."""
    g = g.sort_values(x)
    if len(g) > maxn:
        keep = pd.concat([g.head(maxn // 2), g.tail(maxn // 2)])
        if selected is not None and selected not in set(keep.key):          # always show the selected ZIP
            keep = pd.concat([keep, g[g.key == selected]])
        g = keep.sort_values(x)
    fig = go.Figure(go.Bar(
        y=g.label, x=g[x], orientation="h", text=text(g), textposition="outside",
        marker=dict(color=color(g), colorscale=scale, cmin=cmin, cmax=cmax,
                    line=dict(color=[INK if k == selected else "rgba(0,0,0,0)" for k in g.key],
                              width=[3 if k == selected else 0 for k in g.key])),
        customdata=custom(g), hovertemplate=hover))
    gap = 0.25 if len(g) >= 8 else 0.25 + 0.08 * (8 - len(g))       # keep bars slim when there are only a few
    fig.update_layout(**base_layout(margin=dict(l=10, r=50, t=6, b=24), bargap=gap, showlegend=False,
        yaxis=dict(autorange="reversed", automargin=True, tickfont=dict(size=11), type="category"),
        xaxis=dict(range=[0, g[x].max() * 1.25], gridcolor="#EFEAE0", zeroline=False, **(fmt_axis or {}))))
    return fig


# ------------------------------------------------------------------ search: state, county or ZIP
SEARCHERS = {}          # page prefix -> (suggest, resolve), so the home page can search each page's data
PREVIEW = {}            # page prefix -> fn(state, county, zip) -> headline numbers for the home page cards


def search_bar(prefix, goto=None):
    """goto: a place picked on the home page (from the link); the page opens on it when it loads."""
    return html.Div([
        html.Div([
            html.Span("⌕", className="sicon"),
            dcc.Input(id=f"{prefix}-q", type="text", value="", debounce=False, autoComplete="off",
                      placeholder="Search a state, county, or ZIP code  (e.g. Texas, Harris County, TX, 77449)",
                      className="sinput", n_submit=0),
            html.Button("Search", id=f"{prefix}-go", className="sbtn", n_clicks=0),
        ], className="sbox"),
        html.Div(id=f"{prefix}-ac", className="aclist", style={"display": "none"}),
        html.Div(id=f"{prefix}-smsg", className="smsg", style={"display": "none"}),
        dcc.Store(id=f"{prefix}-acdata", data=[]),
        dcc.Store(id=f"{prefix}-ssug", data=[]),
        dcc.Store(id=f"{prefix}-pending", data=None),      # search target, applied by the dropdown cascades
        dcc.Store(id=f"{prefix}-goto", data=goto or None),
    ], className="searchbar")


_CSUF = r"( county| parish| borough| census area| municipality| city and borough)$"


def _cnorm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().strip()
    s = re.sub(r"\bsaint\b", "st", s).replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+", " ", s)
    return re.sub(_CSUF, "", s).strip()


@lru_cache(maxsize=1)
def places_index():
    """(kind, label, sub, words, state, query, size, county) for every Zillow city / neighborhood — shared by all pages."""
    out = []
    if PLACES is None: return out
    for lvl_, nm, city, cty, st, size in zip(PLACES.level, PLACES.name, PLACES.City, PLACES.County,
                                            PLACES.State, PLACES["size"]):
        if not isinstance(nm, str) or not isinstance(cty, str): continue
        sub = (f"City · {cty}, {STATE_NAMES.get(st, st)}" if lvl_ == "city" else f"Neighborhood · {city}, {cty}, {st}")
        out.append((lvl_, f"{nm}, {st}" if lvl_ == "city" else f"{nm} ({city}, {st})", sub, _cnorm(nm), st,
                    f"@{st}|{cty}", size, cty))
    return out


def register_search(P, zl, COUNTIES):
    """Exact search over this page's data. Anything else is not searched; a dropdown explains why."""
    states = {k for k in COUNTIES}
    ST = {"us": "US", "usa": "US", "united states": "US", "all us": "US", "all u.s.": "US", "u.s.": "US", "u.s": "US"}
    for k in states:
        ST[k.lower()] = k; ST[STATE_NAMES.get(k, k).lower()] = k
    CTY = {}                                           # normalized county name -> [(state, county)]
    for st, cs in COUNTIES.items():
        for c in cs:
            CTY.setdefault(_cnorm(c), []).append((st, c))
    ZIP = {z: (st, c) for z, st, c in zip(zl.zip, zl.State, zl.County)}
    LABELS = ([STATE_NAMES.get(k, k) for k in states] +
              [f"{c}, {st}" for st, cs in COUNTIES.items() for c in cs])

    # ---- autocomplete index: (kind, label, sub, words, state, size)
    nz_c = zl.groupby(["State", "County"]).size().to_dict()
    nz_s = zl.groupby("State").size().to_dict()
    IDX = []
    for k in states:
        IDX.append(("state", STATE_NAMES.get(k, k), f"State · {len(COUNTIES[k])} counties · {nz_s.get(k, 0):,} ZIPs",
                    STATE_NAMES.get(k, k).lower(), k, nz_s.get(k, 0)))
    for st, cs in COUNTIES.items():
        for c in cs:
            IDX.append(("county", f"{c}, {st}", f"County · {STATE_NAMES.get(st, st)} · {nz_c.get((st, c), 0)} ZIP{'' if nz_c.get((st, c), 0) == 1 else 's'}",
                        _cnorm(c), st, nz_c.get((st, c), 0)))
    ZROWS = list(zip(zl.zip, zl.City.fillna(""), zl.County, zl.State))
    # cities and neighborhoods (Zillow) -> open their county, when this page can show that county.
    # The index itself is built once and shared by every page (it's the biggest search structure).
    cset = {(st, c) for st, cs in COUNTIES.items() for c in cs}
    PL = [x[:7] for x in places_index() if (x[4], x[7]) in cset]
    CITY = {}
    for z, city, c, st in ZROWS: CITY.setdefault(_cnorm(city), []).append((z, city, c, st))
    STATE_WORDS = sorted(ST, key=len, reverse=True)

    def split_state(t):
        """'harris co tx' / 'saint louis, mo' / 'harris county texas' / 'katy tex' -> ('harris co', 'TX', exact?).
        Tries a trailing state of 1-3 words; a partial state name (3+ letters) counts if it fits one state."""
        words = [w for w in re.split(r"[,\s]+", t) if w]
        for k in (3, 2, 1):
            if len(words) <= k: continue
            tail, head = " ".join(words[-k:]), " ".join(words[:-k])
            if tail in ST: return head, ST[tail], True
            if k == 1 and len(tail) >= 3:
                full = [x for x in states if STATE_NAMES.get(x, x).lower().startswith(tail)]
                if len(full) == 1: return head, full[0], False
        return t, None, False

    def score(nt, st_f, t, exact_state):
        out = []
        for kind, label, sub, words, st, size in IDX:
            if st_f and st != st_f: continue
            if kind == "state" and st_f: continue
            code = st.lower()
            if kind == "state" and (t == code or t == words): sc = 120
            elif words == nt: sc = 110
            elif words.startswith(nt): sc = 95 - min(len(words) - len(nt), 20) * 0.5
            elif any(w.startswith(nt) for w in words.split()): sc = 80
            elif len(nt) >= 4 and nt in words: sc = 65
            else: continue
            sc += min(np.log1p(size), 7) * (1.2 if kind == "county" else 0.6) + (6 if kind == "state" else 0)
            sc += 8 if (st_f and exact_state) else 0
            out.append((sc, (kind, label, sub, label)))
        if len(nt) >= 2:                                       # Zillow cities / neighborhoods -> their county
            for kind, label, sub, words, st, q_, size in PL:
                if st_f and st != st_f: continue
                if words == nt: sc = 88
                elif words.startswith(nt): sc = 78 - min(len(words) - len(nt), 20) * 0.4
                elif len(nt) >= 4 and any(w.startswith(nt) for w in words.split()): sc = 68
                else: continue
                sc += max(0, 6 - np.log10(size + 1) * 1.5) - (3 if kind == "neighborhood" else 0)
                out.append((sc, (kind, label, sub, q_)))
        if len(nt) >= 3:                                       # city names -> their ZIP codes
            for cn, rows in CITY.items():
                if cn.startswith(nt):
                    for z, city, c, st in rows:
                        if st_f and st != st_f: continue
                        out.append((72 - (len(cn) - len(nt)) * 0.5, ("zip", f"{z} · {city}", f"ZIP code · {c}, {st}", z)))
        return out

    def suggest(q, n=8):
        """Ranked suggestions [(kind, label, sub, query)] for what has been typed so far."""
        t = re.sub(r"\s+", " ", (q or "").strip().lower())
        if not t: return []
        out = []
        if re.fullmatch(r"\d{1,5}", t):                       # ZIP prefix
            for z, city, c, st in ZROWS:
                if z.startswith(t): out.append((100 - len(z) + len(t), ("zip", f"{z} · {city}", f"ZIP code · {c}, {st}", z)))
            out.sort(key=lambda x: (-x[0], x[1][3]))
            return [o for _, o in out[:n]]
        # typed abbreviations for "county"/"parish" at the end ("harr co", "orleans par")
        clean = lambda x: re.sub(r"\s+(c|co|cou|coun|count|cnty|cty|p|pa|par|pari|paris)$", "", _cnorm(x)).strip()
        out += score(clean(t), None, t, False)                 # read the whole text as a name
        head, st_f, exact = split_state(t)                     # ...and also as "name + state" if it ends in one
        if st_f:
            out += score(clean(head), st_f, t, exact)
        if len(out) < 3 and len(clean(head if st_f else t)) >= 4:   # typo tolerance
            nt = clean(head if st_f else t)
            for kind, label, sub, words, st, size in IDX:
                if st_f and st != st_f: continue
                r = difflib.SequenceMatcher(None, nt, words[: len(nt) + 2]).ratio()
                if r >= 0.75: out.append((40 * r, (kind, label, sub, label)))
        seen, res = set(), []
        for sc, o in sorted(out, key=lambda x: -x[0]):
            if (o[1], o[3]) in seen: continue
            seen.add((o[1], o[3])); res.append(o)
            if len(res) == n: break
        return res

    def resolve(q):
        """-> ((state, county, zip), None) on an exact match, else (None, (message, suggestions))."""
        raw = q.strip()
        t = re.sub(r"\s+", " ", raw.lower())
        if not t: return None, None
        if raw.startswith("@") and "|" in raw:                 # picked city / neighborhood -> its county
            st, c = raw[1:].split("|", 1)
            if c in COUNTIES.get(st, []): return (st, c, None), None
        if re.fullmatch(r"\d+", t):
            if len(t) != 5: return None, (f"“{raw}” isn't a ZIP code. ZIP codes have 5 digits.", [])
            if t in ZIP: st, c = ZIP[t]; return (st, c, t), None
            near = [z for z in difflib.get_close_matches(t, ZIP.keys(), n=4, cutoff=0.8)]
            return None, (f"ZIP code {raw} isn't available in this page's data.", [(z, z) for z in near])
        if t in ST: return (ST[t], None, None), None
        # county, optionally followed by a state: "harris county, tx" / "harris county texas" / "harris"
        name, st = t, None
        m = re.match(r"^(.*?),\s*(.+)$", t)
        if m and m.group(2) in ST:
            name, st = m.group(1), ST[m.group(2)]
        else:
            for k in sorted(ST, key=len, reverse=True):
                if t.endswith(" " + k) and len(t) > len(k) + 1:
                    name, st = t[: -len(k) - 1].strip(" ,"), ST[k]; break
        hits = CTY.get(_cnorm(name), [])
        if st: hits = [h for h in hits if h[0] == st]
        if len(hits) == 1: return (hits[0][0], hits[0][1], None), None
        if len(hits) > 1:
            opts = sorted(hits, key=lambda h: STATE_NAMES.get(h[0], h[0]))
            return None, (f"“{raw}” is in {len(hits)} states. Pick one:",
                          [(f"{c}, {s}", f"{c}, {s}") for s, c in opts[:10]])
        # an exact city / neighborhood name (optionally with its state) opens its county —
        # but never when the text names a county ("Loving County" must not fall back to the town of Loving)
        pn, pst = (name, st) if st else (t, None)
        if not re.search(r"\b(county|parish|borough|census area|municipality)\b", pn):
            ph = {(q_, label, size) for kind, label, sub, words, s_, q_, size in PL
                  if words == _cnorm(pn) and (not pst or s_ == pst)}
            targets = {q_ for q_, _, _ in ph}
            if len(targets) == 1:
                s_, c_ = next(iter(targets))[1:].split("|", 1); return (s_, c_, None), None
            if len(targets) > 1:
                opts = sorted(ph, key=lambda x: x[2])[:10]                      # biggest places first
                return None, (f"“{raw}” matches places in {len(targets)} counties. Pick one:",
                              [(lab, q_) for q_, lab, _ in opts])
        near = difflib.get_close_matches(raw, LABELS, n=4, cutoff=0.72) or \
               difflib.get_close_matches(raw.title(), LABELS, n=4, cutoff=0.72)
        return None, (f"“{raw}” doesn't exist in this page's data.", [(n, n) for n in near])

    @callback(Output(f"{P}-state", "value", allow_duplicate=True),
              Output(f"{P}-county", "value", allow_duplicate=True),
              Output(f"{P}-zip", "value", allow_duplicate=True),
              Output(f"{P}-smsg", "children"), Output(f"{P}-smsg", "style"),
              Output(f"{P}-q", "value"), Output(f"{P}-pending", "data"),
              Input(f"{P}-q", "n_submit"), Input(f"{P}-go", "n_clicks"),
              Input({"type": f"{P}-sug", "i": ALL}, "n_clicks"),
              Input({"type": f"{P}-acx", "i": ALL}, "n_clicks"),
              State(f"{P}-q", "value"), State(f"{P}-ssug", "data"), State(f"{P}-acdata", "data"),
              State(f"{P}-state", "value"), State(f"{P}-county", "value"), State(f"{P}-zip", "value"),
              prevent_initial_call=True)
    def search(_s, _g, sug_clicks, ac_clicks, q, sugs, acdata, cur_s, cur_c, cur_z):
        trig = ctx.triggered_id
        if isinstance(trig, dict):                    # clicked a "did you mean" button or an autocomplete item
            if not ctx.triggered[0]["value"]: return (no_update,) * 7
            pool = acdata if trig["type"].endswith("-acx") else sugs
            q = pool[trig["i"]] if trig["i"] < len(pool) else ""
        hit, miss = resolve(q or "")
        hide = {"display": "none"}
        if hit:
            st, co, zp = hit
            # A dropdown drops a value its options don't contain yet, so set only the highest level that
            # changes; the cascades fill in the county / ZIP from `pending` once their options are loaded.
            pend = {"state": st, "county": co, "zip": zp, "t": time.time()}
            if st != cur_s: out = (st, no_update, no_update)
            elif co != cur_c: out = (no_update, co, no_update)
            elif zp != cur_z: out = (no_update, no_update, zp)
            else: out = (no_update,) * 3
            return (*out, "", hide, q if isinstance(trig, dict) else no_update, pend)
        if miss is None: return (no_update,) * 3 + ("", hide, no_update, no_update)
        msg, opts = miss
        body = [html.Div(msg, className="smsg-t")]
        if opts:
            if "Pick one" not in msg: body.append(html.Div("Did you mean:", className="smsg-s"))
            body.append(html.Div([html.Button(lab, id={"type": f"{P}-sug", "i": i}, className="sugbtn", n_clicks=0)
                                  for i, (lab, _) in enumerate(opts)], className="sugs"))
        else:
            body.append(html.Div("Try a state (Texas or TX), a county (Harris County, TX) or a 5-digit ZIP code.",
                                 className="smsg-s"))
        return (no_update,) * 3 + (body, {"display": "block"}, no_update, no_update)

    SEARCHERS[P] = (suggest, resolve)

    @callback(Output(f"{P}-state", "value", allow_duplicate=True), Output(f"{P}-pending", "data", allow_duplicate=True),
              Output(f"{P}-smsg", "children", allow_duplicate=True), Output(f"{P}-smsg", "style", allow_duplicate=True),
              Input(f"{P}-goto", "data"), prevent_initial_call="initial_duplicate")
    def open_goto(q):
        """Opened from the home page search: jump straight to that place."""
        if not q: return (no_update,) * 4
        hit, miss = resolve(q)
        if not hit:
            msg = miss[0] if miss else f"“{q}” isn't available on this page."
            return no_update, no_update, [html.Div(msg, className="smsg-t")], {"display": "block"}
        st, co, zp = hit
        if st == "US": return (no_update,) * 4
        return st, {"state": st, "county": co, "zip": zp, "t": time.time()}, no_update, no_update

    @callback(Output(f"{P}-ssug", "data"), Input(f"{P}-smsg", "children"), State(f"{P}-q", "value"))
    def keep_suggestions(_children, q):
        _, miss = resolve(q or "") if q else (None, None)
        return [v for _, v in miss[1]] if miss else []

    @callback(Output(f"{P}-ac", "children"), Output(f"{P}-ac", "style"), Output(f"{P}-acdata", "data"),
              Input(f"{P}-q", "value"), prevent_initial_call=True)
    def autocomplete(q):
        sug = suggest(q)
        if not sug: return [], {"display": "none"}, []
        if q and q.strip() in (sug[0][1], sug[0][3]):         # already a complete pick: no list
            return [], {"display": "none"}, [o[3] for o in sug]
        items = [ac_item(P, i, k, lab, sub, q) for i, (k, lab, sub, _) in enumerate(sug)]
        items.append(html.Div("↑ ↓ to move · Enter or Tab to pick · Esc to close", className="achint"))
        return items, {"display": "block"}, [o[3] for o in sug]

    @callback(Output(f"{P}-ac", "style", allow_duplicate=True),
              Input(f"{P}-state", "value"), Input(f"{P}-county", "value"), Input(f"{P}-zip", "value"),
              Input(f"{P}-smsg", "style"), prevent_initial_call=True)
    def close_ac(*_):
        trig = ctx.triggered_id
        if trig == f"{P}-smsg" and (ctx.triggered[0]["value"] or {}).get("display") == "none": return no_update
        return {"display": "none"}

    @callback(Output(f"{P}-smsg", "style", allow_duplicate=True), Input(f"{P}-q", "value"), prevent_initial_call=True)
    def hide_on_typing(_q):
        if ctx.triggered and ctx.triggered[0]["prop_id"].endswith(".value"):
            return {"display": "none"}
        return no_update


def ac_item(prefix, i, kind, label, sub, typed):
    icon = {"state": "◆", "county": "▦", "zip": "#", "city": "●", "neighborhood": "⌂"}[kind]
    t = (typed or "").strip()
    j = label.lower().find(t.lower()) if t else -1
    lab = [label[:j], html.B(label[j:j + len(t)]), label[j + len(t):]] if j >= 0 and t else [label]
    return html.Button([html.Span(icon, className=f"acicon ac-{kind}"),
                        html.Span([html.Span(lab, className="aclab"), html.Span(sub, className="acsub")], className="actext")],
                       id={"type": f"{prefix}-acx", "i": i}, className="acitem", n_clicks=0, tabIndex=-1)


def state_labels(fig, codes, values, cmin, cmax):
    """Two-letter labels on the U.S. state map (white on dark fills)."""
    span = (cmax - cmin) or 1
    TINY = {"DC", "DE", "RI", "CT", "NJ", "MD", "MA", "NH", "VT"}      # too small to label without overlapping
    keep = [(c, v) for c, v in zip(codes, values) if c not in TINY]
    codes, values = [c for c, _ in keep], [v for _, v in keep]
    col = ["white" if (v is not None and not pd.isna(v) and (v - cmin) / span > 0.55) else INK for v in values]
    fig.add_trace(go.Scattergeo(locations=list(codes), locationmode="USA-states", text=list(codes), mode="text",
                                textfont=dict(size=10, color=col, family="Inter, system-ui, sans-serif"),
                                hoverinfo="skip", showlegend=False))


def _nice_step(span, n=6):
    raw = span / n
    mag = 10 ** np.floor(np.log10(raw)) if raw > 0 else 1
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag: return m * mag
    return 10 * mag


def _money_tick(v):
    if v >= 1e6: return f"${v / 1e6:.2f}".rstrip("0").rstrip(".") + "M"
    if v >= 1e4: return f"${v / 1e3:.0f}K"
    return f"${v:,.0f}"


def _money_exact(v):
    """Lowest / highest value label: a bit more precise than the tick labels ($166.4K, $1.24M, $1,385)."""
    if v >= 1e6: return f"${v / 1e6:.2f}M"
    if v >= 1e4: return f"${v / 1e3:.1f}K".replace(".0K", "K")
    return f"${v:,.0f}"


def level_scale(values, log=False, pad=0.075):
    """Colour range for one drill level: lowest to highest value shown, padded ~7.5% each side, with tidy ticks.
    Returns (cmin, cmax, tickvals, ticktext); in log mode cmin/cmax/tickvals are log10 values."""
    v = pd.Series(values, dtype="float64").dropna()
    v = v[v > 0] if log else v
    if v.empty: return None
    lo, hi = float(v.min()), float(v.max())
    if hi - lo < max(abs(hi) * 0.02, 1):                  # one value (or nearly equal): give it some room
        lo, hi = lo * 0.95, hi * 1.05
    span = hi - lo
    lo, hi = lo - span * pad, hi + span * pad
    if log: lo = max(lo, float(v.min()) * 0.5)
    if log and hi / lo > 3:                                # wide range on a log scale: 1-2-5 ticks
        ticks = [m * 10 ** k for k in range(int(np.floor(np.log10(lo))), int(np.ceil(np.log10(hi))) + 1)
                 for m in (1, 2, 5) if lo <= m * 10 ** k <= hi]
        if len(ticks) > 6: ticks = [t for t in ticks if str(t).lstrip("0.")[0] in "15"]
    else:
        step = _nice_step(hi - lo)
        ticks = np.arange(np.ceil(lo / step) * step, hi + step * 1e-9, step)
        ticks = [t for t in ticks if lo <= t <= hi and t > 0]
    # label the real lowest and highest values at the ends; keep in-between ticks that don't crowd them
    vmin, vmax = float(v.min()), float(v.max())
    pos = (lambda x: np.log10(x)) if log else (lambda x: x)
    room = (pos(hi) - pos(lo)) * 0.12
    mids = [t for t in ticks if vmin < t < vmax and abs(pos(t) - pos(vmin)) > room and abs(pos(t) - pos(vmax)) > room]
    if vmax - vmin < 1:                                    # a single value: one label
        vals, text = [vmin], [f"{_money_exact(vmin)}"]
    else:
        vals = [vmin] + mids + [vmax]
        text = [f"Low {_money_exact(vmin)}"] + [_money_tick(t) for t in mids] + [f"High {_money_exact(vmax)}"]
    if log: return np.log10(lo), np.log10(hi), list(np.log10(vals)), text
    return lo, hi, vals, text


def scaled_colorbar(cbar, sc):
    """Copy of a colorbar dict with the level's ticks."""
    return dict(cbar, tickvals=sc[2], ticktext=sc[3])
