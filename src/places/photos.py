"""Photos of a building, found once with a search and then remembered.

Only the links are kept, in data/photos.csv. The pictures stay on the websites that own them, so ask those owners before the app goes public.
A photo must come from a page about this very building. No photo is better than a photo of another building.
"""
import io
import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from http.client import HTTPException
from urllib.parse import quote, quote_plus, unquote, urlparse

import pandas as pd
from PIL import Image

from src.paths import DATA
from src.pricing import builder as bd
from src.pricing import live

FILE = DATA / "photos.csv"
COLUMNS = ["checked_on", "building", "region", "image", "site", "page", "hidden"]
KEEP_DAYS, TRY_AGAIN_DAYS, MOST = 180, 30, 4
JUNK = re.compile(r"logo|icon|sprite|avatar|profile|agent|banner[-_ ]?ad|placeholder|no[-_ ]?image|qr[-_ ]?code|\brera\b|whatsapp|\bmap\b|location[-_ ]?map|floor[-_ ]?plan|"
                  r"master[-_ ]?plan|layout|unit[-_ ]?plan|brochure|\bemi\b|chart|graph|\.svg|\.gif|screenshot|headshot|portrait of", re.I)
OUTSIDE = re.compile(r"exterior|elevation|facade|façade|tower|high[- ]?rise|skyscraper|building|aerial|skyline|apartment complex|residential complex", re.I)
INSIDE = re.compile(r"interior|living[-_ ]?room|bed[-_ ]?room|kitchen|bath[-_ ]?room|\bgym|lobby|dining|sofa|sample[-_ ]?flat|show[-_ ]?flat|foyer|reception|deck[-_ ]?chair|swimming|club[-_ ]?house|parking|parked|scooter|motor[-_ ]?(?:cycle|bike)|vehicle|staircase|corridor|elevator|playground|people|person|\bman\b|woman", re.I)
BROWSER = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36", "Accept": "image/webp,image/*,*/*;q=0.8"}


def map_link(building, region):
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(f"{building}, {region}, Maharashtra")


# ---------------------------------------------------------------- which pictures show this building?
def _other_side(region, text):
    """A page about Andheri East is not about a building in Andheri West."""
    words = live._words(region).split()
    if words[-1] not in ("east", "west"):
        return False
    text, place = f" {live._words(text)} ", " ".join(words[:-1])
    return f" {place} {'west' if words[-1] == 'east' else 'east'} " in text and f" {place} {words[-1]} " not in text


def choose(answer, building, region):
    """Links of the pictures that fit, the best first. `answer` is what the search returned."""
    found = {}
    for page in answer.get("results", []):
        title, path = page.get("title") or "", unquote(urlparse(page["url"]).path)
        head = title + " " + path
        about = live.names_it(building, region, title) or live.names_it(building, region, path)
        if _other_side(region, head) or live._far(region, [a for a in live.areas_named(head, building) if not a.startswith("Thane")]):
            continue                                                 # the same name in another part of the city
        host, unnamed = urlparse(page["url"]).netloc.removeprefix("www."), 0
        for picture in page.get("images") or []:
            link, words = (picture, "") if isinstance(picture, str) else (picture.get("url") or "", picture.get("description") or "")
            text = unquote(urlparse(link).path) + " " + words
            link = quote(link, safe="%/:=&?~#+!$,;'@()*[]")          # some websites leave spaces in their links
            if not link.startswith("https://") or JUNK.search(text) or INSIDE.search(text):
                continue
            named, outside = live.names_it(building, region, text if about else unquote(urlparse(link).path)), bool(OUTSIDE.search(text))
            if words and not OUTSIDE.search(words):                  # the description shows no building: scooters, a garden, a gate
                continue
            if not named:                                            # nothing says whose picture it is: only the first ones on the building's own page, and only from outside
                if not (about and outside) or unnamed >= 2:
                    continue
                unnamed += 1
            score = 4 * named + 3 * outside + 2 * (about and bd.is_official(page["url"])) + about
            if link not in found or found[link][0] < score:
                found[link] = (score, host, page["url"])
    return [(link, host, page) for link, (_, host, page) in sorted(found.items(), key=lambda x: -x[1][0])]


def works(link):
    """Can the browser show it, and is it big enough to look good? Reads the start of the picture only."""
    try:
        with urllib.request.urlopen(urllib.request.Request(link, headers=BROWSER), timeout=7) as answer:
            if not answer.headers.get("Content-Type", "").startswith("image/"):
                return False
            wide, high = Image.open(io.BytesIO(answer.read(600_000))).size
    except (OSError, ValueError, SyntaxError, HTTPException, Image.DecompressionBombError):      # one bad picture must not stop the others
        return False
    return wide >= 560 and high >= 320 and 0.6 <= wide / high <= 2.8


# ---------------------------------------------------------------- search and remember
def load():
    return pd.read_csv(FILE, encoding="utf-8-sig", keep_default_na=False) if FILE.exists() else pd.DataFrame(columns=COLUMNS)


def _mine(table, building, region):
    return (table["building"].map(live._words) == live._words(building)) & (table["region"] == region) if len(table) else pd.Series(dtype=bool)


def saved(building, region):
    """The photos to show, an empty list when none exist, or None when nobody has looked yet."""
    table = load()
    rows = table[_mine(table, building, region)]
    days = KEEP_DAYS if (rows["image"] != "").any() else TRY_AGAIN_DAYS
    rows = rows[rows["checked_on"] >= (date.today() - timedelta(days=days)).isoformat()]
    return None if rows.empty else rows[(rows["image"] != "") & (rows["hidden"] != "yes")][["image", "site"]].to_dict("records")


def _write(table):
    table[COLUMNS].to_csv(FILE, index=False, encoding="utf-8-sig")


def hide(building, region, link):
    """A person said this is not the building. It never comes back."""
    table = load()
    table.loc[_mine(table, building, region) & (table["image"] == link), "hidden"] = "yes"
    _write(table)


def find(building, region, key):
    """Search the photos of one building and remember them. 1 Tavily credit. Raises OSError, ValueError or KeyError when the search fails."""
    body = json.dumps({"query": f"{building} {region} Mumbai building exterior elevation photo", "max_results": 8, "country": "india", "search_depth": "basic",
                       "include_images": True, "include_image_descriptions": True, "include_usage": True}).encode()
    request = urllib.request.Request("https://api.tavily.com/search", body, {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(request, timeout=40) as answer:
            found = json.load(answer)
    except HTTPException as error:
        raise OSError(f"the search answer was cut off ({error})") from None
    old = load()
    mine = _mine(old, building, region)
    refused = old[mine & (old["hidden"] == "yes")] if len(old) else old
    links = [x for x in ([] if live.too_common(building) else choose(found, building, region)) if x[0] not in set(refused["image"])][:10]
    with ThreadPoolExecutor(5) as workers:
        good = [x for x, fine in zip(links, workers.map(works, [x[0] for x in links])) if fine][:MOST]
    rows = [[date.today().isoformat(), building, region, link, host, page, ""] for link, host, page in good] or [[date.today().isoformat(), building, region, "", "", "", ""]]
    _write(pd.concat([x for x in (old[~mine] if len(old) else old, refused, pd.DataFrame(rows, columns=COLUMNS)) if len(x)], ignore_index=True))
    return found.get("usage", {}).get("credits")
