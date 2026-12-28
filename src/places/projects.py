"""Homes being built: name, builder, stage, ready-by date, BHK, starting price. Also reads these facts from pages found by a search."""
import re
from datetime import date
from urllib.parse import unquote, urlparse

import pandas as pd
import streamlit as st

from src.pricing import live
from src.paths import DATA

LIST, FOUND, WEB = DATA / "new_projects.csv", DATA / "found_projects.csv", DATA / "web_prices.csv"
NAMES = DATA / "more_buildings.csv"
COLUMNS = ["name", "builder", "region", "place", "status", "ready_by", "bhk", "price_lakh", "source_url"]
BUILDING, LAUNCH, PART, READY = "Under construction", "New launch", "Partly ready", "Ready to move"
STAGES = [(PART, r"partial(?:ly)? (?:ready|possession)"), (BUILDING, r"under[ -]construction|ongoing project|mid stage|advance stage|early stage"),
          (LAUNCH, r"new launch|newly launched|pre launch"), (READY, r"ready to move|ready possession|ready for possession")]
MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"


def squash(name):
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def _read(path):
    return pd.read_csv(path, encoding="utf-8-sig", dtype={"ready_by": str, "bhk": str, "builder": str, "place": str}) if path.exists() else pd.DataFrame(columns=COLUMNS)


def names_only():
    """Buildings that property sites list without a price: region, name and BHK."""
    return pd.read_csv(NAMES, encoding="utf-8-sig", dtype=str).rename(columns={"locality": "name"}).fillna("")


def load():
    """Every known project, one row each. A row found by a later search wins over the saved list only where it knows more."""
    return _load(FOUND.stat().st_mtime if FOUND.exists() else 0)


@st.cache_data(show_spinner=False, max_entries=2)
def _load(changed):
    web = _read(WEB)
    web = web[(web["status"] == BUILDING.title()) & ~web["locality"].str.startswith("Area average")]
    web = web.groupby(["locality", "region"], as_index=False).agg(bhk=("bhk", lambda x: ", ".join(f"{float(v):g}" for v in sorted(set(x.astype(float))))),
                                                                 price_lakh=("price_min", "min"), source_url=("source_url", "first"))
    web = web.rename(columns={"locality": "name"}).assign(status=BUILDING)
    rows = pd.concat([_read(FOUND), _read(LIST), web], ignore_index=True).reindex(columns=COLUMNS)
    rows["key"] = rows["name"].map(squash) + "|" + rows["region"]
    for col in COLUMNS:
        rows[col] = rows[col].where(rows[col].notna() & (rows[col].astype(str) != ""), None)
    rows = rows.groupby("key", sort=False, as_index=False).first().drop(columns="key")      # first value that is not empty
    rows["price_lakh"] = pd.to_numeric(rows["price_lakh"], errors="coerce")
    for col in ("builder", "place", "ready_by", "bhk"):
        rows[col] = rows[col].fillna("").astype(str)
    return rows


def when(text, today=None):
    """'Dec 2028' as a date for sorting, and a note when that month has passed."""
    try:
        day = pd.to_datetime(text, format="%b %Y") + pd.offsets.MonthEnd(0)
    except (ValueError, TypeError):
        return pd.Timestamp.max.normalize(), "Ask the builder"
    if pd.isna(day):
        return pd.Timestamp.max.normalize(), "Ask the builder"
    return day, text if day.date() >= (today or date.today()) else f"{text} (passed)"


def _page_facts(page):
    text = page["text"]
    text = text[:min((x.start() for x in live.OTHERS.finditer(text)), default=len(text))][:6000]
    stage = next((name for name, words in STAGES if re.search(rf"status\W{{0,4}}(?:is )?(?:{words})", text, re.I)), None)
    if not stage:
        stage = min(((x.start(), name) for name, words in STAGES if (x := re.search(words, text, re.I))), default=(0, ""))[1]
    ready = ""
    for lead in ("rera possession", "possession|ready by|completion"):      # the date given to the regulator is the safer one
        x = re.search(rf"(?:{lead})[^.\n]{{0,45}}?\b{MONTH}[-,. ]{{1,2}}'?(20\d\d)", text, re.I)
        if x and 2015 <= int(x[2]) <= 2045:
            ready = f"{x[1].title()} {x[2]}"
            break
    homes = {float(v) for x in re.finditer(r"((?:\d(?:\.5)?\s*(?:,|&|and|/)\s*)*)(\d(?:\.5)?)\s*bhk", text[:2500], re.I) for v in re.findall(r"\d(?:\.5)?", x[0])}
    slug = unquote(urlparse(page["url"]).path).replace("-", " ")
    by = re.search(r"\bby ([A-Z][\w&.]*(?: (?:[A-Z][\w&.]*|and|&)){0,3})", page["title"]) or re.search(r"\bby ([a-z][a-z ]{2,40}?) in ", slug)
    return {"status": stage, "ready_by": ready, "bhk": homes, "builder": by[1].strip().title() if by and by[1].islower() else by[1].strip() if by else ""}


def _about(page, building, region):
    """Is this page about one building of that name in this area, not a list of many homes?"""
    head = page["title"] + " " + unquote(urlparse(page["url"]).path)
    if not live._name_pattern(building).search(live._words(head)) or live._far(region, live.areas_named(head, building)):
        return False
    return not re.search(r"for[ -](?:sale|rent|resale)|/(?:resale|rent|sale)/|(?:flats|property|properties|projects|apartments)[ -](?:in|by)[ -]", head, re.I)


def _page_name(page, building):
    """The full building name: 'Balaji Sapphire' when the search was only 'Balaji'."""
    pattern = live._name_pattern(building)
    slugs = [re.sub(r"^\d+ ", "", s.replace("-", " ")) for s in unquote(urlparse(page["url"]).path).split("/") if s]
    for text in [re.split(r" [-–|] |[|,:]", page["title"])[0], *sorted(slugs, key=len, reverse=True)]:
        text = re.split(r" (?:by|in|at|price|reviews?|navi mumbai|mumbai|thane) ", f" {text} ", flags=re.I)[0].strip()
        areas = "|".join(sorted({re.escape(a) for a, _ in live._region_table()[0]}, key=len, reverse=True))
        text = re.sub(rf"(?: (?:{areas}|east|west|\d{{4,}}))+$", "", text, flags=re.I) if len(text.split()) > 2 else text
        if pattern.search(live._words(text)) and len(text) <= 60:
            return text if text != text.lower() else text.title()
    return ""


def _join(name, region, pages):
    parts = [_page_facts(p) for p in pages]
    most = lambda values: max(values, key=values.count) if (values := [v for v in values if v]) else ""
    homes = sorted({h for p in parts for h in p["bhk"] if 0 < h <= 7})
    return {"name": name, "builder": most([p["builder"] for p in parts]), "region": region, "place": "", "status": most([p["status"] for p in parts]) or "Not known",
            "ready_by": most([p["ready_by"] for p in parts]), "bhk": ", ".join(f"{h:g}" for h in homes), "price_lakh": None, "source_url": pages[0]["url"]}


def facts(pages, building, region):
    """Stage, ready-by date, BHK and builder of one building."""
    mine = [p for p in pages if _about(p, building, region) and squash(_page_name(p, building)) == squash(building)]
    return _join(building, region, mine) if mine else None


def matches(pages, words, region):
    """Every building whose name has these words, one row each."""
    named = {}
    for page in pages:
        name = _page_name(page, words) if _about(page, words, region) else ""
        if name:
            named.setdefault(squash(name), []).append((name, page))
    rows = []
    for group in named.values():
        said = [a for _, p in group for a in live.areas_named(p["title"] + " " + unquote(urlparse(p["url"]).path) + " " + p["text"][:400], group[0][0])]
        where = region if region in said else said[0] if said else ""
        rows.append(_join(group[0][0], where, [p for _, p in group]))
    return rows


def remember(fact):
    """Keep a found project, so that Near me lists it from now on. Ready buildings are kept too, to show their stage."""
    if not fact or not fact["region"] or fact["status"] == "Not known":
        return
    old = _read(FOUND)
    if len(old):
        old = old[~((old["name"].map(squash) == squash(fact["name"])) & (old["region"] == fact["region"]))]
    new = pd.DataFrame([fact]).reindex(columns=COLUMNS)
    pd.concat([old, new], ignore_index=True).to_csv(FOUND, index=False, encoding="utf-8-sig") if len(old) else new.to_csv(FOUND, index=False, encoding="utf-8-sig")
