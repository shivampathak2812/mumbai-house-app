"""Mumbai house price model: data preparation, features and training."""
import numpy as np
import pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score
from sklearn.model_selection import KFold, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.paths import DATA

DATA_FILE = DATA / "mumbai_listings.csv"
CATEGORIES = ["type", "region", "status", "age"]
BASE = ["bhk", "area", "log_area", "area_per_bhk", "type_code", "region_code", "status_code", "age_code"]


# %% Load the data
def load_data():
    df = pd.read_csv(DATA_FILE)
    # The listings file writes "Reputed Builder" when it does not know the builder. Without it, the name is the one people use.
    df["locality"] = df["locality"].astype(str).str.replace(r"^Reputed Builder\s+(?=\w)", "", regex=True)
    df["region"] = df["region"].replace({"Khar West": "Khar", "MATUNGA WEST": "Matunga", "Mahim West": "Mahim"})
    df["building"] = clean_name(df["locality"]) + "|" + df["region"]
    df["log_rate"] = np.log(df["price_lakh"] / df["area"])      # the target: log of price per sq ft
    return df


def clean_name(name):
    return name.str.lower().str.replace(r"\W+", " ", regex=True).str.strip()


def add_basics(df, levels):
    """Simple columns that come straight from one listing."""
    df = df.copy()
    df["log_area"] = np.log(df["area"])
    df["area_per_bhk"] = df["area"] / df["bhk"]
    for col in CATEGORIES:
        df[col + "_code"] = pd.Index(levels[col]).get_indexer(df[col])      # -1 means not seen before
    return df


# %% What do we know about the region and the building?
def price_history(known, new):
    """Look up the usual rate of the region and the building in `known`, for each row of `new`.

    With few listings the average is unreliable, so it is pulled towards the wider average.
    """
    overall = known["log_rate"].mean()
    region = known.groupby("region")["log_rate"].agg(["mean", "count", "std"])
    region["rate"] = (region["mean"] * region["count"] + overall * 10) / (region["count"] + 10)

    extra = known["log_rate"] - known["region"].map(region["rate"])
    building = pd.DataFrame({"building": known["building"], "extra": extra, "log_area": known["log_area"]})
    building = building.groupby("building").agg(total=("extra", "sum"), count=("extra", "size"), log_area=("log_area", "mean"))

    region_rate = new["region"].map(region["rate"]).fillna(overall)
    count = new["building"].map(building["count"]).fillna(0)
    return pd.DataFrame({
        "region_rate": region_rate,
        "region_spread": new["region"].map(region["std"]),
        "building_rate": region_rate + new["building"].map(building["total"]).fillna(0) / (count + 3),
        "building_count": count,
        "size_vs_building": new["building"].map(building["log_area"]) - new["log_area"],
    }, index=new.index).fillna(0)


def make_features(known, new):
    return pd.concat([new[BASE], price_history(known, new)], axis=1)


def training_features(train):
    """Each training row gets its history from the OTHER rows, so it never sees its own price."""
    parts = [price_history(train.iloc[a], train.iloc[b])
             for a, b in KFold(10, shuffle=True, random_state=1).split(train)]
    return pd.concat([train[BASE], pd.concat(parts).loc[train.index]], axis=1)


# %% The final model: the average of two tree models
def make_boosting():
    return HistGradientBoostingRegressor(max_iter=1200, learning_rate=0.04, max_leaf_nodes=63,
                                         min_samples_leaf=15, l2_regularization=3, random_state=0)


def make_forest():
    # 60 trees were as exact as 300 in tests and need 0.5 GB of memory instead of 1.4 GB
    return ExtraTreesRegressor(60, min_samples_leaf=2, max_features=0.6, n_jobs=-1, random_state=0)


class PriceModel:
    def fit(self, train):
        self.levels = {c: sorted(train[c].unique()) for c in CATEGORIES}
        self.known = add_basics(train, self.levels).reset_index(drop=True)
        x, y = training_features(self.known), self.known["log_rate"]
        self.models = [make_boosting().fit(x, y), make_forest().fit(x, y)]
        return self

    def predict(self, listings):
        rows = add_basics(listings, self.levels)
        x = make_features(self.known, rows)
        log_rate = np.mean([m.predict(x) for m in self.models], axis=0)
        return np.exp(log_rate) * rows["area"].to_numpy()        # price in lakh


# %% Simpler models, for comparison
def linear_model(columns, categories=()):
    steps = [(StandardScaler(), columns)]
    if categories:
        steps.append((OneHotEncoder(handle_unknown="ignore", min_frequency=20), list(categories)))
    return make_pipeline(make_column_transformer(*steps), LinearRegression())


def scores(actual, predicted):
    miss = np.abs(predicted - actual) / actual
    return {"R2": r2_score(actual, predicted), "Middle error %": np.median(miss) * 100,
            "Within 20%": np.mean(miss <= 0.20) * 100}


def train_all():
    df = load_data()
    train, test = train_test_split(df, test_size=0.2, random_state=42)
    levels = {c: sorted(train[c].unique()) for c in CATEGORIES}
    a, b = add_basics(train, levels), add_basics(test, levels)
    actual, table = test["price_lakh"].to_numpy(), {}

    size = linear_model(["log_area", "bhk"]).fit(a, np.log(a["price_lakh"]))
    table["Linear: size only"] = scores(actual, np.exp(size.predict(b)))
    place = linear_model(["log_area", "bhk"], CATEGORIES).fit(a, np.log(a["price_lakh"]))
    table["Linear: size + region"] = scores(actual, np.exp(place.predict(b)))
    boost = make_boosting().fit(a[BASE], a["log_rate"])
    table["Gradient Boosting"] = scores(actual, np.exp(boost.predict(b[BASE])) * b["area"].to_numpy())
    final = PriceModel().fit(train)
    predicted = final.predict(test)
    table["Final: + building history"] = scores(actual, predicted)

    result = test.assign(predicted=predicted, known_building=test["building"].isin(set(train["building"])))
    return final, pd.DataFrame(table).T, result
