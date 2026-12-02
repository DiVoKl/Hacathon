"""Builds nexus/data/archive.json: past events in Israel (2019-2026) for historical analysis and matching.

The records are synthetic but modelled on the real operating picture:
- places: Beer Sheva and the Negev towns, the Gaza envelope, the coastal plain, Jerusalem, Haifa, the north;
- types per place and season: rocket impacts in escalation periods (May 2021, Aug 2022, May 2023, Oct 2023-2024),
  flash floods in the Negev in winter, wildfires in summer, storms Dec-Feb, heat-wave grid load Jul-Aug;
- severity drives priority, casualties, people affected and the time to resolve, drawn per type and severity.

Run again with the same seed to get the same file: python tools/makearchive.py
"""

import json
import math
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "nexus" / "data" / "archive.json"
R = random.Random(20261202)

CITIES = {
    # code: (en, he, lat, lng, region, zone)
    "beer_sheva": ("Beer Sheva", "באר שבע", 31.2530, 34.7915, "South", "negev"),
    "ofakim": ("Ofakim", "אופקים", 31.3140, 34.6200, "South", "envelope"),
    "netivot": ("Netivot", "נתיבות", 31.4230, 34.5890, "South", "envelope"),
    "sderot": ("Sderot", "שדרות", 31.5250, 34.5960, "South", "envelope"),
    "rahat": ("Rahat", "רהט", 31.3930, 34.7540, "South", "negev"),
    "dimona": ("Dimona", "דימונה", 31.0700, 35.0330, "South", "negev"),
    "arad": ("Arad", "ערד", 31.2589, 35.2128, "South", "negev"),
    "kiryat_gat": ("Kiryat Gat", "קריית גת", 31.6100, 34.7642, "South", "south"),
    "ashkelon": ("Ashkelon", "אשקלון", 31.6688, 34.5742, "South", "envelope"),
    "ashdod": ("Ashdod", "אשדוד", 31.8014, 34.6435, "South", "coast"),
    "eilat": ("Eilat", "אילת", 29.5577, 34.9519, "South", "arava"),
    "tel_aviv": ("Tel Aviv", "תל אביב", 32.0853, 34.7818, "Dan", "dan"),
    "holon": ("Holon", "חולון", 32.0158, 34.7874, "Dan", "dan"),
    "rishon": ("Rishon LeZion", "ראשון לציון", 31.9730, 34.7925, "Center", "dan"),
    "petah_tikva": ("Petah Tikva", "פתח תקווה", 32.0840, 34.8878, "Center", "dan"),
    "rehovot": ("Rehovot", "רחובות", 31.8928, 34.8113, "Center", "coast"),
    "netanya": ("Netanya", "נתניה", 32.3215, 34.8532, "Sharon", "coast"),
    "jerusalem": ("Jerusalem", "ירושלים", 31.7683, 35.2137, "Jerusalem", "hills"),
    "beit_shemesh": ("Beit Shemesh", "בית שמש", 31.7470, 34.9880, "Jerusalem", "hills"),
    "haifa": ("Haifa", "חיפה", 32.7940, 34.9896, "North", "carmel"),
    "nahariya": ("Nahariya", "נהריה", 33.0060, 35.0950, "North", "border"),
    "kiryat_shmona": ("Kiryat Shmona", "קריית שמונה", 33.2074, 35.5702, "North", "border"),
    "tiberias": ("Tiberias", "טבריה", 32.7940, 35.5300, "North", "north"),
}

# escalation periods (local dates): rocket fire concentrates here
WAVES = [("2019-05-04", "2019-05-06"), ("2019-11-12", "2019-11-14"), ("2021-05-10", "2021-05-21"), ("2022-08-05", "2022-08-07"),
         ("2023-05-09", "2023-05-13"), ("2023-10-07", "2024-01-31"), ("2024-02-01", "2024-11-26")]

S = ["low", "moderate", "medium", "high", "severe", "critical"]
PRIO = {"low": "P4", "moderate": "P3", "medium": "P3", "high": "P2", "severe": "P1", "critical": "P1"}
SCORE = {"low": (12, 24), "moderate": (25, 39), "medium": (40, 54), "high": (55, 69), "severe": (70, 84), "critical": (85, 97)}

# type: en, he, category, headers, zones (weights), months, severity weights (low..critical),
#       minutes to resolve per severity (low, high) for low..critical, injured range per severity, teams, orgs, causes, affected scale
TYPES = {
    "rocket_impact": dict(en="Rocket impact", he="נפילת רקטה", category="missile", headers=["emergency", "medical", "security", "infrastructure"],
        zones={"envelope": 6, "negev": 3, "coast": 2, "south": 2, "border": 4, "dan": 1, "north": 1}, months=None, waves=True,
        sev=[0, 2, 4, 4, 3, 1], ttr=[(40, 90), (60, 150), (90, 240), (180, 480), (300, 720), (480, 1440)], injured=[(0, 0), (0, 2), (0, 4), (1, 12), (3, 25), (8, 60)],
        teams=["Home Front Command search & rescue", "MDA ambulances", "Police bomb disposal", "Fire and Rescue", "Municipal engineering"],
        orgs=["Home Front Command", "Magen David Adom", "Israel Police", "Fire and Rescue Authority", "Municipality"],
        causes=["Direct hit on a residential building", "Impact in an open area near homes", "Hit on a road and parked vehicles", "Impact next to a school (empty)", "Shrapnel damage to power lines"],
        affected=(20, 3000)),
    "interceptor_debris": dict(en="Interceptor debris fall", he="נפילת רסיסי יירוט", category="missile", headers=["security", "emergency"],
        zones={"envelope": 3, "dan": 3, "coast": 3, "negev": 2, "border": 3, "hills": 1}, months=None, waves=True,
        sev=[4, 4, 2, 1, 0, 0], ttr=[(25, 60), (40, 90), (60, 150), (90, 240), (120, 300), (180, 400)], injured=[(0, 0), (0, 1), (0, 2), (0, 4), (0, 6), (0, 8)],
        teams=["Police bomb disposal", "Home Front Command liaison", "Municipal security"], orgs=["Israel Police", "Home Front Command", "Municipality"],
        causes=["Interceptor fragment on a rooftop", "Debris on a highway lane", "Fragment in a playground"], affected=(10, 400)),
    "power_outage": dict(en="Power outage", he="הפסקת חשמל", category="electricity", headers=["electricity", "municipal"],
        zones=None, months=None, sev=[2, 4, 4, 3, 1, 0.4], ttr=[(40, 110), (60, 180), (90, 300), (180, 600), (360, 1080), (600, 2160)],
        injured=[(0, 0)] * 6, teams=["IEC field crew", "IEC mobile generators", "Municipal emergency team"], orgs=["Israel Electric Corporation", "Municipality"],
        causes=["22 kV feeder fault", "Transformer failure", "Storm damage to overhead lines", "Cable cut by excavation work", "Substation protection trip", "Fire near a high-voltage line"],
        affected=(800, 90000)),
    "heat_grid_load": dict(en="Grid overload in a heat wave", he="עומס ברשת החשמל בגל חום", category="electricity", headers=["electricity", "medical", "municipal"],
        zones=None, months=[6, 7, 8, 9], sev=[0, 2, 4, 4, 2, 0.5], ttr=[(60, 150), (90, 240), (120, 360), (240, 600), (360, 900), (600, 1440)],
        injured=[(0, 0), (0, 2), (0, 5), (2, 15), (5, 40), (10, 80)], teams=["IEC load dispatch", "IEC field crew", "MDA heat-stroke teams", "Welfare department"],
        orgs=["Israel Electric Corporation", "Noga grid operator", "Magen David Adom", "Municipality"], causes=["Record demand above 17 GW", "Rolling cuts to protect the grid", "Air-conditioning load at peak hours"],
        affected=(5000, 250000)),
    "water_main_burst": dict(en="Water main burst", he="פיצוץ קו מים ראשי", category="water", headers=["water", "infrastructure"],
        zones=None, months=None, sev=[2, 4, 4, 2, 0.5, 0], ttr=[(90, 200), (120, 300), (180, 420), (300, 720), (480, 1200), (720, 1800)],
        injured=[(0, 0)] * 6, teams=["Water corporation repair crew", "Municipal engineering", "Water tanker unit"], orgs=["Municipal water corporation", "Mekorot", "Municipality"],
        causes=["Old asbestos-cement pipe failed", "Pressure surge after a pump restart", "Damage by heavy machinery", "Corrosion at a junction"], affected=(300, 45000)),
    "sewage_overflow": dict(en="Sewage overflow", he="גלישת ביוב", category="sewage", headers=["water", "municipal"],
        zones=None, months=None, sev=[3, 4, 3, 1, 0.3, 0], ttr=[(120, 300), (180, 480), (240, 720), (480, 1440), (720, 2160), (1440, 2880)],
        injured=[(0, 0)] * 6, teams=["Sewage repair crew", "Environmental unit", "Municipal sanitation"], orgs=["Municipal water corporation", "Ministry of Environmental Protection", "Municipality"],
        causes=["Blocked main line after rain", "Pumping station power loss", "Collapsed manhole"], affected=(100, 15000)),
    "flash_flood": dict(en="Flash flood", he="שיטפון בזק", category="flood", headers=["emergency", "infrastructure", "security"],
        zones={"negev": 6, "arava": 5, "envelope": 2, "south": 1, "hills": 1, "dan": 1}, months=[10, 11, 12, 1, 2, 3, 4],
        sev=[1, 2, 4, 4, 2, 1], ttr=[(60, 150), (90, 240), (120, 360), (180, 600), (300, 900), (480, 1440)], injured=[(0, 0), (0, 1), (0, 2), (0, 4), (1, 6), (2, 10)],
        teams=["Fire and Rescue water rescue", "Police traffic unit", "Municipal drainage crew", "Air Force rescue unit 669"],
        orgs=["Fire and Rescue Authority", "Israel Police", "Municipality", "Drainage authority"],
        causes=["Wadi overflowed onto the road", "Underpass flooded", "Vehicle swept away in a stream bed", "Drainage overwhelmed by 40 mm in an hour"], affected=(50, 20000)),
    "wildfire": dict(en="Wildfire", he="שריפת חורש", category="fire", headers=["emergency", "security", "municipal"],
        zones={"hills": 6, "carmel": 5, "envelope": 4, "north": 3, "border": 3, "south": 1}, months=[4, 5, 6, 7, 8, 9, 10],
        sev=[1, 2, 4, 4, 2, 1], ttr=[(60, 180), (90, 300), (180, 480), (300, 900), (600, 1800), (900, 4320)], injured=[(0, 0), (0, 0), (0, 2), (0, 5), (1, 10), (2, 25)],
        teams=["Fire and Rescue ground teams", "Firefighting aircraft (Elad squadron)", "KKL-JNF foresters", "Police evacuation unit"],
        orgs=["Fire and Rescue Authority", "KKL-JNF", "Israel Police", "Nature and Parks Authority"],
        causes=["Incendiary balloon from Gaza", "Shrapnel from an interception", "Negligence at a picnic site", "Spark from power lines in strong wind", "Arson"], affected=(30, 12000)),
    "building_fire": dict(en="Building fire", he="שריפה בבניין", category="fire", headers=["emergency", "medical"],
        zones=None, months=None, sev=[2, 3, 4, 3, 1, 0.4], ttr=[(30, 75), (45, 120), (60, 180), (90, 300), (150, 420), (240, 600)],
        injured=[(0, 0), (0, 1), (0, 3), (1, 8), (2, 15), (5, 30)], teams=["Fire and Rescue station crew", "MDA ambulances", "Police"],
        orgs=["Fire and Rescue Authority", "Magen David Adom", "Israel Police"], causes=["Electrical fault", "Kitchen fire", "E-bike battery fire", "Gas cylinder"], affected=(10, 600)),
    "building_collapse": dict(en="Building collapse", he="קריסת מבנה", category="collapse", headers=["emergency", "medical", "infrastructure"],
        zones=None, months=None, sev=[0, 1, 2, 3, 2, 1], ttr=[(120, 300), (180, 420), (300, 720), (480, 1440), (720, 2880), (1440, 4320)],
        injured=[(0, 0), (0, 1), (0, 3), (1, 6), (2, 12), (4, 25)], teams=["Home Front Command search & rescue", "Fire and Rescue", "MDA", "Municipal engineering"],
        orgs=["Home Front Command", "Fire and Rescue Authority", "Magen David Adom", "Municipality"],
        causes=["Structural failure of an old building", "Collapse of a balcony", "Sinkhole under a parking lot", "Construction-site collapse"], affected=(5, 300)),
    "road_crash_mci": dict(en="Multi-casualty road crash", he="תאונת דרכים רבת נפגעים", category="transport", headers=["medical", "emergency", "security"],
        zones=None, months=None, sev=[0, 1, 3, 4, 2, 1], ttr=[(40, 90), (50, 120), (60, 150), (90, 240), (120, 300), (180, 420)],
        injured=[(0, 0), (2, 4), (3, 8), (5, 15), (8, 30), (15, 50)], teams=["MDA ambulances and mobile ICU", "Fire and Rescue extrication", "Police traffic unit", "Road authority crew"],
        orgs=["Magen David Adom", "Fire and Rescue Authority", "Israel Police", "Netivei Israel"],
        causes=["Bus and truck collision", "Chain crash in fog", "Head-on collision on a two-lane road", "Crash on a wet road after the first rain"], affected=(5, 80)),
    "hazmat_leak": dict(en="Hazardous materials leak", he="דליפת חומרים מסוכנים", category="other", headers=["emergency", "medical", "security"],
        zones={"negev": 4, "carmel": 4, "coast": 3, "south": 1, "dan": 1}, months=None, sev=[1, 2, 4, 3, 2, 0.5],
        ttr=[(60, 150), (90, 240), (150, 420), (240, 720), (360, 1080), (600, 1800)], injured=[(0, 0), (0, 1), (0, 4), (1, 10), (3, 25), (8, 60)],
        teams=["Fire and Rescue hazmat unit", "Environmental protection unit", "MDA", "Police perimeter"],
        orgs=["Fire and Rescue Authority", "Ministry of Environmental Protection", "Magen David Adom", "Israel Police"],
        causes=["Ammonia leak at a cold-storage plant", "Chlorine leak at a pool", "Tanker spill on the road", "Leak at an industrial zone plant"], affected=(20, 8000)),
    "gas_leak": dict(en="Gas leak", he="דליפת גז", category="other", headers=["emergency", "security"],
        zones=None, months=None, sev=[3, 4, 3, 1, 0.3, 0], ttr=[(20, 60), (30, 90), (45, 120), (60, 180), (90, 240), (120, 360)],
        injured=[(0, 0), (0, 0), (0, 2), (0, 4), (1, 8), (2, 15)], teams=["Fire and Rescue", "Gas company technicians", "Police"], orgs=["Fire and Rescue Authority", "Gas supplier", "Israel Police"],
        causes=["Damaged gas line in a building", "Valve failure at a central installation", "Cylinder leak in a restaurant"], affected=(10, 400)),
    "cyberattack": dict(en="Cyberattack", he="מתקפת סייבר", category="cyber", headers=["cyber", "network"],
        zones=None, months=None, sev=[0.5, 1, 3, 4, 2, 1], ttr=[(120, 360), (240, 720), (480, 1440), (720, 2880), (1440, 4320), (2880, 10080)],
        injured=[(0, 0)] * 6, teams=["National Cyber Directorate CERT", "Sector CERT", "Vendor incident response"], orgs=["Israel National Cyber Directorate", "Ministry of Health CERT", "Municipality IT"],
        causes=["Ransomware at a hospital", "Attack on a municipal network", "Intrusion attempt at a water facility control system", "Data leak by an Iran-linked group", "Compromised supplier"],
        affected=(1000, 300000)),
    "ddos": dict(en="DDoS on public services", he="מתקפת מניעת שירות", category="cyber", headers=["cyber", "network"],
        zones={"dan": 4, "hills": 2, "carmel": 1, "negev": 1}, months=None, sev=[1, 3, 4, 2, 0.5, 0], ttr=[(30, 90), (60, 180), (90, 300), (180, 480), (300, 720), (480, 1200)],
        injured=[(0, 0)] * 6, teams=["National CERT", "Hosting provider NOC"], orgs=["Israel National Cyber Directorate", "Government ICT authority"],
        causes=["Botnet flood against government sites", "Attack on a bank's online services"], affected=(5000, 500000)),
    "comms_outage": dict(en="Communications outage", he="תקלת תקשורת", category="communications", headers=["communications", "network"],
        zones=None, months=None, sev=[2, 3, 4, 3, 1, 0.4], ttr=[(45, 120), (60, 180), (90, 300), (180, 480), (300, 900), (480, 1440)],
        injured=[(0, 0)] * 6, teams=["Bezeq field technicians", "Cellular operator restoration crew", "Portable cell site (COW)"], orgs=["Bezeq", "Cellular operator", "Ministry of Communications"],
        causes=["Fiber cut at a construction site", "Cell sites lost power", "Core router failure", "Storm damage to a microwave link"], affected=(2000, 200000)),
    "suspicious_object": dict(en="Suspicious object", he='חפץ חשוד', category="paha", headers=["security"],
        zones=None, months=None, sev=[5, 3, 1, 0.3, 0, 0], ttr=[(20, 50), (30, 70), (40, 100), (60, 150), (90, 200), (120, 300)],
        injured=[(0, 0)] * 6, teams=["Police bomb disposal", "Police patrol"], orgs=["Israel Police"], causes=["Unattended bag at a bus station", "Suspicious package at a mall", "Object near a school"],
        affected=(20, 2000)),
    "security_attack": dict(en="Security incident (attack)", he="אירוע ביטחוני (פיגוע)", category="assault", headers=["security", "medical", "emergency"],
        zones={"hills": 4, "dan": 3, "negev": 2, "coast": 1, "north": 1, "envelope": 1}, months=None,
        sev=[0, 0, 1, 3, 3, 2], ttr=[(60, 120), (60, 150), (90, 240), (120, 300), (180, 420), (240, 600)], injured=[(0, 0), (0, 1), (1, 3), (1, 6), (2, 10), (4, 20)],
        teams=["Police special patrol unit", "MDA ambulances", "Border Police", "ZAKA"], orgs=["Israel Police", "Magen David Adom", "Shin Bet liaison"],
        causes=["Stabbing attack", "Shooting attack", "Car-ramming attack"], affected=(20, 2000)),
    "storm_damage": dict(en="Storm damage", he="נזקי סערה", category="falling_tree", headers=["municipal", "electricity", "infrastructure"],
        zones=None, months=[11, 12, 1, 2, 3], sev=[2, 4, 4, 2, 0.6, 0.2], ttr=[(60, 180), (90, 240), (120, 360), (240, 720), (480, 1200), (720, 2160)],
        injured=[(0, 0), (0, 0), (0, 2), (0, 4), (1, 6), (2, 10)], teams=["Municipal tree crew", "IEC field crew", "Fire and Rescue"], orgs=["Municipality", "Israel Electric Corporation", "Fire and Rescue Authority"],
        causes=["Fallen trees on roads and cars", "Roof sheets torn off", "Hail and strong winds", "Lightning strike on a pylon"], affected=(200, 30000)),
    "earthquake_tremor": dict(en="Earthquake tremor felt", he="רעידת אדמה מורגשת", category="other", headers=["infrastructure", "emergency"],
        zones={"north": 4, "border": 2, "negev": 2, "arava": 2, "hills": 1, "carmel": 1}, months=None, sev=[5, 3, 1, 0.2, 0, 0],
        ttr=[(30, 90), (60, 150), (90, 240), (180, 480), (360, 900), (600, 1440)], injured=[(0, 0)] * 6,
        teams=["Municipal engineering survey", "Home Front Command", "Fire and Rescue"], orgs=["Geological Survey of Israel", "Home Front Command", "Municipality"],
        causes=["Magnitude 3.5-4.5 tremor in the Jordan Valley rift", "Tremor centred in the Dead Sea", "Tremor near the Sea of Galilee"], affected=(1000, 100000)),
    "traffic_signal_failure": dict(en="Traffic signal failure", he="תקלה ברמזורים", category="transport", headers=["security", "infrastructure"],
        zones=None, months=None, sev=[3, 4, 2, 0.5, 0, 0], ttr=[(30, 90), (45, 120), (60, 180), (90, 240), (120, 300), (180, 360)],
        injured=[(0, 0)] * 6, teams=["Police traffic unit", "Municipal traffic engineering"], orgs=["Israel Police", "Municipality"],
        causes=["Controller power loss", "Software fault at the traffic control center", "Cable damage"], affected=(2000, 60000)),
    "hospital_it_outage": dict(en="Hospital IT outage", he="תקלת מערכות בבית חולים", category="medical", headers=["medical", "cyber", "network"],
        zones={"negev": 3, "dan": 3, "hills": 2, "carmel": 2, "north": 1, "coast": 1}, months=None, sev=[0.5, 2, 4, 3, 1, 0.4],
        ttr=[(90, 240), (120, 360), (240, 720), (480, 1440), (720, 2880), (1440, 4320)], injured=[(0, 0)] * 6,
        teams=["Hospital IT", "Ministry of Health CERT", "Vendor support"], orgs=["Ministry of Health", "Israel National Cyber Directorate"],
        causes=["Patient records system down", "Network switch failure", "Suspected ransomware, systems isolated"], affected=(200, 5000)),
}

FREQ = {"rocket_impact": 34, "interceptor_debris": 12, "power_outage": 22, "heat_grid_load": 6, "water_main_burst": 16, "sewage_overflow": 8,
        "flash_flood": 12, "wildfire": 14, "building_fire": 12, "building_collapse": 4, "road_crash_mci": 14, "hazmat_leak": 7, "gas_leak": 9,
        "cyberattack": 9, "ddos": 5, "comms_outage": 12, "suspicious_object": 12, "security_attack": 8, "storm_damage": 10,
        "earthquake_tremor": 5, "traffic_signal_failure": 8, "hospital_it_outage": 6}

HOUR = {"default": [1, 1, 1, 1, 1, 2, 3, 5, 6, 6, 6, 6, 6, 6, 6, 6, 7, 7, 6, 5, 4, 3, 2, 1]}
LESSONS = {
    "missile": ["Open the public shelters before the first siren", "Pre-position rescue teams by the expected impact zones", "Publish the damage-report number early"],
    "electricity": ["Register life-support residents with IEC in advance", "Keep generators fuelled for 24 h", "Tell residents a restoration time, even a rough one"],
    "water": ["Send water tankers to schools and clinics first", "Isolate the section before digging", "Replace the old pipe section, not only the joint"],
    "sewage": ["Backup power at pumping stations", "Warn beaches and parks quickly"],
    "flood": ["Close underpasses before the rain, not after", "Station rescue teams at known wadi crossings", "Use the early-warning rain gauges upstream"],
    "fire": ["Fire breaks around neighbourhoods before summer", "Evacuate early when the wind shifts", "Request aircraft at the first report"],
    "collapse": ["Survey old buildings after heavy rain", "Bring a structural engineer with the first team"],
    "transport": ["Open a second ambulance route", "Divert traffic at the previous junction", "Use police at junctions until signals return"],
    "other": ["Set a wide perimeter until the substance is identified", "Shelter in place downwind"],
    "cyber": ["Isolate segments before restoring backups", "Keep offline backups and paper procedures", "Report to the national CERT within the hour"],
    "communications": ["Keep satellite phones at the command post", "Deploy portable cell sites to shelters and hospitals"],
    "paha": ["Keep the area clear until the sapper arrives"],
    "assault": ["Close the area and look for a second attacker", "Open a casualty information center"],
    "falling_tree": ["Prune trees near power lines before winter", "Tow damaged cars quickly to reopen roads"],
    "medical": ["Switch to paper procedures immediately", "Divert ambulances to the next hospital"],
}


def pick(weights):
    keys = list(weights)
    return R.choices(keys, weights=[weights[k] for k in keys])[0]


def when(spec):
    """A local date and time that fits the type: escalation periods for rockets, season months for weather."""
    if spec.get("waves"):
        a, b = map(datetime.fromisoformat, R.choice(WAVES[2:] + WAVES[5:6] * 3))  # the 2023-24 war weighs more
        day = a + timedelta(days=R.randint(0, (b - a).days))
    else:
        while True:
            day = datetime(2019, 1, 1) + timedelta(days=R.randint(0, (datetime(2026, 11, 20) - datetime(2019, 1, 1)).days))
            if not spec.get("months") or day.month in spec["months"]:
                break
    hour = R.choices(range(24), weights=HOUR["default"])[0]
    return day.replace(hour=hour, minute=R.randint(0, 59), second=0)


def tz_offset(local):
    """Israel: UTC+3 roughly from the last Friday of March to the last Sunday of October, else UTC+2."""
    return 3 if 4 <= local.month <= 9 or (local.month == 3 and local.day >= 26) or (local.month == 10 and local.day <= 25) else 2


def iso(local):
    return (local - timedelta(hours=tz_offset(local))).replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def place(spec):
    zones = spec.get("zones")
    pool = [c for c, v in CITIES.items() if zones is None or v[5] in zones]
    weights = [(zones or {}).get(CITIES[c][5], 1) * (3 if c == "beer_sheva" else 1) for c in pool]
    return R.choices(pool, weights=weights)[0]


TOTAL = 1000  # how many past events to generate (the FREQ weights are scaled to this)


def counts(total=TOTAL):
    """FREQ weights scaled to exactly `total` events (largest remainders get the leftovers)."""
    raw = {k: v * total / sum(FREQ.values()) for k, v in FREQ.items()}
    out = {k: int(v) for k, v in raw.items()}
    for k in sorted(raw, key=lambda k: raw[k] - out[k], reverse=True)[:total - sum(out.values())]:
        out[k] += 1
    return out


def build():
    out = []
    for kind, count in counts().items():
        spec = TYPES[kind]
        for _ in range(count):
            city = place(spec)
            en, he, lat, lng, region, zone = CITIES[city]
            local = when(spec)
            sev = R.choices(S, weights=spec["sev"])[0]
            k = S.index(sev)
            lo, hi = spec["ttr"][k]
            # log-uniform: most events close nearer the short end, a few drag on
            minutes = int(round(math.exp(R.uniform(math.log(lo), math.log(hi)))))
            if local.hour >= 22 or local.hour < 6:
                minutes = int(minutes * R.uniform(1.05, 1.25))  # night: slower call-out and daylight-dependent work
            detect = R.randint(1, 6) if kind not in ("cyberattack", "hospital_it_outage") else R.randint(10, 240)
            arrive = R.randint(6, 18) + (8 if zone in ("arava", "negev") and city not in ("beer_sheva",) else 0)
            if kind in ("cyberattack", "ddos"):
                arrive = R.randint(15, 60)
            inj_lo, inj_hi = spec["injured"][k]
            injured = R.randint(inj_lo, inj_hi)
            killed = 0
            if sev in ("severe", "critical") and kind in ("rocket_impact", "building_collapse", "road_crash_mci", "security_attack", "building_fire", "wildfire"):
                killed = R.choices([0, 1, 2, 3, 4], weights=[6, 3, 2, 1, 0.5] if sev == "critical" else [12, 3, 1, 0.3, 0.1])[0]
            a_lo, a_hi = spec["affected"]
            affected = int(round(math.exp(math.log(a_lo) + (math.log(a_hi) - math.log(a_lo)) * min(1, (k + R.random()) / 6)), -1 if a_hi > 1000 else 0))
            detected = local + timedelta(minutes=detect)
            first = detected + timedelta(minutes=arrive)
            resolved = detected + timedelta(minutes=minutes)
            score = R.randint(*SCORE[sev])
            n_teams = min(len(spec["teams"]), max(1, k // 2 + R.randint(1, 2)))
            out.append({
                "kind": kind, "title": f"{spec['en']} — {en}", "title_he": f"{spec['he']} — {he}",
                "category": spec["category"], "headers": spec["headers"], "city": city, "city_name": en, "city_he": he,
                "region": region, "lat": round(lat + R.uniform(-0.025, 0.025), 4), "lng": round(lng + R.uniform(-0.025, 0.025), 4),
                "occurred_at": iso(local), "detected_at": iso(detected), "first_team_at": iso(first), "resolved_at": iso(resolved),
                "minutes_to_detect": detect, "minutes_to_arrive": arrive, "minutes_to_resolve": minutes,
                "severity": sev, "priority": PRIO[sev], "risk_score": score, "injured": injured, "killed": killed,
                "people_affected": affected, "teams": R.sample(spec["teams"], n_teams), "organizations": spec["orgs"][:max(1, n_teams)],
                "teams_count": n_teams + (R.randint(0, 3) if k >= 3 else 0), "cause": R.choice(spec["causes"]),
                "escalated": k >= 3 and R.random() < 0.35, "night": local.hour >= 22 or local.hour < 6,
                "weekday": local.strftime("%A"), "hour": local.hour, "month": local.month, "year": local.year,
                "season": "winter" if local.month in (12, 1, 2) else "spring" if local.month in (3, 4, 5) else "summer" if local.month in (6, 7, 8) else "autumn",
                "during_escalation": any(datetime.fromisoformat(a) <= local <= datetime.fromisoformat(b) + timedelta(days=1) for a, b in WAVES),
                "lesson": R.choice(LESSONS.get(spec["category"], ["Debrief with all responding bodies within a week"])),
                "source": "NEXUS historical archive (synthetic, modelled on Israeli operations)",
            })
    out.sort(key=lambda x: x["occurred_at"])
    counters = {}
    for row in out:
        y = row["year"]
        counters[y] = counters.get(y, 0) + 1
        row["code"] = f"PAST-{y}-{counters[y]:04d}"
    return out


if __name__ == "__main__":
    rows = build()
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(rows)} past events → {OUT}")
