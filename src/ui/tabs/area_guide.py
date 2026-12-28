"""Tab 3, Area guide: prices, projects, metro and news for a searched area."""
import pandas as pd
import streamlit as st

from src.places import guide as g
from src.places import projects as pj
from src.ui.common import amount, building_table, plain, project_card, rate_note, rupees


@st.cache_data(ttl=3600, show_spinner="Getting the latest headlines...")
def headlines(query):
    return g.fetch_news(query)


def render(d):
    df, now, building_now, all_areas, usual_homes, regions = d.df, d.now, d.building_now, d.all_areas, d.usual_homes, d.regions

    query = st.text_input("Search an area, building, builder or project", "Lodha Palava",
                          placeholder="For example: Lodha Palava, Powai, Runwal, metro, airport", max_chars=80).strip()
    hits = g.search(query, df, regions)
    now_hits = g.search(query, now, [])["buildings"]
    rising_hits = g.search(query, building_now.rename(columns={"name": "locality"}), [])["buildings"]
    options = list(dict.fromkeys(hits["areas"] + list(now_hits["region"].value_counts().index) + list(rising_hits["region"].value_counts().index)
                                 + [a for a in hits["buildings"]["region"].value_counts().index if a in regions] + [a for p in hits["projects"] for a in p["areas"]]))
    options = [a for a in options if a in all_areas.index and all_areas["rate"].get(a) == all_areas["rate"].get(a)] or options
    if not hits["areas"] and len(now_hits) > len(hits["projects"]):         # a building or builder was typed: show the areas where it has a 2026 price or a new project
        sure = set(now_hits["region"]) | set(rising_hits["region"])
        options = [a for a in options if a in sure] or options
    if not options:
        st.info("Nothing in the property data matches this. Try an area name such as Thane West, or check the live headlines below.",
                icon=":material/search:")
    else:
        chosen = st.selectbox("Area", options, key=f"guide_{query}") if len(options) > 1 else options[0]
        named = chosen not in hits["areas"]
        here_now = now[now["region"] == chosen]
        found_now = now_hits[now_hits["region"] == chosen] if named else here_now
        focus = found_now if len(found_now) else here_now
        title = f"{query} in {chosen}" if named and len(found_now) else chosen
        area_rates = now.groupby("region")["rate"].median()
        label, good, watch = g.outlook(chosen, area_rates.get(chosen, area_rates.median()), area_rates.median())

        st.subheader(plain(title))
        c1, c2, c3 = st.columns(3)
        two = focus[focus["bhk"] == 2]
        rate_here = focus["rate"].median() if named and len(found_now) else all_areas["rate"].get(chosen, float("nan"))
        usual = usual_homes.loc[chosen] if chosen in usual_homes.index else {1: float("nan"), 2: float("nan")}
        if rate_here == rate_here:
            c1.metric("2026 rate per sq ft (carpet)", amount(rate_here), border=True)
            if not (named and len(found_now)):
                c1.caption(rate_note(all_areas.loc[chosen]))
            if len(focus):
                c2.metric("Prices start at", rupees(focus["price_lakh"].min()), border=True)
            else:
                c2.metric("Usual 1 BHK price", f"about {rupees(usual[1])}", border=True)
            c3.metric("Usual 2 BHK price", rupees(two["price_lakh"].median()) if len(two) else f"about {rupees(usual[2])}", border=True)
        if len(focus):
            st.markdown(f"**2026 prices: {plain(title)}**")
            st.dataframe(pd.DataFrame({"Building": focus["locality"], "BHK": focus["bhk"].map("{:g}".format), "Carpet (sq ft)": focus["area"].map("{:,.0f}".format),
                                       "Price": focus["price_lakh"].map(rupees), "Rate per sq ft": focus["rate"].map("₹{:,.0f}".format)}), hide_index=True, width="stretch")
            st.caption("New buildings cost more per sq ft than older resale ones, so a bigger flat in an older building can cost less.")
        else:
            st.caption(f"These are estimates from the usual rate in {chosen}, because no building there has a saved 2026 price." if rate_here == rate_here
                       else f"No 2026 rate is known for {chosen}. Type a building there in Predict a price to look it up.")
        rising = building_now[(building_now["region"] == chosen) & (building_now["status"] != pj.READY)]
        if named and len(rising_hits[rising_hits["region"] == chosen]):
            rising = rising_hits[(rising_hits["region"] == chosen) & (rising_hits["status"] != pj.READY)].rename(columns={"locality": "name"})
        if len(rising):
            st.markdown(f"**Homes being built in {chosen}**")
            building_table(rising.assign(day=rising["ready_by"].map(lambda x: pj.when(x)[0])).sort_values(["day", "name"]))

        left, right = st.columns([6, 5], gap="large")
        with left:
            near = g.nearby(chosen)
            st.markdown(f"**Infrastructure near {chosen}** (checked {g.CHECKED})")
            for p in near:
                project_card(p)
            if not near:
                st.write("No major project is in our list for this area. Check the live headlines.")
        with right:
            st.markdown("**Thinking of investing here?**")
            with st.container(border=True):
                st.markdown(f'<div class="muted">Connectivity</div><div style="font-size:1.45rem;font-weight:600;padding-bottom:1rem">{label}</div>', unsafe_allow_html=True)
            if good:
                st.markdown("Good points\n" + "\n".join("- " + x for x in good))
            if watch:
                st.markdown("Watch points\n" + "\n".join("- " + x for x in watch))
            st.markdown("""Check before you pay
- Look up the project's registration, promised date and complaints on [MahaRERA](https://maharera.maharashtra.gov.in/).
- Compare the price per sq ft of **carpet area** with recent registered sales in the same building.
- Ask for the occupancy certificate if the home is ready.
- Work out rent minus loan EMI and maintenance. Would you still hold it if prices stay flat for 5 years?""")
            st.caption("These points follow fixed rules. They are information for your own decision, not financial advice, and nobody can promise future prices.")

    if query:
        st.markdown(f"**Latest headlines for “{plain(query)}”**")
        topic = f"{query} Mumbai property OR metro OR road OR bridge"
        try:
            news = headlines(topic)
        except Exception:
            news = None
        if news:
            for item in news:
                st.markdown(f"- [{plain(item['title'])}]({item['link'].replace(')', '%29')}) ({item['date']})")
        elif news is None:
            st.write("Headlines could not be loaded. Check your internet connection.")
        else:
            st.write("No recent headlines found.")
        st.markdown(f"[Open more news on Google News]({g.news_link(topic)})")
