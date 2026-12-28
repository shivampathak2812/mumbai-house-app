"""The photo card under the price: photos that change slowly, the building's name, and a button that opens Google Maps."""
import random

import streamlit as st

GOLD = "#E2C28C"


def _towers():
    """Line-drawn towers for a building without a photo."""
    rng, x, parts = random.Random(7), 0, []
    while x < 420:
        w, h = rng.randint(34, 62), rng.randint(60, 168)
        rows = "".join(f"M{x + 9} {190 - h + y}h{w - 18}" for y in range(14, h - 8, 13))
        parts.append(f'<path d="M{x} 190V{190 - h}h{w}V190"/><path class="floor" d="{rows}"/>')
        x += w + 9
    return "".join(parts)


_card = st.components.v2.component("photo_card", html=f"""<figure class="card"><div class="stage"></div>
<svg class="towers" viewBox="0 0 440 191" preserveAspectRatio="xMaxYMax meet" aria-hidden="true">{_towers()}</svg><div class="shade"></div><div class="shimmer"></div>
<figcaption><div class="words"><b id="name"></b><span id="place"></span></div>
<a id="map" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2a7 7 0 0 0-7 7c0 5.2 7 13 7 13s7-7.8 7-13a7 7 0 0 0-7-7zm0 9.6A2.6 2.6 0 1 1 12 6.4a2.6 2.6 0 0 1 0 5.2z"/></svg>See on Google Maps</a></figcaption>
<div class="dots"></div><button id="wrong" type="button" title="Remove this photo" aria-label="Remove this photo">&times;</button></figure>""", css=f"""
.card {{position: relative; height: clamp(15rem, 17vw, 20rem); margin: 0; overflow: hidden; border-radius: 8px; border: 1px solid rgba(226, 194, 140, .28); background: #1B1C21; font-family: var(--st-font); isolation: isolate;}}
.card.plain {{height: 8.5rem; background: linear-gradient(100deg, #1B1C21 30%, #2B2724);}}
.stage, .shade, .shimmer {{position: absolute; inset: 0;}}
.stage img {{position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; object-position: 50% 38%; opacity: 0; transition: opacity 1.1s ease;}}
.stage img.on {{opacity: 1;}}
.stage img.move {{animation: closer 16s ease-in-out infinite alternate;}}
@keyframes closer {{from {{transform: scale(1.01);}} to {{transform: scale(1.09) translateY(-1.2%);}}}}
.shade {{background: linear-gradient(180deg, rgba(14, 15, 18, 0) 38%, rgba(14, 15, 18, .9));}}
.plain .shade, .plain .stage {{display: none;}}
.towers {{display: none; position: absolute; right: 14.5rem; bottom: 0; height: 100%; width: 36%; fill: none; stroke: {GOLD}; stroke-width: 1.2; opacity: .34;}}
.towers .floor {{opacity: .5;}}
.plain .towers {{display: block;}}
.shimmer {{display: none; background: linear-gradient(100deg, transparent 30%, rgba(226, 194, 140, .16) 50%, transparent 70%) 0 0 / 220% 100%; animation: pass 1.5s linear infinite;}}
.busy .shimmer {{display: block;}}
@keyframes pass {{from {{background-position: 160% 0;}} to {{background-position: -60% 0;}}}}
figcaption {{position: absolute; inset: auto 0 0 0; display: flex; align-items: flex-end; justify-content: space-between; gap: 1rem; padding: 1.3rem 1.5rem;}}
.plain figcaption {{inset: 0; align-items: center;}}
.words {{min-width: 0;}}
b {{display: block; color: #fff; font-size: 1.4rem; font-weight: 600; letter-spacing: -.015em; line-height: 1.25;}}
span {{display: block; margin-top: .2rem; color: #DAD6D0; font-size: .95rem;}}
a {{flex: none; display: inline-flex; align-items: center; gap: .45rem; min-height: 2.75rem; padding: 0 1.05rem; box-sizing: border-box; border-radius: 6px; background: {GOLD}; color: #1A150C; font-size: .98rem; font-weight: 600; text-decoration: none; transition: background .2s ease;}}
a:hover {{background: #F0D7A8;}}
a svg {{width: 1.1rem; height: 1.1rem; fill: currentColor;}}
a:focus-visible, button:focus-visible {{outline: 2px solid #fff; outline-offset: 2px;}}
.busy a {{visibility: hidden;}}
.dots {{position: absolute; top: .55rem; left: 1rem; display: flex;}}
.dots button {{width: 1.9rem; height: 1.7rem; padding: 0; border: 0; background: none; cursor: pointer;}}
.dots button::before {{content: ""; display: block; width: 1.4rem; height: 3px; margin: auto; border-radius: 2px; background: rgba(255, 255, 255, .5); box-shadow: 0 0 4px rgba(0, 0, 0, .5); transition: background .3s ease;}}
.dots button[aria-current="true"]::before {{background: {GOLD};}}
#wrong {{position: absolute; top: .8rem; right: .9rem; width: 2rem; height: 2rem; padding: 0; border: 0; border-radius: 50%; background: rgba(14, 15, 18, .62); color: #fff; font: 400 1.3rem/1 var(--st-font); cursor: pointer; opacity: 0; transition: opacity .2s ease;}}
.card:hover #wrong, #wrong:focus-visible {{opacity: 1;}}
.plain #wrong, .plain .dots {{display: none;}}
@media (prefers-reduced-motion: reduce) {{.stage img.move, .shimmer {{animation: none;}}}}
@media (max-width: 620px) {{figcaption {{flex-direction: column; align-items: flex-start; gap: .7rem; padding: 1rem;}} .plain figcaption {{align-items: flex-start; justify-content: center;}} .card.plain {{height: 11rem;}} .towers {{right: 0;}} b {{font-size: 1.15rem;}}}}
@media (hover: none) {{#wrong {{opacity: 1;}}}}""", js="""
export default function ({ parentElement, data, setTriggerValue }) {
  const find = (x) => parentElement.querySelector(x);
  const card = find(".card"), stage = find(".stage"), dots = find(".dots");
  const same = JSON.stringify(data);
  if (card.shows === same) { card.play(); find("#wrong").onclick = () => card.wrong(setTriggerValue); return card.stop; }      // nothing new: the photos stay as they are
  card.shows = same;
  card.classList.toggle("busy", data.busy);
  find("#name").textContent = data.name;
  find("#map").href = data.map;
  let good = [], at = 0, timer;
  const words = () => { find("#place").textContent = data.busy ? "Finding a photo..." : data.place + (good.length ? "  |  Photo: " + good[at].site : ""); };
  const turn = (to) => {
    at = to;
    good.forEach((x, i) => { x.image.classList.toggle("on", i === at); x.dot.setAttribute("aria-current", String(i === at)); });
    words();
  };
  const play = () => { clearInterval(timer); if (good.length > 1 && !matchMedia("(prefers-reduced-motion: reduce)").matches) timer = setInterval(() => turn((at + 1) % good.length), 6500); };
  stage.replaceChildren();
  dots.replaceChildren();
  card.classList.toggle("plain", !data.photos.length && !data.busy);
  words();
  let waiting = data.photos.length;
  data.photos.forEach((photo) => {
    const image = new Image();
    image.referrerPolicy = "no-referrer";
    image.alt = data.name;
    image.className = "move";
    const done = () => { waiting -= 1; if (!waiting && !good.length && card.shows === same) card.classList.add("plain"); };
    image.onload = () => {
      if (card.shows !== same) return;                // another building was chosen meanwhile
      const dot = document.createElement("button");
      dot.type = "button";
      dot.setAttribute("aria-label", "Photo " + (good.length + 1));
      const mine = good.length;
      dot.onclick = () => { turn(mine); play(); };
      stage.append(image);
      image.getBoundingClientRect();                 // so that the first photo fades in, too
      good.push({ image, dot, link: photo.image, site: photo.site });
      if (good.length === 2) dots.append(good[0].dot);
      if (good.length > 1) dots.append(dot);
      turn(at);
      play();
      done();
    };
    image.onerror = done;                            // a photo that is gone from its website is skipped
    image.src = photo.image;
  });
  card.onmouseenter = () => clearInterval(timer);
  card.onmouseleave = play;
  card.play = play;
  card.wrong = (send) => { if (good.length) send("wrong", good[at].link); };
  find("#wrong").onclick = () => card.wrong(setTriggerValue);
  card.stop = () => { clearInterval(timer); };
  return card.stop;
}""")


def waiting(place, name):
    """Shown for the seconds in which photos are looked up."""
    with place.container():
        _card(key="photo_wait", data={"name": name, "place": "", "map": "", "photos": [], "busy": True})


def card(place, name, area, map_link, photos, on_wrong):
    """`on_wrong` gets the link of a photo that a person removed."""
    def removed():
        on_wrong(st.session_state["photo_card"].wrong)

    with place.container():
        _card(key="photo_card", data={"name": name, "place": area, "map": map_link, "photos": photos, "busy": False}, on_wrong_change=removed)
