import dash
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import html, dcc, Input, Output, State, ctx, no_update, callback, dash_table
from dash.dash_table.Format import Format, Scheme, Sign, Symbol
from utils import *

dash.register_page(__name__, path="/rent", name="Rentals", title="Zillow Housing Dashboard | Rentals")
P = "rent"
YEARS = sorted(snap.year.unique())
if "r5" not in snap: snap = add_change(snap, "rent", "r5", 5)          # same-ZIP rent change vs 5 years earlier
agg = snap.groupby(["year", "State"]).agg(ptr=("ptr", "median"), value=("value", "median"), ryoy=("ryoy", "median"),
                                          rent=("rent", "median"), n=("ptr", "size")).reset_index()
us = snap.groupby("year").agg(ptr=("ptr", "median"), value=("value", "median"), ryoy=("ryoy", "median"),
                              rent=("rent", "median"), n=("ptr", "size")).reset_index(); us["State"] = "US"
agg = pd.concat([agg, us], ignore_index=True)
AGGS = dict(rent=("rent", "median"), value=("value", "median"), ptr=("ptr", "median"), ryoy=("ryoy", "median"))

def layout(place=None, **_):
    """place: opened from the home page search (?place=...)."""
    return html.Div([
    search_bar(P, place),
    hero(P, "theme-rent", ["The ", html.Span("Rent"), " Picture"],
         "What does a month of rent cost, where is it highest, and how fast is it rising? "
         "Pick a state, then a county and ZIP code, or click the map to drill in.",
         YEARS, YEARS, 1400),
    crumbs(P),
    html.Div(id=f"{P}-story", className="story"),
    html.Div([ban(P, "r", "Median monthly rent", SAND, tip=INFO_RENT), ban(P, "ry", "Change vs last year", RENT),
              ban(P, "r5", "Change vs 5 years ago", "#D9A520"), ban(P, "top", "Price ranking", "#1F2A44"),
              ban(P, "n", "ZIP codes analyzed", "#8A93A8")], className="bans"),

    html.Div([
        html.Div([html.H3(id=f"{P}-map-t"), html.Div(id=f"{P}-map-c", className="cap"),
                  dcc.Graph(id=f"{P}-map", config={"displayModeBar": False}, style={"height": "400px"}),
                  html.Div(id=f"{P}-map-l", className="legend")],
                 className="card c7"),
        html.Div([html.H3(id=f"{P}-bar-t"), html.Div(id=f"{P}-bar-c", className="cap"),
                  dcc.Graph(id=f"{P}-bar", config={"displayModeBar": False}, style={"height": "430px"})],
                 className="card c5"),
    ], className="grid"),

    html.Div([
        html.Div([html.H3("Yearly rent change"), html.Div(id=f"{P}-chg-c", className="cap"),
                  dcc.Graph(id=f"{P}-chg", config={"displayModeBar": False}, style={"height": "330px"})],
                 className="card c5"),
        html.Div([html.H3(id=f"{P}-hist-t"), html.Div(id=f"{P}-hist-c", className="cap"),
                  dcc.Graph(id=f"{P}-hist", config={"displayModeBar": False, "doubleClick": False},
                            style={"height": "330px"})],
                 className="card c7"),
    ], className="grid"),

    html.Div([html.Div([
        html.Div([html.H3(id=f"{P}-tb-t"), html.Div(id=f"{P}-tb-c", className="cap")], className="cardhead"),
        dash_table.DataTable(
            id=f"{P}-tb", sort_action="native", page_size=10, page_action="native", cell_selectable=True,
            columns=[{"name": "Name", "id": "name"},
                     {"name": "Median rent", "id": "rent", "type": "numeric",
                      "format": Format(precision=0, scheme=Scheme.fixed, group=True, symbol=Symbol.yes, symbol_prefix="$")},
                     {"name": "1-yr change", "id": "ryoy", "type": "numeric",
                      "format": Format(precision=1, scheme=Scheme.percentage, sign=Sign.positive)},
                     {"name": "ZIP codes", "id": "n", "type": "numeric"}],
            style_as_list_view=True, style_table={"overflowX": "auto"},
            style_header={"fontWeight": 700, "fontSize": "12px", "textTransform": "uppercase", "letterSpacing": ".6px"},
            style_cell={"fontFamily": "Inter, system-ui, sans-serif", "fontSize": "14px", "padding": "9px 12px", "textAlign": "left"},
            style_cell_conditional=[{"if": {"column_id": c}, "textAlign": "right"} for c in ("rent", "ryoy", "n")],
            style_header_conditional=[{"if": {"column_id": c}, "textAlign": "right"} for c in ("rent", "ryoy", "n")],
            style_data_conditional=[
                {"if": {"filter_query": "{ryoy} > 0", "column_id": "ryoy"}, "color": BUY, "fontWeight": 600},
                {"if": {"filter_query": "{ryoy} < 0", "column_id": "ryoy"}, "color": RENT, "fontWeight": 600}]),
    ], className="card c12 places")], className="grid"),

    html.Div("Typical rent = Zillow Observed Rent Index (ZORI): the average asking rent of homes and apartments in the "
             "middle third of the market (35th–65th percentile). State, county and U.S. figures are the median across their ZIP codes. "
             "Rent data covers about 2,200 ZIPs in 2019 growing to about 8,300 in 2026; state figures need at least 5 ZIPs. "
             "Changes compare the same ZIP codes from one October to the next, so ZIPs joining the data don't distort them. "
             "For how rent compares with buying, see the Rent vs. Buy page.", className="foot"),
])

register_drill(P, snap, [f"{P}-map", f"{P}-bar"])
SEL = [Input(f"{P}-state", "value"), Input(f"{P}-county", "value"), Input(f"{P}-zip", "value"), Input(f"{P}-year", "value")]


def pct(v):
    return "n/a" if v is None or pd.isna(v) else f"{'+' if v >= 0 else '−'}{abs(v):.1f}%"


def summary(state, county, zipc, year):
    """Median rent, same-ZIP changes and ZIP count for the selection."""
    lv = level(state, county, zipc)
    d = rows_in(snap, state, county, zipc, year)
    if lv in ("us", "state"):
        r = agg[(agg.State == state) & (agg.year == year)]
        if r.empty: return None
        r = r.iloc[0]
        y = yoy[(yoy.State == state) & (yoy.date == pd.Timestamp(f"{year}-10-31"))]
        return dict(rent=r.rent, n=int(r.n), ryoy=y.rent_yoy.iloc[0] if len(y) else d.ryoy.median(),
                    r5=d.r5.median(), ok=r.n >= MIN_N)
    if d.empty: return None
    return dict(rent=d.rent.median(), n=len(d), ryoy=d.ryoy.median(), r5=d.r5.median(), ok=True)


def rent_series(state, county=None, zipc=None):
    """Yearly rent for the long view. One ZIP: its own rent. Otherwise: the median rent of the latest year, walked
    back with the median same-ZIP change each year, so ZIPs joining the data later don't bend the line."""
    d = rows_in(snap, state, county, zipc)
    if d.empty: return pd.DataFrame(columns=["rent", "yoy", "n"])
    if zipc:
        s = d.set_index("year").sort_index()
        return pd.DataFrame({"rent": s.rent, "yoy": s.ryoy, "n": 1})
    g = d.groupby("year").agg(med=("rent", "median"), yoy=("ryoy", "median"), n=("rent", "size")).sort_index()
    if state != "US" and not county: g = g[g.n >= MIN_N]
    if g.empty: return pd.DataFrame(columns=["rent", "yoy", "n"])
    lvl = {g.index[-1]: g.med.iloc[-1]}
    for y in reversed(list(g.index[1:])):
        ch = g.loc[y, "yoy"]
        lvl[y - 1] = lvl[y] / (1 + ch / 100) if pd.notna(ch) and (y - 1) in g.index else g.med.get(y - 1, np.nan)
    return pd.DataFrame({"rent": pd.Series(lvl), "yoy": g.yoy, "n": g.n}).sort_index()


@callback(Output(f"{P}-play", "children"), Output(f"{P}-tick", "disabled"),
          Input(f"{P}-play", "n_clicks"), State(f"{P}-tick", "disabled"))
def toggle(n, disabled):
    if not n: return "▶ Play", True
    return ("⏸ Pause", False) if disabled else ("▶ Play", True)

@callback(Output(f"{P}-year", "value"), Input(f"{P}-tick", "n_intervals"), State(f"{P}-year", "value"),
          prevent_initial_call=True)
def advance(_, y):
    return int(YEARS[0] if y >= YEARS[-1] else y + 1)

@callback(Output(f"{P}-story", "children"),
          Output(f"{P}-r-val", "children"), Output(f"{P}-r-sub", "children"),
          Output(f"{P}-ry-val", "children"), Output(f"{P}-ry-sub", "children"),
          Output(f"{P}-r5-val", "children"), Output(f"{P}-r5-sub", "children"),
          Output(f"{P}-top-val", "children"), Output(f"{P}-top-sub", "children"),
          Output(f"{P}-n-val", "children"), Output(f"{P}-n-sub", "children"),
          Output(f"{P}-r-lab", "children"), Output(f"{P}-top-lab", "children"), *SEL)
def bans(state, county, zipc, year):
    lv = level(state, county, zipc)
    name = place(state, county, zipc, snap)
    lab = ban_label("Typical monthly rent" if zipc else "Median monthly rent", INFO_RENT)
    top_lab = "Rank in county" if lv == "zip" else f"Priciest {LEVEL_WORD[lv]}"
    s = summary(state, county, zipc, year)
    if s is None or not s["ok"]:
        n = 0 if s is None else s["n"]
        return (f"{name}, Oct {year}: {'no' if not n else f'only {n}'} ZIP code(s) have rent data this year, too few for a reliable read. "
                "Try a later year or another area.", "n/a", "", "n/a", "", "n/a", "", "n/a", "", str(n), "", lab, top_lab)
    # compare with the level above
    up, upname = parent_of(state, county, zipc)
    tail = "."
    if up:
        ps = summary(*up, year)
        if ps and ps["ok"] and ps["rent"]:
            gap = (s["rent"] / ps["rent"] - 1) * 100
            tail = f", {abs(gap):.0f}% {'above' if gap > 0 else 'below'} {'the U.S.' if upname == 'All U.S.' else upname}."
    lead = "a typical month of rent is " if lv == "zip" else "the median monthly rent across its ZIP codes is "
    story = html.Span([f"{name}, Oct {year}: {lead}", html.B(money(s["rent"])), tail])
    # priciest child / rank of the ZIP
    g = children(snap, state, county, zipc, year, AGGS)
    if lv == "us": g = g[g.n >= MIN_N]
    if lv == "zip":
        g = g.sort_values("rent", ascending=False).reset_index(drop=True)
        rk = g.index[g.key == zipc]
        top_v, top_s = (f"#{rk[0] + 1} of {len(g)}" if len(rk) else "n/a"), f"ZIP codes in {county} by rent"
    elif len(g):
        t = g.sort_values("rent").iloc[-1]; top_v, top_s = t.label, f"{money(t.rent)}/mo median"
    else:
        top_v, top_s = "n/a", ""
    what = "This ZIP code · average of mid-priced rentals" if lv == "zip" else "Across ZIP codes with rent data"
    r5 = s["r5"]
    return (story, f"{money(s['rent'])}/mo", what,
            arrow(s["ryoy"]), "this ZIP code, year over year" if lv == "zip" else "same ZIP codes, year over year",
            arrow(r5) if not pd.isna(r5) else "n/a",
            ("this ZIP code" if lv == "zip" else "same ZIP codes") if not pd.isna(r5) else "needs 5 years of rent data",
            top_v, top_s, f"{s['n']:,}", "this ZIP" if lv == "zip" else f"with rent data in {year}", lab, top_lab)

@callback(Output(f"{P}-map", "figure"), Output(f"{P}-map-t", "children"), Output(f"{P}-map-c", "children"),
          Output(f"{P}-map-l", "children"), *SEL)
def draw_map(state, county, zipc, year):
    lv = level(state, county, zipc)
    cbar = dict(title=dict(text="Monthly rent", font=dict(size=11)), thickness=10, len=0.7, outlinewidth=0,
                tickvals=[1000, 1500, 2000, 2500, 3000, 3500], ticktext=["$1K", "$1.5K", "$2K", "$2.5K", "$3K", "$3.5K+"])
    hover = ("<b>%{customdata[1]}</b><br>Rent: %{customdata[2]}/mo<br>1-yr change: %{customdata[3]}"
             "<br>ZIPs: %{customdata[4]}<extra></extra>")
    if lv == "us":
        d = agg[(agg.year == year) & (agg.State != "US")].copy()
        d["z"] = d.rent.where(d.n >= MIN_N)
        fig = go.Figure(go.Choropleth(
            locations=d.State, z=d.z, locationmode="USA-states", colorscale=RENT_SCALE, zmin=1000, zmax=3500,
            marker_line_color="white", marker_line_width=1,
            customdata=np.stack([d.State, d.State.map(STATE_NAMES), d.rent.map(money), d.ryoy.map(pct), d.n], axis=-1),
            hovertemplate=hover, colorbar=cbar))
        state_labels(fig, d.State, d.z, 1000, 3500)
        fig.update_geos(scope="usa", bgcolor="rgba(0,0,0,0)", showlakes=False, showland=False, landcolor="rgba(0,0,0,0)")
        fig.update_layout(**base_layout(margin=dict(l=0, r=0, t=0, b=0)))
        return (fig, "Rent by state", "Median monthly rent across each state's ZIP codes. Click a state to see its counties.",
                "Grey = fewer than 5 ZIPs with rent data")
    g = children(snap, state, county, zipc, year, AGGS)
    if g.empty: return empty_fig("No ZIP codes with rent data here this year", 400), "Rent", "", ""
    sc = level_scale(g.rent)                           # colours stretch to this level's lowest / highest rent
    fig = point_map(g, g.rent, RENT_SCALE, sc[0], sc[1],
                    np.stack([g.key, g.label, g.rent.map(money), g.ryoy.map(pct), g.n], axis=-1), hover,
                    scaled_colorbar(cbar, sc), lv, zipc)
    if lv == "state":
        return (fig, f"Rent by county in {STATE_NAMES[state]}",
                "Median monthly rent across each county's ZIP codes. Grey = no ZIP codes with rent data. Click a county to see its ZIP codes; double-click outside the state to go back.", "")
    return (fig, f"Rent by ZIP code in {county}", "Typical monthly rent in each ZIP code (Zillow: average of mid-priced rentals). Click a ZIP code to focus on it; double-click outside the ZIP codes to go back.", "")

@callback(Output(f"{P}-bar", "figure"), Output(f"{P}-bar-t", "children"), Output(f"{P}-bar-c", "children"), *SEL)
def draw_bar(state, county, zipc, year):
    lv = level(state, county, zipc)
    g = children(snap, state, county, zipc, year, AGGS)
    if lv == "us": g = g[g.n >= MIN_N]
    words = LEVEL_WORDS[lv]
    title = f"Rent ranking by {LEVEL_WORD[lv]}"
    cap = (f"Highest and lowest {'typical' if lv in ('county', 'zip') else 'median'} rents among {words}" + (" (top and bottom 8" + (" plus the selected ZIP)" if lv == "zip" else ")") if len(g) > 16 else "") +
           (". Click a bar to drill in." if lv != "zip" else ". The outlined bar is the selected ZIP."))
    if g.empty: return empty_fig("Not enough rent data for this selection"), title, cap
    lo, hi = (1000, 3500) if lv == "us" else level_scale(g.rent)[:2]
    fig = hbar(g, "rent", lambda d: d.rent.map(money), lambda d: d.rent, RENT_SCALE, lo, hi,
               "<b>%{y}</b><br>Typical rent: %{x:$,.0f}/mo<br>1-yr change: %{customdata[1]}<br>ZIPs: %{customdata[2]}<extra></extra>",
               lambda d: np.stack([d.key, d.ryoy.map(pct), d.n], axis=-1), zipc, fmt_axis=dict(tickprefix="$", tickformat="~s"))
    return fig, title, cap


@callback(Output(f"{P}-chg", "figure"), Output(f"{P}-chg-c", "children"), *SEL)
def draw_change(state, county, zipc, year):
    lv = level(state, county, zipc)
    d = rent_series(state, county, zipc).dropna(subset=["yoy"])
    who = "This ZIP code's rent" if lv == "zip" else "Median rent change across the same ZIP codes"
    cap = f"{who}, one October to the next. The outlined bar is the slider year."
    if d.empty: return empty_fig("Needs at least two years of rent data", 330), cap
    fig = go.Figure(go.Bar(
        x=d.index, y=d.yoy, name=place(state, county, zipc).split(",")[0] if lv != "us" else "All U.S.",
        marker=dict(color=[BUY if v >= 0 else RENT for v in d.yoy],
                    line=dict(color=[INK if y == year else "rgba(0,0,0,0)" for y in d.index],
                              width=[2.5 if y == year else 0 for y in d.index])),
        hovertemplate="Oct %{x}<br>%{y:+.1f}% vs prior year<extra></extra>"))
    up, upname = parent_of(state, county, zipc)
    if up:
        u = rent_series(*up).dropna(subset=["yoy"])
        fig.add_trace(go.Scatter(x=u.index, y=u.yoy, name=upname, mode="lines+markers", line=dict(color=INK, width=2, dash="dot"),
                                 hovertemplate=upname + " %{y:+.1f}%<extra></extra>"))
    fig.update_layout(**base_layout(margin=dict(l=10, r=10, t=6, b=10), bargap=0.25, legend=dict(orientation="h", y=1.1, x=0),
        yaxis=dict(ticksuffix="%", gridcolor="#EFEAE0", zeroline=True, zerolinecolor="#BBB"),
        xaxis=dict(gridcolor="#EFEAE0", dtick=1)))
    return fig, cap


@callback(Output(f"{P}-hist", "figure"), Output(f"{P}-hist-t", "children"), Output(f"{P}-hist-c", "children"), *SEL)
def draw_hist(state, county, zipc, year):
    lv = level(state, county, zipc)
    name = "All U.S." if lv == "us" else place(state, county, zipc).split(",")[0]
    d = rent_series(state, county, zipc).dropna(subset=["rent"])
    title = "Rent history" + ("" if lv == "us" else f" in {name}")
    cap = (("This ZIP code's typical rent each October." if lv == "zip" else
            f"Median rent across ZIP codes, tracking the same ZIPs year to year and ending at the {int(d.index.max()) if len(d) else ''} median.")
           + (f" The grey line is {parent_of(state, county, zipc)[1]}." if lv != "us" else "")
           + " Drag across the chart to see the change between two years.")
    if d.empty: return empty_fig("No rent history here", 330), title, cap
    x = pd.to_datetime([f"{y}-10-31" for y in d.index])
    fig = go.Figure()
    up, upname = parent_of(state, county, zipc)
    if up:
        u = rent_series(*up).dropna(subset=["rent"])
        fig.add_trace(go.Scatter(x=pd.to_datetime([f"{y}-10-31" for y in u.index]), y=u.rent, name=upname, mode="lines+markers",
                                 line=dict(color="#9AA3B5", width=2), hovertemplate="%{x|%b %Y}<br>" + upname + ": $%{y:,.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=x, y=d.rent, name=name, mode="lines+markers", line=dict(color="#E8A317", width=3),
                             hovertemplate="%{x|%b %Y}<br>" + name + ": $%{y:,.0f}/mo<extra></extra>"))   # last trace = measured
    fig.add_vline(x=pd.Timestamp(f"{year}-10-31").timestamp() * 1000, line=dict(color=RENT, dash="dash", width=1.5))
    fig.update_layout(**base_layout(margin=dict(l=10, r=10, t=30, b=10), hovermode="x unified", dragmode=False,
        legend=dict(orientation="h", y=1.18, x=0), yaxis=dict(tickprefix="$", tickformat=",.0f", gridcolor="#EFEAE0", fixedrange=True),
        xaxis=dict(gridcolor="#EFEAE0", fixedrange=True, dtick="M12", tickformat="%Y")))
    return fig, title, cap


@callback(Output(f"{P}-tb", "data"), Output(f"{P}-tb-t", "children"), Output(f"{P}-tb-c", "children"),
          Output(f"{P}-tb", "page_current"), *SEL)
def rent_table(state, county, zipc, year):
    lv = level(state, county, zipc)
    g = children(snap, state, county, zipc, year, AGGS)
    if lv == "us": g = g[g.n >= MIN_N]
    words = LEVEL_WORDS[lv]
    where = {"us": "", "state": f" in {STATE_NAMES.get(state, state)}", "county": f" in {county}", "zip": f" in {county}"}[lv]
    title = f"{ {'us': 'States', 'state': 'Counties'}.get(lv, 'ZIP codes') } by rent{where}"
    if g.empty: return [], title, "No rent data for this selection.", 0
    g = g.sort_values("rent", ascending=False)
    kind = "typical" if lv in ("county", "zip") else "median"
    out = pd.DataFrame({"name": g.label, "rent": g.rent.round(0), "ryoy": g.ryoy / 100, "n": g.n, "key": g.key})
    cap = (f"{kind.capitalize()} monthly rent, October {year} · {len(out):,} {words} · highest first. "
           + ("Click a row to open it. " if lv != "zip" else "Click a row to focus on that ZIP. ") + "Click a column name to sort.")
    return out.to_dict("records"), title, cap, 0


@callback(Output(f"{P}-state", "value", allow_duplicate=True), Output(f"{P}-county", "value", allow_duplicate=True),
          Output(f"{P}-zip", "value", allow_duplicate=True), Output(f"{P}-tb", "active_cell"),
          Input(f"{P}-tb", "active_cell"), State(f"{P}-tb", "derived_viewport_data"),
          State(f"{P}-state", "value"), State(f"{P}-county", "value"), State(f"{P}-zip", "value"), prevent_initial_call=True)
def table_click(cell, rows, state, county, zipc):
    """Clicking a row drills in, like clicking the map."""
    if not cell or not rows or cell["row"] >= len(rows): return no_update, no_update, no_update, None
    key = rows[cell["row"]].get("key")
    lv = level(state, county, zipc)
    if lv == "us" and key in STATE_NAMES: return key, None, None, None
    if lv == "state": return no_update, key, None, None
    if lv in ("county", "zip"): return no_update, no_update, (None if key == zipc else key), None
    return no_update, no_update, no_update, None


def preview(state, county=None, zipc=None):
    """Home page card: latest median rent and 1-year change."""
    y = int(snap.year.max())
    s = summary(state, county, zipc, y)
    if not s or not s["ok"] or pd.isna(s["rent"]): return None
    return dict(val=f"{money(s['rent'])}/mo", chg=s["ryoy"], what=f"median rent · Oct {y}")


PREVIEW[P] = preview
