"""Tab 2, Near me: homes being built, ready homes and offices around a place."""
import urllib.parse

import pandas as pd
import streamlit as st

from src.places import guide as g
from src.places import nearby as nb
from src.places import projects as pj
from src.pricing import live
from src.ui.common import STATUS_COLOR, building_table, plain, rupees


def render(d):
    df, now, building_now = d.df, d.now, d.building_now

    st.markdown("**What is being built, ready to buy or on offer around you**")
    point = nb.ask_location()
    names = sorted(nb.area_points()["region"])
    c1, c2 = st.columns(2)
    picked_area = c1.selectbox("Or choose an area", ["My location"] + names, index=0 if point else names.index("Vashi") + 1,
                               key="near_area_live" if point else "near_area")
    radius = c2.slider("How far? (km)", 1, 20, 5)

    if picked_area == "My location" and point:
        lat, lon = float(point["lat"]), float(point["lon"])
        c1.caption(f"Your device gave this location to within about {point['accuracy']:,} m. It is not saved.")
    else:
        spot = nb.area_points().set_index("region").loc[picked_area if picked_area != "My location" else "Vashi"]
        lat, lon = float(spot["lat"]), float(spot["lon"])
        if picked_area == "My location":
            c1.caption("Press the button first. Showing Vashi for now.")

    close = nb.areas_near(lat, lon)
    if close["km"].iloc[0] > 25:
        st.info(f"The nearest area in the data is {close['region'].iloc[0]}, {close['km'].iloc[0]:,.0f} km away. This app covers only Mumbai and nearby cities.",
                icon=":material/location_off:")
    else:
        here_name = close["region"].iloc[0]
        inside = close[close["km"] <= max(radius, close["km"].iloc[0])]
        km = inside.set_index("region")["km"]
        shops = nb.offices()
        shops = shops[shops["region"].isin(km.index)]

        st.subheader(f"Around {here_name}")
        show_what = st.segmented_control("Show", ["Being built", "Ready homes", "Offices"], default="Being built", label_visibility="collapsed") or "Being built"
        if show_what != "Offices":
            wanted = st.text_input("Find a building by name", placeholder="For example: Balaji", max_chars=60, key="near_name").strip()
            rising = building_now[building_now["status"] != pj.READY]
            if show_what == "Being built":
                rows = rising[rising["region"].isin(km.index)]
                rows = rows.assign(km=rows["region"].map(km), day=rows["ready_by"].map(lambda x: pj.when(x)[0])).sort_values(["km", "day", "name"])
                picked = rows[rows["name"].map(lambda x: live._words(wanted) in live._words(x))] if wanted else rows
                if len(picked):
                    building_table(picked, km)
                    st.caption("Dates and starting prices are what the property sites show. “Passed” means that date is over, so ask the builder for the new one. Confirm them with the builder or on [MahaRERA](https://maharera.maharashtra.gov.in/).")
                elif wanted:
                    st.info(f"No building named “{plain(wanted)}” is being built in our list within {radius} km.", icon=":material/search:")
                else:
                    st.info("Nothing being built is in our list within this distance. Try a larger distance.", icon=":material/info:")
            else:
                old = df[df["region"].isin(km.index) & (df["status"] == "Ready to move") & ~df["locality"].str.startswith("Reputed Builder")]
                named = pd.concat([old[["region", "building", "locality", "bhk"]], now.loc[now["region"].isin(km.index), ["region", "building", "locality", "bhk"]]])
                rising_keys = set(rising["region"] + "|" + rising["name"].map(pj.squash))
                named = named[~(named["region"] + "|" + named["locality"].map(pj.squash)).isin(rising_keys)]
                ready = named.groupby(["region", "building"], as_index=False).agg(locality=("locality", "last"), bhk=("bhk", lambda x: ", ".join(f"{v:g}" for v in sorted(set(x)))))
                prices = now.sort_values("bhk").groupby("building").apply(lambda x: "; ".join(f"{b:g} BHK {rupees(p)}" for b, p in zip(x["bhk"], x["price_lakh"])), include_groups=False)
                ready["price"], ready["km"] = ready["building"].map(prices), ready["region"].map(km)
                ready = ready.assign(none=ready["price"].isna()).sort_values(["none", "km", "locality"])
                picked = ready[ready["locality"].map(lambda x: live._words(wanted) in live._words(x))] if wanted else ready
                if len(picked):
                    st.dataframe(pd.DataFrame({"Building": picked["locality"], "Area": picked["region"], "Distance": picked["km"].map(lambda x: "In this area" if x < 0.1 else f"{x:.1f} km"), "BHK": picked["bhk"],
                                               "2026 price": picked["price"].fillna("See Predict a price")}), hide_index=True, width="stretch")
                    st.caption("Buildings with a 2026 price come first. For any other building, choose it in Predict a price.")
                else:
                    st.info("No ready building matches. Try a larger distance or another name.", icon=":material/info:")
            if wanted:
                elsewhere = building_now[~building_now["region"].isin(km.index) & building_now["name"].map(lambda x: live._words(wanted) in live._words(x))]
                if len(elsewhere):
                    st.markdown("**Same name in other areas**")
                    building_table(elsewhere)
                if live.key() and len(live._words(wanted)) >= 3 and st.button(f"Check for more buildings named “{wanted}”", icon=":material/search:"):
                    try:
                        with st.spinner("Looking up this name..."):
                            more = pj.matches(live.search(wanted, here_name, live.key()), wanted, here_name)
                    except live.LiveError as error:
                        st.warning(str(error), icon=":material/cloud_off:")
                    else:
                        for fact in more:
                            pj.remember(fact)
                        if more:
                            building_table(pd.DataFrame(more))
                            st.caption("Buildings with a known stage are now saved in the list.")
                        else:
                            st.write(f"The property sites show no building with this name near {here_name}. Check the spelling, or ask for its MahaRERA number.")

        elif shops.empty:
            st.info("No office price is saved within this distance. Try a larger distance.", icon=":material/info:")
        else:
            total = nb.building_summary(shops)
            total["km"] = total["region"].map(km)
            total = total.sort_values(["km", "units"], ascending=[True, False])
            st.dataframe(pd.DataFrame({
                "Building": total["building"], "Area": total["region"], "Where": total["place"], "Prices found": total["units"],
                "Sale rate per sq ft": [("₹{:,.0f}".format(x) + (" (built-up)" if y else "")) if x == x else "Not found" for x, y in zip(total["sale_rate"], total["built_up"])],
                "Rent per sq ft a month": total["rent_rate"].map(lambda x: f"₹{x:,.0f}" if x == x else "Not found"),
                "Rent return a year": total["return"].map(lambda x: f"{x:.1f}%" if x == x else "Not known")}), hide_index=True, width="stretch")

            chosen_building = st.selectbox("Open a building to see its offices", list(total["building"]))
            units = shops[shops["building"] == chosen_building]
            info = total[total["building"] == chosen_building].iloc[0]
            st.markdown(f"**Offices in {chosen_building}, {info['place']}, {info['region']}**")

            def unit_price(x):
                if x["kind"] == "rent":
                    return f"₹{x['price_lakh'] * 1e5:,.0f} a month"
                return rupees(x["price_lakh"]) if x["price_lakh"] == x["price_lakh"] else f"about {rupees(x['rate'] * x['sqft'] / 1e5)}"

            st.dataframe(pd.DataFrame({
                "Office": units["unit"], "Type": units["type"], "Size (sq ft)": units["sqft"].map("{:,.0f}".format), "Area type": units["area_type"],
                "Price": units.apply(unit_price, axis=1), "Rate per sq ft": units["rate"].map("₹{:,.0f}".format),
                "Date": units["updated"], "Source": units["source_url"]}), hide_index=True, width="stretch",
                column_config={"Source": st.column_config.LinkColumn(display_text="Open")})
            if (units["kind"] == "deal").any():
                st.caption("Registered deals: the source names the unit and size but not each amount, so the price is the building's average registered rate times the size.")
            if info["return"] == info["return"]:
                st.markdown(f"Asking rent here gives a return of about **{info['return']:.1f}% a year** before tax, maintenance and empty months.")
            search_text = urllib.parse.quote_plus(f"{chosen_building} {info['region']} office for sale rent price")
            st.markdown(f"[Check today's listings for {chosen_building} on Google](https://www.google.com/search?q={search_text})")

        if show_what == "Offices":
            with st.expander("See names of offices within 600 m"):
                st.caption("Names come from OpenStreetMap. It has no prices, and not every office is on it. Pressing the button sends this point to its server.")
                if st.button("Show office names"):
                    try:
                        found = nb.places_around(round(lat, 4), round(lon, 4), 600)
                    except Exception:
                        st.warning("OpenStreetMap did not answer. Check the internet and try again in a minute.", icon=":material/warning:")
                    else:
                        if found.empty:
                            st.write("No named office is mapped within 600 m.")
                        else:
                            st.dataframe(found, hide_index=True, width="stretch")
                            st.caption("Data © OpenStreetMap contributors")
            st.markdown("""Before you invest in an office
- Compare **registered deals** in the same building, not only asking prices.
- Ask for the current rent agreement and how long the unit has been empty.
- Check parking, maintenance charges and whether the building allows your kind of business.""")

        coming_here = g.nearby(here_name)
        if coming_here:
            st.markdown(f"**Metro, roads and other projects near {here_name}**")
            st.markdown("\n".join(f"- :{STATUS_COLOR[p['status']]}-badge[{p['status']}] {p['name']}. {p['target']}." for p in coming_here))
        st.caption("Distance is measured to the centre of each area, not to the building.")
