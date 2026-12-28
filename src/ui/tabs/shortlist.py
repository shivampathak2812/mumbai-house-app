"""Tab 4, Shortlist: what a budget can buy."""
import pandas as pd
import streamlit as st

from src.places import areas as ar
from src.places import guide as g
from src.ui.common import amount, in_lakh, on_phone, plain


def new_budget_unit():
    """Crore or lakh is only another way to write the same budget, so the amount in the box changes with it."""
    budget = st.session_state.get("last_budget", 300.0)
    st.session_state["budget_Lakh"], st.session_state["budget_Crore"] = float(round(budget)), round(budget / 100, 2)


def render(d):
    all_areas, for_sale = d.all_areas, d.for_sale

    st.subheader("What can your budget buy?")
    c0, c1, c2, _ = st.columns([2, 4, 4, 3], vertical_alignment="top")
    unit = c0.segmented_control("Show prices in", ["Crore", "Lakh"], default="Crore", required=True, key="budget_unit", on_change=new_budget_unit)
    in_crore = unit == "Crore"
    st.session_state.setdefault(f"budget_{unit}", 3.0 if in_crore else 300.0)
    typed = c1.number_input(f"Budget (₹ {unit.lower()})", min_value=0.1 if in_crore else 1.0, max_value=100000.0, value=None, step=0.5 if in_crore else 10.0, format="%.2f" if in_crore else "%.0f",
                            key=f"budget_{unit}", help="For 9 crore, type 9. For 85 lakh, type 0.85." if in_crore else "For 85 lakh, type 85. For 9 crore, type 900.")
    empty = typed is None                         # an emptied box keeps the last budget until a new one is typed
    budget = st.session_state.get("last_budget", 300.0) if empty else in_lakh(typed) if in_crore else typed
    st.session_state["last_budget"] = budget
    price = lambda lakh: f"₹{lakh / 100:,.2f} Cr" if in_crore else f"{amount(lakh)} lakh"
    size = c2.selectbox("Home size", ["Any size", ar.RK, 1, 2, 3, 4], format_func=lambda n: n if n == "Any size" else ar.size_name(n))
    c1.caption(f"₹{budget / 100:,.2f} crore = {amount(budget)} lakh" + (". Type a new budget and press Enter." if empty else ""))
    found_areas = ar.for_budget(for_sale, all_areas, budget, None if size == "Any size" else size)
    for bhk_size, lines in found_areas.items():
        st.markdown(f"**{ar.size_name(bhk_size)} homes for {price(budget)}**")
        rows = [{
            "Area": x["area"], "Side of the city": x["zone"], f"Usual {ar.size_name(bhk_size)} price": price(x["usual"]),
            "Buildings near your budget": "; ".join(f"{plain(h.locality)} ({price(h.price_lakh)})" for h in x["homes"].head(3 if budget >= 45 else 5).itertuples()) or "No building price saved yet",
            "Metro and roads open": ", ".join([p["name"].split(":")[0] for p in g.nearby(x["area"]) if p["status"] in (g.OPEN, g.PART)][:2]) or "None listed"} for x in lines]
        if on_phone():                    # five columns do not fit there, so each area gets its own card
            for row in rows:
                area, side, usual, homes, roads = row.values()
                with st.container(border=True):
                    st.markdown(f"**{area}** :gray[{side}]  \nUsual price **{usual}**  \n{homes}" + (f"  \n:gray[Open: {roads}]" if roads != "None listed" else ""))
        else:
            st.table(pd.DataFrame(rows).set_index("Area"))
    if any(x["enough"] for lines in found_areas.values() for x in lines):
        st.caption("Where the usual price is well below your budget, the budget is more than enough for that area.")
    if not found_areas:
        wanted = for_sale if size == "Any size" else for_sale[for_sale["bhk"] == size]
        least = wanted.loc[wanted["price_lakh"].idxmin()]
        st.info(f"No {'home' if size == 'Any size' else ar.size_name(size)} is known at this budget. The cheapest one we found is a {ar.size_name(least['bhk'])} in "
                f"{plain(least['locality'])}, {least['region']}, from about {price(least['price_lakh'])}.", icon=":material/info:")
    st.caption("The costliest areas your budget can reach come first. The usual price uses 2026 asking prices, before taxes, and the area's rate where few buildings are known. "
               "Below about 35 lakh many are starting prices for small homes far from the city, so confirm the price and the MahaRERA registration first. This is a starting point, not financial advice.")
