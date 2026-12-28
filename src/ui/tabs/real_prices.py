"""Tab 5, Real prices: every building of one area, and the prices people added."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.places import areas as ar
from src.places import nearby as nb
from src.pricing import feedback as fb
from src.pricing import live
from src.ui import scene
from src.ui.common import bar_room, match_word, rate_note, rupees, show
from src.ui.data import area_summary


def render(d):
    df, real, all_areas = d.df, d.real, d.all_areas
    MAIN = scene.current()["chart"]
    ACCENT = scene.current()["accent"]

    st.subheader("Building prices by area")
    c1, c2, c3 = st.columns([2, 2, 2], vertical_alignment="bottom")
    places = list(all_areas.index)
    real_area = c1.selectbox("Area", places, index=places.index("Dombivali"), key="real_area")
    looking = c2.text_input("Building name", placeholder="Leave empty to see all", key="real_name", max_chars=60).strip()
    use = c3.segmented_control("Property", ["All", "Residential", "Commercial"], default="All", key="real_use") or "All"
    here_is = all_areas.loc[real_area]
    homes_here = area_summary(real_area, d)
    work = nb.offices()
    work = work[work["region"] == real_area]
    work = nb.building_summary(work) if len(work) else pd.DataFrame()
    if looking:
        has = lambda x: live._words(looking) in live._words(x)
        homes_here = homes_here[homes_here["Building"].map(has)] if len(homes_here) else homes_here
        work = work[work["building"].map(has)] if len(work) else work

    if ar.part_of(real_area):
        st.caption(f"{real_area} is a part of {ar.part_of(real_area)}. Choose {ar.part_of(real_area)} above to see more buildings.")
    a, b, c = st.columns(3)
    a.metric("This area is", here_is["use"], border=True, help="A general label: what most of the area is used for")
    b.metric("Home rate per sq ft", f"₹{here_is['rate']:,.0f}" if here_is["rate"] == here_is["rate"] else "Not found yet", border=True, help=f"Based on: {here_is['basis']}")
    b.caption(rate_note(here_is))
    c.metric("Office rent per sq ft a month", f"₹{here_is['rent_low']:,.0f} to ₹{here_is['rent_high']:,.0f}" if here_is["rent"] == here_is["rent"] else "Not found yet", border=True)

    bars = []
    if use != "Commercial" and len(homes_here):
        by = homes_here.groupby("Building")["Rate (₹ per sq ft)"].median()
        bars.append(pd.DataFrame({"name": by.index, "rate": by.to_numpy(), "type": "Residential"}))
    if use != "Residential" and len(work):
        sold = work[work["sale_rate"].notna() & ~work["built_up"]]
        bars.append(pd.DataFrame({"name": sold["building"], "rate": sold["sale_rate"], "type": "Commercial"}))
    bars = pd.concat(bars) if bars else pd.DataFrame(columns=["name", "rate", "type"])
    if len(bars) > 1:
        st.markdown(f"**How the buildings in {real_area} compare, rate per sq ft**")
        options = list(bars.sort_values("rate", ascending=False)["name"].unique())
        wanted_bars = st.multiselect("Choose buildings to compare", options, key=f"compare_{real_area}", placeholder=f"Showing all {len(options)}. Choose buildings to compare only those.",
                                     label_visibility="collapsed")
        part = bars[bars["name"].isin(wanted_bars)] if wanted_bars else bars
        part = part.sort_values("rate")
        fig = go.Figure()
        for word, color in (("Residential", MAIN), ("Commercial", ACCENT)):
            x = part[part["type"] == word]
            if len(x):
                fig.add_bar(y=x["name"], x=x["rate"], orientation="h", name=word, marker=dict(color=color, cornerradius=3), text=x["rate"].map("₹{:,.0f}".format),
                            textposition="outside", cliponaxis=False, hovertemplate="%{y}<br>₹%{x:,.0f} per sq ft<extra>" + word + "</extra>")
        fig.update_xaxes(visible=False, range=[0, part["rate"].max() * bar_room()])
        fig.update_yaxes(categoryorder="array", categoryarray=list(part["name"].unique()))
        fig.update_layout(bargap=0.4, barmode="group" if part["name"].duplicated().any() else "overlay")
        with st.container(height=560 if len(part) > 15 else "content", border=False):
            show(fig, 90 + 32 * len(part), legend=part["type"].nunique() > 1, key="real_compare")
        if len(part) > 15:
            st.caption("Scroll inside the chart to see more buildings.")

    if use != "Commercial":
        if len(homes_here):
            st.markdown(f"**Residential buildings in {real_area}**")
            st.dataframe(pd.DataFrame({
                "Building": homes_here["Building"], "Type": "Residential", "BHK": homes_here["BHK"].map("{:g}".format), "Carpet (sq ft)": homes_here["Carpet size (sq ft)"].map("{:,.0f}".format),
                "Price": homes_here["Price (₹ lakh)"].map(rupees), "Likely between": [f"{rupees(a)} and {rupees(b)}" for a, b in zip(homes_here["Low (₹ lakh)"], homes_here["High (₹ lakh)"])],
                "Rate per sq ft": homes_here["Rate (₹ per sq ft)"].map("₹{:,.0f}".format), "Price from": homes_here["Price from"], "Match": ["One price list" if source == "2026 price list" else match_word(level, n) for level, n, source in zip(homes_here["Match"], homes_here["Websites read"], homes_here["Price from"])]}), hide_index=True, width="stretch")
            st.caption("Prices are before taxes. Match shows how well the sources agree. Check a price that says “Only 1 source”, “Sources differ” or “One price list” before you rely on it.")
        done = set(homes_here["Building"].map(live._words)) if len(homes_here) else set()
        others = df[(df["region"] == real_area) & ~df["locality"].str.startswith("Reputed Builder")].groupby("building").agg(name=("locality", "first"), bhk=("bhk", lambda x: ", ".join(f"{v:g}" for v in sorted(set(x)))))
        more = d.names_only[d.names_only["region"] == real_area]
        others = pd.concat([others, more[["name", "bhk"]]], ignore_index=True)
        others = others[~others["name"].map(live._words).duplicated()]
        others = others[~others["name"].map(live._words).isin(done) & others["name"].map(lambda x: live._words(looking) in live._words(x))].sort_values("name")
        if len(others):
            with st.expander(f"More residential buildings in {real_area}, without a 2026 price yet", expanded=not len(homes_here)):
                st.dataframe(pd.DataFrame({"Building": others["name"], "Type": "Residential", "BHK": others["bhk"]}), hide_index=True, width="stretch")
                st.caption("Choose one of these in Predict a price to get its price.")
        elif not len(homes_here):
            st.info("No residential building is saved here yet. Type a building name in Predict a price to get its price.", icon=":material/info:")
    if use != "Residential":
        if len(work):
            st.markdown(f"**Commercial buildings in {real_area}**")
            st.dataframe(pd.DataFrame({
                "Building": work["building"], "Type": "Commercial", "Where": work["place"],
                "Sale rate per sq ft": [("₹{:,.0f}".format(x) + (" (built-up)" if y else "")) if x == x else "Not found" for x, y in zip(work["sale_rate"], work["built_up"])],
                "Rent per sq ft a month": work["rent_rate"].map(lambda x: f"₹{x:,.0f}" if x == x else "Not found")}), hide_index=True, width="stretch")
        elif use == "Commercial":
            st.info(f"No commercial building is saved in {real_area} yet." + (" The usual office rent of the area is shown above." if here_is["rent"] == here_is["rent"] else ""), icon=":material/info:")

    st.subheader("Prices people added")
    if real.empty:
        st.info("No prices yet. Go to Predict a price, choose a home, and enter the price you know.", icon=":material/info:")
    else:
        shown = real.iloc[::-1]
        st.dataframe(pd.DataFrame({"Date": shown["saved_on"], "Area": shown["region"], "Building": shown["locality"].replace("", "Not given"),
                                   "BHK": shown["bhk"], "Size (sq ft)": shown["area"], "Real price": shown["price_lakh"].map(rupees),
                                   "Source": shown["source"]}),
                     hide_index=True, width="stretch")
        a, b = st.columns([1, 2], vertical_alignment="bottom")
        a.download_button("Download as CSV", fb.FILE.read_bytes(), "user_prices.csv", "text/csv", icon=":material/download:")
        with b.popover("Delete a wrong price"):
            labels = {x.id: f"{x.saved_on}: {x.locality or x.region}, {int(x.bhk)} BHK, {rupees(x.price_lakh)}" for x in shown.itertuples()}
            wrong = st.selectbox("Which one?", list(labels), format_func=labels.get)
            if st.button("Delete it"):
                fb.remove(wrong)
                st.rerun()
    st.caption("A price you add in Predict a price is used for that building at once. A registered deal counts the most, a guess the least.")
