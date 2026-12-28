"""How close is the live price to real prices you know?

1. Fill data/check_buildings.csv with 10 to 15 real homes.   2. Run:  python -m scripts.check_accuracy
"""
import sys

import pandas as pd

from src.pricing import area_model as am
from src.pricing import builder as bd
from src.pricing import feedback as fb
from src.pricing import live
from src.pricing import model as m
from src.paths import DATA, REPORTS

table = pd.read_csv(DATA / "check_buildings.csv", encoding="utf-8-sig")
table = table[pd.to_numeric(table["real_price_lakh"], errors="coerce") > 0]
if table.empty:
    sys.exit("Fill the real_price_lakh column in data/check_buildings.csv first (85 means 85 lakh, 120 means 1.2 crore).")
if not live.key():
    sys.exit("No Tavily key found in .streamlit/secrets.toml.")

print("Training the area model, up to a minute...")
model = m.train_all()[0]
web = fb.load_web(model)
new_model = am.AreaModel().fit(am.prepare(web))
rows = []
for x in table.itertuples():
    home = pd.DataFrame([{"bhk": x.bhk, "type": "Apartment", "locality": "", "area": x.carpet_area, "region": x.area_name,
                          "status": "Ready to move", "age": x.new_or_resale, "building": ""}])
    old_price = float(model.predict(home)[0])
    near = live.nearest_km(x.area_name, web["region"].unique()) < 3
    area_price = float(new_model.predict(home.assign(model_price_lakh=old_price))[0]) if near else old_price * fb.multiplier(web, x.area_name)
    prices = live.saved(x.building, x.area_name)
    if prices is None:
        try:
            prices, _ = live.collect(live.search(x.building, x.area_name, live.key()), x.building, x.area_name)
        except live.LiveError as error:
            sys.exit(str(error))
        live.store(prices, x.building, x.area_name)
    bd.refresh(x.building, x.area_name, live.key())
    key = m.clean_name(pd.Series([x.building]))[0] + "|" + x.area_name
    answer = live.answer_for(x.building, x.area_name, key, x.bhk, x.carpet_area, x.new_or_resale == "Resale", area_price * 1e5 / x.carpet_area,
                             prices, web, fb.load().iloc[:0])          # prices you typed are left out, so the test is fair
    off = lambda p: round((p / x.real_price_lakh - 1) * 100, 1)
    rows.append({"building": x.building, "real": x.real_price_lakh, "live": round(answer["price"], 1) if answer else None, "live off %": off(answer["price"]) if answer else None,
                 "from": answer["lead"] if answer else "Not found", "area estimate": round(area_price, 1), "area off %": off(area_price)})
result = pd.DataFrame(rows)
print(result.to_string(index=False))
got = result.dropna(subset=["live"])
print(f"\nFound live: {len(got)} of {len(result)}")
if len(got):
    print(f"Middle error, live price:    {got['live off %'].abs().median():.1f}%")
    print(f"Middle error, area estimate: {got['area off %'].abs().median():.1f}%   (same buildings)")
    print(f"Within 8% of the real price: {(got['live off %'].abs() <= 8).sum()} of {len(got)}")
REPORTS.mkdir(exist_ok=True)
result.to_csv(REPORTS / "check_result.csv", index=False, encoding="utf-8-sig")
