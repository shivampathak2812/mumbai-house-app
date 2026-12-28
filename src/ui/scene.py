"""The look of the app: the header with Mumbai at dusk and at night, the light and dark switch, the price panel and the page styles."""
import random

import streamlit as st
from streamlit import config

COAL, GOLD = "#17181D", "#E2C28C"
LOOKS = {
    "light": dict(page="#FFFFFF", panel="#F5F5F7", field="#FFFFFF", answer="#1B1C21", line="#DCDCE1", text="#1A1B1F", quiet="#5D5E67", action="#1F2026", on_action="#FFFFFF", hover="#3A3A42",
                  chart="#9A7341", dots="#B4B5BE", accent="#2C6B9F", grid="#E7E7EB", link="#85581E", badge="#FFFFFF"),
    "dark": dict(page="#0E0F12", panel="#17181C", field="#202126", answer="#1E1F24", line="#303138", text="#EFEEEC", quiet="#A9A9B1", action="#DDB97B", on_action="#1A150C", hover="#EBCD98",
                 chart="#C79F61", dots="#5E5F69", accent="#86B8E0", grid="#27282E", link="#E2C28C", badge="#0E0F12")}


def current():
    """Colours of the chosen mode, dark unless the person switched to light. The choice sits in the page address, so a refresh keeps it."""
    return LOOKS["light" if st.query_params.get("mode") == "light" else "dark"]


def look():
    """The same colours, after telling Streamlit about them."""
    c = current()
    name = "light" if c is LOOKS["light"] else "dark"
    wanted = {"base": name, "primaryColor": c["action"], "backgroundColor": c["page"], "secondaryBackgroundColor": c["panel"], "textColor": c["text"],
              "borderColor": c["line"], "dataframeHeaderBackgroundColor": c["panel"], "linkColor": c["link"]}
    if any(config.get_option("theme." + key) != value for key, value in wanted.items()):
        for key, value in wanted.items():
            config.set_option("theme." + key, value)
        st.rerun()                                      # the browser gets the new colours with the next run
    return c


def skyline():
    """Two rows of towers behind the bridge. Some windows are always lit, others go on and off in groups."""
    rng = random.Random(22)
    far, near, lit, groups, beacons = [], [], [], [[] for _ in range(9)], []
    for row, low, high, wide, step in ((far, 34, 104, (15, 30), 5), (near, 18, 66, (20, 40), 9)):
        x = 760
        while x < 1930:
            w, h = rng.randint(*wide), rng.randint(low, high)
            top = 178 - h
            crown = rng.choice(["flat", "step", "slope", "mast"])
            if crown == "step":
                row.append(f"M{x + w * .2:.0f} {top}v-8h{w * .6:.0f}v8z")
            elif crown == "slope":
                row.append(f"M{x} {top}l{w} -9v9z")
            elif crown == "mast" and h > 70:
                row.append(f"M{x + w / 2 - .5:.1f} {top}v-13h1v13z")
                beacons.append((x + w / 2, top - 13))
            row.append(f"M{x} {top}h{w}V178H{x}z")
            for wx in range(int(x) + 4, int(x + w) - 4, 5):
                for wy in range(top + 6, 172, 7):
                    luck = rng.random()
                    if luck < .13:
                        lit.append(f"M{wx} {wy}h2v3h-2z")
                    elif luck < .27:
                        rng.choice(groups).append(f"M{wx} {wy}h2v3h-2z")
            x += w + rng.randint(1, step)
    windows = "".join(f'<path class="window" style="animation-duration:{7 + i * 1.7:.1f}s;animation-delay:-{i * 3.1:.1f}s" d="{"".join(g)}"/>' for i, g in enumerate(groups))
    red = "".join(f'<circle class="beacon" cx="{x:.1f}" cy="{y}" r="1.5" style="animation-delay:-{i * .7:.1f}s"/>' for i, (x, y) in enumerate(beacons))
    return f'<path class="far" d="{"".join(far)}"/><path class="near" d="{"".join(near)}"/><g class="windows"><path d="{"".join(lit)}"/>{windows}</g>{red}'


def sea_link():
    """The cable-stayed bridge: two pairs of masts, their cables and the deck. It draws itself again and again over a faint copy of itself, so the header is never empty."""
    parts, faint, deck = [], [], 178

    def stroke(shape, wait, more="", name="draw"):
        faint.append(f"<{shape} {more}/>")
        return f'<{shape} pathLength="1" class="{name}" style="animation-delay:{wait:.2f}s" {more}/>'

    for mast, top, reach, count, begin in ((1330, 32, 262, 17, .15), (1690, 60, 205, 13, .45)):
        for i in range(1, count + 1):
            for way in (-1, 1):
                parts.append(stroke(f'line x1="{mast}" y1="{top + i * 3:.1f}" x2="{mast + way * reach * i / count:.1f}" y2="{deck}"', begin + .45 + i * .045))
        parts.append(stroke(f'path d="M{mast - 11} 226 L{mast} {top - 12} L{mast + 11} 226"', begin, 'stroke-width="2.4" stroke-opacity="1"'))
    parts.append(stroke(f'line x1="1010" y1="{deck}" x2="1920" y2="{deck}"', .4, 'stroke-width="2.6" stroke-opacity="1"', "draw road"))
    lights = f'<circle class="car one" cx="0" cy="{deck - 4}" r="2.1" fill="#FFF3D6"/><circle class="car two" cx="0" cy="{deck - 4}" r="1.8" fill="#FF8F6E"/>'
    return f"""<g fill="none" stroke="{GOLD}" stroke-width=".9" stroke-opacity=".62"><g opacity=".3">{''.join(faint)}</g><g class="bridge">{''.join(parts)}</g></g>{lights}"""


def city():
    rng = random.Random(5)
    stars = "".join(f'<circle cx="{rng.randint(700, 1900)}" cy="{rng.randint(6, 84)}" r="{rng.choice([.6, .8, 1.1])}"/>' for _ in range(46))
    water = "".join(f'<rect class="wave" x="{x}" y="{186 + rng.randint(0, 42)}" width="{rng.randint(14, 46)}" height="1.3" rx=".6" style="animation-delay:-{rng.random() * 6:.1f}s"/>' for x in range(1000, 1900, 27))
    return f"""<svg class="city" viewBox="0 0 1920 236" preserveAspectRatio="xMaxYMax slice" aria-hidden="true"><defs>
<linearGradient id="dusk" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1D1D24"/><stop offset=".42" stop-color="#3B2D30"/><stop offset=".74" stop-color="#8C5637"/><stop offset="1" stop-color="#D08B51"/></linearGradient>
<linearGradient id="dark" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0B0C10"/><stop offset=".6" stop-color="#15161C"/><stop offset="1" stop-color="#2B2522"/></linearGradient>
<linearGradient id="sea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2E2523"/><stop offset=".5" stop-color="#1B1A1F"/><stop offset="1" stop-color="{COAL}"/></linearGradient>
<radialGradient id="sun"><stop offset="0" stop-color="#FFC98A" stop-opacity=".85"/><stop offset=".35" stop-color="#F29A55" stop-opacity=".4"/><stop offset="1" stop-color="#F29A55" stop-opacity="0"/></radialGradient>
<linearGradient id="left"><stop offset="0" stop-color="{COAL}"/><stop offset=".48" stop-color="{COAL}"/><stop offset=".72" stop-color="{COAL}" stop-opacity="0"/></linearGradient></defs>
<g class="day"><rect width="1920" height="178" fill="url(#dusk)"/><ellipse class="glow" cx="1510" cy="176" rx="430" ry="128" fill="url(#sun)"/></g>
<g class="night"><rect width="1920" height="178" fill="url(#dark)"/><g class="stars" fill="#fff">{stars}</g></g>
{skyline()}<rect y="178" width="1920" height="58" fill="url(#sea)"/><g fill="{GOLD}">{water}</g><rect width="1920" height="236" fill="url(#left)"/>{sea_link()}</svg>"""


_header = st.components.v2.component("app_header", css=f"""
.top {{position: relative; height: 236px; overflow: hidden; background: {COAL}; color: #fff; font-family: var(--st-font);}}
.in {{position: relative; max-width: 1360px; height: 100%; margin: 0 auto; padding: 0 2.5rem; box-sizing: border-box;}}
.city {{position: absolute; inset: 0; width: 100%; height: 100%;}}
h1 {{position: relative; margin: 0; padding-top: 58px; font-size: clamp(1.8rem, 2.9vw, 2.6rem); font-weight: 600; letter-spacing: -.022em; line-height: 1.12;}}
p {{position: relative; margin: .6rem 0 0; font-size: 1.06rem; line-height: 1.5; color: #D6D2CC; max-width: 30rem;}}
/* light mode is dusk, dark mode is night */
.night {{opacity: 0;}}  .dark .night {{opacity: 1;}}  .dark .day {{opacity: 0;}}
.far {{fill: #4A3630;}}  .near {{fill: #251F22;}}  .dark .far {{fill: #22232A;}}  .dark .near {{fill: #131419;}}
.windows {{fill: #FFD698; opacity: .62;}}  .dark .windows {{opacity: .92;}}
.window {{animation: window 9s ease-in-out infinite;}}
@keyframes window {{0%, 44% {{opacity: 1;}} 52%, 88% {{opacity: .08;}} 96%, 100% {{opacity: 1;}}}}
.beacon {{fill: #FF5A48; animation: beacon 2.4s ease-in-out infinite;}}
@keyframes beacon {{0%, 100% {{opacity: .15;}} 50% {{opacity: 1;}}}}
.glow {{transform-origin: 1510px 176px; animation: breathe 9s ease-in-out infinite;}}
@keyframes breathe {{0%, 100% {{opacity: .72; transform: scale(.96);}} 50% {{opacity: 1; transform: scale(1.06);}}}}
.wave {{opacity: .12; animation: wave 6s ease-in-out infinite;}}
@keyframes wave {{0%, 100% {{opacity: .06; transform: translateX(-7px);}} 50% {{opacity: .5; transform: translateX(7px);}}}}
/* one round is 12 seconds: drawn in 2, held, faded out, then each line starts over while nothing shows */
.draw {{stroke-dasharray: 1; stroke-dashoffset: 1; animation: draw 12s cubic-bezier(.35, 0, .2, 1) infinite backwards;}}
.road {{animation-name: road;}}
.bridge {{animation: rest 12s linear infinite;}}
@keyframes draw {{0% {{stroke-dashoffset: 1;}} 6%, 86% {{stroke-dashoffset: 0;}} 86.01%, 100% {{stroke-dashoffset: 1;}}}}
@keyframes road {{0% {{stroke-dashoffset: 1;}} 12%, 86% {{stroke-dashoffset: 0;}} 86.01%, 100% {{stroke-dashoffset: 1;}}}}
@keyframes rest {{0%, 76% {{opacity: 1;}} 85%, 99.9% {{opacity: 0;}} 100% {{opacity: 1;}}}}
.car {{opacity: 0;}}
.one {{animation: over 17s linear 1s infinite;}}  .two {{animation: back 21s linear 3s infinite;}}
@keyframes over {{0% {{transform: translateX(1010px); opacity: 0;}} 6%, 94% {{opacity: 1;}} 100% {{transform: translateX(1920px); opacity: 0;}}}}
@keyframes back {{0% {{transform: translateX(1920px); opacity: 0;}} 6%, 94% {{opacity: .9;}} 100% {{transform: translateX(1010px); opacity: 0;}}}}
@media (prefers-reduced-motion: reduce) {{.draw, .bridge, .window, .beacon, .glow, .wave {{animation: none; stroke-dashoffset: 0;}} .car {{display: none;}}}}
@media (max-width: 900px) {{.city {{opacity: .32;}} .in {{padding: 0 1.1rem;}} h1 {{padding-top: 60px;}}}}
/* on a phone the city stands below the words, so that both can be seen */
@media (max-width: 640px) {{.top {{height: 374px;}} .city {{opacity: 1; top: auto; bottom: 30px; height: 236px; -webkit-mask-image: linear-gradient(transparent, #000 42%); mask-image: linear-gradient(transparent, #000 42%);}}
  h1 {{font-size: clamp(1.45rem, 7vw, 1.8rem);}} p {{font-size: 1rem;}}}}
""", html=f"""<div class="top dark">{city()}<div class="in"><h1>Mumbai House Price Predictor</h1>
<p>What a home costs in 2026, building by building, across Mumbai, Thane and Navi Mumbai.</p></div></div>""", js="""
export default function ({ parentElement, data }) { parentElement.querySelector(".top").classList.toggle("dark", data.dark); }""")


# The switch: the sun slides over and becomes the moon, then the new colours open as a circle from it.
# The browser keeps showing the old page until the new colours have arrived, so nothing flashes in between.
_switch = st.components.v2.component("mode_switch", html="""<button type="button" role="switch" aria-checked="true" aria-label="Dark mode" title="Light or dark">
<i class="star a"></i><i class="star b"></i><i class="star c"></i><i class="ray"></i><i class="disc"></i></button>""", css=f"""
button {{position: relative; display: block; width: 66px; height: 34px; padding: 0; border: 1px solid rgba(255, 255, 255, .34); border-radius: 17px; overflow: hidden; cursor: pointer;
  background: linear-gradient(100deg, #E9A25F, #8E5638 75%); transition: border-color .3s ease; -webkit-tap-highlight-color: transparent;}}
button::before {{content: ""; position: absolute; inset: 0; background: linear-gradient(100deg, #0C0D12, #2A2C3A); opacity: 0; transition: opacity .3s ease;}}
button[aria-checked="true"]::before {{opacity: 1;}}
button:hover {{border-color: {GOLD};}}
button:focus-visible {{outline: 2px solid {GOLD}; outline-offset: 3px;}}
.disc, .ray {{position: absolute; top: 4px; left: 4px; width: 24px; height: 24px; border-radius: 50%; transition: transform .32s cubic-bezier(.3, 1.2, .5, 1), background .28s ease, box-shadow .3s ease, opacity .28s ease;}}
.disc {{background: #FFF0CF; box-shadow: inset 0 0 0 0 #FFF3DC;}}
.ray {{background: rgba(255, 240, 207, .38); transform: scale(1.4);}}
[aria-checked="true"] .disc {{background: transparent; box-shadow: inset 8px -3px 0 0 #FFF3DC; transform: translateX(32px) rotate(-14deg);}}
[aria-checked="true"] .ray {{transform: translateX(32px) scale(.7); opacity: 0;}}
.star {{position: absolute; width: 2px; height: 2px; border-radius: 50%; background: #fff; opacity: 0; transform: translateY(7px); transition: opacity .4s ease .1s, transform .5s ease .1s;}}
.a {{left: 13px; top: 9px;}} .b {{left: 23px; top: 20px;}} .c {{left: 32px; top: 8px;}}
[aria-checked="true"] .star {{opacity: .9; transform: none;}}
@media (prefers-reduced-motion: reduce) {{* , button::before {{transition: none !important;}}}}""", js="""
export default function ({ parentElement, data, setTriggerValue }) {
  const button = parentElement.querySelector("button");
  if (!button.dataset.busy) button.setAttribute("aria-checked", String(data.dark));
  button.onclick = () => {
    if (button.dataset.busy) return;
    button.dataset.busy = "1";
    const dark = button.getAttribute("aria-checked") !== "true";
    button.setAttribute("aria-checked", String(dark));
    const app = document.querySelector('[data-testid="stApp"]');
    const arrived = () => new Promise((ok) => {
      const begin = performance.now();
      const look = () => {
        if (getComputedStyle(app).getPropertyValue("--mode").trim() === (dark ? "dark" : "light")) setTimeout(ok, 60);
        else if (performance.now() - begin > 3400) ok();
        else setTimeout(look, 30);
      };
      look();
    });
    setTriggerValue("flip", dark ? "dark" : "light");
    const done = () => { delete button.dataset.busy; };
    if (!document.startViewTransition || matchMedia("(prefers-reduced-motion: reduce)").matches) { arrived().then(done); return; }
    setTimeout(() => {                                    // the sun has nearly crossed by then, and the new colours are still on their way
      const at = button.getBoundingClientRect(), x = at.left + at.width / 2, y = at.top + at.height / 2;
      const root = document.documentElement.style;
      root.setProperty("--reveal-x", x + "px");
      root.setProperty("--reveal-y", y + "px");
      root.setProperty("--reveal-r", Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y)) + "px");
      document.startViewTransition(arrived).finished.then(done, done);
    }, 240);
  };
}""")


_price = st.components.v2.component("price_figure", html='''<div class="box"><div class="line" id="title"></div><div class="row"><span id="price"></span> <span id="tax"></span></div>
<div id="range"><div class="line" id="name"></div><div class="track"><i id="dot"></i></div><div class="ends"><span id="low"></span><span id="high"></span></div></div><div id="lines"></div></div>''', css="""
.box {font-family: var(--st-font);}
.line {color: #C8C5C0; font-size: 1rem; line-height: 1.6;}
.row {margin: .1rem 0 .3rem;}
#price {color: #fff; font-size: 3.1rem; font-weight: 600; line-height: 1.15; letter-spacing: -.02em; font-variant-numeric: tabular-nums;}
.small #price {font-size: 2.1rem;}
#tax {color: #C8C5C0; font-size: 1rem; font-weight: 500; white-space: nowrap;}
#range {max-width: 25rem; margin: .7rem 0 .8rem;}
.track {position: relative; height: 4px; margin: .75rem 0 .6rem; border-radius: 2px; background: linear-gradient(90deg, rgba(226, 194, 140, .25), GOLD, rgba(226, 194, 140, .25));}
#dot {position: absolute; top: -5px; left: 0; width: 14px; height: 14px; margin-left: -7px; border-radius: 50%; background: GOLD; box-shadow: 0 0 14px GOLD;}
#dot.slide {transition: left .85s cubic-bezier(.16, 1, .3, 1);}
#dot::after {content: ""; position: absolute; inset: 0; border-radius: 50%; background: GOLD; animation: glow 2.6s ease-out infinite;}
@keyframes glow {0% {transform: scale(1); opacity: .55;} 70%, 100% {transform: scale(2.3); opacity: 0;}}
.ends {display: flex; justify-content: space-between; color: #fff; font-size: 1rem; font-variant-numeric: tabular-nums;}
@media (prefers-reduced-motion: reduce) {#dot::after {animation: none; opacity: 0;}}""".replace("GOLD", GOLD), js="""
export default function ({ parentElement, data }) {
  const find = (id) => parentElement.querySelector("#" + id);
  const box = parentElement.querySelector(".box"), price = find("price");
  box.classList.toggle("small", data.small);
  find("title").textContent = data.title;
  find("tax").textContent = "+ additional taxes";
  find("tax").title = data.tax;
  find("lines").replaceChildren(...data.lines.map((text) => {
    const line = document.createElement("div");
    line.className = "line";
    line.textContent = text;
    return line;
  }));
  const dot = find("dot"), place = data.range.at * 100 + "%";
  find("name").textContent = data.range.name;
  find("low").textContent = data.range.low;
  find("high").textContent = data.range.high;
  if (box.dataset.shown === data.price) { price.textContent = data.price; dot.style.left = place; return; }      // same price, nothing to count
  box.dataset.shown = data.price;
  if (innerWidth <= 760) setTimeout(() => {          // on a phone the answer is below the form, so bring it into view
    const page = document.querySelector('[data-testid="stMain"]');
    page?.scrollBy({ top: box.getBoundingClientRect().top - 90, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  }, 150);
  const figure = data.price.match(/[\\d,.]*\\d/);
  if (!figure || matchMedia("(prefers-reduced-motion: reduce)").matches) { price.textContent = data.price; dot.style.left = place; return; }
  dot.classList.remove("slide");
  dot.style.left = "0%";
  dot.getBoundingClientRect();                       // the dot starts at the low end, then slides
  dot.classList.add("slide");
  dot.style.left = place;
  const end = parseFloat(figure[0].replaceAll(",", ""));
  const places = (figure[0].split(".")[1] || "").length;
  const begin = performance.now();
  let frame;
  const step = (now) => {
    const part = Math.min(Math.max(now - begin, 0) / 850, 1);
    const value = end * (1 - Math.pow(1 - part, 4));
    price.textContent = part < 1 ? data.price.replace(figure[0], value.toLocaleString("en-IN", { minimumFractionDigits: places, maximumFractionDigits: places })) : data.price;
    if (part < 1) frame = requestAnimationFrame(step);
  };
  frame = requestAnimationFrame(step);
  return () => { cancelAnimationFrame(frame); price.textContent = data.price; };
}""")


def price_figure(title, price, tax, spread, lines, small=False):
    """The price, counting up once when it is new, above a line that shows where it sits. spread: name, low text, high text, place from 0 to 1."""
    name, low, high, at = spread
    _price(key="price_figure", data={"title": title, "price": price, "tax": tax, "lines": lines, "small": small,
                                     "range": {"name": name, "low": low, "high": high, "at": min(max(float(at), 0), 1)}})


_waiting = st.components.v2.component("waiting", html=f"""<div class="box" role="status">
<svg viewBox="170 0 270 200" aria-hidden="true"><g fill="none" stroke="{GOLD}" stroke-width="1.3">{"".join(
    f'<line pathLength="1" style="animation-delay:{i * .06:.2f}s" x1="300" y1="{22 + i * 5}" x2="{300 + way * 13 * i}" y2="188"/>' for i in range(1, 10) for way in (-1, 1))}
<path d="M289 200 L300 8 L311 200" stroke-width="3"/><path d="M172 188 L438 188" stroke-width="3"/></g></svg>
<div><b>Looking up this building...</b><span>This takes a few seconds.</span><div class="track"><i></i></div></div></div>""", css=f"""
.box > div {{min-width: 0; flex: 1;}}
.box {{display: flex; align-items: center; gap: 1.8rem; min-height: 9rem; font-family: var(--st-font);}}
svg {{height: 8rem; width: auto; flex: none;}}
svg line {{stroke-dasharray: 1; stroke-dashoffset: 1; animation: cable 2.4s ease-in-out infinite backwards;}}
@keyframes cable {{0% {{stroke-dashoffset: 1;}} 45%, 65% {{stroke-dashoffset: 0;}} 100% {{stroke-dashoffset: -1;}}}}
b {{display: block; color: #fff; font-size: 1.5rem; font-weight: 600; letter-spacing: -.015em;}}
span {{color: #C8C5C0; font-size: 1rem; line-height: 1.8;}}
.track {{position: relative; width: 16rem; max-width: 100%; height: 3px; margin-top: .8rem; overflow: hidden; border-radius: 2px; background: rgba(255, 255, 255, .2);}}
.track i {{position: absolute; inset: 0; width: 38%; background: {GOLD}; border-radius: 2px; animation: along 1.5s ease-in-out infinite;}}
@keyframes along {{from {{transform: translateX(-100%);}} to {{transform: translateX(265%);}}}}
@media (prefers-reduced-motion: reduce) {{svg line {{animation: none; stroke-dashoffset: 0;}} .track i {{animation: none;}}}}
@media (max-width: 760px) {{svg {{height: 4.4rem;}} .box {{gap: 1rem; min-height: 0;}} b {{font-size: 1.15rem;}}}}""")


def waiting(place):
    """The moving bridge in the price panel, for the seconds a building is looked up. Clear it with place.empty()."""
    with place.container(key="waiting"):
        _waiting(key="waiting_figure")


def page_css(c):
    name = "light" if c is LOOKS["light"] else "dark"
    return f"""<style>
[data-testid="stApp"] {{background: {c["page"]}; --mode: {name}; --on-action: {c["on_action"]};}}
[data-testid="stMain"] {{overflow-x: hidden;}}
[data-testid="stHeader"], [data-testid="stHeader"] * {{background: transparent; pointer-events: none;}}
[data-testid="stHeader"] button, [data-testid="stHeader"] button *, [data-testid="stMainMenu"] {{pointer-events: auto;}}
[data-testid="stHeader"] button, [data-testid="stHeader"] span, [data-testid="stHeader"] svg {{color: #fff;}}
[data-testid="stMainBlockContainer"] {{position: relative; padding: 0 2.5rem 5rem; max-width: 1360px;}}
[data-testid="stElementContainer"]:has(> [data-testid="stMarkdown"] style) {{display: none;}}
.st-key-header {{width: 100vw !important; max-width: none !important; margin-left: calc(50% - 50vw);}}
.st-key-header > div {{width: 100% !important; max-width: none !important;}}

[data-testid="stAppDeployButton"], [data-testid="stStatusWidget"] {{display: none;}}
.st-key-answer [data-testid="stCaptionContainer"] {{opacity: 1;}}

/* the sections sit on the header, like the menu of a product */
.st-key-page {{position: relative; z-index: 2; margin-top: -5.45rem;}}
[data-testid="stTabs"] [role="tablist"] {{gap: 2.1rem; border: 0; box-shadow: none; height: 3.45rem;}}
[data-testid="stTabs"] [role="tablist"]::after, [data-testid="stTabs"] [role="tablist"]::before, [data-baseweb="tab-border"] {{display: none !important; background: transparent !important;}}
[data-testid="stTab"], button[data-baseweb="tab"] {{height: 3.45rem; padding: 0 .1rem; background: transparent;}}
[data-testid="stTab"] p, button[data-baseweb="tab"] p {{font-size: 1.04rem; font-weight: 500; color: #CDC8C1 !important;}}
[data-testid="stTab"]:hover p, button[data-baseweb="tab"]:hover p, [data-testid="stTab"][aria-selected="true"] p, button[data-baseweb="tab"][aria-selected="true"] p {{color: #fff !important;}}
[data-testid="stTab"][aria-selected="true"], button[data-baseweb="tab"][aria-selected="true"] {{box-shadow: inset 0 -4px 0 {GOLD};}}
[data-testid="stTab"]:focus-visible {{outline: 2px solid {GOLD}; outline-offset: -4px;}}
[data-baseweb="tab-highlight"], [data-testid="stTabs"] .react-aria-SelectionIndicator {{background: transparent !important;}}
[data-testid="stTabPanel"], [data-baseweb="tab-panel"] {{padding-top: 2.2rem;}}

/* light and dark: the new page opens as a circle from the switch */
::view-transition-old(root), ::view-transition-new(root) {{animation: none; mix-blend-mode: normal;}}
::view-transition-new(root) {{z-index: 1; animation: reveal .8s cubic-bezier(.45, 0, .15, 1) both;}}
@keyframes reveal {{from {{clip-path: circle(0 at var(--reveal-x) var(--reveal-y));}} to {{clip-path: circle(var(--reveal-r) at var(--reveal-x) var(--reveal-y));}}}}
.st-key-mode {{position: absolute; z-index: 3; top: 4rem; right: 2.5rem; width: auto !important;}}      /* below the top bar, where a host puts its own buttons */
@media (max-width: 1500px) {{.st-key-mode {{right: 4.4rem;}}}}
@media (max-width: 640px) {{.st-key-mode {{top: 1rem; left: 1rem; right: auto;}}}}
.st-key-mode label p {{color: #fff !important; font-weight: 500;}}
.st-key-mode label > div:first-of-type {{background: {GOLD if c["page"] != "#FFFFFF" else "rgba(255, 255, 255, .28)"} !important;}}

[data-testid="stBaseButton-segmented_controlActive"], button[kind="segmented_controlActive"], [data-testid="stButtonGroup"] [aria-checked="true"] {{background: {c["action"]} !important; border-color: {c["action"]} !important;}}
[data-testid="stBaseButton-segmented_controlActive"] *, button[kind="segmented_controlActive"] *, [data-testid="stButtonGroup"] [aria-checked="true"] * {{color: {c["on_action"]} !important; font-weight: 600;}}

[data-testid="stMultiSelectTagsContainer"] > span > span, [data-testid="stMultiSelectTagsContainer"] > span > span * {{color: {c["on_action"]} !important;}}

/* the form */
.st-key-form {{background: {c["panel"]}; border: 1px solid {c["line"]}; border-radius: 6px; padding: 1.5rem 1.5rem 1.6rem;}}
.st-key-form [data-baseweb="select"] > div, .st-key-form [data-baseweb="input"], .st-key-form [data-baseweb="base-input"], .st-key-form [data-testid="stNumberInputContainer"], .st-key-form [data-testid="stExpander"] details {{background: {c["field"]};}}
[data-testid="stWidgetLabel"] p {{font-weight: 500; color: {c["text"]};}}
button[kind="primary"], button[kind="primaryFormSubmit"] {{font-weight: 600; min-height: 3rem;}}
button[kind="primary"], button[kind="primaryFormSubmit"] {{position: relative; overflow: hidden; background: {c["action"]}; border-color: {c["action"]}; transition: background .25s ease, transform .15s ease;}}
button[kind="primary"] *, button[kind="primaryFormSubmit"] * {{color: {c["on_action"]} !important;}}
button[kind="primary"]:hover, button[kind="primaryFormSubmit"]:hover {{background: {c["hover"]}; border-color: {c["hover"]};}}
button[kind="primary"]:active, button[kind="primaryFormSubmit"]:active {{transform: scale(.985);}}
button[kind="primary"]::after, button[kind="primaryFormSubmit"]::after {{content: ""; position: absolute; inset: 0; background: linear-gradient(105deg, transparent 35%, rgba(255, 226, 172, .38) 50%, transparent 65%); transform: translateX(-100%);}}
button[kind="primary"]:hover::after, button[kind="primaryFormSubmit"]:hover::after {{transform: translateX(100%); transition: transform .7s ease;}}

/* while a building is looked up, the older answer below it is hidden */
[data-testid="stElementContainer"]:has(> [data-testid="stEmpty"]) {{display: none;}}
[data-testid="stVerticalBlock"] > *:has(.st-key-waiting) ~ *, .st-key-waiting ~ * {{display: none !important;}}

/* the answer: the one dark panel on the page */
.st-key-answer, .st-key-waiting {{background: radial-gradient(120% 130% at 100% 0%, rgba(208, 139, 81, .34), transparent 58%) {c["answer"]}; border: 1px solid rgba(226, 194, 140, .28); border-radius: 8px; padding: 1.7rem 1.8rem;
  background-size: 135% 135%; animation: drift 14s ease-in-out infinite alternate;}}
@keyframes drift {{from {{background-position: 100% 0%;}} to {{background-position: 45% 25%;}}}}
@media (prefers-reduced-motion: reduce) {{.st-key-answer, .st-key-waiting {{animation: none;}}}}
.st-key-answer .price {{color: #fff;}}
.st-key-answer .muted, .st-key-answer .tax, .st-key-answer [data-testid="stCaptionContainer"] p {{color: #C8C5C0 !important;}}
.st-key-answer p, .st-key-answer strong {{color: #fff;}}
.st-key-answer [data-testid="stTooltipIcon"] svg, .st-key-answer [data-testid="stTooltipIcon"] svg *, .st-key-answer .stTooltipIcon svg, .st-key-answer .stTooltipIcon svg * {{color: #C8C5C0 !important; stroke: #C8C5C0 !important;}}
.st-key-answer .stMarkdownBadge {{background: {c["badge"]} !important;}}
.st-key-answer [data-testid="stAlertContainer"] {{background: rgba(255, 255, 255, .1);}}
.st-key-answer [data-testid="stAlertContainer"] * {{color: #fff;}}
[data-testid="stForm"] {{border-radius: 6px; padding: 1.4rem 1.5rem;}}

/* figures: ruled, not boxed */
[data-testid="stMetric"] {{background: none; border: 0 !important; border-top: 2px solid {c["chart"]} !important; border-radius: 0; padding: .85rem 0 .4rem;}}
[data-testid="stMetric"] > div {{padding: 0;}}
[data-testid="stMetricLabel"] p {{font-size: .98rem; color: {c["quiet"]};}}
[data-testid="stMetricValue"] {{font-size: 1.75rem; font-weight: 600; letter-spacing: -.02em; color: {c["text"]}; font-variant-numeric: tabular-nums;}}
[data-testid="stMetricDelta"] {{background: none !important; padding: 0; font-size: 1rem; color: {c["quiet"]} !important;}}
h3 {{font-size: 1.6rem !important; font-weight: 600 !important; letter-spacing: -.018em; color: {c["text"]};}}
[data-testid="stTable"] th {{color: {c["quiet"]}; font-weight: 600;}}
[data-testid="stTable"] td {{font-variant-numeric: tabular-nums;}}
@media (max-width: 760px) {{[data-testid="stMainBlockContainer"] {{padding: 0 1.1rem 3rem;}} [data-testid="stTabs"] [role="tablist"] {{gap: 1.2rem;}} .st-key-answer, .st-key-form {{padding: 1.1rem;}}}}

/* tablet held upright: the form is too narrow beside the answer, so it goes above it */
@media (max-width: 900px) {{[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] .st-key-form) {{flex-wrap: wrap;}} [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] .st-key-form) > [data-testid="stColumn"] {{min-width: 100%;}}}}

/* phone */
@media (max-width: 640px) {{
[data-testid="stTabs"] [role="tablist"] {{gap: 1.05rem;}}
[data-testid="stTab"] p, button[data-baseweb="tab"] p {{font-size: 1rem;}}
[data-testid="stTabPanel"], [data-baseweb="tab-panel"] {{padding-top: 1.5rem; animation: rise .45s cubic-bezier(.2, .7, .2, 1) backwards;}}
[data-testid="stMainMenu"], [data-testid="stElementToolbar"] {{display: none;}}
[data-testid="stTabsScrollRight"] {{background: linear-gradient(to right, transparent, {COAL} 45%) !important;}}
[data-testid="stTabsScrollRight"] svg, [data-testid="stTabsScrollLeft"] svg {{color: #fff; fill: #fff;}}
[data-testid="stTabsScrollLeft"] {{background: linear-gradient(to left, transparent, {COAL} 45%) !important;}}
input, textarea {{font-size: 16px !important;}}      /* with smaller letters an iPhone zooms in when a box is touched */
h3 {{font-size: 1.4rem !important;}}
/* short boxes and figures stand two in a row */
.st-key-form [data-testid="stHorizontalBlock"], [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]):not(:has([data-testid="stHorizontalBlock"])) {{gap: .9rem;}}
.st-key-form [data-testid="stHorizontalBlock"] > [data-testid="stColumn"], [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]):not(:has([data-testid="stHorizontalBlock"])) > [data-testid="stColumn"] {{min-width: calc(50% - .45rem); flex: 1 1 calc(50% - .45rem);}}
[data-testid="stMetricValue"] {{font-size: 1.35rem;}}
[data-testid="stMetricValue"] *, [data-testid="stMetricLabel"] * {{white-space: normal !important; overflow: visible !important;}}
[data-testid="stTable"] {{font-size: .92rem;}}
/* while a building is looked up, the message stays in sight at the bottom */
.st-key-waiting {{position: fixed !important; z-index: 1000; left: .8rem; right: .8rem; bottom: .8rem; width: auto !important; padding: .8rem 1rem; box-shadow: 0 10px 34px rgba(0, 0, 0, .5); animation: rise .4s ease backwards;}}
}}
@keyframes rise {{from {{opacity: 0; transform: translateY(14px);}} to {{opacity: 1; transform: none;}}}}
@media (prefers-reduced-motion: reduce) {{[data-testid="stTabPanel"], [data-baseweb="tab-panel"], .st-key-waiting {{animation: none !important;}}}}
</style>"""


def _flipped():
    """The choice of the switch goes into the page address."""
    if st.session_state["mode_switch"].flip == "light":
        st.query_params["mode"] = "light"
    else:
        st.query_params.pop("mode", None)


def show(c):
    dark = c is LOOKS["dark"]
    st.markdown(page_css(c), unsafe_allow_html=True)
    with st.container(key="header"):
        _header(key="app_header", data={"dark": dark})
    with st.container(key="mode"):
        _switch(key="mode_switch", data={"dark": dark}, on_flip_change=_flipped)
