"""Quick checks before a demo or after a change. They use no internet and no Tavily credits, and change no data.

    python -m unittest
"""
import unittest
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from src.paths import DATA, ROOT
from src.places import areas as ar
from src.places import photos
from src.pricing import live
from src.ui.common import amount, in_lakh, rupees


class Money(unittest.TestCase):
    def test_how_prices_are_written(self):
        self.assertEqual(rupees(85), "₹85.0 lakh")
        self.assertEqual(rupees(305), "₹3.05 Cr")
        self.assertEqual(amount(110000), "₹1,10,000")

    def test_budget_is_typed_in_crore(self):
        self.assertEqual(in_lakh(9), 900)
        self.assertEqual(in_lakh(900), 900)      # 900 can only mean lakh


class Data(unittest.TestCase):
    def test_every_low_cost_home_is_in_a_known_area(self):
        homes = pd.read_csv(DATA / "budget_homes.csv", encoding="utf-8-sig")
        self.assertEqual(set(homes["region"]) - set(ar.base().index), set())


class Prices(unittest.TestCase):
    def test_one_website_does_not_decide_for_a_township(self):
        """Three dated prices of one old tower stood against many flats for sale at a higher rate."""
        row = lambda area, price, site, sale, dated: {"kind": "price", "sale": sale, "bhk": 2.0, "area": area, "area_type": "carpet", "price_lakh": price,
                                                      "rate": price * 1e5 / area, "page_date": pd.Timestamp.today().strftime("%Y-%m") if dated else "", "trust": 1.0 if dated else 0.6, "site": site}
        tower = [row(620, 109, "a", "new", True), row(775, 138, "a", "new", True), row(780, 139, "a", "new", True)]
        others = [row(640 + n, 135 + n, "b", "resale", False) for n in range(8)] + [row(642, 134, "c", "new", False), row(650, 137, "d", "new", False)]
        price = live.estimate(pd.DataFrame(tower + others), 2, 647, True, 22000)["price"]
        self.assertTrue(128 < price < 142, price)

    def test_area_rate_stays_inside_what_property_sites_publish(self):
        rows = ar.market(pd.DataFrame({"buildings": {"Airoli": 9}, "rate": {"Airoli": 40000.0}}))
        self.assertTrue(21000 <= rows["rate"]["Airoli"] <= 25250, rows["rate"]["Airoli"])
        ranged = rows[rows["low"].notna()]
        self.assertTrue(((ranged["rate"] >= ranged["low"]) & (ranged["rate"] <= ranged["high"])).all())

    def test_thane_east_lists_its_own_buildings(self):
        old = pd.read_csv(DATA / "mumbai_listings.csv")
        names = " ".join(old.loc[old["region"] == "Thane East", "locality"])
        self.assertNotIn("Godrej Ascend", names)
        self.assertGreaterEqual(live.load().query("region == 'Thane East' and kind == 'price'")["building"].nunique(), 15)


class Photos(unittest.TestCase):
    def test_only_photos_of_this_building_are_chosen(self):
        page = lambda url, title, pictures: {"url": url, "title": title, "images": [{"url": u, "description": d} for u, d in pictures]}
        answer = {"results": [
            page("https://www.rustomjee.com/projects/rustomjee-urbania-thane/", "Rustomjee Urbania Thane West",
                 [("https://r.com/tower.jpg", "High-rise towers"), ("https://r.com/logo.png", "Logo"), ("https://r.com/room.jpg", "Interior of a living room"),
                  ("https://r.com/rustomjee-urbania-2.jpg", "Several scooters parked beside a building")]),
            page("https://www.x.com/new-projects-in-thane", "New projects in Thane", [("https://x.com/lodha-amara.jpg", "A tower")]),
            page("https://y.com/rustomjee-urbania-virar", "Rustomjee Urbania Virar West", [("https://y.com/rustomjee-urbania.jpg", "A tower")])]}
        self.assertEqual([x[0] for x in photos.choose(answer, "Rustomjee Urbania", "Thane West")], ["https://r.com/tower.jpg"])


    def test_a_link_with_spaces_does_not_stop_the_search(self):
        self.assertFalse(photos.works("https://localhost:1/Runwal Gardens Phase I.jpg"))
        answer = {"results": [{"url": "https://r.com/runwal-gardens-dombivli", "title": "Runwal Gardens Dombivli",
                               "images": [{"url": "https://r.com/Runwal Gardens Phase I.jpg?width=900&height=600", "description": "A tower"}]}]}
        self.assertEqual(photos.choose(answer, "Runwal Gardens", "Dombivali")[0][0], "https://r.com/Runwal%20Gardens%20Phase%20I.jpg?width=900&height=600")

    def test_a_list_of_homes_is_not_one_home(self):
        page = {"title": "KDC Central Heights in Mumbra", "url": "https://example.com/projects/kdc-central-heights",
                "text": "Configurations 1 BHK, 2 BHK Carpet Area 400 - 550 Sq.ft INR 45.0 Lacs Onwards"}
        rows, _ = live.read_page(page, "KDC Central Heights", "Mumbra")
        self.assertEqual({(r["bhk"], r["area"]) for r in rows if r["kind"] == "size"}, {(1.0, 400.0), (2.0, 550.0)})
        self.assertFalse([r for r in rows if r["kind"] == "price" and r["bhk"] == 2.0])

    def test_a_short_name_is_not_a_longer_one(self):
        self.assertTrue(live.names_it("Accord", "Andheri West", "Accord CHS Andheri West, Mumbai"))
        for other in ("Accord Bindra One Andheri East", "Unique Accord Mira Road", "Flats by Accord in Mumbai"):
            self.assertFalse(live.names_it("Accord", "Andheri West", other), other)


class App(unittest.TestCase):
    def test_app_opens_and_gives_a_price(self):
        with patch.object(live, "key", return_value=""), patch("src.places.guide.fetch_news", return_value=[]):
            app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=600).run()
            self.assertEqual(len(app.exception), 0)
            next(x for x in app.button if x.label == "Get price").click()
            app.run()
            self.assertEqual(len(app.exception), 0)
            self.assertIn("Rate per sq ft", [x.label for x in app.metric])


if __name__ == "__main__":
    unittest.main()
