"""Look up the photos of buildings before a demo, so the app shows them at once.

    python -m scripts.collect_photos 20                                      20 buildings that already have a price, the surest prices first
    python -m scripts.collect_photos "Rustomjee Urbania, Thane West" "Lodha Park, Lower Parel"      only these

Cost: 1 Tavily credit for a building. What is already saved is skipped.
"""
import sys

from src.places import photos
from src.pricing import homes, live
import pandas as pd

if __name__ == "__main__":
    key = live.key()
    if not key:
        sys.exit("No Tavily key found in .streamlit/secrets.toml.")
    asked = sys.argv[1:] or ["20"]
    if asked[0].isdigit():
        known = pd.read_csv(homes.FILE, encoding="utf-8-sig").dropna(subset=["locality"]).drop_duplicates(["region", "building"])
        known = known.assign(order=known["match"].map({"Good": 0, "Fair": 1}).fillna(2), turn=known.groupby(["region", "match"]).cumcount()).sort_values(["order", "turn"])
        todo = [(x.locality, x.region) for x in known.itertuples() if photos.saved(x.locality, x.region) is None][:int(asked[0])]
    else:
        todo = [tuple(part.strip() for part in x.rsplit(",", 1)) for x in asked]
        if any(len(x) != 2 for x in todo):
            sys.exit('Write each building as "Name, Area", for example "Rustomjee Urbania, Thane West".')
        todo = [x for x in todo if photos.saved(*x) is None]
    spent = 0
    for number, (name, region) in enumerate(todo, 1):
        try:
            cost = photos.find(name, region, key)
        except (OSError, ValueError, KeyError) as error:
            sys.exit(f"Stopped: {error}. If the free credits are used up, try again next month.")
        spent += cost or 1
        print(f"{number} of {len(todo)}  {name}, {region}: {len(photos.saved(name, region))} photos", flush=True)
    print(f"Done. About {spent} Tavily credits used.")
