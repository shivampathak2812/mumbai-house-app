"""Prices from the builder's OWN website. They lead every other price in the app.

data/builder_pages.csv lists the official price pages. data/builder_prices.csv keeps what was read from them.
Builders print a starting price for each plan, such as "3 Bed ₹ 1.55 Cr+", usually without the size.
"""
import json
import re
import urllib.request
from datetime import date, timedelta
from urllib.parse import urlparse

import numpy as np
import pandas as pd

from src.paths import DATA

PAGES, PRICES = DATA / "builder_pages.csv", DATA / "builder_prices.csv"
COLUMNS = ["checked_on", "building", "area", "builder", "plan", "bhk", "price_lakh", "url"]
KEEP_DAYS = 30
# Only sites that belong to the builder. Many look-alike sites are run by brokers.
SITES = ["lodhagroup.com", "hiranandani.com", "hiranandanicommunities.com", "houseofhiranandani.com", "godrejproperties.com", "oberoirealty.com",
         "rustomjee.com", "runwal.com", "piramalrealty.com", "kalpataru.com", "lntrealty.com", "mahindralifespaces.com", "tatahousing.com",
         "adanirealty.com", "dostirealty.com", "thewadhwagroup.com", "krahejacorphomes.com", "sunteckindia.com", "marathonrealty.com"]
BRANDS = ["lodha", "casa ", "palava", "hiranandani", "godrej", "oberoi", "rustomjee", "runwal", "piramal", "kalpataru", "l&t", "mahindra", "tata ", "adani",
          "dosti", "wadhwa", "raheja", "sunteck", "marathon"]
PLAN = re.compile(r"(\d(?:\.5)?)\s*(?:bhk|beds?|bedrooms?)\b([^₹\d]{0,70}?)(?:₹|rs\.?)\s*(\d[\d,]*(?:\.\d+)?)\s*(crores?|cr|lakhs?|lacs?|l)\b", re.I)


def is_official(url):
    host = urlparse(url).netloc.lower()
    return any(host == site or host.endswith("." + site) for site in SITES)


def is_big_builder(name):
    """Worth a search on the builders' own sites?"""
    return any(word in str(name).lower() for word in BRANDS)


def names_in(region):
    """Buildings with an official price page in this area, for the drop-down list."""
    table = pages()
    return set(table.loc[table["area"].map(lambda a: a != "" and _same_area(a, region)), "building"])


def _key(name):
    words = re.sub(r"[^a-z0-9]+", " ", str(name).lower()).split()
    return " ".join(w.rstrip("s") for w in words if w not in ("lodha", "by", "the", "palava", "codename", "at"))


def _same_area(a, b):
    """'Andheri' on the builder's site is Andheri East or West in the app. An empty area fits any, for names used only once."""
    a, b = a.lower(), b.lower()
    return not a or a == b or a.startswith(b + " ") or b.startswith(a + " ")


def read_text(text):
    """All (plan name, bhk, price in lakh) on a builder's page. 'with study' counts as half a room."""
    text = re.sub(r"[ \t\r\n|*•#]+", " ", text)
    text = re.split(r"similar (?:projects|propert)|other projects|you may also|explore more|more projects|nearby projects", text, flags=re.I)[0]
    rows = []
    for f in PLAN.finditer(text):
        if re.search(r"[&,/-]\s*$", text[max(0, f.start() - 3):f.start()]):
            continue                      # "2 & 3 BHK from ₹..." does not say which one costs this
        price = float(f[3].replace(",", "")) * (100 if f[4].lower().startswith("c") else 1)
        if 10 <= price <= 20000:
            bhk = float(f[1]) + (0.5 if "study" in f[2].lower() and "." not in f[1] else 0)
            rows.append((text[f.start():f.start(3)].rstrip("₹ .:-RrSs")[:60].strip(), bhk, price))
    return list(dict.fromkeys(rows))


def pages():
    return pd.read_csv(PAGES, encoding="utf-8-sig", keep_default_na=False)


def load():
    return pd.read_csv(PRICES, encoding="utf-8-sig", keep_default_na=False) if PRICES.exists() else pd.DataFrame(columns=COLUMNS)


def _pick(table, building, region):
    return table[(table["building"].map(_key) == _key(building)) & table["area"].map(lambda a: _same_area(str(a), region))]


def page_of(building, region):
    found = _pick(pages(), building, region)
    return None if found.empty else found.iloc[0]


def saved(building, region, fresh_only=False):
    rows = _pick(load(), building, region)
    return rows[rows["checked_on"] >= (date.today() - timedelta(days=KEEP_DAYS)).isoformat()] if fresh_only else rows


def store(new):
    """Replace the old prices of the same page. An empty read never deletes a saved price."""
    if len(new):
        old = load()
        pd.concat([x for x in (old[~old["url"].isin(new["url"])], new) if len(x)], ignore_index=True)[COLUMNS].to_csv(PRICES, index=False, encoding="utf-8-sig")


def fetch(wanted, key):
    """Read up to 20 official price pages through Tavily (1 credit for 5 pages). `wanted` is rows of builder_pages.csv."""
    body = json.dumps({"urls": wanted["price_page"].tolist()[:20], "extract_depth": "basic", "format": "markdown"}).encode()
    request = urllib.request.Request("https://api.tavily.com/extract", body, {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(request, timeout=60) as answer:
        found = {r["url"].rstrip("/"): r.get("raw_content") or "" for r in json.load(answer)["results"]}
    rows = []
    for page in wanted.itertuples():
        for plan, bhk, price in read_text(found.get(page.price_page.rstrip("/"), "")):
            rows.append([date.today().isoformat(), page.building, page.area, page.builder, plan, bhk, price, page.price_page])
    return pd.DataFrame(rows, columns=COLUMNS)


def refresh(building, region, key):
    """Read this building's official page again if the saved price is over 30 days old. Trouble here never stops the app."""
    page = page_of(building, region)
    if page is None or not key or len(saved(building, region, fresh_only=True)):
        return
    try:
        store(fetch(pd.DataFrame([page]), key))
    except (OSError, ValueError, KeyError):
        pass


def choose(rows, bhk, area, rate, sizes):
    """The builder's price for this home, or None.

    A builder can have two plans with the same BHK, so take the one that fits this size best.
    `rate` is the usual rate per sq ft here. `sizes` are the known carpet sizes of this BHK in the building.
    """
    rows = rows[(rows["bhk"] - bhk).abs() < 0.3]
    if rows.empty:
        return None
    gap = np.abs(np.log(rows["price_lakh"].to_numpy(float) * 1e5 / area / rate))
    best = rows.iloc[int(gap.argmin())]
    listed = float(best["price_lakh"])
    price, size = listed, None
    sizes = [s for s in sizes if s and s == s]
    if sizes:
        size = min(sizes, key=lambda s: abs(np.log(listed * 1e5 / s / rate)))
        if abs(area / size - 1) > 0.04 and abs(np.log(area / size)) < 0.5:
            price = listed * area / size      # another size than the one the builder quotes
    return {"price": price, "listed": listed, "plan": best["plan"], "url": best["url"], "checked_on": best["checked_on"], "size": size}
