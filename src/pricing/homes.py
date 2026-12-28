"""The price of every known home type of every building, worked out the same way as on the first page.

Working all of them out takes a while, so the answers are kept in data/home_prices.csv. Only buildings whose prices changed are worked out again.
"""
import zlib

import numpy as np
import pandas as pd

from src.places import areas as ar
from src.pricing import model as m
from src.pricing import summary as sm
from src.paths import DATA

FILE = DATA / "home_prices.csv"
RULES = "3"                      # change this when the price rules change, so that everything is worked out again
COLUMNS = ["stamp", "region", "building", "locality", "bhk", "area", "price_lakh", "rate", "match", "size_is"]


def _marks(rows, name, columns):
    """One number for each building that changes when any of its prices change."""
    if rows.empty:
        return pd.Series(dtype="int64")
    text = pd.Series([zlib.crc32("|".join(map(str, x)).encode()) for x in rows[columns].itertuples(index=False, name=None)], index=rows.index)
    return text.groupby([rows[name].rename("building"), rows["region"]]).sum()


def table(found, listed, people):
    """found: prices from websites, listed: the 2026 price list, people: prices entered in the app."""
    found = found[found["kind"] != "none"].copy()
    found["key"] = m.clean_name(found["building"]) + "|" + found["region"] if len(found) else ""
    listed = listed[~listed["locality"].str.startswith("Area average")]
    people = people[(people["locality"] != "") & (people["source"] != "My own guess")] if len(people) else people
    marks = [_marks(found, "key", ["kind", "sale", "bhk", "area", "area_type", "price_lakh", "rate", "page_date", "site"]),
             _marks(listed, "building", ["bhk", "area", "price_lakh"]), _marks(people, "building", ["bhk", "area", "price_lakh", "source"]) if len(people) else pd.Series(dtype="int64")]
    stamp = pd.concat([x for x in marks if len(x)], axis=1).fillna(0).astype("int64").astype(str).agg("-".join, axis=1) + "-" + RULES
    saved = pd.read_csv(FILE, encoding="utf-8-sig", dtype={"stamp": str}) if FILE.exists() else pd.DataFrame(columns=COLUMNS)
    same = saved.loc[np.array([stamp.get((b, r)) == s for b, r, s in zip(saved["building"], saved["region"], saved["stamp"])], dtype=bool)]
    done = set(zip(same["building"], same["region"]))
    todo = [place for place in stamp.index if place not in done]
    if not todo:
        return _good(same)
    usual, fresh = ar.base()["home_rate"], []
    seen = pd.concat([listed.groupby("region")["rate"].median().rename("a"), found.groupby("region")["rate"].median().rename("b")], axis=1)      # areas without a published rate
    for building, region in todo:
        rate = usual.get(region, np.nan)
        rate = rate if rate == rate else seen.loc[region].dropna().iloc[0] if region in seen.index and seen.loc[region].notna().any() else listed["rate"].median()
        own = people[(people["building"] == building) & (people["region"] == region)] if len(people) else people
        lines = sm.summary(found[(found["key"] == building) & (found["region"] == region)].drop(columns="key"), listed[(listed["building"] == building) & (listed["region"] == region)], own, usual=float(rate))
        if lines.empty:           # nothing usable: remember that, too
            fresh.append({"stamp": stamp[(building, region)], "region": region, "building": building})
        for x in lines.itertuples(index=False) if len(lines) else []:
            fresh.append(dict(zip(COLUMNS, [stamp[(building, region)], region, building, x[0], x[2], x[3], x[5], x[8], x[10], x[4]])))
    out = pd.concat([x for x in (same, pd.DataFrame(fresh, columns=COLUMNS)) if len(x)], ignore_index=True)
    try:
        out.to_csv(FILE, index=False, encoding="utf-8-sig")
    except OSError:               # open in Excel, for example: the app still works
        pass
    return _good(out)


def _good(rows):
    """One line for each BHK of a building. A price with little behind it and a guessed size is left out."""
    rows = rows[rows["price_lakh"].notna() & ~((rows["match"] == "Weak") & (rows["size_is"] == "Estimate"))]
    rows = rows.drop_duplicates(["region", "building", "bhk"]).drop(columns="stamp")
    usual = rows.groupby("region")["rate"].transform("median").where(rows.groupby("region")["rate"].transform("size") >= 4)
    return rows[~(rows["rate"] < usual * 0.45)].reset_index(drop=True)      # less than half the rate of its own area is a mistake on a page
