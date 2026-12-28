"""Mumbai House Price Predictor.   Run:  python -m streamlit run app.py

This file only opens the page. The work is done in src: pricing (prices), places (areas) and ui (screens).
"""
import streamlit as st

from src.ui import data, scene
from src.ui.tabs import area_guide, explore, near_me, predict, real_prices, shortlist

st.set_page_config(page_title="Mumbai House Prices", page_icon=":material/apartment:", layout="wide")

LOOK = scene.look()
scene.show(LOOK)          # first, so the header is there at once and the switch answers fast
d = data.load()

st.markdown(f"""<style>
.price {{font-size: 3.1rem; font-weight: 600; line-height: 1.15; font-variant-numeric: tabular-nums; color: {LOOK["chart"]}; letter-spacing: -0.02em;}}
.tax {{display: inline-block; font-size: 1rem; font-weight: 500; letter-spacing: 0; color: {LOOK["quiet"]};}}
.muted {{color: {LOOK["quiet"]};}}  .small {{font-size: .92rem; margin-top: .25rem;}}
</style>""", unsafe_allow_html=True)

screens = {"Predict a price": predict, "Near me": near_me, "Area guide": area_guide, "Shortlist": shortlist, "Real prices": real_prices, "Explore areas": explore}
for tab, screen in zip(st.container(key="page").tabs(list(screens)), screens.values()):
    with tab:
        screen.render(d)
