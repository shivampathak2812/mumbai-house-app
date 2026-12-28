"""Tab 6, Explore areas: compare all areas."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.places import areas as ar
from src.places import guide as g
from src.places import projects as pj
from src.ui import scene
from src.ui.common import amount, bar_room, on_phone, rupees, show


def render(d):
    now, building_now, all_areas = d.now, d.building_now, d.all_areas
    MAIN = scene.current()["chart"]
    ACCENT = scene.current()["accent"]

    st.subheader("Compare every area")
    c1, c2 = st.columns([3, 2], vertical_alignment="bottom")
    zones = list(dict.fromkeys(all_areas["zone"]))
    side = c1.selectbox("Area or part of the city", ["All of Mumbai and nearby"] + zones + [a for a in all_areas.index if a not in zones], key="side")
    one = side if side in all_areas.index and side not in zones else None      # one area was chosen, so show it next to areas like it
    look = c2.segmented_control("Property", ["Residential", "Commercial"], default="Residential", key="explore_use") or "Residential"
    chosen_areas = all_areas if side.startswith("All") else all_areas[all_areas["zone"] == (all_areas["zone"][one] if one else side)]
    column, unit = ("rate", "per sq ft") if look == "Residential" else ("rent", "per sq ft a month")
    known_areas = chosen_areas[chosen_areas[column].notna()]
    if known_areas.empty or (one and one not in known_areas.index):
        st.info(f"No {'home rate' if look == 'Residential' else 'office rent'} is saved for {one or 'this part of the city'} yet.", icon=":material/info:")
    else:
        a, b, c = st.columns(3)
        top_one, low_one = known_areas[column].idxmax(), known_areas[column].idxmin()
        if one:
            place = int((known_areas[column] > known_areas[column][one]).sum()) + 1
            a.metric(one, amount(known_areas[column][one]), unit, delta_color="off", delta_arrow="off", border=True)
            b.metric(f"Place in {all_areas['zone'][one]}", f"{place} of {len(known_areas)}", "1 is the costliest", delta_color="off", delta_arrow="off", border=True)
        else:
            a.metric("Costliest", top_one, f"{amount(known_areas[column].max())} {unit}", delta_color="off", delta_arrow="off", border=True)
            b.metric("Cheapest", low_one, f"{amount(known_areas[column].min())} {unit}", delta_color="off", delta_arrow="off", border=True)
        c.metric(f"Middle of {all_areas['zone'][one]}" if one else "Middle of these areas", amount(known_areas[column].median()), unit, delta_color="off", delta_arrow="off", border=True)

        left, right = st.columns(2, gap="large")
        with left:
            st.markdown(f"**{'Home rate' if look == 'Residential' else 'Office rent'} {unit}**")
            if one:
                ranked = all_areas[all_areas[column].notna()].sort_values(column)
                at = ranked.index.get_loc(one)
                start = max(0, min(at - 7, len(ranked) - 15))
                top = ranked.iloc[start:start + 15]                                   # the areas just above and just below it
            else:
                view = st.segmented_control("Show", ["Costliest", "Cheapest"], default="Costliest", label_visibility="collapsed") or "Costliest"
                top = known_areas.sort_values(column, ascending=view == "Costliest")      # Plotly draws the last row at the top
            plain_color, marked = (MAIN, ACCENT) if look == "Residential" else (ACCENT, MAIN)
            fig = go.Figure(go.Bar(y=top.index, x=top[column], orientation="h", marker=dict(color=[marked if x == one else plain_color for x in top.index], cornerradius=3), text=top[column].map(amount),
                                   textposition="outside", cliponaxis=False, hovertemplate="%{y}<br>₹%{x:,.0f} " + unit + "<extra></extra>"))
            fig.update_xaxes(visible=False, range=[0, top[column].max() * bar_room()])
            fig.update_layout(bargap=0.35)
            with st.container(height=540 if len(top) > 16 else "content", border=False):
                show(fig, 90 + 29 * len(top), key="regions")
            st.caption(f"{one} is marked, next to the areas priced closest to it." if one else f"All {len(top)} areas with a rate are here." + (" Scroll inside the chart to see more." if len(top) > 16 else ""))
        with right:
            st.markdown("**Compare areas side by side**")
            close = known_areas[known_areas.index != one]
            start = [one, *(close[column] - known_areas[column][one]).abs().nsmallest(2).index] if one else [x for x in ["Matunga", "Mahim", "Colaba"] if x in known_areas.index] or list(known_areas.nlargest(3, column).index)
            start = start[:2] if on_phone() else start
            picked = st.multiselect("Compare areas", sorted(all_areas.index[all_areas[column].notna()]), default=start, max_selections=4, label_visibility="collapsed", key=f"side_by_side_{side}_{look}")
            if picked:
                usual = now[now["bhk"].isin([1, 2, 3])].pivot_table(index="region", columns="bhk", values="price_lakh", aggfunc="median")
                facts_of = {}
                for name in picked:
                    x = all_areas.loc[name]
                    facts_of[name] = {
                        "Area type": x["use"], "Home rate per sq ft": amount(x["rate"]) if x["rate"] == x["rate"] else "Not found yet",
                        **{f"Usual {n} BHK price": rupees(usual.loc[name, n]) if name in usual.index and n in usual.columns and usual.loc[name, n] == usual.loc[name, n] else "Not found yet" for n in (1, 2, 3)},
                        "Office rent a month": f"{amount(x['rent_low'])} to {amount(x['rent_high'])}" if x["rent"] == x["rent"] else "Not found yet",
                        "Homes being built": ", ".join(building_now.loc[(building_now["region"] == name) & (building_now["status"] != pj.READY), "name"].head(3)) or "None in our list",
                        "Metro and roads": ", ".join(p["name"].split(":")[0] for p in g.nearby(name)[:3]) or "None in our list"}
                st.table(pd.DataFrame(facts_of))

    st.markdown("**All areas**")
    order = chosen_areas.sort_values(column, ascending=False, na_position="last")
    st.dataframe(pd.DataFrame({
        "Area": order.index, "Part of the city": order["zone"], "Area type": order["use"],
        "Home rate per sq ft": order["rate"].map(lambda x: amount(x) if x == x else "Not found yet"), "Registered deals per sq ft": order["registered"].map(lambda x: amount(x) if x == x else "Not found yet"), "Based on": order["basis"],
        "Office rent per sq ft a month": [f"{amount(x)} to {amount(y)}" if x == x else "Not found yet" for x, y in zip(order["rent_low"], order["rent_high"])],
        "Rate source": order["home_source"].where(order["basis"].isin([ar.PUBLISHED, ar.DEALS, ar.AROUND])), "Rent source": order["rent_source"]}),
        hide_index=True, width="stretch", height=460, column_config={"Rate source": st.column_config.LinkColumn(display_text="Open"), "Rent source": st.column_config.LinkColumn(display_text="Open")})
    st.caption("Home rates are 2026 asking rates. “Published average” is the middle of what property sites say for the area. Some sites do not say if it is carpet area. "
               "“Building prices” is the middle of 3 or more buildings in the app, used where no site gives a rate. "
               "“Registered deals” is the average of real sales, used where no site gives an asking rate, and it is usually lower. “Larger area around it” borrows the rate of the area that a small place belongs to. “Estimate” is worked out from old listings, so trust it least. Area type is a general label.")
