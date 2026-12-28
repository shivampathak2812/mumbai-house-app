"""One line for each home type of each building. The app and the Excel file both use it."""
import pandas as pd

from src.pricing import live
from src.pricing import model as m


def summary(found, listed, people, usual=None):
    """One line for each home type of each building: size, price, and how sure it is."""
    names = {"builder": "Builder's own website", "deal": "Registered deal", "person": "Price entered in the app", "list": "2026 price list", "middle": "Middle of website prices"}
    area_rate = listed.groupby("region")["rate"].median()
    usual = usual or listed["rate"].median()
    places = {(live._words(a), b): (a, b) for a, b in list(zip(listed["locality"], listed["region"])) + list(zip(found["building"], found["region"]))
              if not str(a).startswith("Area average")}
    by_place = {k: g for k, g in found.groupby([found["building"].map(live._words), "region"])} if len(found) else {}
    rows = []
    for (word, region), (name, _) in places.items():
        part, key = by_place.get((word, region)), m.clean_name(pd.Series([name]))[0] + "|" + region
        own = listed[listed["building"] == key]
        kinds = set(own["bhk"]) | (set(part["bhk"].dropna()) if part is not None else set())
        memo = {}
        homes = {bhk: live.carpet_sizes(part, listed, key, bhk, memo) for bhk in sorted(kinds)}
        some_sure = any(sizes and not rough for sizes, rough in homes.values())
        for bhk, (sizes, rough) in homes.items():
            if rough and some_sure and (part is None or (part["bhk"].eq(bhk) & part["price_lakh"].notna()).sum() < 3):       # a stray number from another building, for example a 1 BHK where only 3 BHK exist
                continue
            for size in sizes[:2]:
                x = live.answer_for(name, region, key, bhk, size, True, area_rate.get(region, usual), part, listed, people)
                if x:
                    rows.append({"Building": name, "Area": region, "BHK": bhk, "Carpet size (sq ft)": size, "Size is": "Estimate" if rough else "From websites",
                                 "Price (₹ lakh)": x["price"], "Low (₹ lakh)": x["low"], "High (₹ lakh)": x["high"], "Rate (₹ per sq ft)": x["rate"],
                                 "Price from": names[x["lead"]], "Match": x["level"], "Websites that agree": x["sites"], "Websites read": x["used"]["site"].nunique()})
    return pd.DataFrame(rows).sort_values(["Area", "Building", "BHK"]) if rows else pd.DataFrame()
