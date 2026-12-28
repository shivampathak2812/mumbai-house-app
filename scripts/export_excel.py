"""Put all the app's data into one Excel file: reports/Mumbai_House_Data.xlsx

    python -m scripts.export_excel

collect_prices.py also does this at the end. The app itself keeps using the CSV files, so editing the Excel changes nothing there.
"""
from datetime import datetime

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from src.pricing import builder as bd
from src.pricing import live
from src.pricing import model as m
from src.pricing import summary as sm
from src.paths import DATA, REPORTS

FILE = REPORTS / "Mumbai_House_Data.xlsx"
FONT = "Arial"


def read(name):
    path = DATA / name
    return pd.read_csv(path, encoding="utf-8-sig") if path.exists() else pd.DataFrame()


def all_prices(found, listed, official, people):
    """Every 2026 price in one table. The rate is always per sq ft of carpet area."""
    parts = []
    if len(found):
        parts.append(pd.DataFrame({"Building": found["building"], "Area": found["region"], "BHK": found["bhk"], "Size (sq ft)": found["area"], "Size type": found["area_type"],
                                   "Price (₹ lakh)": found["price_lakh"], "Carpet rate (₹ per sq ft)": found["rate"], "New or resale": found["sale"].str.capitalize(),
                                   "From": "Property website", "Website": found["site"], "Page date": found["page_date"], "Collected on": found["checked_on"], "Link": found["url"]}))
    if len(listed):
        parts.append(pd.DataFrame({"Building": listed["locality"], "Area": listed["region"], "BHK": listed["bhk"], "Size (sq ft)": listed["area"], "Size type": "carpet",
                                   "Price (₹ lakh)": listed["price_lakh"], "Carpet rate (₹ per sq ft)": listed["price_lakh"] * 1e5 / listed["area"], "New or resale": listed["age"],
                                   "From": "2026 price list", "Website": listed["source_url"].str.extract(r"//(?:www\.)?([^/]+)")[0], "Page date": listed["updated"],
                                   "Collected on": "2026-12-23", "Link": listed["source_url"]}))
    if len(official):
        parts.append(pd.DataFrame({"Building": official["building"], "Area": official["area"], "BHK": official["bhk"], "Price (₹ lakh)": official["price_lakh"], "New or resale": "New",
                                   "From": "Builder's own website", "Website": official["url"].str.extract(r"//(?:www\.)?([^/]+)")[0], "Collected on": official["checked_on"], "Link": official["url"]}))
    if len(people):
        parts.append(pd.DataFrame({"Building": people["locality"], "Area": people["region"], "BHK": people["bhk"], "Size (sq ft)": people["area"], "Size type": "carpet",
                                   "Price (₹ lakh)": people["price_lakh"], "Carpet rate (₹ per sq ft)": people["price_lakh"] * 1e5 / people["area"], "New or resale": people["age"],
                                   "From": "Entered in the app: " + people["source"], "Collected on": people["saved_on"].astype(str).str[:10]}))
    return pd.concat(parts, ignore_index=True).sort_values(["Area", "Building", "BHK", "Size (sq ft)"]) if parts else pd.DataFrame()


def add_sheet(book, name, table, widths):
    sheet = book.create_sheet(name)
    sheet.append(list(table.columns))
    for row in table.astype(object).where(table.notna(), None).itertuples(index=False):
        sheet.append([x.item() if isinstance(x, np.generic) else x for x in row])
    for cell in sheet[1]:
        cell.font, cell.fill = Font(name=FONT, bold=True, color="FFFFFF"), PatternFill("solid", fgColor="0F5A78")
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    formats = {"lakh": "#,##0.0", "sq ft": "#,##0", "BHK": "0.#"}
    body, link = Font(name=FONT, size=10), Font(name=FONT, size=10, color="0563C1", underline="single")
    for i, title in enumerate(table.columns, 1):
        sheet.column_dimensions[get_column_letter(i)].width = widths.get(title, 14)
        style = next((f for word, f in formats.items() if word in title), None)
        if title == "BHK":
            style = "General"
        is_link = title == "Link" and len(table) < 60000
        for (cell,) in sheet.iter_rows(min_row=2, min_col=i, max_col=i):
            cell.font = body
            if style:
                cell.number_format = style
            if is_link and cell.value:
                cell.hyperlink, cell.font = cell.value, link
    sheet.row_dimensions[1].height = 32
    sheet.freeze_panes = "B2"
    sheet.auto_filter.ref = sheet.dimensions


def export():
    found, listed, official, people, old = live.load(), read("web_prices.csv"), bd.load(), read("user_prices.csv"), read("mumbai_listings.csv")
    found = found[~found["kind"].isin(["none", "size"])]
    listed["building"] = m.clean_name(listed["locality"]) + "|" + listed["region"]
    listed["rate"] = listed["price_lakh"] * 1e5 / listed["area"]
    if len(people):
        people["building"], people["rate"] = m.clean_name(people["locality"].astype(str)) + "|" + people["region"], people["price_lakh"] * 1e5 / people["area"]
    else:
        people = pd.DataFrame(columns=["building", "rate", "source", "age", "saved_on", "id", "area", "price_lakh", "bhk", "locality", "region"])
    short, prices = sm.summary(found, listed, people), all_prices(found, listed, official, people)
    owner = pd.DataFrame({"Building": official["building"], "Area": official["area"], "Builder": official["builder"], "Plan on the website": official["plan"], "BHK": official["bhk"],
                          "Starting price (₹ lakh)": official["price_lakh"], "Checked on": official["checked_on"], "Link": official["url"]}).sort_values(["Builder", "Building", "BHK"])
    old = pd.DataFrame({"Building": old["locality"], "Area": old["region"], "BHK": old["bhk"], "Type": old["type"], "Size (sq ft)": old["area"], "Status": old["status"],
                        "New or resale": old["age"], "Price (₹ lakh)": old["price_lakh"], "Rate (₹ per sq ft)": old["price_lakh"] * 1e5 / old["area"]})
    book = Workbook()
    about = book.active
    about.title = "About"
    lines = [("Mumbai house price data", ""), ("Made on", datetime.now().strftime("%d %b %Y, %H:%M")), ("", ""), ("Sheet", "What it holds"),
             ("Building summary", f"{len(short):,} lines. One line for each home type: carpet size, price, range and source. It can differ a little from the app, which also uses the model."),
             ("All prices", f"{len(prices):,} prices collected in 2026, each with its link."),
             ("Builder prices", f"{len(owner):,} starting prices read from the builders' own websites."),
             ("Old listings", f"{len(old):,} older listings that trained the model. They have no date, and do not say if the size is carpet or built-up."), ("", ""),
             ("Unit", "100 lakh = 1 crore. Taxes are not included unless a website adds them."),
             ("Rate", "Per sq ft of carpet area. Built-up sizes count as 85% carpet, super built-up as 70%. Old listings use the size as printed."),
             ("Prices are", "Mostly asking prices, not final deal prices."),
             ("Changing this file", "Does not change the app. The app reads the CSV files in the data folder.")]
    for line in lines:
        about.append(line)
    for row in about.iter_rows():
        for cell in row:
            cell.font, cell.alignment = Font(name=FONT, size=11, bold=cell.column == 1), Alignment(wrap_text=True, vertical="top")
    about["A1"].font = Font(name=FONT, size=16, bold=True, color="0F5A78")
    about.column_dimensions["A"].width, about.column_dimensions["B"].width = 30, 95
    wide = {"Building": 34, "Area": 20, "Link": 60, "From": 30, "Website": 26, "Price from": 26, "Plan on the website": 28, "Page date": 15, "Status": 20, "Type": 18}
    for name, table in (("Building summary", short), ("All prices", prices), ("Builder prices", owner), ("Old listings", old)):
        add_sheet(book, name, table, wide)
    REPORTS.mkdir(exist_ok=True)
    try:
        book.save(FILE)
        return FILE
    except PermissionError:               # the file is open in Excel
        other = FILE.with_name(f"Mumbai_House_Data_{datetime.now():%Y%m%d_%H%M}.xlsx")
        book.save(other)
        return other


if __name__ == "__main__":
    print("Making the Excel file, up to a minute...")
    print("Saved:", export())
