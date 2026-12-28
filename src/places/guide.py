"""Area guide: infrastructure near each area, free-text search, live headlines and a simple outlook.

The project facts were checked on 23 December 2026. Dates move often, so update PROJECTS from time to time.
"""
import difflib
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

CHECKED = "23 December 2026"
OPEN, PART, BUILDING, PLANNED = "Open", "Partly open", "Under construction", "Approved or planned"
STATUSES = [OPEN, PART, BUILDING, PLANNED]

TRACKER = ("Property Nivesh tracker, Nov 2026", "https://propertynivesh.in/blog/upcoming-infrastructure-projects-in-mumbai-that-could-impact-property-prices")
METRO = ("Mumbai Metro Times, Oct 2026", "https://www.mumbaimetrotimes.com/mumbai-metro/")
FPJ_AIROLI = ("Free Press Journal, Oct 2026", "https://www.freepressjournal.in/mumbai/mmrda-completes-key-girder-work-on-airolikatai-naka-road-6-km-stretch-nears-opening-travel-time-to-drop-by-40-minutes")

DOMBIVLI = ["Dombivali", "Dombivali East", "Nilje Gaon", "Shil Phata"]
KALYAN = ["Kalyan West", "Kalyan East"]


def project(name, status, target, detail, areas, source, words=""):
    return dict(name=name, status=status, target=target, detail=detail, areas=areas, source=source, words=words)


PROJECTS = [
    project("Palava flyover (Katai-Nilje)", OPEN, "Open since July 2025",
            "Flyover on Kalyan-Shil Road outside Lodha Palava, built for about ₹250 crore to ease the Shilphata-Kalyan traffic. "
            "Potholes were reported soon after it opened.",
            DOMBIVLI, ("The Daily Jagran, Jul 2025", "https://www.thedailyjagran.com/maharashtra/mumbai/mumbais-newly-inaugurated-palava-flyover-termed-skidding-zone-as-netizens-flag-poor-condition-of-road-watch-10251530"),
            "lodha palava bridge road"),
    project("Airoli-Katai Naka freeway and tunnel", BUILDING, "First 6 km soon; full road October 2028",
            "12.71 km road linking Mulund and Airoli with Kalyan-Shil Road. The Airoli end is built and the tunnel section is in its final stage. "
            "The stretch that reaches Katai Naka comes last.",
            DOMBIVLI + KALYAN + ["Airoli", "Ghansoli", "Mulund East", "Ambernath East", "Badlapur East"], FPJ_AIROLI, "lodha palava bridge road mulund"),
    project("Mankoli-Motagaon bridge", OPEN, "Open since December 2023",
            "Six-lane bridge over Ulhas Creek. It gives Dombivli a shorter road to Bhiwandi, Thane and the Nashik highway.",
            DOMBIVLI[:2] + ["Kalyan West", "Bhiwandi", "Anjurdive"], ("NestSaver, checked with MMRDA, Oct 2026", "https://nestsaver.in/blog/real-estate-news/dombivli-mankoli-flyover-status-opening"), "road"),
    project("Metro 12: Kalyan-Dombivli-Taloja", BUILDING, "2028",
            "23.6 km elevated line with 19 stations, about 54% complete. It passes the Palava side of Dombivli.",
            DOMBIVLI + KALYAN + ["Taloja"], METRO, "orange line lodha palava"),
    project("Metro 5: Thane-Bhiwandi-Kalyan", BUILDING, "Thane-Bhiwandi part around December 2026 as reported; Kalyan part not announced",
            "The Thane (Kapurbawdi) to Bhiwandi (Dhamankar Naka) part is mostly built. The part to Kalyan has no date.",
            ["Thane West", "Bhiwandi", "Anjurdive", "Kalyan West"], METRO, "orange line"),
    project("Metro 4 and 4A: Wadala-Thane-Gaimukh", BUILDING, "Thane part December 2026; full line about 2028",
            "32 km line along LBS Road and Ghodbunder Road. The Gaimukh-Cadbury Junction part has finished trials and waits for safety approval.",
            ["Thane West", "Mulund West", "Bhandup West", "Kanjurmarg", "Vikhroli", "Ghatkopar East", "Ghatkopar West", "Wadala"], METRO, "green line"),
    project("Metro 9: Dahisar-Mira Bhayandar", PART, "First part open since April 2026; next 4 stations December 2026",
            "Dahisar East to Kashigaon has been open since April 2026. The rest to Bhayandar is expected next.",
            ["Mira Road East", "Bhayandar East", "Bhayandar West", "Dahisar"], METRO, "red line"),
    project("Metro 2B: Andheri West-Bandra-Chembur-Mandale", PART, "Chembur part open; full line 2027 to 2028",
            "Mandale to Chembur is open. The western part through Juhu, Bandra, BKC and Kurla is still being built.",
            ["Chembur", "Deonar", "Kurla", "Bandra Kurla Complex", "Bandra East", "Bandra West", "Khar", "Santacruz West", "Juhu", "Ville Parle West", "Andheri West"], METRO, "yellow line"),
    project("Metro 3: Cuffe Parade-BKC-Aarey", OPEN, "Fully open since October 2025",
            "33.5 km underground line that connects South Mumbai, Worli, BKC and the airport.",
            ["Colaba", "Marine Lines", "Girgaon", "Tardeo", "Mahalaxmi", "Worli", "Prabhadevi", "Dadar West", "Mahim", "Bandra Kurla Complex", "Bandra East", "Santacruz East", "Andheri East"], METRO, "aqua line"),
    project("Metro 6: Lokhandwala-Powai-Vikhroli", BUILDING, "In stages from 2027",
            "15.3 km line along JVLR that joins the western and eastern suburbs.",
            ["Jogeshwari West", "Jogeshwari East", "Andheri West", "Powai", "Kanjurmarg", "Vikhroli"], METRO, "pink line"),
    project("Goregaon-Mulund Link Road", BUILDING, "February 2029",
            "12.2 km road with twin tunnels under the national park. Both tunnel machines are now digging. Earlier target dates were missed.",
            ["Goregaon East", "Malad East", "Mulund West", "Nahur East", "Bhandup West"], TRACKER, "gmlr tunnel"),
    project("Thane-Borivali twin tunnel", BUILDING, "May 2028 officially; 2029 is more likely",
            "11.8 km tunnel road under the national park. Only 13.73% was complete in August 2026, so a delay is likely.",
            ["Thane West", "Borivali East", "Kandivali East"], ("Mumbai Metro Times, Dec 2026", "https://www.mumbaimetrotimes.com/infrastructure/thane-borivali-tunnel/"), "road"),
    project("Versova-Bandra Sea Link", BUILDING, "December 2028",
            "Sea bridge that will extend the coastal route to Versova. About 30% complete in 2026.",
            ["Bandra West", "Khar", "Santacruz West", "Juhu", "Andheri West"], TRACKER, "bridge road"),
    project("Versova-Bhayandar coastal road", PLANNED, "March 2029",
            "About 26 km along the western suburbs. It is at an early stage and no progress figure has been published.",
            ["Andheri West", "Goregaon West", "Malad West", "Kandivali West", "Borivali West", "Dahisar", "Bhayandar West"], TRACKER, "road"),
    project("South Mumbai Coastal Road", OPEN, "Open",
            "Signal-free road from Marine Drive to the Bandra-Worli Sea Link.",
            ["Colaba", "Marine Lines", "Girgaon", "Tardeo", "Mahalaxmi", "Worli", "Lower Parel", "Bandra West"], TRACKER, "road"),
    project("Sewri-Worli connector", BUILDING, "Early 2027",
            "4.5 km elevated road between Atal Setu and Worli. The bridge at Elphinstone Road was 63% built in November 2026.",
            ["Sewri", "Parel", "Lower Parel", "Prabhadevi", "Worli"], TRACKER, "bridge road"),
    project("Orange Gate-Marine Drive tunnel", BUILDING, "December 2028",
            "Underground road from the Eastern Freeway to Marine Drive. Tunnelling began in December 2025.",
            ["Mazagaon", "Byculla", "Girgaon", "Marine Lines", "Colaba"], TRACKER, "road"),
    project("Atal Setu (Mumbai Trans Harbour Link)", OPEN, "Open since January 2024; expressway link February 2027",
            "Sea bridge from Sewri to Navi Mumbai. A 7.35 km link to the Mumbai-Pune Expressway was 67% built in November 2026.",
            ["Sewri", "Ulwe", "Panvel", "Karanjade", "Dronagiri"], TRACKER, "mthl bridge road"),
    project("Navi Mumbai International Airport", OPEN, "Open since December 2025",
            "Domestic flights began in December 2025 and international flights in July 2026.",
            ["Ulwe", "Panvel", "Karanjade", "Kharghar", "Kamothe", "Kalamboli", "Dronagiri", "Seawoods", "Nerul", "Belapur", "Taloja", "Vashi", "Sanpada", "Juinagar"], TRACKER, "nmia"),
    project("Metro 8: Mumbai airport to Navi Mumbai airport", PLANNED, "From 2030",
            "34.9 km line with 20 stations between the two airports, approved by the state in January 2026. No construction yet.",
            ["Vashi", "Sanpada", "Juinagar", "Nerul", "Seawoods", "Belapur", "Kurla"], TRACKER, "gold line"),
    project("Ulwe Coastal Road", BUILDING, "Target was November 2026; opening not confirmed",
            "Direct road from Atal Setu to the new airport, about 80% done.",
            ["Ulwe"], TRACKER, "road"),
    project("Navi Mumbai Metro Line 1", OPEN, "Open since November 2023",
            "11 stations from Belapur to Pendhar near Taloja, through Kharghar.",
            ["Belapur", "Kharghar", "Taloja"], METRO, ""),
    project("Navi Mumbai Metro Line 2 to the airport", PLANNED, "2031 to 2032",
            "Approved in June 2026. Construction is expected to start in 2027-28.",
            ["Taloja", "Kalamboli", "Kamothe", "Panvel"], TRACKER, ""),
    project("Mumbai-Ahmedabad bullet train", BUILDING, "Mumbai side about 2029",
            "Stations are planned at BKC, on the Thane-Diva side, Virar and Boisar. The Gujarat part opens first.",
            ["Bandra Kurla Complex", "Diva", "Dombivali", "Shil Phata", "Virar", "Boisar"], ("Railzi, Nov 2026", "https://railzi.com/stories/mumbai-ahmedabad-bullet-train-corridor"), "high speed rail lodha palava"),
    project("Virar-Alibaug corridor", PLANNED, "Not announced; work may start in 2027 if funding is settled",
            "Highway around the region, approved in May 2026. Reports in December 2026 say funding is still not settled.",
            ["Virar", "Vasai", "Naigaon East", "Bhiwandi", "Kalyan West", "Dombivali", "Panvel"], ("Alibag Real Estate, Dec 2026", "https://alibagrealestate.com/alibag-infrastructure-status-property-buyers/"), "road"),
    project("Metro 13: Mira Bhayandar-Virar", PLANNED, "2031",
            "Approved in September 2026. No construction yet.",
            ["Bhayandar East", "Naigaon East", "Vasai", "Nala Sopara", "Virar"], TRACKER, ""),
    project("Panvel-Karjat suburban railway", BUILDING, "Not announced; about 99% built",
            "New local train route that will shorten the trip between Karjat and Navi Mumbai.",
            ["Karjat", "Panvel", "Neral"], TRACKER, "train"),
    project("Metro 14: Kanjurmarg-Badlapur", PLANNED, "Not announced; only a study so far",
            "Only a feasibility study so far. Do not count on it when you buy.",
            ["Badlapur East", "Badlapur West", "Ambernath East", "Ambernath West"], TRACKER, ""),
]

ALIASES = {"dombivli": "dombivali", "dombivili": "dombivali", "nalasopara": "nala sopara", "bkc": "bandra kurla complex",
           "vile": "ville", "koparkhairane": "koper khairane", "ambarnath": "ambernath", "shilphata": "shil phata",
           "vikroli": "vikhroli", "chembhur": "chembur"}
IGNORE = set("a an the in of at to for near and with flat flats home house homes price prices rate rates property project projects builder "
             "group mumbai area ke ka ki ko me mein paas pass aur hai detail details info information investment future kya".split())


def words_of(text):
    text = re.sub(r"[^\w]+", " ", text.lower())
    text = " ".join(ALIASES.get(w, w) for w in text.split())
    return [w for w in text.split() if w not in IGNORE]


def nearby(area):
    return sorted((p for p in PROJECTS if area in p["areas"]), key=lambda p: STATUSES.index(p["status"]))


def search(query, df, areas):
    """Find areas, buildings and infrastructure projects that match free text."""
    words = words_of(query)
    empty = {"areas": [], "buildings": df.iloc[0:0], "projects": []}
    if not words:
        return empty
    phrase = " ".join(words)

    def area_hit(area):
        name = area.lower()
        return re.search(rf"\b{re.escape(name)}\b", phrase) or all(re.search(rf"\b{re.escape(w)}", name) for w in words)

    found = [a for a in areas if area_hit(a)]
    names = df["locality"].str.lower()
    hit = names.notna()
    for w in words:
        hit &= names.str.contains(rf"\b{re.escape(w)}", regex=True)
    buildings = df[hit]
    projects = [p for p in PROJECTS
                if all(re.search(rf"\b{re.escape(w)}", (p["name"] + " " + p["words"]).lower()) for w in words)]
    if not found and buildings.empty and not projects:                       # spelling mistake?
        spellings = {}
        for area in areas:
            for name in (area.lower(), area.lower().rsplit(" ", 1)[0]):      # "borivali west" and "borivali"
                spellings.setdefault(name, []).append(area)
        close = difflib.get_close_matches(phrase, spellings, n=1, cutoff=0.75)
        found = spellings[close[0]] if close else []
    return {"areas": found, "buildings": buildings, "projects": projects}


def outlook(area, rate, overall_rate):
    """Plain good points and watch points. Rules only, no prediction of future prices."""
    near = nearby(area)
    by = {s: [p for p in near if p["status"] == s] for s in STATUSES}
    ready, coming = by[OPEN] + by[PART], by[BUILDING]
    good, watch = [], []
    if ready:
        good.append("Already in use: " + ", ".join(p["name"] for p in ready) + ".")
    if coming:
        good.append("Being built now, with expected dates: " + "; ".join(f"**{p['name']}** ({p['target']})" for p in coming) + ".")
    if rate < overall_rate * 0.75:
        good.append(f"Rate per sq ft is {(1 - rate / overall_rate) * 100:.0f}% below the middle of all areas, so the entry cost is lower.")
    if rate > overall_rate * 2:
        watch.append(f"Rate per sq ft is {rate / overall_rate:.1f} times the middle of all areas, so you need a much bigger budget.")
    if coming:
        watch.append("All expected dates are tentative and often slip. Sellers may already have added the benefit to the price.")
    if by[PLANNED]:
        watch.append("Only on paper so far: " + "; ".join(f"{p['name']} ({p['target']})" for p in by[PLANNED]) + ".")
    if not near:
        watch.append("No major project is in our list for this area. Check the live news and local plans.")
    if ready and coming:
        label = "Projects open, more being built"
    elif ready:
        label = "Projects already open"
    elif coming:
        label = "Being built, so you have to wait"
    elif by[PLANNED]:
        label = "Only plans so far"
    else:
        label = "No major project listed"
    return label, good, watch


def news_link(query):
    return "https://news.google.com/search?" + urllib.parse.urlencode({"q": query, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"})


def parse_news(xml, limit=6):
    items = []
    for item in ET.fromstring(xml).iter("item"):
        title, link = item.findtext("title", "").strip(), item.findtext("link", "").strip()
        if title and link.startswith("https://"):
            items.append({"title": title, "link": link, "date": item.findtext("pubDate", "")[5:16]})
    return items[:limit]


def fetch_news(query):
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": query, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"})
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=8) as reply:
        return parse_news(reply.read(2_000_000))
