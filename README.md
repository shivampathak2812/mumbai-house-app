# Mumbai House Price Predictor

A Streamlit app that estimates what a home in Mumbai, Thane or Navi Mumbai costs in 2026, building by building.

## Run it

```powershell
cd D:\mumbai_house_app
.\.venv\Scripts\Activate.ps1
python -m streamlit run app.py
```

Or double-click `run_app.bat`. The app opens at http://localhost:8501.

Live search needs a Tavily key. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and put the key in it. Never share that file.

## Folders

```
mumbai_house_app/
  app.py                 starts the app and opens the six tabs
  run_app.bat            double-click to start
  requirements.txt       Python packages the app needs
  .streamlit/            colours, and the secret Tavily key
  src/
    paths.py             where the data and reports are kept
    pricing/             how a price is worked out
      live.py            searches property sites, reads prices, picks the final price
      builder.py         reads prices from the builders' own websites
      model.py           model 1: learns from 54,713 old listings
      area_model.py      model 2: learns 2026 prices per sq ft of carpet area
      homes.py           keeps one price for each BHK of each building
      summary.py         makes those price lines
      feedback.py        saves and uses the prices people type in the app
    places/              what is known about areas
      areas.py           rate of every area, and what a budget can buy
      projects.py        homes under construction
      nearby.py          location, distances and offices
      guide.py           metro, roads, news and area search
      photos.py          finds photos of a building and remembers their links
    ui/                  what the user sees
      scene.py           header picture, dark and light mode, animations
      photo.py           the photo card under the price
      data.py            loads all the data once for the tabs
      common.py          shared tables, charts and money format
      tabs/              one file for each tab
  scripts/               jobs you run by hand
  tests/                 quick checks
  data/                  all CSV files
  notebooks/             the model training notebook, for teaching
  reports/               the Excel file and check results
```

## How a price is made

1. The user picks an area, a building and a BHK (`src/ui/tabs/predict.py`).
2. The app looks in `data/live_prices.csv`. A building checked in the last 30 days is used at once.
3. Otherwise `live.py` searches property sites through Tavily, reads the prices, drops the ones that do not fit, and saves the rest.
4. All sizes are turned into carpet area: built-up counts as 85%, super built-up as 70%.
5. The best source gives the price, in this order:
   1. a registered deal (for a resale home)
   2. the builder's own website
   3. a price a person added
   4. the 2026 price list
   5. the middle of all prices found
6. If the building has no price at all, the two models estimate it from the area, size and BHK. The app marks this as "Estimate".
7. For redevelopment, the chosen gain (40% unless changed) is added, but not if the building is already a new project.

## Data files

| File in `data/` | What it holds | Who changes it |
|---|---|---|
| `mumbai_listings.csv` | Old listings that train model 1 | nobody |
| `web_prices.csv` | 2026 price list of projects | by hand |
| `live_prices.csv` | Prices found on property sites | the app |
| `builder_prices.csv` | Prices from builders' websites | the app |
| `user_prices.csv` | Prices people typed in the app | the app |
| `home_prices.csv` | Ready price for each BHK. Can be deleted, the app makes it again | the app |
| `new_projects.csv`, `found_projects.csv` | Homes under construction | by hand, the app |
| `more_buildings.csv` | Names of buildings that have no price yet | by hand |
| `photos.csv` | Links of building photos. The pictures stay on the websites that own them | the app, and `python -m scripts.collect_photos 20` |
| `area_rates.csv` | Rate, office rent and type of each area | by hand |
| `market_rates.csv` | Asking and registered rate per sq ft of each area, from property sites. The area rate comes from here | by hand |
| `budget_homes.csv` | Low-cost homes for the Shortlist | by hand |
| `area_points.csv`, `offices.csv`, `builder_pages.csv` | Map points, offices, builder page links | by hand |
| `check_buildings.csv` | Real prices you know, for the accuracy check | by hand |

## Jobs to run by hand

Run them from the main folder, with the environment active.

| Command | What it does |
|---|---|
| `python -m scripts.collect_prices 50` | Collects prices for 50 more buildings. Uses about 2 Tavily credits each |
| `python -m scripts.collect_photos 20` | Looks up photos of 20 buildings before a demo. Uses 1 Tavily credit each |
| `python -m scripts.export_excel` | Makes `reports/Mumbai_House_Data.xlsx` |
| `python -m scripts.check_accuracy` | Compares the app with real prices in `data/check_buildings.csv`. May use credits |
| `python -m unittest` | Checks that the app opens and gives a price. Uses no credits |

## Good to know

- Prices are mostly asking prices, before taxes. They are estimates, not an offer or financial advice.
- "Only 1 source" and "Sources differ" mean the price is less sure. Check such a price before relying on it.
- Before publishing the app, read the terms of the property sites its prices come from.
