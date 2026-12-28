<div align="center">

# Mumbai House Price Predictor

**What a home costs in 2026, building by building, across Mumbai, Thane and Navi Mumbai.**

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.69+-FF4B4B?logo=streamlit&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.4+-F7931E?logo=scikitlearn&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-5.24+-3F4F75?logo=plotly&logoColor=white)

<img src="docs/screenshots/predict-dark.png" alt="Price of a 3 BHK in Rustomjee Urbania, with its likely range and the number of sources" width="850">

</div>

## Contents

- [What it does](#what-it-does)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [How a price is made](#how-a-price-is-made)
- [Accuracy](#accuracy)
- [Project structure](#project-structure)
- [Data](#data)
- [Maintenance jobs](#maintenance-jobs)
- [Tests](#tests)
- [Deployment](#deployment)
- [Troubleshooting](#troubleshooting)
- [Limits and responsible use](#limits-and-responsible-use)

## What it does

Property sites quote different prices for the same building, and many mix carpet area with built-up area. This app reads those prices, turns every size into carpet area, and gives one price with a likely range and a note on how well the sources agree.

| Tab | What you get |
|---|---|
| **Predict a price** | The price of a chosen building and BHK, its range, its sources, and a photo when one is found |
| **Near me** | Homes being built, ready homes and offices around your location |
| **Area guide** | Rates, metro and road projects, and news for an area or a builder |
| **Shortlist** | Areas and buildings that fit a budget |
| **Real prices** | Every priced building in an area, side by side |
| **Explore areas** | All 211 areas ranked and compared by home rate or office rent |

**In the data today:** 211 areas, 656 buildings with a 2026 price, 512 projects under construction, and 54,712 older listings for training.

<table>
<tr>
<td width="50%"><img src="docs/screenshots/real-prices.png" alt="Real prices tab showing the buildings of Mumbra"></td>
<td width="50%"><img src="docs/screenshots/explore-areas.png" alt="Explore areas tab ranking every area by rate"></td>
</tr>
<tr>
<td align="center"><b>Real prices</b></td>
<td align="center"><b>Explore areas</b></td>
</tr>
</table>

Dark mode is the default. The switch in the header turns on [light mode](docs/screenshots/predict-light.png).

## Quick start

You need Git and [Python](https://www.python.org/downloads/). The app is tested on Python 3.13.

### Windows

```powershell
git clone https://github.com/shivampathak2812/mumbai-house-app.git
cd mumbai-house-app
.\run_app.bat
```

The first run creates a virtual environment and installs the packages. Later runs only start the app.

### macOS and Linux

```bash
git clone https://github.com/shivampathak2812/mumbai-house-app.git
cd mumbai-house-app
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m streamlit run app.py
```

The app opens at <http://localhost:8501>. The first load can take up to a minute, because the models are trained at start.

## Configuration

The app works without any key, using the prices saved in `data/`. A [Tavily](https://tavily.com) key adds live search for buildings that are not saved yet, and building photos.

1. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`.
2. Put your key in it:

   ```toml
   TAVILY_API_KEY = "your-key-here"
   ```

3. Restart the app.

> [!WARNING]
> Never commit `secrets.toml`. It is already in `.gitignore`. If a key is ever exposed, delete it in Tavily and create a new one.

| Action | Tavily credits |
|---|---|
| Open a saved building (checked in the last 30 days) | 0 |
| Look up the price of a new building | about 2 (3 for big builders) |
| Look up the photos of a building | 1 |

## How a price is made

```mermaid
flowchart TD
    A[Area, building and BHK] --> B{Checked in the<br/>last 30 days?}
    B -- Yes --> D[Saved prices]
    B -- No --> C[Live search of property sites]
    C --> E[Read prices, sizes and BHK<br/>and drop the ones that do not fit]
    E --> D
    D --> F[Turn every size into carpet area]
    F --> G{Any price for<br/>this building?}
    G -- Yes --> H[Best source gives the price]
    G -- No --> I[Models estimate it from<br/>area, size and BHK]
    H --> J[Price, range and match]
    I --> K[Price marked as Estimate]
```

**Which source leads.** The first one available is used:

1. A registered deal, for a resale home
2. The builder's own website
3. A price a person added in the app
4. The 2026 price list
5. The weighted middle of all website prices

**Carpet area.** Built-up area counts as 85% carpet, and super built-up as 70%.

**When no price exists.** Two scikit-learn models work together. The first learns from the older listings. The second corrects it to 2026 levels using known prices nearby, and the result is then moved towards the published rate of the area.

**How sure the price is:**

| Label | Meaning |
|---|---|
| Strong match | 3 or more sources agree |
| Fair match | 2 or more sources agree |
| Sources differ | Several sources, but their prices are far apart |
| Only 1 source | A single website gave the price |
| Builder's website price, From a registered deal, From a price you added, From the 2026 price list | That one source leads, as in the order above |
| Estimate | No price for this building, so the models worked it out |

## Accuracy

Measured in December 2026 by hiding prices from the app and asking it to work them out again.

| Test | Cases | Middle error | Within 20% |
|---|---|---|---|
| Website prices, Strong match | 1,066 | 11% | 73% |
| Website prices, Fair match | 401 | 16% | 63% |
| Website prices, Only 1 source or Sources differ | 282 | 20% | 51% |
| Models only, whole building hidden | 1,021 | 12% | 73% |

The hidden prices are asking prices from property sites, not registered deals. So this shows how well the app matches the market's asking level, not the final sale price.

To check against homes you know, fill `data/check_buildings.csv` and run `python -m scripts.check_accuracy`.

## Project structure

```
mumbai-house-app/
├── app.py                  Opens the page and the six tabs
├── run_app.bat             Sets up and starts the app on Windows
├── requirements.txt
├── .streamlit/             Theme, and the secret key (not in Git)
├── src/
│   ├── paths.py            Where data and reports are kept
│   ├── pricing/            How a price is worked out
│   │   ├── live.py         Searches property sites, reads prices, picks the final one
│   │   ├── builder.py      Reads prices from builders' websites
│   │   ├── model.py        Model 1: older listings
│   │   ├── area_model.py   Model 2: 2026 carpet rates
│   │   ├── homes.py        One price for each BHK of each building
│   │   ├── summary.py      Builds those price lines
│   │   └── feedback.py     Prices people add in the app
│   ├── places/             What is known about areas
│   │   ├── areas.py        Rate of every area, and what a budget can buy
│   │   ├── projects.py     Homes under construction
│   │   ├── nearby.py       Location, distances and offices
│   │   ├── guide.py        Metro, roads, news and area search
│   │   └── photos.py       Finds building photos and remembers their links
│   └── ui/                 What the user sees
│       ├── scene.py        Header picture, dark and light mode
│       ├── photo.py        Photo card
│       ├── data.py         Loads everything once for the tabs
│       ├── common.py       Shared tables, charts and money format
│       └── tabs/           One file for each tab
├── scripts/                Maintenance jobs
├── tests/                  Automatic checks
├── data/                   All CSV files
├── notebooks/              Model training, step by step
└── docs/screenshots/
```

## Data

All data is plain CSV, so it can be read and corrected without a database.

| File in `data/` | What it holds | Updated by |
|---|---|---|
| `mumbai_listings.csv` | Older listings that train model 1 | Nobody |
| `live_prices.csv` | Prices found on property sites | The app |
| `builder_prices.csv` | Prices from builders' websites | The app |
| `user_prices.csv` | Prices people added | The app |
| `home_prices.csv` | Ready price of each home type. Safe to delete, the app makes it again | The app |
| `photos.csv` | Links to building photos. The pictures stay on the sites that own them | The app |
| `found_projects.csv` | Projects found by live search | The app |
| `new_projects.csv` | Homes under construction | By hand |
| `web_prices.csv` | The 2026 price list | By hand |
| `more_buildings.csv` | Known buildings without a price | By hand |
| `area_rates.csv` | Zone, type and office rent of each area | By hand |
| `market_rates.csv` | Asking and registered rate of each area, with its source link | By hand |
| `budget_homes.csv` | Low-cost homes for the Shortlist | By hand |
| `area_points.csv`, `offices.csv`, `builder_pages.csv` | Map points, offices, builder page links | By hand |
| `check_buildings.csv` | Real prices you know, for the accuracy check | By hand |

**To add an area:** add one row to `area_rates.csv`, one to `area_points.csv`, and its rate with a source link to `market_rates.csv`.

## Maintenance jobs

Run these from the main folder, with the virtual environment active.

| Command | What it does | Uses credits |
|---|---|---|
| `python -m scripts.collect_prices 50` | Collects prices for 50 more buildings | Yes |
| `python -m scripts.collect_photos 20` | Finds photos of 20 buildings | Yes |
| `python -m scripts.check_accuracy` | Compares the app with real prices you know | Maybe |
| `python -m scripts.export_excel` | Makes `reports/Mumbai_House_Data.xlsx` | No |

## Tests

```bash
python -m unittest
```

11 checks cover money formatting, area rates, page reading, photo selection, and opening the app to get a price. They use no internet and no credits, and take about half a minute. Run them before every push.

## Deployment

The app runs on any host that supports Streamlit. Before you publish it:

- **Set the key as a secret on the host**, not in the code.
- **Plan for saved data.** The app writes new prices to CSV files in `data/`. Many cloud hosts reset their disk on restart, so use a persistent disk, or move these files to a database.
- **Limit who can use it.** The app has no login, and each new building searched spends your credits.
- **Read the terms** of the property sites the data comes from.

## Troubleshooting

| Problem | Fix |
|---|---|
| New areas or prices do not show | Stop the app with `Ctrl + C` and start it again |
| "Live search is off because no Tavily key is set" | Add the key as shown in [Configuration](#configuration) and restart |
| Port 8501 is busy | `python -m streamlit run app.py --server.port 8502` |
| `ModuleNotFoundError` | Activate `.venv`, then run `pip install -r requirements.txt` |
| A photo shows the wrong building | Press the small × on the photo. The app will not use it again |
| A price looks wrong | Check its label, then add the price you know on the right side |

## Limits and responsible use

- Prices are mostly asking prices, before stamp duty, registration and GST. They are estimates, not an offer, a valuation or financial advice.
- Not every building in Mumbai is listed, and small or old buildings often have a single source.
- Prices belong to the sites they were read from, and each saved price keeps its source link. Check those sites' terms before sharing or selling the data.
- The repository has no open-source licence yet, so ask before reusing the code.

## Author

**Shivam Pathak**, Data & AI Engineer · [Portfolio](https://www.shivam-pathak.com) · [GitHub](https://github.com/shivampathak2812)
