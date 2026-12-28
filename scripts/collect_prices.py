"""Collect prices for Mumbai buildings, save them, make the Excel file, and let the model learn from them.

    python -m scripts.collect_prices                 builder websites, then 50 buildings
    python -m scripts.collect_prices 300             builder websites, then 300 buildings
    python -m scripts.collect_prices all             every building, until the credits end
    python -m scripts.collect_prices 40 Dombivali    40 buildings in one area
    python -m scripts.collect_prices 15 "Dombivali, Powai, Thane West"    15 buildings in each of these areas

It takes the biggest buildings of every area in turn, and skips what it already has. So run it again any time and it continues.
Cost: 1 Tavily credit for 5 builder pages, 2 credits for a building (3 for the big builders). Ctrl+C stops it safely.
"""
import sys
from datetime import date, timedelta

import pandas as pd

from src.pricing import builder as bd
from src.pricing import live
from src.pricing import model as m

SKIP_DAYS = 120


def to_do(area=None):
    """Buildings without collected prices: first the biggest one of each area, then the second one, and so on."""
    listings = m.load_data()
    table = listings.groupby("building").agg(name=("locality", lambda x: x.mode().iloc[0]), region=("region", "first"), count=("region", "size")).reset_index(drop=True)
    table = table[table["name"].str.contains(r"[a-z]{3}", case=False) & (table["name"].str.lower() != table["region"].str.lower()) & ~table["name"].map(live.too_common)]
    if area:
        table = table[table["region"].str.lower().str.startswith(area.lower())]
    if table.empty:
        return table.assign(turn=0)
    table["turn"] = table.groupby("region")["count"].rank(method="first", ascending=False)
    have = live.load()
    have = have[have["checked_on"] >= (date.today() - timedelta(days=SKIP_DAYS)).isoformat()]
    have = set(zip(have["building"].map(live._words), have["region"]))
    table = table[[(live._words(n), r) not in have for n, r in zip(table["name"], table["region"])]]
    return table.sort_values(["turn", "count"], ascending=[True, False])


def builder_pages(key):
    old = bd.load()
    fresh = set(old.loc[old["checked_on"] >= (date.today() - timedelta(days=bd.KEEP_DAYS)).isoformat(), "url"])
    pages = bd.pages()
    pages = pages[~pages["price_page"].isin(fresh)]
    for start in range(0, len(pages), 20):
        part = pages.iloc[start:start + 20]
        try:
            found = bd.fetch(part, key)
        except (OSError, ValueError, KeyError) as error:
            print("   Could not read these pages:", error)
            return
        bd.store(found)
        print(f"   {found['building'].nunique()} of {len(part)} buildings show a price", flush=True)


if __name__ == "__main__":
    key = live.key()
    if not key:
        sys.exit("No Tavily key found in .streamlit/secrets.toml.")
    limit, area = (sys.argv[1] if len(sys.argv) > 1 else "50"), (" ".join(sys.argv[2:]) or None)
    print("1. Builder websites")
    builder_pages(key)
    areas = [a.strip() for a in (area or "").split(",") if a.strip()]
    todo = to_do(areas[0] if len(areas) == 1 else None)
    if todo.empty:
        sys.exit("Nothing left to collect" + (f" in {area}." if area else "."))
    part = todo if limit == "all" else todo.head(int(limit))
    if len(areas) > 1:
        lists = [to_do(a) for a in areas]
        for a, one in zip(areas, lists):
            if one.empty:
                print(f"   Nothing to collect in '{a}'. Check the spelling.")
        lists = [one if limit == "all" else one.head(int(limit)) for one in lists]
        # One building of each area in turn, so every area gets some if the credits end early
        part = pd.concat([one.assign(turn=range(len(one))) for one in lists]).sort_values("turn", kind="stable")
        part = part[~part.index.duplicated()]
        todo = part
    print(f"2. {len(part):,} of {len(todo):,} buildings left, about {len(part) * 2:,} credits")
    got = 0
    for i, x in enumerate(part.itertuples(), 1):
        try:
            rows, _ = live.collect(live.search(x.name, x.region, key), x.name, x.region)
        except live.LiveError as error:
            print("   Stopped:", error, "Run it again later and it continues from here.")
            break
        except KeyboardInterrupt:
            print("   Stopped by you. Everything found so far is saved.")
            break
        live.store(rows, x.name, x.region)
        prices = int((rows["kind"] != "size").sum())
        got += prices > 0
        print(f"   {i}. {x.name}, {x.region}: {prices} prices", flush=True)
    print(f"Done. {got} buildings now have a price. Start the app again, and the model trains on them by itself.")
    print("3. Making the Excel file, up to a minute...")
    try:
        from scripts import export_excel
        print("   Saved:", export_excel.export())
    except ImportError:
        print("   Excel support is missing. Run:  python -m pip install openpyxl   and then:  python -m scripts.export_excel")
