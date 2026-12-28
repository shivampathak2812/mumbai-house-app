"""Near me: browser location, distances, office prices, and named offices from OpenStreetMap."""
import json
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd
import streamlit as st

from src.paths import DATA

KIND = {"deal": "Registered deal", "sale": "For sale", "rent": "For rent"}

_locate = st.components.v2.component(
    "locate_me",
    html="""<button id="go" type="button">Use my location</button> <span id="say" role="status"></span>""",
    css="""
button {font: inherit; font-weight: 600; color: var(--on-action, white); background: var(--st-primary-color); border: 0;
        border-radius: var(--st-base-radius); padding: 0.55rem 1.1rem; cursor: pointer;}
button:hover {filter: brightness(1.12);}
button:focus-visible {outline: 3px solid var(--st-text-color); outline-offset: 2px;}
span {margin-left: 0.6rem; color: var(--st-text-color); font-family: var(--st-font);}
button {font-family: var(--st-font);}""",
    js="""
export default function ({ parentElement, setStateValue }) {
  const button = parentElement.querySelector("#go");
  const say = parentElement.querySelector("#say");
  button.onclick = () => {
    if (!navigator.geolocation) { say.textContent = "This browser cannot share a location."; return; }
    say.textContent = "Finding you...";
    navigator.geolocation.getCurrentPosition(
      (p) => {
        say.textContent = "";
        setStateValue("point", { lat: p.coords.latitude, lon: p.coords.longitude,
                                 accuracy: Math.round(p.coords.accuracy), at: Date.now() });
      },
      (e) => {
        say.textContent = e.code === 1 ? "Location is blocked. Allow it in the browser, or choose an area."
                                       : "Location not found. Choose an area instead.";
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 });
  };
}""")


def ask_location():
    """Show the button. Returns {lat, lon, accuracy} after the person allows it, else None."""
    result = _locate(key="locate_me", on_point_change=lambda: None)
    return getattr(result, "point", None) if result is not None else None


@st.cache_data
def area_points():
    return pd.read_csv(DATA / "area_points.csv")


@st.cache_data
def offices():
    df = pd.read_csv(DATA / "offices.csv", encoding="utf-8-sig")
    df["type"] = df["kind"].map(KIND)
    return df


def distance_km(lat, lon, lats, lons):
    lat, lon, lats, lons = (np.radians(np.asarray(v, dtype=float)) for v in (lat, lon, lats, lons))
    a = np.sin((lats - lat) / 2) ** 2 + np.cos(lat) * np.cos(lats) * np.sin((lons - lon) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def areas_near(lat, lon):
    points = area_points()
    return points.assign(km=distance_km(lat, lon, points["lat"], points["lon"])).sort_values("km").reset_index(drop=True)


def building_summary(df):
    """One row per office building, with sale rate, rent and a rough rent return."""
    rows = []
    for (region, building), part in df.groupby(["region", "building"], sort=False):
        buy = part[(part["kind"] != "rent") & (part["area_type"] == "carpet")]
        buy = buy if len(buy) else part[part["kind"] != "rent"]
        rent = part[part["kind"] == "rent"]
        sale_rate = buy["rate"].median() if len(buy) else np.nan
        rent_rate = rent["rate"].median() if len(rent) else np.nan
        built_up = len(buy) > 0 and (buy["area_type"] == "built-up").all()          # not comparable with carpet-area rent
        yearly = np.nan if built_up else rent_rate * 12 / sale_rate * 100
        rows.append({"region": region, "building": building, "place": part["place"].iloc[0], "units": len(part),
                     "sale_rate": sale_rate, "rent_rate": rent_rate, "return": yearly,
                     "built_up": built_up})
    return pd.DataFrame(rows)


def parse_places(data, lat, lon, limit=40):
    found = {}
    for item in data.get("elements", []):
        tags = item.get("tags", {})
        spot = item if "lat" in item else item.get("center", {})
        name = tags.get("name:en") or tags.get("name")
        if not name or "lat" not in spot:
            continue
        kind = "Office" if "office" in tags else "Commercial building"
        detail = tags.get("office", "").replace("_", " ")
        metres = float(distance_km(lat, lon, spot["lat"], spot["lon"])) * 1000
        if name not in found or metres < found[name]["Distance (m)"]:
            found[name] = {"Name": name, "What": kind + (f": {detail}" if detail not in ("", "yes") else ""),
                           "Floor": tags.get("addr:floor") or tags.get("level") or "", "Distance (m)": round(metres)}
    return pd.DataFrame(sorted(found.values(), key=lambda r: r["Distance (m)"])[:limit])


@st.cache_data(ttl=3600, show_spinner="Asking OpenStreetMap...")
def places_around(lat, lon, metres):
    """Named offices and commercial buildings around a point. Sends the point to the OpenStreetMap server."""
    around = f"(around:{int(metres)},{lat:.5f},{lon:.5f})"
    query = (f'[out:json][timeout:20];(nwr["office"]["name"]{around};'
             f'nwr["building"~"^(office|commercial)$"]["name"]{around};);out center 150;')
    request = urllib.request.Request("https://overpass-api.de/api/interpreter",
                                     data=urllib.parse.urlencode({"data": query}).encode(),
                                     headers={"User-Agent": "mumbai-house-price-app/1.0 (learning project)"})
    with urllib.request.urlopen(request, timeout=25) as reply:
        return parse_places(json.loads(reply.read(5_000_000)), lat, lon)
