"""Live prices for one building: search the web, read the prices, drop the wrong ones, take the middle.

Search runs on Tavily (free key at tavily.com). Only the numbers and the page link are kept, in data/live_prices.csv.
"""
import json
import os
import re
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from functools import lru_cache
from urllib.parse import unquote, urlparse

import numpy as np
import pandas as pd

from src.pricing import builder as bd
from src.places import nearby as nb
from src.paths import DATA, SECRETS

FILE = DATA / "live_prices.csv"
COLUMNS = ["checked_on", "building", "region", "kind", "sale", "bhk", "area", "area_type", "price_lakh",
           "rate", "page_date", "trust", "site", "url"]          # rate is always per sq ft of CARPET area
KEEP_DAYS = 30
TO_CARPET = {"carpet": 1.0, "built-up": 0.85, "super built-up": 0.70, "not said": 0.85, "carpet, assumed": 1.0}      # usual share of carpet area
FILLER = {"chs", "chsl", "ltd", "society", "apartment", "apartments", "building", "co", "op", "housing", "the", "by", "project"}


LISTING_SITES = ["magicbricks.com", "99acres.com", "housing.com", "nobroker.in", "squareyards.com", "commonfloor.com", "makaan.com", "proptiger.com"]


class LiveError(Exception):
    pass


# ---------------------------------------------------------------- search
def search(building, region, key):
    """Project price lists, current listings on the big property sites, and for big builders their own websites. 1 credit each."""
    pages = {}
    for text, only in ((f'{building} {region} Mumbai flat price list BHK carpet area sq ft', []),
                       (f'flats for sale in {building} {region} Mumbai', LISTING_SITES),
                       (f'{building} {region} price BHK', bd.SITES))[:3 if bd.is_big_builder(building) else 2]:
        body = json.dumps({"query": text, "max_results": 5 if only else 10, "country": "india", "include_raw_content": "text", "include_domains": only}).encode()
        request = urllib.request.Request("https://api.tavily.com/search", body,
                                         {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
        try:
            with urllib.request.urlopen(request, timeout=40) as answer:
                found = json.load(answer)["results"]
        except urllib.error.HTTPError as error:
            raise LiveError({401: "The Tavily key is wrong. Check .streamlit/secrets.toml.",
                             429: "Too many searches at once. Wait a minute and try again.",
                             432: "This month's free searches are used up."}.get(error.code, f"The search service gave error {error.code}.")) from None
        except (OSError, ValueError, KeyError):
            raise LiveError("The search service did not answer. Check the internet and try again.") from None
        for page in found:
            pages[page["url"]] = {"url": page["url"], "title": page.get("title") or "",
                                  "text": "\n".join([page.get("content") or "", page.get("raw_content") or ""])[:60000]}
    return list(pages.values())


# ---------------------------------------------------------------- is the page about this building?
def _words(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _name_pattern(building):
    """Match the name in order, allowing one extra word between, a missing plural and joined words."""
    words = [w for w in _words(building).split() if w not in FILLER] or _words(building).split()
    parts = [re.escape(w[:-1]) + "s?" if len(w) > 4 and w.endswith("s") else re.escape(w) + "s?" for w in words]
    return re.compile(r"\b" + r" ?(?:\w+ )?".join(parts) + r"\b")


AROUND = set("in at of for the and near on from by sale rent resale buy new flat flats apartment apartments bhk property properties project projects chs chsl society building tower wing "
             "price prices rate rates list photos mumbai navi thane west east residential details overview page".split())


def names_it(building, region, text):
    """Does this text name the building itself? "Accord" is not "Accord Bindra One", "Unique Accord" or a builder called Accord."""
    words, pattern = _words(text), _name_pattern(building)
    if len(_words(building).split()) > 1:
        return bool(pattern.search(words))
    fits = AROUND | set(_words(region).split())
    for found in pattern.finditer(words):
        before, after = words[:found.start()].split()[-1:], words[found.end():].split()[:1]
        if all(w in fits or w.isdigit() for w in before + after) and before != ["by"]:
            return True
    return False


def _region_table():
    points = nb.area_points()
    names = [(re.sub(r" (east|west)$", "", r.lower()), r) for r in points["region"]]
    extra = {"dombivli": "Dombivali", "kopar khairane": "Koper Khairane", "chandivali": "Powai", "balkum": "Thane West", "kolshet": "Thane West",
             "ghodbunder": "Thane West", "vile parle": "Ville Parle East", "bkc": "Bandra Kurla Complex", "cbd belapur": "Belapur",
             "mahalakshmi": "Mahalaxmi", "borivli": "Borivali East", "kandivli": "Kandivali East", "ambernath": "Ambernath East"}
    return names + list(extra.items()), points.set_index("region")


def areas_named(text, building):
    """Which known areas does a title or link name? The building's own words are ignored."""
    text = " " + _name_pattern(building).sub(" ", _words(text)) + " "
    names, _ = _region_table()
    hits = [(short, region) for short, region in names if f" {short} " in text]
    longest = [h for h in hits if not any(h[0] != other[0] and f" {h[0]} " in f" {other[0]} " for other in hits)]
    return sorted({region for _, region in longest})


def _far(region, others):
    _, points = _region_table()
    if region not in points.index or not others:
        return False
    here = points.loc[region]
    return min(np.hypot((points.loc[o, "lat"] - here["lat"]) * 111, (points.loc[o, "lon"] - here["lon"]) * 105) for o in others) > 6


def nearest_km(region, others):
    """Distance to the closest area that has a 2026 price."""
    _, points = _region_table()
    others = [o for o in others if o in points.index]
    if region in others:
        return 0.0
    if region not in points.index or not others:
        return 999.0
    here = points.loc[region]
    return float(min(np.hypot((points.loc[o, "lat"] - here["lat"]) * 111, (points.loc[o, "lon"] - here["lon"]) * 105) for o in others))


# ---------------------------------------------------------------- read the numbers
NUM = r"(\d[\d,]*(?:\.\d+)?)"
DASH = r"\s*(?:-|–|to)\s*"
UNIT = r"(crores?|crs?|lakhs?|lacs?|lac|l)\b"
PRICE = re.compile(rf"(?:₹|rs\.?|inr)?\s*{NUM}\s*{UNIT[:-2]}?(?:{DASH}(?:₹|rs\.?|inr)?\s*{NUM})?\s*{UNIT}", re.I)
SIZE = re.compile(rf"{NUM}(?:\s*(?:sq\.?\s*ft\.?|sqft)?{DASH}{NUM})?\s*(?:sq\.?\s*(?:ft|feet)|sqft|square feet|ft²)", re.I)
RATE = re.compile(rf"{NUM}\s*(k|l)?\s*(?:/|per)\s*sq", re.I)
BHK = re.compile(r"(\d(?:\.5)?)\s*bhk", re.I)
BHK_LIST = re.compile(r"\d(?:\.5)?\s*(?:bhk)?\s*(?:(?:,|&|/|-|–|\band\b|\bto\b)\s*\d(?:\.5)?\s*(?:bhk)?\s*)+", re.I)      # "2 & 3 BHK" or "1 BHK, 2 BHK": no single home
OTHERS = re.compile(r"similar (?:propert|project|commercial)|comparable project|compare similar|kms? away|popular localit|nearby (?:propert|project)|other projects", re.I)
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


def _n(text):
    return float(text.replace(",", ""))


def _lakh(value, unit):
    return value * (100 if unit.lower().startswith("c") else 1)


def _area_type(text):
    text = text.lower()
    if "carpet" in text:
        return "carpet"
    if re.search(r"super|sale?able", text):
        return "super built-up"
    return "built-up" if re.search(r"built[\s-]*up", text) else ""


def page_date(text):
    found = re.search(r"(?:last updated?|updated on|prices? as on|as on|as of)\s*:?\s*(?:(\d{1,2})\s+)?([a-z]{3})[a-z]*\.?\s*(?:(\d{1,2}),?\s+)?(20\d\d)", text, re.I)
    if not found or found[2].lower() not in MONTHS:
        return None
    return date(int(found[4]), MONTHS.index(found[2].lower()) + 1, 1)


def read_page(page, building, region, today=None):
    """Return (rows, reason). `reason` says why a page gave nothing."""
    today = today or date.today()
    link = unquote(urlparse(page["url"]).path)
    head = page["title"] + " " + link
    pattern = _name_pattern(building)
    text = re.sub(r"[ \t\r\n|*•·]+", " ", page["text"])
    subject = names_it(building, region, page["title"]) or names_it(building, region, link)
    named = areas_named(head, building) or areas_named(text[:400], building)
    named = [a for a in named if not a.startswith("Thane")]            # websites use Thane for the whole district
    if _far(region, named):
        return [], ("elsewhere", named) if subject else ("other", None)
    if not subject:                       # an area page: read only the lines right after the building's name
        loose = re.compile(pattern.pattern.replace(" ", r"[\W_]+"), re.I)
        pieces = [text[f.start():f.start() + 320] for f in loose.finditer(text) if names_it(building, region, text[max(0, f.start() - 25):f.end() + 25])]
        pieces = [re.split(r"#|for sale in .{0,60}?for sale", p, flags=re.I)[0] for p in pieces]
        text = "  ".join(pieces)
        if not text:
            return [], ("other", None)
    if re.search(r"/rent/|for-rent", link):
        return [], ("rent", None)
    updated = page_date(page["text"])
    if len(re.findall(r"\boffices?\b", text, re.I)) > 2 * len(BHK.findall(text)):
        return [], ("office", None)
    age = (today - updated).days if updated else None
    if age is not None and age > 730:
        return [], ("old", None)
    fresh = 0.6 if age is None else 1.0 if age <= 200 else 0.8 if age <= 400 else 0.3      # new prices count more
    site = urlparse(page["url"]).netloc.removeprefix("www.").removeprefix("www1.")
    sale = "resale" if re.search(r"resale|for-sale|/sale/|/property/", link) else "new"
    page_type = _area_type(text) or ("carpet, assumed" if sale == "new" else "not said")      # builders must quote carpet area

    skip = [m.end() for m in OTHERS.finditer(text)]
    loose = re.compile(pattern.pattern.replace(" ", r"[\W_]+"), re.I)

    def someone_else(at):
        before = [s for s in skip if 0 <= at - s < 500]
        return bool(before) and not loose.search(text[before[-1]:at])

    sizes = [(f.start(), f.end(), _n(f[1]), _n(f[2]) if f[2] else None) for f in SIZE.finditer(text)]
    sizes = [s for s in sizes if 150 <= s[2] <= 12000 and (s[3] is None or s[2] < s[3] <= 12000)]
    rates = [(f.start(), _n(f[1]) * {"k": 1e3, "l": 1e5}.get((f[2] or "").lower(), 1)) for f in RATE.finditer(text)]
    rates = [r for r in rates if 2000 <= r[1] <= 300000]
    lists = [f.span() for f in BHK_LIST.finditer(text) if "bhk" in f[0].lower()]
    rooms = [(f.start(), f.end(), float(f[1])) for f in BHK.finditer(text) if not any(a <= f.start() < b for a, b in lists)
             and not re.search(r"\d\s*(?:&|,|/|-|–|and|to)\s*$", text[max(0, f.start() - 6):f.start()], re.I)]
    prices = []
    for f in PRICE.finditer(text):
        after = text[f.end():f.end() + 14].lower()
        around = text[max(0, f.start() - 70):f.end() + 70].lower()
        if re.match(r"\s*(?:/|per|emi|a month)", after) or re.search(r"sold out|brokerage|historical|for rent", around) or someone_else(f.start()):
            continue
        low = _lakh(_n(f[1]), f[2] or f[4])
        high = _lakh(_n(f[3]), f[4]) if f[3] else None
        if 10 <= low <= 20000:
            prices.append((f.start(), f.end(), low, high))

    def neighbours(p):
        """The size just before and just after a price, with no other price between them."""
        before = [s for s in sizes if s[1] <= p[0] and p[0] - s[1] < 160 and not any(s[1] <= q[0] < p[0] for q in prices)]
        after = [s for s in sizes if s[0] >= p[1] and s[0] - p[1] < 160 and not any(p[1] <= q[0] < s[0] for q in prices)]
        return (before[-1] if before else None), (after[0] if after else None)

    pairs = [(p, *neighbours(p)) for p in prices]

    def misfit(side):
        """Does this page write the size before the price (0) or after it (1)? The right order gives steadier rates."""
        both = [((b, a)[side], p) for p, b, a in pairs if (b, a)[side]]
        if not both:
            return 0, 9, 0
        gap = float(np.median([p[0] - s[1] if side == 0 else s[0] - p[1] for s, p in both]))
        return -len(both), round(float(np.std([np.log(p[2] / s[2]) for s, p in both])) if len(both) > 1 else 1.0, 2), gap

    first = 0 if misfit(0) <= misfit(1) else 1

    def room_of(left, right):
        inside = [r for r in rooms if left <= r[0] < right]
        before = [r for r in rooms if r[1] <= left and left - r[1] < 90][-1:]
        after = [r for r in rooms if r[0] >= right and r[0] - right < 90][:1]
        found = inside or (before or after if first == 0 else after or before)
        return found[0][2] if found else np.nan

    rows = []

    def add(kind, bhk, area, area_type, price, rate, trust):
        rows.append({"checked_on": today.isoformat(), "building": building, "region": region, "kind": kind, "sale": sale, "bhk": bhk, "area": area,
                     "area_type": area_type, "price_lakh": price, "rate": rate / TO_CARPET[area_type],
                     "page_date": updated.isoformat()[:7] if updated else "", "trust": round(trust * fresh, 2), "site": site, "url": page["url"]})

    for p, b, a in pairs:
        near_rates = [r for at, r in rates if -40 <= at - p[1] < 90]
        off = lambda s: min((abs(p[2] * 1e5 / s[2] / r - 1) for r in near_rates), default=1)
        agree = sorted((s for s in (b, a) if s and off(s) < 0.04), key=off)
        size = agree[0] if agree else ((b, a)[first] or (a, b)[first])
        if not size:
            continue
        if p[3] and size[3]:
            rate = (p[2] / size[2] + p[3] / size[3]) / 2 * 1e5
        elif p[3] and p[3] > p[2] * 1.15:
            continue                      # a price range for one size tells little
        else:
            rate = p[2] * 1e5 / size[2]
        left, right = min(p[0], size[0]), max(p[1], size[1])
        room = np.nan if size[3] and size[3] > size[2] * 1.7 else room_of(left, right)
        area_type = _area_type(text[size[1]:size[1] + 30]) or _area_type(text[max(0, size[0] - 30):size[0]]) or page_type
        trust = 1.0 if agree or area_type in ("carpet", "built-up", "super built-up") else 0.6
        beside = text[max(0, p[0] - 30):p[1] + 30].lower()
        if re.search(r"onwards|starting|starts (?:at|from)|all[ -]in\b|all[ -]inclusive", beside):
            trust *= 0.6                  # the cheapest flat only, or a price with taxes inside
        add("price", room, size[2], area_type, p[2], rate, trust)

    # sentences that give the building's own average rate
    for at, rate in rates:
        lead = text[max(0, at - 130):at].lower()
        deal = re.search(r"transaction", lead) and re.search(r"avg|average", lead)
        own = re.search(r"current asking price|(?:avg|average)[^₹]{0,25}price is", lead) and loose.search(text[max(0, at - 200):at])
        if (deal or own) and not re.search(r"compared|locality|per sq ft in", lead[-60:]) and not someone_else(at):
            add("registered average" if deal else "average rate", np.nan, np.nan, "not said" if deal and page_type != "carpet" else page_type, np.nan, rate, 1.0 if deal else 0.5)
    if subject:                           # sizes printed without a price still tell how big each home is
        end = min(skip, default=len(text))
        priced = {r["bhk"] for r in rows if r["area"] == r["area"]}
        for bhk, size in _plain_sizes(text[:end]):
            if bhk not in priced:
                add("size", bhk, size, page_type, np.nan, np.nan, 0.0)
    unique = {(r["kind"], r["bhk"], r["area"], r["price_lakh"], round(np.nan_to_num(r["rate"]))): r for r in rows}
    return list(unique.values()), None if rows else ("no price", None)


def _plain_sizes(text):
    """(BHK, size) pairs like "3 BHK: 760 sqft, 780 sqft" and "2, 3 BHK Apartment 560 - 780 Sq.ft" (smallest and largest home)."""
    found, homes = set(), [f for f in re.finditer(r"((?:\d\s*(?:bhk\s*)?(?:,|&|and|/|-|–|to)\s*)*)(\d)\s*bhk", text, re.I)]
    for this, following in zip(homes, homes[1:] + [None]):
        part = text[this.end():min(this.end() + 90, following.start() if following else len(text))]
        if re.search(r"₹|\brs\b|rent", part, re.I):
            continue
        first = re.findall(r"\d", this[1])
        for size in SIZE.finditer(part):
            low, high = _n(size[1]), _n(size[2]) if size[2] else None
            if first and high:
                found |= {(float(first[0]), low), (float(this[2]), high)}
            elif not first:
                found |= {(float(this[2]), x) for x in (low, high) if x}
    return sorted((bhk, size) for bhk, size in found if int(bhk) in USUAL_SIZE and USUAL_SIZE[int(bhk)][0] <= size <= USUAL_SIZE[int(bhk)][1])


def homes_here(found, sure, old):
    """Which BHK does this building have, how many sources were read, and which BHK does only one website name?

    `sure` holds (bhk values, source) from checked lists. `old` is the undated listings file, used only when little else is known.
    A BHK that a single website names, while 4 or more sources were read, is a mistake on that website."""
    named, sites = {}, set()
    if found is not None:
        for bhk, site in found.loc[found["bhk"].notna(), ["bhk", "site"]].itertuples(index=False):
            named.setdefault(float(bhk), set()).add(site)
            sites.add(site)
    checked = set()
    for values, source in sure:
        values = {float(v) for v in values if v == v}
        checked |= values
        sites |= {source} if values else set()
    often = set()                         # 3 dated listings of one BHK are real flats, even when only one website shows them
    if found is not None:
        dated = found[found["bhk"].notna() & found["price_lakh"].notna() & (found["page_date"].fillna("") != "")].drop_duplicates(["bhk", "site", "area", "price_lakh"])
        often = {float(bhk) for (bhk, _), count in dated.groupby(["bhk", "site"]).size().items() if count >= 3}
    homes = checked | often | {bhk for bhk, by in named.items() if len(by) >= 2 or len(sites) < 4}
    if len(sites) < 2:
        homes |= {float(v) for v in old}
    unsure = []
    for bhk in sorted(set(named) - homes):       # believable only when its size is a normal one for that many rooms
        low, high = USUAL_SIZE.get(int(bhk), (0, 0))
        if found.loc[found["bhk"] == bhk, "area"].between(low, high).any():
            unsure.append(bhk)
    return sorted(homes), len(sites), unsure


def suggestions(pages, building):
    """Close names from page titles, for when the typed name is not found."""
    first = _words(building).split()[0]
    names = {re.split(r"[,|:–]| - | in ", p["title"])[0].strip() for p in pages}
    names = {n for n in names if first in _words(n).split() and 1 < len(n.split()) <= 5 and not re.search(r"flat|bhk|sale|propert|rent", n, re.I)}
    return sorted(names)[:5]


# One-word names that many buildings share, so a page about "Jewel Crest" would be taken for "Crest"
TOO_COMMON = set("residency presidency heights arcade samriddhi daffodil akruti burlington mayflower imperial euphoria pride sunshine crest daisy residence serena lords".split())


def too_common(building):
    return _words(building) in TOO_COMMON


def collect(pages, building, region, today=None):
    if too_common(building):
        return pd.DataFrame(columns=COLUMNS), []
    rows, elsewhere = [], set()
    for page in pages:
        found, reason = read_page(page, building, region, today)
        rows += found
        if reason and reason[0] == "elsewhere":
            elsewhere.update(reason[1])
    _keep_official(pages, building, region)
    return pd.DataFrame(rows, columns=COLUMNS), sorted(elsewhere)


def _keep_official(pages, building, region):
    """Save prices that the search found on a builder's own page for this building."""
    rows = []
    for page in pages:
        head = page["title"] + " " + unquote(urlparse(page["url"]).path)
        if bd.is_official(page["url"]) and _name_pattern(building).search(_words(head)) and not _far(region, [a for a in areas_named(head, building) if not a.startswith("Thane")]):
            for plan, bhk, price in bd.read_text(page["text"]):
                rows.append([date.today().isoformat(), building, region, urlparse(page["url"]).netloc.removeprefix("www."), plan, bhk, price, page["url"]])
    bd.store(pd.DataFrame(rows, columns=bd.COLUMNS))


# ---------------------------------------------------------------- one price from many
def middle(values, weights, at=0.5):
    order = np.argsort(values)
    values, weights = np.asarray(values, float)[order], np.asarray(weights, float)[order]
    return float(np.interp(at, (np.cumsum(weights) - weights / 2) / weights.sum(), values))


def estimate(rows, bhk, area, resale, anchor):
    """Middle carpet rate of one building, after removing prices that do not fit. None if nothing is usable.

    `anchor` is the app's own area rate. It only removes impossible numbers.
    """
    result = _estimate(rows, bhk, area, resale, anchor)
    if result and _one_site_decides(rows, bhk, area, anchor, result["rate"]):
        return _estimate(rows, bhk, area, resale, anchor, trust_dates=False)
    return result


def _recent(rows):
    """Which rows carry a date from the last 14 months, and which of those agree with each other."""
    dates = rows["page_date"].astype(str)
    recent = pd.to_datetime(dates.where(dates.str.fullmatch(r"20\d\d-\d\d"), None), format="%Y-%m") >= pd.Timestamp.today() - pd.Timedelta(days=430)
    return recent, recent & (rows["rate"] / rows.loc[recent, "rate"].median()).between(0.75, 1.33)


def _one_site_decides(rows, bhk, area, anchor, rate):
    """True when the dated prices of this home come from one website and most other prices are clearly higher.

    A big township has old and new towers. One website that dates the prices of one tower must not decide for all of it.
    Lower prices do not count: pages without a date often still show an old launch price.
    """
    use = rows[(rows["rate"] > anchor * 0.35) & (rows["rate"] < anchor * 3)]
    recent, agree = _recent(use)
    same_bhk = (use["bhk"] - bhk).abs() <= 0.5
    if agree.sum() < 3 or use.loc[agree & same_bhk, "site"].nunique() >= 2:
        return False
    others = use[~recent].groupby("site")["rate"].median() / rate
    if len(others) >= 3 and (others > 1.1).mean() >= 0.7:
        return True
    flats = use[~recent & same_bhk & use["price_lakh"].notna()].drop_duplicates(["site", "price_lakh", "area"])
    this_size = flats[(flats["area"] * flats["area_type"].map(TO_CARPET).astype(float) / area).between(0.93, 1.07)]
    return any(len(x) >= enough and x["rate"].median() / rate > 1.15 for x, enough in ((this_size, 5), (flats, 10)))      # many flats like this one for sale


def _estimate(rows, bhk, area, resale, anchor, trust_dates=True):
    if rows.empty:
        return None
    use = rows[(rows["rate"] > anchor * 0.35) & (rows["rate"] < anchor * 3)].copy()
    if use.empty:
        return None
    use["w"] = use["trust"].astype(float)
    # Undated project pages often still show the launch price. With 3 or more dated, recent prices, those decide
    recent, agree = _recent(use)
    if agree.sum() >= 3:
        use.loc[recent, "w"] = use.loc[recent, "w"].clip(lower=0.8)
        if trust_dates:
            use.loc[~recent, "w"] *= 0.1
    use.loc[use["bhk"].notna() & ((use["bhk"] - bhk).abs() > 0.5), "w"] *= 0.35
    use.loc[use["bhk"].isna(), "w"] *= 0.6
    if (use["sale"] == "resale").nunique() == 2:                    # a builder's new flat and a resale flat are priced differently
        use.loc[(use["sale"] == "resale") != resale, "w"] *= 0.35
    size = use["area"] * use["area_type"].map(TO_CARPET) / area
    use.loc[~size.between(0.96, 1.04), "w"] *= 0.5                  # the same flat size says the most
    alike = use[size.between(0.93, 1.07) & (use["bhk"] == bhk) & ((use["sale"] == "resale") == resale)].drop_duplicates(["site", "price_lakh", "area"])
    votes = (use["site"].map(alike["site"].value_counts()).fillna(0) / 3).clip(1.0, 3.0)      # one vote for each website, up to 3 when it shows many flats like this one
    use["w"] /= (use.groupby("site")["w"].transform("sum") / votes).clip(lower=1.0)
    centre = middle(use["rate"], use["w"])
    use = use[(use["rate"] / centre).between(0.7, 1.4)]
    if use.empty:
        return None
    centre = middle(use["rate"], use["w"])
    low, high = (middle(use["rate"], use["w"], q) / centre for q in (0.2, 0.8))
    sites = int((use.groupby("site")["rate"].median() / centre).between(0.88, 1.14).sum()) or 1      # websites that agree with this price
    floor = 0.05 if sites >= 3 and len(use) >= 4 else 0.10
    low, high = min(low, 1 - floor), max(high, 1 + floor)
    spread = (high - low) / 2
    # In tests with hidden prices, 4 websites that agree were as exact with a spread of 0.2 as 3 websites with 0.12
    level = "Good" if sites >= 3 and len(use) >= 4 and spread <= (0.2 if sites >= 4 else 0.12) else "Fair" if sites >= 2 and spread <= 0.2 else "Weak"
    price = centre * area / 1e5
    return {"price": price, "low": price * low, "high": price * high, "rate": centre, "level": level, "sites": sites, "count": len(use),
            "spread": spread, "used": use.sort_values("w", ascending=False), "dropped": len(rows) - len(use)}


def known_prices(web, real, building_key):
    """Prices the app already has for this building, in the same shape as live ones. Guesses are left out."""
    a = web[web["building"] == building_key]
    b = real[(real["building"] == building_key) & (real["source"] != "My own guess")]
    empty = {"kind": "price", "area_type": "carpet"}
    a = a.assign(sale="new", trust=0.7, page_date=a["updated"].astype(str), url=a["source_url"], **empty)
    a["site"] = a["url"].map(lambda u: urlparse(u).netloc.removeprefix("www."))
    b = b.assign(sale=np.where(b["age"] == "Resale", "resale", "new"), page_date=b["saved_on"].astype(str).str[:7], url="", site="Added by a person, " + b["id"].astype(str),
                 trust=b["source"].map({"Actual deal (registered)": 1.0, "Broker or builder quote": 0.8}).fillna(0.6), rate=b["price_lakh"] * 1e5 / b["area"], **empty)
    parts = [x.reindex(columns=COLUMNS) for x in (a, b) if len(x)]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=COLUMNS)


USUAL_SIZE = {1: (220, 900), 2: (380, 1800), 3: (550, 3500), 4: (850, 6500), 5: (1100, 12000)}      # carpet sq ft a home of this BHK can have


def _size_groups(found, web, building_key):
    """The sizes known for a building, near-equal ones put together, each with the BHK that most websites give it."""
    parts = [web.loc[web["building"] == building_key, ["bhk", "area"]].assign(site="saved list", votes=3)]
    if found is not None and len(found):
        rows = found[found["area"].notna() & found["bhk"].notna()]
        parts.append(rows.loc[rows["area_type"] == "carpet", ["bhk", "area", "site"]].sort_values("bhk").drop_duplicates(["area", "site"]).assign(votes=1))
    rows = pd.concat([p for p in parts if len(p)], ignore_index=True) if any(map(len, parts)) else pd.DataFrame(columns=["bhk", "area", "site", "votes"])
    groups, left = [], rows
    while len(left):
        # start from the listed size, or the one most websites print, and take the sizes within 1.5% along with it
        votes = left.drop_duplicates(["area", "site"]).groupby("area")["votes"].sum()
        listed = left.loc[left["votes"] == 3, "area"]
        size = float(listed.iloc[0] if len(listed) else votes.idxmax())
        same = left[(left["area"] / size - 1).abs() <= 0.015]
        left = left.drop(same.index)
        label = same.drop_duplicates(["bhk", "site"]).groupby("bhk")["votes"].sum()
        groups.append({"size": size, "votes": label, "bhk": label[label == label.max()].index.min(), "support": same.drop_duplicates("site")["votes"].sum()})
    for group in groups:                  # a 3 BHK is not smaller than a 2 BHK, so such a size belongs to the smaller home
        for other in groups:
            if other["bhk"] < group["bhk"] and other["support"] >= 2 and other["size"] > group["size"] and other["bhk"] in group["votes"].index:
                group["bhk"] = other["bhk"]
    return groups


def carpet_sizes(found, web, building_key, bhk, memo=None):
    """The real carpet sizes of this BHK in this building, the most trusted first, and whether they are only an estimate.

    The saved 2026 price list is trusted. A size from a live page needs a second website, because pages mix up numbers.
    `memo` is an empty dictionary that keeps the work when several BHKs of one building are asked for.
    """
    memo = {} if memo is None else memo
    if found is not None and (found["kind"] == "size").any():      # sizes printed without a price are weaker, so they only fill a gap
        sizes, rough = carpet_sizes(found[found["kind"] != "size"], web, building_key, bhk, memo.setdefault("priced", {}))
        if sizes:
            return sizes, rough
        found, memo = found[found["kind"] == "size"], memo.setdefault("printed", {})
    if "groups" not in memo:
        memo["groups"] = _size_groups(found, web, building_key)
    if bhk in memo:
        return memo[bhk]
    # Pages also mix up numbers: drop an impossible size, and an unconfirmed one that is not bigger than the next smaller home here
    low, high = USUAL_SIZE.get(int(bhk), (150, 12000))
    smaller = carpet_sizes(found, web, building_key, int(np.ceil(bhk)) - 1, memo)[0] if bhk > 1 else []
    low_here = max(low, min(smaller) * 1.03 if smaller else 0)
    good = [(g["support"], g["size"]) for g in memo["groups"] if g["bhk"] == bhk and (g["support"] >= 3 or g["support"] >= 2 and low <= g["size"] <= high)]
    memo[bhk] = ([], True)
    if good:
        memo[bhk] = ([size for _, size in sorted(good, key=lambda g: -g[0])][:4], False)
    elif found is not None and len(found):      # nothing confirmed: the middle of what the websites say, turned into carpet area
        rows = found[(found["bhk"] == bhk) & found["area"].notna()]
        rows = rows.assign(size=rows["area"] * rows["area_type"].map(TO_CARPET).astype(float))
        rows = rows[rows["size"].between(low_here, high)].drop_duplicates(["site", "size"])
        if len(rows):
            memo[bhk] = ([float(rows["size"].median())], True)
    return memo[bhk]


def join(found, known):
    """Live and saved prices together, one of the two for each website: the saved one if the live page shows no date."""
    if len(found) and len(known):
        dated = set(found.loc[found["page_date"].fillna("") != "", "site"])
        known = known[~known["site"].isin(dated)]
        found = found[~found["site"].isin(known["site"])]
    parts = [x for x in (found, known) if len(x)]
    return pd.concat(parts, ignore_index=True) if parts else known


def lessons():
    return _lessons(_version()).copy()


@lru_cache(maxsize=1)
def _lessons(version):
    """One middle price for each building found live on two or more websites, so the area estimate learns too."""
    rows = load()
    rows = rows[(rows["kind"] != "none") & rows["rate"].notna()]
    if rows.empty:
        return pd.DataFrame()
    table = rows.assign(resale=rows["sale"] == "resale").groupby(["building", "region"], as_index=False).agg(
        sites=("site", "nunique"), rate=("rate", "median"), area=("area", "median"), bhk=("bhk", "median"), resale=("resale", "mean"))
    table = table[table["sites"] >= 2].fillna({"area": 650, "bhk": 2})
    return pd.DataFrame({"region": table["region"], "locality": table["building"], "bhk": table["bhk"].round(), "type": "Apartment", "area": table["area"],
                         "status": "Ready to move", "age": np.where(table["resale"] > 0.5, "Resale", "New"),
                         "price_lakh": table["rate"] * table["area"] / 1e5}).reset_index(drop=True)


def answer_for(building, region, building_key, bhk, area, resale, anchor, found, web, real):
    """The price to show for one building. The best single source leads, the other prices give the range.

    Order: the builder's own website, a price a person entered, the saved 2026 price list, then the middle of all live prices.
    A registered resale deal comes before the builder's price when the home is a resale.
    """
    known = known_prices(web, real, building_key)
    evidence = join(found if found is not None else pd.DataFrame(columns=COLUMNS), known)
    result = estimate(evidence, bhk, area, resale, anchor)
    person = known["site"].astype(str).str.startswith("Added by a person")
    near = ((known["bhk"] - bhk).abs() <= 0.3) & (known["area"] / area).between(0.85, 1.15)
    close = ((known["bhk"] - bhk).abs() <= 0.3) & (known["area"] / area).between(0.7, 1.4)      # the rate of the same BHK holds for a somewhat other size
    mine, listed = known[person & near], known[~person & close]
    same_bhk = lambda rows: rows.loc[(rows["bhk"] - bhk).abs() <= 0.3, "area"].tolist()
    official = bd.choose(bd.saved(building, region), bhk, area, result["rate"] if result else anchor,
                         same_bhk(known[~person]) or (same_bhk(result["used"]) if result else []))
    deals = mine[mine["trust"] >= 1]
    if resale and len(deals):
        lead, price = "deal", deals["rate"].median() * area / 1e5
    elif official:
        lead, price = "builder", official["price"]
    elif len(mine):
        best = mine[mine["trust"] == mine["trust"].max()]
        lead, price = "person", best["rate"].median() * area / 1e5
    elif len(listed):
        best = listed.iloc[int((listed["area"] / area - 1).abs().argmin())]
        lead, price = "list", best["rate"] * area / 1e5
    else:
        return result and {**result, "lead": "middle", "official": None}
    low, high = (result["low"] / price, result["high"] / price) if result else (1, 1)
    if lead == "builder":                 # builders print the starting price, so the real one is this or more
        low, high = 1.0, float(np.clip(high, 1.08, 1.2))
    else:
        low, high = float(np.clip(low, 0.85, 0.95)), float(np.clip(high, 1.05, 1.15))
    used = result["used"] if result else pd.DataFrame(columns=COLUMNS)
    if lead == "builder":
        row = pd.DataFrame([{"site": urlparse(official["url"]).netloc.removeprefix("www."), "kind": "builder's own price", "sale": "new", "bhk": bhk,
                             "area": official["size"], "area_type": "carpet" if official["size"] else "not said", "price_lakh": official["listed"],
                             "rate": price * 1e5 / area, "page_date": official["checked_on"][:7], "url": official["url"]}])
        used = pd.concat([row, used], ignore_index=True) if len(used) else row
    return {"price": price, "low": price * low, "high": price * high, "rate": price * 1e5 / area, "level": "Good", "lead": lead, "official": official,
            "sites": used["site"].nunique(), "count": len(used), "used": used, "dropped": result["dropped"] if result else 0}


# ---------------------------------------------------------------- saved answers
def _version():
    return FILE.stat().st_mtime_ns if FILE.exists() else 0


def load():
    return _read(_version()).copy()


@lru_cache(maxsize=1)
def _read(version):
    """The file is read again only when it has changed."""
    if not FILE.exists():
        return pd.DataFrame(columns=COLUMNS)
    return pd.read_csv(FILE, encoding="utf-8-sig", dtype={"page_date": str}).fillna({"page_date": "", "site": "", "url": ""})


def saved(building, region, days=KEEP_DAYS):
    """Rows found in the last 30 days, or None when this building must be searched."""
    rows = load()
    rows = rows[(rows["building"].map(_words) == _words(building)) & (rows["region"] == region)]
    rows = rows[rows["checked_on"] >= (date.today() - timedelta(days=days)).isoformat()]
    empty_and_old = (rows["kind"] == "none") & (rows["checked_on"] < date.today().isoformat())      # nothing found: try again the next day
    rows = rows[~empty_and_old]
    return None if rows.empty else rows[rows["kind"] != "none"].reset_index(drop=True)


def store(rows, building, region):
    old = load()
    old = old[~((old["building"].map(_words) == _words(building)) & (old["region"] == region))]
    if rows.empty:                        # remember an empty answer too, so it is not searched again and again
        rows = pd.DataFrame([{"checked_on": date.today().isoformat(), "building": building, "region": region, "kind": "none"}], columns=COLUMNS)
    (rows if old.empty else pd.concat([old, rows], ignore_index=True)).to_csv(FILE, index=False, encoding="utf-8-sig")


def key():
    found = os.environ.get("TAVILY_API_KEY", "")
    if not found and SECRETS.exists():
        match = re.search(r'TAVILY_API_KEY\s*=\s*["\']([^"\']+)', SECRETS.read_text(encoding="utf-8-sig"))
        found = match[1] if match else ""
    return found.strip()
