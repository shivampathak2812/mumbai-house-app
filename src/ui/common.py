"""Small helpers that several tabs share: how money is written, the tables and the charts."""
import pandas as pd
import streamlit as st

from src.places import guide as g
from src.places import projects as pj
from src.ui import scene

STATUS_COLOR = {g.OPEN: "green", g.PART: "green", g.BUILDING: "orange", g.PLANNED: "gray"}


def on_phone():
    """True when the page is open on a phone. Charts and wide tables are drawn differently there."""
    return "Mobi" in (st.context.headers.get("User-Agent") or "")


def bar_room():
    """How far a bar chart's axis runs past its longest bar, so that the number beside it fits."""
    return 1.55 if on_phone() else 1.18


def plain(text):
    """Stop headline text from being read as formatting."""
    for mark in "\\`*_[]<>$~|#:":
        text = text.replace(mark, "\\" + mark)
    return text


def rupees(lakh):
    return f"₹{lakh / 100:,.2f} Cr" if lakh >= 100 else f"₹{lakh:,.1f} lakh"


def in_lakh(typed):
    """Amounts are typed in crore. Nobody means 900 crore for a home, so a number above 100 is read as lakh."""
    return typed * 100 if typed <= 100 else typed


def amount(x):
    """₹1,10,000 style commas."""
    text = f"{x:.0f}"
    head, tail = text[:-3], text[-3:]
    while len(head) > 2:
        head, tail = head[:-2], head[-2:] + "," + tail
    return f"₹{head},{tail}" if head else f"₹{tail}"


def match_word(level, read):
    """How sure a price is, in words a visitor understands. `read` is the number of websites that gave a price."""
    return {"Good": "Strong match", "Fair": "Fair match"}.get(level, "Only 1 source" if read < 2 else "Sources differ")


def rate_note(area):
    """The lines under an area's rate: what property sites ask, what registered deals paid, and new against resale."""
    has = lambda name: area[name] == area[name]
    lines = []
    if has("low") and area["high"] > area["low"]:
        lines.append(f"Property sites: {amount(area['low'])} to {amount(area['high'])}")
    if has("registered"):
        lines.append(f"Registered deals: {amount(area['registered'])}")
    if has("new"):
        lines.append(f"New {amount(area['new'])}, resale {amount(area['resale'])}")
    return "  \n".join(lines)


def web_table(rows):
    def span(low, high, show):
        return show(low) if low == high else f"{show(low)} to {show(high)}"

    st.dataframe(pd.DataFrame({
        "Project": rows["locality"], "Area": rows["region"], "BHK": rows["bhk"].map("{:g}".format),
        "Carpet (sq ft)": [span(a, b, "{:,.0f}".format) for a, b in zip(rows["area_min"], rows["area_max"])],
        "Price": [span(a, b, rupees) for a, b in zip(rows["price_min"], rows["price_max"])],
        "Rate per sq ft": rows["rate"].map("₹{:,.0f}".format), "Updated": rows["updated"], "Source": rows["source_url"]}),
        hide_index=True, width="stretch", column_config={"Source": st.column_config.LinkColumn(display_text="Open")})


def building_table(rows, km=None, short=False):
    """Homes being built, with the details a buyer asks first."""
    table = pd.DataFrame({
        "Building": rows["name"], "Builder": rows["builder"].replace("", "Not given"),
        "Area": [f"{a}, {b}" if b and a else a or "Not clear" for a, b in zip(rows["region"], rows["place"])],
        "Stage": rows["status"], "Ready by": [pj.when(x)[1] if s != pj.READY else "Ready" for x, s in zip(rows["ready_by"], rows["status"])],
        "BHK": rows["bhk"].replace("", "Not given"), "Price starts at": [rupees(x) if x == x and x is not None else "Ask the builder" for x in rows["price_lakh"]]})
    if km is not None:
        table.insert(3, "Distance", ["In this area" if x < 0.1 else f"{x:.1f} km" for x in rows["region"].map(km)])
    if short:                    # one area only, in a narrow place
        table = table.drop(columns=["Area", "Builder"])
    table["Source"] = rows["source_url"].to_numpy()
    st.dataframe(table, hide_index=True, width="stretch", column_config={"Source": st.column_config.LinkColumn(display_text="Open")})


def project_card(p):
    with st.container(border=True):
        st.markdown(f"**{p['name']}** :{STATUS_COLOR[p['status']]}-badge[{p['status']}]  \n{p['detail']}")
        word = "Status" if p["status"] == g.OPEN else "Expected date (tentative)"
        st.markdown(f"**{word}:** {p['target']}")
        st.caption(f"Source: [{p['source'][0]}]({p['source'][1]})")


def show(fig, height, x="", y="", legend=False, key=None):
    look = scene.current()
    fig.update_layout(height=height, margin=dict(l=10, r=20, t=20, b=10), showlegend=legend,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(family="IBM Plex Sans, Segoe UI, sans-serif", size=15, color=look["text"]),
                      hoverlabel=dict(bgcolor=look["field"], font=dict(size=14, color=look["text"]), bordercolor=look["line"]),
                      legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0))
    axis = dict(gridcolor=look["grid"], zeroline=False, tickfont_color=look["quiet"], title_font_color=look["quiet"], automargin=True)
    fig.update_xaxes(title=x, **axis)
    fig.update_yaxes(title=y, **axis)
    if on_phone():                        # a finger on the chart scrolls the page
        fig.update_layout(dragmode=False, font_size=12, margin=dict(l=0, r=8, t=20, b=6))
        fig.update_xaxes(fixedrange=True)
        fig.update_yaxes(fixedrange=True)
    st.plotly_chart(fig, width="stretch", theme=None, key=key, config={"displayModeBar": False})
