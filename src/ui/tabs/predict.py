"""Tab 1, Predict a price: the form on the left, the price on the right."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.places import areas as ar
from src.places import guide as g
from src.places import photos
from src.places import projects as pj
from src.pricing import builder as bd
from src.pricing import feedback as fb
from src.pricing import live
from src.pricing import model as m
from src.ui import photo, scene
from src.ui.common import STATUS_COLOR, amount, building_table, in_lakh, match_word, plain, rate_note, rupees, show, web_table

ANY = "Not listed / not sure"
TAX_NOTE = "Stamp duty and registration, plus GST if the home is under construction. Parking, club and society charges can also be extra."
SIZE_TYPES = {"Carpet": 1.0, "Built-up": live.TO_CARPET["built-up"], "Super built-up": live.TO_CARPET["super built-up"]}      # share that is carpet area

OLD_NOTE = "These come from an undated listings file and are well below 2026 prices. Use them to compare areas, not as today's price."
NEW_NOTE = ("Prices are worked out per sq ft of carpet area, from 2026 prices. Most of those are new projects, so an older resale home may cost less.")


def shown_size(carpet, size_type):
    return int(min(max(round(carpet / SIZE_TYPES[size_type]), 150), 15000))


def new_size_type(home_key, carpet):
    """Another size type is the same home, so the size the app filled in changes with it. A size that a person typed stays."""
    if st.session_state.get(f"size_{home_key}") in [shown_size(carpet, x) for x in SIZE_TYPES]:
        st.session_state[f"size_{home_key}"] = shown_size(carpet, st.session_state[f"type_{home_key}"])


def show_photos(place, building, region, pictures):
    photo.card(place, building.title() if building.islower() else building, region, photos.map_link(building, region), pictures, lambda link: link and photos.hide(building, region, link))


def render(d):
    df, real, price_model, web, learn, after_learning, new_model, priced_areas, building_now, all_areas, regions = d.df, d.real, d.price_model, d.web, d.learn, d.after_learning, d.new_model, d.priced_areas, d.building_now, d.all_areas, d.regions
    LOOK = scene.current()
    SOFT = LOOK["dots"]
    ACCENT = LOOK["accent"]

    left, right = st.columns([5, 9], gap="large")
    wait = right.empty()
    with left.container(key="form"):
        region = st.selectbox("Area", regions, index=regions.index("Andheri West"))
        chosen_area, larger = region, ar.part_of(region)
        named, online = {}, live.load()          # every building known in this area, each written one way only
        area_of = {}
        for region in [chosen_area] + [larger] * bool(larger):
            here = df[df["region"] == region]
            for name in [*here["locality"].value_counts().index, *learn.loc[learn["region"] == region, "locality"], *online.loc[(online["region"] == region) & (online["kind"] != "none"), "building"],
                         *building_now.loc[building_now["region"] == region, "name"], *d.names_only.loc[d.names_only["region"] == region, "name"], *bd.names_in(region)]:
                if pj.squash(name) and pj.squash(name) not in named:
                    named[pj.squash(name)], area_of[name] = name, region
        building = st.selectbox("Building or project", [ANY] + sorted(named.values()),
                                accept_new_options=True, key=f"building_{chosen_area}",
                                help="Choose it, or type any building name and press Enter. The app then works out its price.") or ANY
        if building != ANY and pj.squash(building) not in named:      # only a part of a name was typed
            same = [name for name in named.values() if f" {live._words(building)} " in f" {live._words(name)} "]
            if len(same) == 1:
                building = same[0]
                st.caption(f"Showing **{plain(building)}**, the only building in the list with that name.")
        region = area_of.get(building, chosen_area)      # a building of the larger area keeps its prices under that name
        here = df[df["region"] == region]
        if larger:
            st.caption(f"{chosen_area} is a part of {larger}, so the buildings of {larger} are in this list too.")
        bhk = st.segmented_control("BHK", [1, 2, 3, 4, 5], default=2, key="bhk") or 2

        # Prices and sizes of this building come first, so that the size box can start at its real carpet size
        known = building != ANY
        building_key = m.clean_name(pd.Series([building]))[0] + "|" + region
        found, trouble, extra = None, "", st.session_state.setdefault("live_notes", {})
        spot = f"{building}|{region}"
        if known:
            found = live.saved(building, region)
            failed = st.session_state.setdefault("live_failed", {})
            if found is None and spot in failed:
                trouble = failed[spot]
            elif found is None and live.key():
                scene.waiting(wait)
                try:
                    pages = live.search(building, region, live.key())
                    found, other_areas = live.collect(pages, building, region)
                    live.store(found, building, region)
                    try:
                        pj.remember(pj.facts(pages, building, region))      # Near me then shows it too
                    except Exception:
                        pass
                    extra[spot] = (other_areas, live.suggestions(pages, building))
                except live.LiveError as error:
                    trouble = failed[spot] = str(error)
                finally:
                    wait.empty()
            if found is None:                 # no search possible now: older prices are better than none
                found = live.saved(building, region, days=365)
                trouble = "" if found is not None and len(found) else trouble
        homes_known, sites, unsure = [], 0, []
        if known:
            same_name = building_now[(building_now["region"] == region) & (building_now["name"].map(pj.squash) == pj.squash(building))]
            homes_known, sites, unsure = live.homes_here(
                found, [(web.loc[web["building"] == building_key, "bhk"], "homebazaar.com"), (bd._pick(bd.load(), building, region)["bhk"], "builder"),
                (real.loc[real["building"] == building_key, "bhk"], "person"),
                        ([x for text in same_name["bhk"] for x in text.split(", ") if x], "project list")], here.loc[here["building"] == building_key, "bhk"])
        no_such_home = sites >= 2 and len(homes_known) > 0 and bhk not in [*homes_known, *unsure]      # 2 or more sources name its homes, and none has this BHK
        if bhk in unsure:
            st.caption(f"Only one website lists a {bhk} BHK in this building. Check with the building before you rely on its price.")
        sizes, rough = live.carpet_sizes(found, web, building_key, bhk) if known else ([], True)

        match = here[here["bhk"] == bhk]
        in_building = match[match["locality"] == building]
        new_here = web[(web["region"] == region) & (web["bhk"] == bhk)]
        new_building = new_here[new_here["locality"] == building]
        old_sizes = [x.assign(area=x["area"] * 0.7) for x in (in_building, match, df[df["bhk"] == bhk])]      # old sizes are not carpet area
        typical = next(x for x in (new_building, new_here, *old_sizes) if len(x))
        z1, z2 = st.columns(2)
        home_key = f"{region}_{building}_{bhk}"
        usual_size = sizes[0] if sizes else typical["area"].median()
        size_type = z2.selectbox("Size type", list(SIZE_TYPES), key=f"type_{home_key}", on_change=new_size_type, args=(home_key, usual_size),
                                 help="Carpet is the floor inside the home. Built-up adds walls and balcony. Super built-up adds lobby and lift.")
        st.session_state.setdefault(f"size_{home_key}", shown_size(usual_size, size_type))
        given_size = z1.number_input("Size (sq ft)", 150, 15000, step=10, key=f"size_{home_key}",
                                     help="Starts at this building's own size when it is known, otherwise at the usual size in the area")
        area = max(150, round(given_size * SIZE_TYPES[size_type]))
        if size_type != "Carpet":
            fits = lambda size: not rough and any(abs(size / x - 1) <= .05 for x in sizes)
            if fits(given_size) and not fits(area):      # the number typed is this building's carpet size, so do not shrink it
                area = given_size
                st.caption(f"{given_size:,} sq ft is the carpet size of the {bhk} BHK in this building, so the price is for {area:,} sq ft of carpet area.")
            else:
                st.caption(f"About {area:,} sq ft of carpet area. This share is a usual value, so use the real carpet size if you have it.")
        c1, c2 = st.columns(2)
        status = c1.selectbox("Status", ["Ready to move", "Under Construction", "Redevelopment"],
                              help="Redevelopment: the old building is replaced by a new one. The app takes today's price of the old home and adds the gain.")
        redo = status == "Redevelopment"
        age = c2.selectbox("New or resale", ["New", "Resale", "Unknown"], index=0 if status == "Under Construction" else 1,
                           key=f"age_{status}")
        gain = 0
        if redo:
            gain = st.number_input("Price gain after redevelopment (%)", 0, 150, ar.USUAL_GAIN, step=5, key="gain")
            zone = ar.zone_of(region)
            seen = ar.NEW_OVER_OLD.get(zone)
            st.caption(f"In a 2025 study, new homes in {'Thane' if zone == 'Thane' else zone or 'this area'} cost {seen}% more than resale homes." if seen
                       else "No study was found for this side of the city. Across Mumbai city, new homes cost 23% more than resale homes in 2025.")
        with st.expander("Property type"):
            kind = st.selectbox("Property type", ["Apartment", "Studio Apartment", "Independent House", "Villa", "Penthouse"],
                                label_visibility="collapsed")
        choice = (region, building, bhk, area, status, age, kind, gain)
        if st.button("Get price", type="primary", icon=":material/calculate:", width="stretch"):
            st.session_state["asked_for"] = choice

    # The price shows only after the button, and only for exactly these choices
    if st.session_state.get("asked_for") != choice:
        with right:
            changed = "asked_for" in st.session_state
            with st.container(key="answer"):
                st.markdown(f'<div class="price" style="font-size:1.9rem">{"The home has changed" if changed else "Choose a home to see its price"}</div>'
                            f'<div class="muted" style="margin-top:.4rem">Pick the area, building and BHK on the left, then press Get price{" to see its new price" if changed else ""}.</div>', unsafe_allow_html=True)
            if region in all_areas.index:
                about = all_areas.loc[region]
                st.markdown(f"**{region} at a glance**")
                a, b, c = st.columns(3)
                a.metric("Home rate per sq ft", amount(about["rate"]) if about["rate"] == about["rate"] else "Not found yet", border=True)
                a.caption(rate_note(about))
                b.metric("Office rent per sq ft a month", f"{amount(about['rent_low'])} to {amount(about['rent_high'])}" if about["rent"] == about["rent"] else "Not found yet", border=True)
                c.metric("Area type", about["use"], border=True)
            rising_here = building_now[(building_now["region"] == region) & (building_now["status"] != pj.READY)]
            if len(rising_here):
                st.markdown(f"**Homes being built in {region}**")
                building_table(rising_here.assign(day=rising_here["ready_by"].map(lambda x: pj.when(x)[0])).sort_values(["day", "name"]).head(6), short=True)
    elif no_such_home:
        with right.container(border=True):
            st.markdown(f":red-badge[No {bhk} BHK here]")
            st.markdown(f"**{plain(building)} has no {bhk} BHK in any price list we found, so no price is shown.**")
            st.markdown(f"Homes found here: **{', '.join(f'{x:g}' for x in homes_known)} BHK**. Choose one of these on the left, then press **Get price**.")
    else:
        home = pd.DataFrame([{"bhk": bhk, "type": kind, "locality": building, "area": area, "region": region,
                              "status": "Ready to move" if redo else status, "age": age,
                              "building": building_key}])
        model_price = float(price_model.predict(home)[0])
        low, high = np.quantile(after_learning, [0.1, 0.9])

        def without_building(home, old_price, building_key=""):
            """The model's price. The 2026 model needs known prices within 3 km. Farther away the corrected listings model did better in tests."""
            if live.nearest_km(region, priced_areas) < 3:
                return float(new_model.predict(home.assign(model_price_lakh=old_price))[0])
            return old_price * fb.multiplier(learn, region, building_key)

        def like_the_market(price):
            """Pull an estimate towards the published rate of the area: all the way with few known buildings, 40% otherwise (this did best in tests)."""
            if region not in all_areas.index or all_areas["basis"][region] not in (ar.PUBLISHED, ar.DEALS, ar.AROUND):
                return price
            usual_homes = [home.assign(locality="", building="", bhk=2, area=650, type="Apartment", status="Ready to move", age=x) for x in ("New", "Resale")]
            usual_rate = np.mean([without_building(x, float(price_model.predict(x)[0])) for x in usual_homes]) * 1e5 / 650
            return price * (all_areas["rate"][region] / usual_rate) ** (0.4 if all_areas["buildings"][region] >= 3 else 1)

        price = without_building(home, model_price, home["building"][0] if building != ANY else "")
        plain_home = home.assign(locality="", building="")
        area_price = without_building(plain_home, float(price_model.predict(plain_home)[0]))
        if known:
            bd.refresh(building, region, live.key())
        answer = live.answer_for(building, region, home["building"][0], bhk, area, age == "Resale", area_price * 1e5 / area, found, web, real) if known else None
        if answer:
            price, low, high = answer["price"], answer["low"] / answer["price"], answer["high"] / answer["price"]
        else:
            price = like_the_market(price)
        already_new = redo and ((known and (same_name["status"] != pj.READY).any()) or bool(answer and answer["lead"] == "builder"))
        today = price
        if redo and not already_new:
            price *= 1 + gain / 100
        rate, usual = price * 1e5 / area, here["rate"].median()
        size_note = f"For {area:,} sq ft of carpet area" + (", the usual size here" if known and (rough or not sizes) and abs(area - usual_size) <= 1 else "")

        def spread(name):
            return name, rupees(price * low), rupees(price * high), (1 - low) / (high - low) if high > low else .5

        with right:
            said, asked = st.columns([7, 5])
            with said.container(key="answer", height="stretch"):
                if answer:
                    scene.price_figure("Price after redevelopment" if redo and not already_new else "Price of this building", rupees(price), TAX_NOTE,
                                       spread("Likely range"), [size_note])
                    read = answer["used"]["site"].nunique()
                    colour = {"Good": "green", "Fair": "orange", "Weak": "red"}[answer["level"]]
                    label = {"builder": "Builder's website price", "deal": "From a registered deal", "person": "From a price you added",
                             "list": "From the 2026 price list"}.get(answer["lead"], match_word(answer["level"], read))
                    st.markdown(f":{colour}-badge[{label}] {answer['count']} price{'s' * (answer['count'] > 1)} from {read} source{'s' * (read > 1)}"
                                + (f", {answer['sites']} close to this price" if answer["sites"] < read else ""),
                                help="The builder's own website leads when it shows a price. Then a price you added, then the 2026 price list, then the middle of all prices found. "
                                     "For that middle: a Strong match is 3 or more sources that agree, Fair is 2 or more. With only 1 source, or sources that differ, check the price with the building.")
                else:
                    title = "Area estimate: this building's own price was not found" if known else "Area estimate, not one building"
                    st.markdown(":orange-badge[Estimate]")
                    scene.price_figure(title, f"about {rupees(price)}", TAX_NOTE, spread("Wide range"), [size_note], small=True)
                    st.caption("This is only what similar homes in the area cost. " + ("Add a price you know, on the right." if known else "Choose or type a building for its own price."))
                if redo and already_new:
                    st.info("This building is already a new project, so its price already includes redevelopment. Nothing was added.", icon=":material/info:")
                elif redo:
                    st.markdown(f"Today, as an old building: **{rupees(today)}**  \nGain added: **{gain}%**, that is {rupees(price - today)}")
            with asked.form("real_price", border=True, height="stretch"):
                st.markdown("**What should the price be?**")
                given = st.number_input("Price (₹ crore)", min_value=0.0, max_value=50000.0, value=None, step=0.05, format="%.2f", placeholder="For example 1.25",
                                        help="For 85 lakh, type 0.85")
                given = in_lakh(given) if given else None
                source = st.selectbox("How do you know?", list(fb.TRUST), index=1, help="An actual deal teaches the model more than a guess")
                sent = st.form_submit_button("Save this price", type="primary", width="stretch")
            if sent and redo and not already_new:
                st.warning("Set Status to Ready to move first, then save the price of the home as it is today.", icon=":material/warning:")
            elif sent:
                problem = "Enter a price first." if not given else fb.check(given, today)
                if problem:
                    st.error(problem)
                else:
                    fb.save({**home.iloc[0].to_dict(), "locality": "" if building == ANY else building}, given, source, model_price)
                    st.session_state["saved"] = f"Saved {rupees(given)} for a {bhk} BHK in {region if building == ANY else building}. The estimate now includes it."
                    st.rerun()
            if "saved" in st.session_state:
                st.success(st.session_state.pop("saved"), icon=":material/check:")

            if known:
                if trouble:
                    st.warning(trouble, icon=":material/cloud_off:")
                elif found is None:
                    st.info("Live search is off because no Tavily key is set. This uses only prices saved in the app.", icon=":material/key:")
                other_areas, close_names = extra.get(spot, ([], []))
                if other_areas:
                    st.info(f"A building with this name also exists in {', '.join(other_areas)}. Those prices were left out.", icon=":material/wrong_location:")
                if not answer and close_names:
                    st.info("Did you mean: " + ", ".join(plain(n) for n in close_names) + "?", icon=":material/search:")

            photo_spot = st.empty()
            pictures = photos.saved(building, region) if known else []
            look_up = known and pictures is None and live.key() and not st.session_state.get("photo_failed")
            if known and not look_up:
                show_photos(photo_spot, building, region, pictures or [])

            p, q = st.columns(2)
            p.metric("Rate per sq ft", f"₹{rate:,.0f}", border=True)
            nearby_new = web[web["region"] == region]
            if region in all_areas.index and all_areas["basis"][region] in (ar.PUBLISHED, ar.DEALS):
                q.metric(f"Usual rate in {region}", amount(all_areas["rate"][region]), border=True, help="The middle of what property sites say for this area")
            elif len(nearby_new):
                q.metric("2026 rate, projects in this area", f"₹{nearby_new['rate'].median():,.0f}", border=True)
            else:
                q.metric("Rate in old listings", f"₹{usual:,.0f}", border=True, help=OLD_NOTE)
            same = real[(real["region"] == region) & ((real["locality"] == building) | (building == ANY))]
            if len(same):
                st.markdown(f"**Real prices people gave for {region if building == ANY else plain(building)}:** "
                            + "; ".join(f"{int(x.bhk)} BHK, {int(x.area):,} sq ft: **{rupees(x.price_lakh)}** ({x.saved_on[:10]})" for x in same.tail(4).itertuples()))
            st.caption(NEW_NOTE)
            if not len(nearby_new) and region not in priced_areas:
                st.info(f"No 2026 price is saved for {region} yet, so the correction comes from other areas. Add one if you know it.", icon=":material/info:")
            if len(match) >= 10 and not match["area"].quantile(0.01) * 0.6 <= area <= match["area"].quantile(0.99):
                st.warning(f"This size is unusual for a {bhk} BHK in {region}, so trust the price less.", icon=":material/warning:")

            st.markdown(f"**Your home among {bhk} BHK listings in {region}**")
            region_lift = fb.multiplier(learn, region)
            dots = match.sample(min(len(match), 600), random_state=1)
            fig = go.Figure(go.Scatter(x=dots["area"], y=dots["price_lakh"] * region_lift / 100, mode="markers", name="Old listings, moved to 2026 level", text=dots["locality"],
                                       marker=dict(size=8, color=SOFT, opacity=0.6, line=dict(color=LOOK["page"], width=1)),
                                       hovertemplate="%{text}<br>%{x:,} sq ft<br>₹%{y:.2f} Cr<extra></extra>"))
            fig.add_scatter(x=[area], y=[price / 100], mode="markers", name="Your home",
                            marker=dict(size=17, color=ACCENT, line=dict(color=LOOK["page"], width=2)),
                            hovertemplate="Your home<br>%{x:,} sq ft<br>₹%{y:.2f} Cr<extra></extra>")
            show(fig, 320, "Size (sq ft)", "Price (₹ crore)", legend=True, key="peers")

        if answer:
            used = answer["used"]
            st.markdown(f"**Where this price comes from: {plain(building)}**")
            if answer["lead"] == "builder":
                o = answer["official"]
                other_size = f", moved from {o['size']:,.0f} to {area:,} sq ft" if o["size"] and abs(o["price"] - o["listed"]) > 0.01 else ""
                st.markdown(f"The builder's website shows **{plain(o['plan'])}: {rupees(o['listed'])} and above**{other_size}. "
                            f"Checked on {o['checked_on']}.")
            st.dataframe(pd.DataFrame({
                "Website": used["site"], "What": used["kind"].str.capitalize() + np.where(used["sale"] == "resale", ", resale", ", new"),
                "BHK": used["bhk"].map(lambda x: f"{x:g}" if x == x else ""), "Size (sq ft)": used["area"].map(lambda x: f"{x:,.0f}" if x == x else ""),
                "Size type": used["area_type"], "Price": used["price_lakh"].map(lambda x: rupees(x) if x == x else ""),
                "Carpet rate per sq ft": used["rate"].map("₹{:,.0f}".format), "Page date": used["page_date"].replace("", "Not shown"),
                "Source": used["url"].where(used["kind"] != "builder's own price", "").fillna("")}), hide_index=True, width="stretch", column_config={"Source": st.column_config.LinkColumn(display_text="Open")})
            left_out = f" {answer['dropped']} price{'s' * (answer['dropped'] > 1)} that did not fit {'were' if answer['dropped'] > 1 else 'was'} left out." if answer["dropped"] else ""
            when = f" Searched on {found['checked_on'].iloc[0]}." if found is not None and len(found) else ""
            st.caption("Built-up sizes are turned into carpet area: built-up counts as 85% carpet, super built-up as 70%. "
                       "These are mostly asking prices, and the final deal is often different." + left_out + when)

        around = g.nearby(region)
        if around:
            st.markdown(f"**Roads, metro and other projects near {region}**")
            st.markdown("\n".join(f"- :{STATUS_COLOR[p['status']]}-badge[{p['status']}] {p['name']}. {p['target']}." for p in around))
            st.caption("Search this area in the Area guide tab for details, sources and live news.")

        fresh = web[web["building"] == home["building"][0]]
        heading = plain(building) if len(fresh) else f"{bhk} BHK projects in {region}"
        fresh = fresh if len(fresh) else web[(web["region"] == region) & web["bhk"].between(bhk - 0.5, bhk + 0.5)]
        if len(fresh):
            st.markdown(f"**2026 prices: {heading}**")
            web_table(fresh)

        st.markdown("**Most similar old listings**")
        pool = in_building if len(in_building) >= 3 else match
        near = pool.assign(gap=(pool["area"] - area).abs()).sort_values("gap").head(6)
        if len(near):
            st.dataframe(pd.DataFrame({
                "Building": near["locality"], "BHK": near["bhk"], "Size (sq ft)": near["area"],
                "Asking price": near["price_lakh"].map(rupees), "Rate per sq ft": near["rate"].map("₹{:,.0f}".format),
                "Status": near["status"], "New or resale": near["age"]}), hide_index=True, width="stretch")
        else:
            st.write("No listing of this size and area in the data.")

        if look_up:                                  # last, so that the price does not wait for the photos
            photo.waiting(photo_spot, building.title() if building.islower() else building)
            try:
                photos.find(building, region, live.key())
            except (OSError, ValueError, KeyError):      # no internet, or the free searches are used up: do not try again in this visit
                st.session_state["photo_failed"] = True
            show_photos(photo_spot, building, region, photos.saved(building, region) or [])
