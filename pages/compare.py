import dash
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import html, dcc, Input, Output, State, callback
from utils import *

dash.register_page(__name__, path="/compare", name="Rent vs. Buy", title="Zillow Housing Dashboard | Rent vs. Buy")
P = "cmp"
YEARS = sorted(snap.year.unique())
LATEST = int(YEARS[-1])                                   # this page always uses the latest data
if "r5" not in snap: snap = add_change(snap, "rent", "r5", 5)

# median home value and rent for the same rental ZIPs, by state and for the U.S.
agg = snap.groupby(["year", "State"]).agg(value=("value", "median"), rent=("rent", "median"),
                                          ptr=("ptr", "median"), n=("ptr", "size")).reset_index()
us = snap.groupby("year").agg(value=("value", "median"), rent=("rent", "median"),
                              ptr=("ptr", "median"), n=("ptr", "size")).reset_index(); us["State"] = "US"
agg = pd.concat([agg, us], ignore_index=True)

DEFAULTS = dict(rate=6.5, down=20, stay=7, own=2.5, appr=3.0, rentg=3.0, ret=5.0)
CLOSE_BUY, CLOSE_SELL = 0.03, 0.06


def num(id_, label, value, step, suffix, mn=0, mx=100, hint=False):
    return html.Div([html.Label(label),
                     html.Div([dcc.Input(id=f"{P}-{id_}", type="number", value=value, step=step, min=mn, max=mx,
                                         debounce=True, className="numin"),
                               html.Span(suffix, className="numsuf")], className="numwrap"),
                     *([html.Div(id=f"{P}-{id_}-hint", className="numhint")] if hint else [])],
                    className="numctl")


def layout(place=None, **_):
    """place: opened from the home page search (?place=...)."""
    return html.Div([
    search_bar(P, place),
    hero(P, "theme-cmp", ["Rent ", html.Span("or"), " Buy?"],
         "Is it cheaper to rent or to buy a typical home where you live, based on today's prices and rents? "
         "Pick a place, adjust the assumptions, and see how the total cost of each choice adds up over time.",
         YEARS, YEARS, 1400, fixed_year=LATEST),
    crumbs(P),
    html.Div([
        html.Div([html.H3("Assumptions"),
                  html.Div("Home price and rent growth start at this area's average yearly change over the last 5 years. "
                           "Change any value to update the comparison.", className="cap")]),
        html.Div([
            num("rate", "Mortgage rate", DEFAULTS["rate"], 0.125, "%", 0, 20),
            num("down", "Down payment", DEFAULTS["down"], 1, "%", 0, 100),
            num("stay", "Years you'll stay", DEFAULTS["stay"], 1, "yrs", 1, 30),
            num("own", "Tax, insurance & upkeep", DEFAULTS["own"], 0.1, "%/yr", 0, 10),
            num("appr", "Home price growth", DEFAULTS["appr"], 0.1, "%/yr", -10, 20, hint=True),
            num("rentg", "Rent growth", DEFAULTS["rentg"], 0.1, "%/yr", -10, 20, hint=True),
            num("ret", "Return on savings", DEFAULTS["ret"], 0.5, "%/yr", 0, 20),
        ], className="numgrid"),
    ], className="card assump"),

    html.Div(id=f"{P}-story", className="story"),
    html.Div([ban(P, "v", "Median home price", "#27375F", tip=INFO_HOME_ZIPMED),
              ban(P, "r", "Median monthly rent", SAND, tip=INFO_RENT),
              ban(P, "own", "Monthly cost to own", BUY), ban(P, "ptr", "Price-to-rent ratio", "#1F2A44"),
              ban(P, "yld", "Gross rent yield", "#2FA394"), ban(P, "be", "Break-even point", RENT)], className="bans six"),

    html.Div([
        html.Div([html.H3("Total cost: renting vs. buying"),
                  html.Div("Running net cost of each choice. Buying counts the down payment, closing costs, mortgage, "
                           "upkeep and lost investment returns, minus the equity you keep if you sell.", className="cap"),
                  dcc.Graph(id=f"{P}-line", config={"displayModeBar": False}, style={"height": "520px"})],
                 className="card c7"),
        html.Div([html.H3(id=f"{P}-bar-t"), html.Div(id=f"{P}-bar-c", className="cap"),
                  dcc.Graph(id=f"{P}-bar", config={"displayModeBar": False}, style={"height": "520px"})],
                 className="card c5"),
    ], className="grid"),
    html.Div([
        html.Div([html.H3(id=f"{P}-sc-t"), html.Div(id=f"{P}-sc-c", className="cap"),
                  dcc.Graph(id=f"{P}-scatter", config={"displayModeBar": False}, style={"height": "430px"}),
                  html.Div([html.Span([html.Span(className="dot", style={"background": BUY}), "Buying favored"]),
                            html.Span([html.Span(className="dot", style={"background": "#F6EBD3", "border": "1px solid #ddd"}), "Toss-up"]),
                            html.Span([html.Span(className="dot", style={"background": RENT}), "Renting favored"])], className="legend")],
                 className="card c7"),
        html.Div([html.H3("Rent vs. home value growth"), html.Div(id=f"{P}-gr-c", className="cap"),
                  dcc.Graph(id=f"{P}-growth", config={"displayModeBar": False}, style={"height": "430px"})],
                 className="card c5"),
    ], className="grid"),
    html.Div("Typical home price and rent are Zillow's indexes (ZHVI, ZORI): averages of the middle third of the market "
             "(35th–65th percentile), not medians or sale prices. For a state, county or the U.S. this page uses the median "
             "home price and median rent across ZIP codes that have both. "
             "State figures need at least 5 ZIP codes. Assumes a 30-year fixed mortgage, 3% closing costs to buy and 6% to sell. Ignores tax deductions and PMI. "
             "Price-to-rent = home value ÷ (12 × monthly rent); gross rent yield = 12 × rent ÷ home value. 15x / 20x are rules of thumb. "
             "This is a simplified estimate, not financial advice.", className="foot"),
])


def simulate(price, rent0, rate, down, stay, own, appr, rentg, ret):
    """Year-by-year cumulative net cost of renting and buying."""
    rate, down, own, appr, rentg, ret = (x / 100 for x in (rate, down, own, appr, rentg, ret))
    yrs = int(max(1, min(30, stay)))
    loan = price * (1 - down)
    mr, n = rate / 12, 360
    pmt = loan * mr / (1 - (1 + mr) ** -n) if mr > 0 else loan / n
    upfront = price * down + price * CLOSE_BUY
    bal, rent, paid_buy, paid_rent = loan, rent0, upfront, 0.0
    buy, rnt = [0.0], [0.0]
    for y in range(1, yrs + 1):
        value_start = price * (1 + appr) ** (y - 1)
        for _ in range(12):
            interest = bal * mr
            bal = max(bal - (pmt - interest), 0)
            paid_buy += pmt
            paid_rent += rent
        paid_buy += own * value_start
        rent *= 1 + rentg
        value = price * (1 + appr) ** y
        equity = value * (1 - CLOSE_SELL) - bal
        lost_returns = upfront * ((1 + ret) ** y - 1)
        buy.append(paid_buy - equity + lost_returns)
        rnt.append(paid_rent)
    own_month = pmt + own * price / 12
    return np.arange(yrs + 1), np.array(buy), np.array(rnt), own_month


register_drill(P, snap, [f"{P}-bar", f"{P}-scatter"])
SEL = [Input(f"{P}-state", "value"), Input(f"{P}-county", "value"), Input(f"{P}-zip", "value"), Input(f"{P}-year", "value")]
# (the hidden year control never moves on this page: it stays at LATEST)


def summary(state, county, zipc, year):
    if level(state, county, zipc) in ("us", "state"):
        r = agg[(agg.State == state) & (agg.year == year)]
        if r.empty: return None
        r = r.iloc[0]; return dict(value=r.value, rent=r.rent, ptr=r.ptr, n=int(r.n), ok=r.n >= MIN_N)
    d = rows_in(snap, state, county, zipc, year)
    if d.empty: return None
    return dict(value=d.value.median(), rent=d.rent.median(), ptr=d.ptr.median(), n=len(d), ok=True)


@callback(Output(f"{P}-play", "children"), Output(f"{P}-tick", "disabled"),
          Input(f"{P}-play", "n_clicks"), State(f"{P}-tick", "disabled"))
def toggle(n, disabled):
    if not n: return "▶ Play", True
    return ("⏸ Pause", False) if disabled else ("▶ Play", True)


@callback(Output(f"{P}-year", "value"), Input(f"{P}-tick", "n_intervals"), State(f"{P}-year", "value"),
          prevent_initial_call=True)
def advance(_, y):
    return int(YEARS[0] if y >= YEARS[-1] else y + 1)


IN = [Input(f"{P}-{k}", "value") for k in DEFAULTS]


def area_growth(state, county=None, zipc=None):
    """Average yearly home-price and rent change over the last 5 years for the area (None when there's no history)."""
    y = LATEST
    g5 = np.nan
    if GEO_OK and not zipc:                                # Zillow's official U.S. / state / county series
        k = ("us", "US") if state == "US" else (("state", state) if not county else ("county", county_fips(state, county)))
        r = GEO_OCT[(GEO_OCT.level == k[0]) & (GEO_OCT.key == k[1]) & (GEO_OCT.year == y)]
        if len(r): g5 = r.g5.iloc[0]
    if pd.isna(g5):                                        # a ZIP, or no official series: median ZIP change
        d = rows_in(hvz, state, county, zipc, y)
        g5 = d.g5.median() if len(d) else np.nan
    rd = rows_in(snap, state, county, zipc, y)
    r5 = rd.r5.median() if len(rd) else np.nan
    ann = lambda g: (None if pd.isna(g) else round(float(np.clip(((1 + g / 100) ** 0.2 - 1) * 100, -5, 12)), 1))
    return ann(g5), ann(r5)


@callback(Output(f"{P}-appr", "value"), Output(f"{P}-rentg", "value"),
          Output(f"{P}-appr-hint", "children"), Output(f"{P}-rentg-hint", "children"),
          Input(f"{P}-state", "value"), Input(f"{P}-county", "value"), Input(f"{P}-zip", "value"))
def area_defaults(state, county, zipc):
    """Start the growth assumptions at the selected area's own 5-year average."""
    a, r = area_growth(state, county, zipc)
    where = "this ZIP" if zipc else ("the U.S." if state == "US" else (county or STATE_NAMES.get(state, state)))
    hint = lambda v: (f"5-yr average for {where}: {v:+.1f}%" if v is not None else f"No 5-yr history for {where}: using 3%")
    return (a if a is not None else DEFAULTS["appr"]), (r if r is not None else DEFAULTS["rentg"]), hint(a), hint(r)


@callback(Output(f"{P}-v-lab", "children"), Output(f"{P}-r-lab", "children"),
          Input(f"{P}-zip", "value"))
def card_titles(zipc):
    """Median for a state / county / the U.S.; Zillow's typical figure for a single ZIP."""
    word = "Typical" if zipc else "Median"
    return (ban_label(f"{word} home price", INFO_HOME if zipc else INFO_HOME_ZIPMED),
            ban_label(f"{word} monthly rent", INFO_RENT))


@callback(Output(f"{P}-story", "children"), Output(f"{P}-line", "figure"),
          Output(f"{P}-v-val", "children"), Output(f"{P}-v-sub", "children"),
          Output(f"{P}-r-val", "children"), Output(f"{P}-r-sub", "children"),
          Output(f"{P}-own-val", "children"), Output(f"{P}-own-sub", "children"),
          Output(f"{P}-ptr-val", "children"), Output(f"{P}-ptr-sub", "children"),
          Output(f"{P}-be-val", "children"), Output(f"{P}-be-sub", "children"),
          Output(f"{P}-yld-val", "children"), Output(f"{P}-yld-sub", "children"),
          *SEL, *IN)
def compare(state, county, zipc, year, *vals):
    vals = [d if v is None else v for v, d in zip(vals, DEFAULTS.values())]
    rate, down, stay, own, appr, rentg, ret = vals
    name = place(state, county, zipc, snap)
    s = summary(state, county, zipc, year)
    if s is None or not s["ok"]:
        n = 0 if s is None else s["n"]
        msg = f"{name}, Oct {year}: {'no' if not n else f'only {n}'} ZIP code(s) have both rent and home value data. Try another area."
        return (msg, empty_fig("Not enough data for this selection", 400),
                "n/a", "", "n/a", "", "n/a", "", "n/a", "", "n/a", "", "n/a", "")
    r = pd.Series(s)
    yrs, buy, rnt, own_m = simulate(r.value, r.rent, rate, down, stay, own, appr, rentg, ret)
    diff = rnt[-1] - buy[-1]
    better = "Buying" if diff > 0 else "Renting"
    col = BUY if diff > 0 else RENT
    cross = next((int(y) for y, b, rr in zip(yrs[1:], buy[1:], rnt[1:]) if b < rr), None)
    if cross is None:
        _, b30, r30, _ = simulate(r.value, r.rent, rate, down, 30, own, appr, rentg, ret)
        cross30 = next((y for y in range(1, 31) if b30[y] < r30[y]), None)
        be_val = f"{cross30} yrs" if cross30 else "30+ yrs"
        be_sub = "buying never catches up in 30 yrs" if not cross30 else "longer than you plan to stay"
    else:
        be_val, be_sub = f"{cross} yr{'s' if cross > 1 else ''}", "buying becomes cheaper"
    v, vcol = verdict(r.ptr)
    story = html.Span([f"{name}, Oct {year}: over {int(stay)} years, ",
                       html.B(better.lower(), style={"color": col}),
                       " a typical home comes out about ", html.B(money(abs(diff))), " ahead."])

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=yrs, y=rnt, name="Renting", line=dict(color="#E8A317", width=3),
                             hovertemplate="Year %{x}<br>Renting: %{y:$,.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=yrs, y=buy, name="Buying", line=dict(color=BUY, width=3),
                             hovertemplate="Year %{x}<br>Buying: %{y:$,.0f}<extra></extra>"))
    if cross is not None:
        fig.add_vline(x=cross, line=dict(color="#8A93A8", dash="dot", width=1.5))
        fig.add_annotation(x=cross, y=1, yref="paper", text="Break-even", showarrow=False, yshift=8,
                           font=dict(size=11, color=MUTED))
    fig.update_layout(**base_layout(margin=dict(l=10, r=10, t=22, b=10), hovermode="x unified",
        legend=dict(orientation="h", y=1.1, x=0),
        xaxis=dict(title="Years from purchase", dtick=1 if len(yrs) <= 12 else 2, gridcolor="#EFEAE0", zeroline=False),
        yaxis=dict(tickprefix="$", tickformat="~s", gridcolor="#EFEAE0", zeroline=False)))

    what = "This ZIP code · average of mid-priced homes" if zipc else "Across ZIP codes with price and rent data"
    what_r = "This ZIP code · average of mid-priced rentals" if zipc else "Across ZIP codes with price and rent data"
    return (story, fig, money(r.value), what, f"{money(r.rent)}/mo", what_r,
            f"{money(own_m)}/mo", "mortgage + upkeep, year 1",
            f"{r.ptr:.1f}x", html.Span(v, style={"color": vcol, "fontWeight": 600}), be_val, be_sub,
            f"{100 / r.ptr:.1f}%", "annual rent ÷ price")


@callback(Output(f"{P}-bar", "figure"), Output(f"{P}-bar-t", "children"), Output(f"{P}-bar-c", "children"), *SEL)
def draw_bar(state, county, zipc, year):
    lv = level(state, county, zipc)
    words = LEVEL_WORDS[lv]
    where = {"us": "", "state": f" in {STATE_NAMES.get(state, '')}", "county": f" in {county}", "zip": f" in {county}"}[lv]
    title = f"Price-to-rent ratio by {LEVEL_WORD[lv]}{where}"
    cap = (f"Price-to-rent ratio by {LEVEL_WORD[lv]}. Under 15x tends to favor buying; over 20x tends to favor renting."
           + (" Click a bar to drill in." if lv != "zip" else " The outlined bar is the selected ZIP."))
    if lv == "us":
        d = agg[(agg.year == year) & (agg.State != "US") & (agg.n >= MIN_N)].rename(columns={"State": "key"}).copy()
        d["label"] = d.key
    else:
        d = children(snap, state, county, zipc, year, dict(value=("value", "median"), rent=("rent", "median"), ptr=("ptr", "median")))
    if d.empty: return empty_fig("Not enough data this year", 520), title, cap
    d = d.sort_values("ptr")
    if len(d) > 40:
        keep = pd.concat([d.head(20), d.tail(20)])
        if zipc and zipc not in set(keep.key): keep = pd.concat([keep, d[d.key == zipc]])
        d = keep.sort_values("ptr"); cap += " Showing the 20 lowest and 20 highest" + (" plus the selected ZIP." if zipc else ".")
    colors = [BUY if p < 15 else ("#D9A520" if p <= 20 else RENT) for p in d.ptr]
    fig = go.Figure(go.Bar(
        y=d.label, x=d.ptr, orientation="h",
        marker=dict(color=colors, line=dict(color=[INK if k == zipc else "rgba(0,0,0,0)" for k in d.key],
                                            width=[2.5 if k == zipc else 0 for k in d.key])),
        customdata=np.stack([d.key, d.label, d.value.map(money), d.rent.map(money)], axis=-1),
        hovertemplate="<b>%{customdata[1]}</b><br>Price-to-rent: %{x:.1f}x<br>Home: %{customdata[2]}"
                      "<br>Rent: %{customdata[3]}/mo<extra></extra>"))
    for xv, c in ((15, BUY), (20, RENT)):
        fig.add_vline(x=xv, line=dict(color=c, dash="dot", width=1.2))
    fs = 8 if len(d) > 25 else 11
    fig.update_layout(**base_layout(margin=dict(l=10, r=10, t=6, b=24), bargap=0.2, showlegend=False,
        yaxis=dict(autorange="reversed", tickfont=dict(size=fs), tickmode="array", tickvals=list(d.label), automargin=True, type="category"),
        xaxis=dict(ticksuffix="x", gridcolor="#EFEAE0", zeroline=False)))
    return fig, title, cap


# ---- market evidence (moved from the Rentals page)
@callback(Output(f"{P}-scatter", "figure"), Output(f"{P}-sc-t", "children"), Output(f"{P}-sc-c", "children"), *SEL)
def draw_scatter(state, county, zipc, year):
    lv = level(state, county, zipc)
    d = rows_in(snap, state, county, zipc, year, context=True)
    where = {"us": "in the U.S.", "state": f"in {STATE_NAMES.get(state, '')}", "county": f"in {county}",
             "zip": f"in {county}"}[lv]
    title = f"Rent vs. home value by ZIP code {where}"
    cap = ("Each dot is a ZIP. Dots above the 15x line favor buying; dots below the 20x line favor renting."
           + (f" ZIP {zipc} is outlined." if zipc else ""))
    if d.empty: return empty_fig("No ZIP codes with rent data here"), title, cap
    sel = d[d.zip == zipc] if zipc else d.iloc[0:0]
    rest = d if sel.empty else d[d.zip != zipc]
    def trace(df, size, opacity, outline=False):
        return go.Scattergl(x=df.value, y=df.rent, mode="markers",
            marker=dict(size=size, opacity=opacity, color=df.ptr, colorscale=PTR_SCALE, cmin=10, cmax=30,
                        line=dict(color=INK if outline else "rgba(0,0,0,0)", width=2 if outline else 0), showscale=False),
            customdata=np.stack([df.zip, df.City, df.State, df.value.map(money), df.rent.map(money), df.ptr.round(1)], axis=-1),
            hovertemplate="<b>%{customdata[0]}</b> · %{customdata[1]}, %{customdata[2]}<br>Home value: %{customdata[3]}"
                          "<br>Rent: %{customdata[4]}/mo<br>Price-to-rent: %{customdata[5]}x<extra></extra>")
    big = 6 if lv in ("us", "state") else 11
    fig = go.Figure()
    fig.add_trace(trace(rest, big, 0.3 if zipc else (0.6 if lv in ("us", "state") else 0.85)))
    if not sel.empty: fig.add_trace(trace(sel, 16, 1, outline=True))
    xs = np.array([max(d.value.min() * 0.8, 3e4), d.value.max() * 1.2]); ymax = d.rent.max() * 1.25
    for r_, col, lab in ((15, BUY, "15x"), (20, RENT, "20x")):
        fig.add_trace(go.Scatter(x=xs, y=xs / (12 * r_), mode="lines", line=dict(color=col, dash="dot", width=1.5),
                                 hoverinfo="skip", showlegend=False))
        fig.add_annotation(x=np.log10(xs[1]), y=np.log10(min(xs[1] / (12 * r_), ymax)), text=lab, showarrow=False,
                           font=dict(color=col, size=11, family="Inter"), xanchor="right", yshift=10)
    fig.update_layout(**base_layout(margin=dict(l=10, r=10, t=6, b=10), showlegend=False,
        xaxis=dict(type="log", title="Typical home value", range=[np.log10(xs[0]), np.log10(xs[1])],
                   tickvals=[5e4, 1e5, 2e5, 5e5, 1e6, 2e6, 5e6], ticktext=["$50K", "$100K", "$200K", "$500K", "$1M", "$2M", "$5M"],
                   gridcolor="#EFEAE0", zeroline=False),
        yaxis=dict(type="log", title="Monthly rent", range=[np.log10(max(d.rent.min() * 0.85, 400)), np.log10(ymax)],
                   tickvals=[500, 750, 1000, 1500, 2000, 3000, 5000], ticktext=["$500", "$750", "$1K", "$1.5K", "$2K", "$3K", "$5K"],
                   gridcolor="#EFEAE0", zeroline=False)))
    return fig, title, cap

@callback(Output(f"{P}-growth", "figure"), Output(f"{P}-gr-c", "children"), *SEL)
def draw_growth(state, county, zipc, year):
    lv = level(state, county, zipc)
    fig = go.Figure()
    if lv in ("us", "state"):
        d = yoy[yoy.State == state].sort_values("date")
        d = d.assign(home_yoy=d.home_yoy.where(d.n >= MIN_N), rent_yoy=d.rent_yoy.where(d.n >= MIN_N))
        if d.rent_yoy.notna().sum() < 3: return empty_fig("Too few ZIPs with rent history in this state"), ""
        x, hy, ry, mode, fmt = d.date, d.home_yoy, d.rent_yoy, "lines", "%{x|%b %Y}"
        cap = "Median year-over-year change for the same ZIPs, monthly. Orange above blue means rent is outpacing home values."

    else:
        d = rows_in(snap, state, county, zipc).groupby("year").agg(hy=("vyoy", "median"), ry=("ryoy", "median")).dropna()
        if len(d) < 1: return empty_fig("Not enough rent history here yet (needs two Octobers of data)"), ""
        x, hy, ry, mode, fmt = d.index, d.hy, d.ry, "lines+markers", "Oct %{x}"
        cap = (("This ZIP code's" if lv == "zip" else "Median ZIP-code") +
               " change from one October to the next. Orange above blue means rent is outpacing home values.")

    fig.add_trace(go.Scatter(x=x, y=hy, name="Home value", mode=mode, line=dict(color="#4C6FD1", width=3),
                             hovertemplate=fmt + "<br>Home value: %{y:+.1f}% YoY<extra></extra>"))
    fig.add_trace(go.Scatter(x=x, y=ry, name="Rent", mode=mode, line=dict(color="#E8A317", width=3),
                             hovertemplate=fmt + "<br>Rent: %{y:+.1f}% YoY<extra></extra>"))
    fig.add_hline(y=0, line=dict(color="#BBB", width=1))
    fig.update_layout(**base_layout(margin=dict(l=10, r=10, t=6, b=10), hovermode="x unified",
        legend=dict(orientation="h", y=1.08, x=0), yaxis=dict(ticksuffix="%", gridcolor="#EFEAE0", zeroline=False),
        xaxis=dict(gridcolor="#EFEAE0", dtick=1 if lv in ("county", "zip") else None)))
    return fig, cap


def preview(state, county=None, zipc=None):
    """Home page card: who wins with the page's starting assumptions (area's own 5-yr growth)."""
    s = summary(state, county, zipc, LATEST)
    if not s or not s["ok"]: return None
    a, r = area_growth(state, county, zipc)
    d = dict(DEFAULTS, appr=a if a is not None else DEFAULTS["appr"], rentg=r if r is not None else DEFAULTS["rentg"])
    _, buy, rnt, _ = simulate(s["value"], s["rent"], *d.values())
    diff = rnt[-1] - buy[-1]
    return dict(val=f"{'Buying' if diff > 0 else 'Renting'} wins", win="buy" if diff > 0 else "rent",
                what=f"by about {money(abs(diff))} over {DEFAULTS['stay']} years")


PREVIEW[P] = preview
