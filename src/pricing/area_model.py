"""The price model trained on 2026 carpet-area prices. Used when a building has no price of its own.

Target: log of price per sq ft of CARPET area. It is regression, because the answer is a number.
The same inputs also train a small classifier that names the price group.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier, ExtraTreesRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.places import nearby as nb

GROUPS = ["Budget (under ₹1 Cr)", "Mid-range (₹1 to 2.5 Cr)", "Premium (₹2.5 to 6 Cr)", "Luxury (over ₹6 Cr)"]


def group_of(price_lakh):
    return np.digitize(price_lakh, [100, 250, 600])


def prepare(rows):
    """Keep real 2026 prices only and add the target and the map position."""
    points = nb.area_points().set_index("region")
    rows = rows[(rows["area"] > 0) & (rows["price_lakh"] > 0) & rows["region"].isin(points.index)]
    if "source" in rows:
        rows = rows[rows["source"] != "My own guess"]
    rows = rows.reset_index(drop=True)
    return _position(rows, points).assign(y=np.log(rows["price_lakh"] / rows["area"]), place=rows["building"].where(rows["building"] != "", rows["region"]))


def _position(rows, points=None):
    points = nb.area_points().set_index("region") if points is None else points
    return rows.assign(lat=rows["region"].map(points["lat"]), lon=rows["region"].map(points["lon"]), old=np.log(rows["model_price_lakh"] / rows["area"]),
                       brand=rows["locality"].astype(str).str.lower().str.split().str[0].fillna(""))


def features(known, rows, skip_own):
    """Size, BHK, the old model's view, and what nearby projects and the same builder charge."""
    if len(rows) > 500:                   # in parts, so thousands of buildings fit in memory
        return np.vstack([features(known, rows.iloc[i:i + 500], skip_own) for i in range(0, len(rows), 500)])
    p = known.groupby("place").agg(y=("y", "median"), lat=("lat", "first"), lon=("lon", "first"), old=("old", "median"), brand=("brand", "first"))
    km = np.hypot(np.subtract.outer(rows["lat"].to_numpy(), p["lat"].to_numpy()) * 111, np.subtract.outer(rows["lon"].to_numpy(), p["lon"].to_numpy()) * 105)
    allowed = np.ones(km.shape)
    if skip_own:                          # a project must not see its own price while training
        allowed = (rows["place"].to_numpy()[:, None] != p.index.to_numpy()[None, :]).astype(float)
    columns = [rows["bhk"], np.log(rows["area"]), rows["old"], rows["lat"], rows["lon"]]
    y, gap = p["y"].to_numpy(), (p["y"] - p["old"]).to_numpy()
    for reach in (1.0, 4.0):
        w = (np.exp(-km / reach) + 1e-9) * allowed
        columns += [w @ y / w.sum(1), w @ gap / w.sum(1)]
    near = columns[5]
    same = (rows["brand"].to_numpy()[:, None] == p["brand"].to_numpy()[None, :]) * np.exp(-km / 10) * allowed
    columns.append((same * (y[None, :] - near[:, None])).sum(1) / (same.sum(1) + 2))
    columns.append((np.exp(-km) * allowed).sum(1))
    return np.column_stack([np.asarray(c, float) for c in columns])


class AreaModel:
    def fit(self, rows):
        self.known = rows
        x, weight = features(rows, rows, True), 1 / rows.groupby("place")["y"].transform("size")
        self.trees = ExtraTreesRegressor(400, min_samples_leaf=3, max_features=0.6, random_state=0, n_jobs=-1).fit(x, rows["y"], sample_weight=weight)
        self.line = make_pipeline(StandardScaler(), Ridge(5)).fit(x, rows["y"], ridge__sample_weight=weight)
        self.classes = ExtraTreesClassifier(400, min_samples_leaf=2, max_features=0.6, random_state=0, n_jobs=-1).fit(x, group_of(rows["price_lakh"]), sample_weight=weight)
        return self

    def predict(self, homes):
        """Price in lakh. `homes` needs region, locality, bhk, area and model_price_lakh."""
        homes = _position(homes)
        x = features(self.known, homes, False)
        return np.exp((self.trees.predict(x) + self.line.predict(x)) / 2) * homes["area"].to_numpy(float)

    def predict_group(self, homes):
        return self.classes.predict(features(self.known, _position(homes), False))


def hidden_test(rows, folds=8):
    """Fair test: hide whole projects, train on the others, predict the hidden ones."""
    names = rows["place"].unique()
    ratio, right = [], []
    for _, hidden in KFold(folds, shuffle=True, random_state=0).split(names):
        test = rows["place"].isin(names[hidden])
        model = AreaModel().fit(rows[~test].reset_index(drop=True))
        part = rows[test]
        ratio.extend(part["price_lakh"] / model.predict(part))
        right.extend(model.predict_group(part) == group_of(part["price_lakh"]))
    return np.array(ratio), float(np.mean(right))
