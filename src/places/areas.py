"""Every area of Mumbai and nearby in one table: homes, offices, and how much a redeveloped home gains."""
import numpy as np
import pandas as pd
import streamlit as st

from src.paths import DATA

FILE, MARKET = DATA / "area_rates.csv", DATA / "market_rates.csv"
HOMES, MIXED, OFFICES = "Mainly homes", "Homes and offices", "Mainly commercial"
FROM_BUILDINGS, PUBLISHED, FEW, GUESS, NONE = "Building prices", "Published average", "Only 1 or 2 buildings", "Estimate", "Not found yet"
DEALS, AROUND = "Registered deals", "Larger area around it"      # used where no site gives an asking rate
CARPET_SITE = "99acres.com"        # the one site that always says its rate is for carpet area, so it counts twice
# New homes cost this much more than resale homes. 1 Finance Magazine and CRE Matrix, 2025 data, published March 2026.
NEW_OVER_OLD = {"South Mumbai": 46, "Western suburbs": 44, "Eastern suburbs": 30, "Central Mumbai": 8, "Thane": 8}
USUAL_GAIN = 40
LOW_COST, RK = DATA / "budget_homes.csv", 0.5      # a 1 RK is one room and a kitchen


@st.cache_data
def base():
    return pd.read_csv(FILE, encoding="utf-8-sig").set_index("area")


def part_of(area):
    """The larger area that a small area belongs to, or "". Property sites list most of its buildings under the larger name."""
    name = base()["part_of"].get(area, "")
    return name if isinstance(name, str) else ""


def zone_of(area):
    return base()["zone"].get(area, "")


def market(own):
    """The middle of the rates that property sites publish for each area, with their range and the rate of registered deals.

    A few costly buildings can make an area look dearer than it is, so the app's own buildings are only one vote, and only when there are 5 or more.
    """
    rows = pd.read_csv(MARKET, encoding="utf-8-sig")
    asking, deals = rows[rows["kind"] == "asking"], rows[rows["kind"] == "registered"].set_index("area")
    out = {}
    for area, part in asking.groupby("area"):
        votes = part["rate"].tolist() + part.loc[part["site"] == CARPET_SITE, "rate"].tolist()
        if own["buildings"].get(area, 0) >= 5:
            votes.append(own["rate"][area])
        low, high = (part["rate"].min(), part["rate"].max()) if len(part) > 1 else (part["low"].iloc[0], part["high"].iloc[0])
        middle = float(np.median(votes))
        best = part.sort_values("site", key=lambda s: s != CARPET_SITE).iloc[0]
        deal = deals["rate"].get(area, np.nan)
        out[area] = {"rate": min(max(middle, low), high) if low == low else middle, "low": low, "high": high, "sites": len(part), "link": best["source_url"],
                     "registered": deal if deal <= part["rate"].max() * 1.05 else np.nan}      # deals of only a few new towers can lie above every asking rate
    return pd.DataFrame.from_dict(out, orient="index")


def new_and_resale(found, rows):
    """The usual new and resale rate of an area. Left out with few buildings, or when a rate does not fit what property sites publish."""
    prices = found[(found["kind"] == "price") & found["rate"].notna()]
    each = prices.groupby(["region", "building", "sale"])["rate"].median().groupby(["region", "sale"]).agg(["median", "size"]).unstack()
    rate, count = each["median"].reindex(rows.index), each["size"].reindex(rows.index)
    fits = rate.ge(rows["low"] * 0.95, axis=0) & rate.le(rows["high"] * 1.05, axis=0)
    good = (count >= 4).all(axis=1) & fits.all(axis=1)
    return rate[["new", "resale"]].where(good)


@st.cache_data(show_spinner=False)
def table(now, web, old, found):
    """One line for each area. `now` has 2026 building prices, `web` the published averages, `old` the undated listings, `found` the prices from websites."""
    rows = base().copy()
    own = now.groupby("region").agg(buildings=("building", "nunique"), rate=("rate", "median"))
    average = web[web["locality"].str.startswith("Area average")].groupby("region")["rate"].median()
    rows["buildings"] = own["buildings"].reindex(rows.index).fillna(0).astype(int)
    sites = market(own).reindex(rows.index)
    published = sites["rate"].fillna(average.reindex(rows.index)).fillna(rows["home_rate"])
    link = web[web["locality"].str.startswith("Area average")].groupby("region")["source_url"].first().reindex(rows.index)
    rows["home_source"] = sites["link"].fillna(link).fillna(rows["home_source"])
    rows[["low", "high", "registered", "sites"]] = sites[["low", "high", "registered", "sites"]]
    rows[["new", "resale"]] = new_and_resale(found, rows)
    mine = own["rate"].reindex(rows.index)
    past = old.groupby("region")["rate"].agg(["median", "size"])
    past = past.loc[past["size"] >= 15, "median"].reindex(rows.index)
    rate = published.fillna(mine.where(rows["buildings"] >= 3))
    lift = (rate / past).groupby(rows["zone"]).transform("median").fillna((rate / past).median())      # how far old listings are below 2026 on this side of the city
    guess = past * lift
    rows["rate"] = rate.fillna(mine).fillna(guess)
    rows["basis"] = np.select([published.notna(), rows["buildings"] >= 3, mine.notna(), guess.notna()], [PUBLISHED, FROM_BUILDINGS, FEW, GUESS], NONE)
    paid = pd.read_csv(MARKET, encoding="utf-8-sig").query("kind == 'registered'").set_index("area")
    around = rows["part_of"].map(rows["rate"])
    for basis, value, link in ((DEALS, paid["rate"].reindex(rows.index), paid["source_url"].reindex(rows.index)), (AROUND, around, rows["part_of"].map(rows["home_source"]))):
        gap = rows["rate"].isna() & value.notna()
        rows.loc[gap, "rate"], rows.loc[gap, "basis"], rows.loc[gap, "home_source"] = value[gap], basis, link[gap]
    rows["rent"] = (rows["rent_low"] + rows["rent_high"]) / 2
    return rows


def size_name(bhk):
    return "1 RK" if bhk == RK else f"{bhk:g} BHK"


def with_low_cost(now):
    """The building prices plus low-cost homes far from the city, whose starting prices were read from property websites."""
    low = pd.read_csv(LOW_COST, encoding="utf-8-sig")
    low = low.assign(building=low["locality"].str.lower() + "|" + low["region"], rate=low["price_lakh"] * 1e5 / low["area"])
    now = now[(now["bhk"] >= 1) | (now["area"] <= 420)]              # a 1 RK is small: a bigger one is a mistake on a page
    now = now.assign(bhk=now["bhk"].astype(float).replace(0.0, RK))
    return pd.concat([now, low], ignore_index=True)


def usual_prices(now, areas):
    """The usual price in lakh of a 1, 2, 3 and 4 BHK in each area. With few buildings, the area's own rate and the usual size carry more weight."""
    sizes = now.groupby("bhk")["area"].median()
    part = now.groupby(["region", "bhk"])["price_lakh"].agg(["median", "size"])
    out = {}
    for bhk in (RK, 1, 2, 3, 4):
        if bhk == RK and not (now["bhk"] == RK).any():
            continue
        seen = part.xs(bhk, level="bhk").reindex(areas.index) if bhk in part.index.get_level_values("bhk") else pd.DataFrame(index=areas.index, columns=["median", "size"], dtype=float)
        from_rate = areas["rate"] * sizes.get(bhk, 350 * bhk) / 1e5
        weight = seen["size"].fillna(0) / (seen["size"].fillna(0) + 2)
        blend = np.exp(weight * np.log(seen["median"].astype(float).fillna(1)) + (1 - weight) * np.log(from_rate.astype(float)))
        out[bhk] = blend.fillna(seen["median"])
    return pd.DataFrame(out)


def for_budget(now, areas, budget, bhk=None, most=6):
    """Areas where the usual home costs about this much (lakh), the costliest area first. {bhk: lines}, each area once."""
    usual, taken, out = usual_prices(now, areas), set(), {}
    normal = pd.Series([usual[b].get(a, np.nan) if b in usual else np.nan for a, b in zip(now["region"], now["bhk"])], index=now.index)
    odd = now["price_lakh"] < normal * 0.5             # half the usual price of its area: more likely a mistake than a bargain

    def lines_for(size, prices, enough=False):
        homes = now[(now["bhk"] == size) & now["price_lakh"].between(0 if enough else budget * 0.6, budget * 1.05) & ~odd]
        lines = []
        for area, price in prices.items():
            here = homes[homes["region"] == area]
            here = here.loc[(here["price_lakh"] / budget - 1).abs().sort_values().index]
            lines.append({"area": area, "zone": areas["zone"].get(area, ""), "usual": price, "homes": here, "enough": enough})
        key = (lambda x: -x["usual"]) if enough else (lambda x: (len(x["homes"]) == 0, -areas["rate"].get(x["area"], 0)))      # areas with a building to show first
        return sorted(lines, key=key)

    for size in [bhk] if bhk else [3, 2, 4, 1] if budget >= 200 else [2, 1, 3] if budget >= 45 else [1, RK, 2]:
        price = usual[size].dropna()
        fits = price.between(budget * 0.75, budget * 1.08)
        sold = price.index.isin(now.loc[(now["bhk"] == size) & ~odd & now["price_lakh"].between(budget * 0.6, budget * 1.05), "region"])
        if budget < 75:                   # few homes cost this little, so one real building is enough to show an area
            fits |= sold
        if size == RK:                    # without a building, a 1 RK in an area is only a guess
            fits &= sold
        lines = lines_for(size, price[fits & ~price.index.isin(taken)])[:most]
        if bhk and len(lines) < most:                 # the budget is above most areas: add the costliest ones it covers
            rest = (price < budget * 0.75) & ~price.index.isin([x["area"] for x in lines]) & (sold | (size != RK))
            lines += lines_for(size, price[rest], enough=True)[:most - len(lines)]
        if lines:
            out[size] = lines
            taken |= {x["area"] for x in lines if budget >= 75 or len(x["homes"])}      # a small budget may have a building in a smaller size there
    if not out and budget > 1000:
        price = usual[4].dropna()
        lines = lines_for(4, price[price < budget], enough=True)[:most]
        out = {4: lines} if lines else {}
    return out
