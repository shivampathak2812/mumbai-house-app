"""Real prices given by people: save them to a CSV and learn from them.

The main model learned from old listings. Adding one new row to 43,769 old rows would change almost nothing,
so real prices train a small second layer instead. It learns how far real prices are from the model:
first for the whole market, then for the area, then for the building. Each new price updates it at once.
"""
import csv
import uuid
from datetime import datetime

import numpy as np
import pandas as pd

from src.pricing import model as m
from src.paths import DATA

FILE = DATA / "user_prices.csv"
WEB_FILE = DATA / "web_prices.csv"      # 2026 project prices from property sites
COLUMNS = ["id", "saved_on", "region", "locality", "bhk", "type", "area", "status", "age",
           "price_lakh", "source", "model_price_lakh"]
# How much each kind of price counts while learning
TRUST = {"Actual deal (registered)": 1.0, "Broker or builder quote": 0.6, "Online listing": 0.5, "My own guess": 0.2}
WEB_TRUST = 0.5
# Higher number = more prices needed before the layer moves
CAUTION = {"market": 5, "region": 0.5, "building": 0.5}


def load():
    if not FILE.exists():
        return pd.DataFrame(columns=COLUMNS + ["building", "gap", "weight"])
    df = pd.read_csv(FILE, dtype={"id": str, "locality": str}, keep_default_na=False, encoding="utf-8-sig")
    for col in ("bhk", "area", "price_lakh", "model_price_lakh"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df[(df["price_lakh"] > 0) & (df["model_price_lakh"] > 0) & (df["area"] > 0)].reset_index(drop=True)
    return _prepare(df, df["source"].map(TRUST).fillna(0.2))


def _prepare(df, weight):
    df["building"] = m.clean_name(df["locality"].astype(str)) + "|" + df["region"]
    df.loc[df["locality"] == "", "building"] = ""
    df["gap"] = np.log(df["price_lakh"] / df["model_price_lakh"])
    df["weight"] = weight
    return df


def load_web(price_model):
    """Prices collected from property websites, with the listings model's own estimate beside each one."""
    df = pd.read_csv(WEB_FILE, encoding="utf-8-sig")
    df["building"] = m.clean_name(df["locality"]) + "|" + df["region"]
    df["model_price_lakh"] = price_model.predict(df)
    df["rate"] = df["price_lakh"] * 1e5 / df["area"]
    return _prepare(df, WEB_TRUST)


def check(price, model_price):
    """Return a message when the price looks like a typing mistake."""
    ratio = price / model_price
    if ratio > 6 or ratio < 1 / 6:
        return "This is very far from the estimate. Check the amount: type crore, so 85 lakh is 0.85."
    return ""


def save(home, price, source, model_price):
    new_file = not FILE.exists()
    name = " ".join(str(home["locality"]).split())[:80].lstrip("=+-@")      # keep Excel from reading it as a formula
    row = [uuid.uuid4().hex[:8], datetime.now().strftime("%Y-%m-%d %H:%M"), home["region"], name, home["bhk"], home["type"],
           home["area"], home["status"], home["age"], round(price, 2), source, round(model_price, 2)]
    FILE.parent.mkdir(exist_ok=True)
    with FILE.open("a", newline="", encoding="utf-8-sig" if new_file else "utf-8") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(COLUMNS)
        writer.writerow(row)


def remove(entry_id):
    rows = pd.read_csv(FILE, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    rows[rows["id"] != entry_id].to_csv(FILE, index=False, encoding="utf-8-sig")


def _shrunk(rows, base, caution, group=None):
    """Weighted average gap beyond `base`, pulled towards zero when there are few prices.

    With `group`, many prices from one place count at most as one full vote. So five deals
    in one building cannot move the whole city.
    """
    if rows.empty:
        return 0.0
    weight, gap = rows["weight"], rows["gap"] - base
    if group:
        total = weight.groupby(rows[group]).transform("sum")
        weight = weight / total.clip(lower=1)
    return float((weight * gap).sum() / (weight.sum() + caution))


def multiplier(prices, region, building=""):
    """What to multiply the model price by, after learning from real prices."""
    if prices.empty:
        return 1.0
    prices = prices.assign(place=prices["building"].where(prices["building"] != "", prices["region"]))
    total = _shrunk(prices, 0.0, CAUTION["market"], "region")
    total += _shrunk(prices[prices["region"] == region], total, CAUTION["region"], "place")
    if building:
        total += _shrunk(prices[prices["building"] == building], total, CAUTION["building"])
    return float(np.exp(total))


def hidden_test(prices):
    """Fair test: hide one whole project at a time, learn from the rest, then predict the hidden one.

    Returns each real price divided by the prediction, before and after learning.
    """
    key = prices["building"].where(prices["building"] != "", prices["region"])
    before, after = [], []
    for name in key.unique():
        hidden = prices[key == name]
        factor = multiplier(prices[key != name], hidden["region"].iloc[0])
        ratio = hidden["price_lakh"] / hidden["model_price_lakh"]
        before.extend(ratio)
        after.extend(ratio / factor)
    return np.array(before), np.array(after)


def middle_error(ratio):
    return float(np.median(np.abs(1 / ratio - 1)) * 100)


def with_lessons(rows, price_model):
    """Prices found live, one per building, ready for the learning layer."""
    if rows.empty:
        return rows
    rows = rows.assign(building=m.clean_name(rows["locality"]) + "|" + rows["region"])
    rows["model_price_lakh"] = price_model.predict(rows)
    return _prepare(rows, WEB_TRUST)
