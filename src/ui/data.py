"""Loads everything the tabs need, once, and keeps it ready. Streamlit remembers each result until its data changes."""
from types import SimpleNamespace

import pandas as pd
import streamlit as st

from src.paths import ROOT
from src.places import areas as ar
from src.places import projects as pj
from src.pricing import area_model as am
from src.pricing import builder as bd
from src.pricing import feedback as fb
from src.pricing import homes as hm
from src.pricing import live
from src.pricing import model as m
from src.pricing import summary as sm


@st.cache_data
def listings():
    return m.load_data().assign(rate=lambda d: d["price_lakh"] * 1e5 / d["area"])


@st.cache_resource(show_spinner="Getting the app ready. This can take up to a minute.")
def trained():
    return m.train_all()


@st.cache_data(show_spinner="Reading 2026 prices...")
def web_prices():
    return fb.load_web(trained()[0])


@st.cache_data(show_spinner=False)
def hidden_test(prices):
    ratio, right = am.hidden_test(am.prepare(prices))
    return fb.hidden_test(prices)[0], ratio, right


@st.cache_data(show_spinner=False)
def live_lessons(step):
    """Prices found on the web, ready for training. Refreshed after every 25 new buildings, so one search does not retrain everything."""
    return fb.with_lessons(live.lessons(), trained()[0])


@st.cache_resource(show_spinner=False, max_entries=3)
def area_model(prices):
    """The 2026 carpet-price model. Trains again by itself when a real price is added."""
    return am.AreaModel().fit(am.prepare(prices))


@st.cache_data(show_spinner="Working out the building prices...", max_entries=2)
def home_prices(version, listed, people):
    """One row for each home type of each building, with its own size and price. `version` changes when new prices are found."""
    return hm.table(live.load(), listed, people)


@st.cache_data(show_spinner="Working out the prices of this area...", max_entries=40)
def _area_summary(area, stamp, _d):
    """The app's own price for every known home type in one area. `stamp` changes when any price changes."""
    found = live.load()
    found = found[(found["region"] == area) & (found["kind"] != "none")]
    rate = _d.all_areas["rate"].get(area)
    return sm.summary(found, _d.web[_d.web["region"] == area], _d.real[_d.real["region"] == area], usual=float(rate) if rate == rate else _d.web["rate"].median())


def area_summary(area, d):
    return _area_summary(area, (live.FILE.stat().st_mtime if live.FILE.exists() else 0, len(d.real), bd.PRICES.stat().st_mtime if bd.PRICES.exists() else 0), d)


@st.cache_resource(show_spinner=False)
def _files_seen():
    return {}


def _forget_old_files():
    """When a data file or the code changes while the app runs, work everything out again. Old results may not fit the new code."""
    files = [ar.FILE, ar.MARKET, fb.WEB_FILE, pj.LIST, pj.NAMES, *(ROOT / "src").rglob("*.py")]
    now = {str(f): f.stat().st_mtime for f in files if f.exists()}
    seen = _files_seen()
    if seen and seen != now:
        st.cache_data.clear()
    seen.update(now)


def load():
    """All the data, in one object that every tab gets as `d`."""
    _forget_old_files()
    d = SimpleNamespace()
    d.df = listings()                                    # old listings, which trained the first model
    d.real = fb.load()                                   # prices people typed in the app
    d.price_model = trained()[0]
    d.web = web_prices()                                 # the 2026 price list
    taught = live_lessons(live.load()["building"].nunique() // 25)
    d.learn = pd.concat([x for x in (d.web, d.real, taught) if len(x)], ignore_index=True)
    d.after_learning = hidden_test(d.web)[1]
    d.new_model = area_model(d.learn)
    d.priced_areas = d.learn["region"].unique()
    d.now = home_prices(live._version(), d.web, d.real)  # one line for each BHK of each building
    d.building_now = pj.load()                           # homes under construction
    d.names_only = pj.names_only()                       # known buildings that have no price yet
    d.all_areas = ar.table(d.now, d.web, d.df, live.load())
    d.usual_homes = ar.usual_prices(d.now, d.all_areas)
    d.for_sale = ar.with_low_cost(d.now)
    counts = d.df["region"].value_counts()
    d.regions = sorted(set(d.all_areas.index) | set(counts[counts >= 20].index))
    return d
