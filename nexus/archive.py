"""Historical archive: past events in Israel, for analysis and for matching a new event to similar ones.

- ensure(): fills the past_events table from data/archive.json when it is empty (new and existing databases).
- stats(): time to resolve per type and per severity (count, median, 90th percentile, average).
- similar(incident): the closest past events (same kind of problem first, then severity, place, headers),
  with the expected time to resolve taken from them.
"""

import json
from math import cos, radians, sqrt
from pathlib import Path
from statistics import mean, median

from sqlalchemy import delete, func, select

from . import db, headers, risk

FILE = Path(__file__).parent / "data" / "archive.json"

KINDS = {  # kind → (English, Hebrew)
    "rocket_impact": ("Rocket impact", "נפילת רקטה"), "interceptor_debris": ("Interceptor debris", "רסיסי יירוט"),
    "power_outage": ("Power outage", "הפסקת חשמל"), "heat_grid_load": ("Grid overload (heat)", "עומס חשמל בחום"),
    "water_main_burst": ("Water main burst", "פיצוץ קו מים"), "sewage_overflow": ("Sewage overflow", "גלישת ביוב"),
    "flash_flood": ("Flash flood", "שיטפון בזק"), "wildfire": ("Wildfire", "שריפת חורש"), "building_fire": ("Building fire", "שריפה בבניין"),
    "building_collapse": ("Building collapse", "קריסת מבנה"), "road_crash_mci": ("Multi-casualty crash", "תאונה רבת נפגעים"),
    "hazmat_leak": ("Hazmat leak", "דליפת חומ״ס"), "gas_leak": ("Gas leak", "דליפת גז"), "cyberattack": ("Cyberattack", "מתקפת סייבר"),
    "ddos": ("DDoS", "מניעת שירות"), "comms_outage": ("Comms outage", "תקלת תקשורת"), "suspicious_object": ("Suspicious object", "חפץ חשוד"),
    "security_attack": ("Security incident", "אירוע ביטחוני"), "storm_damage": ("Storm damage", "נזקי סערה"),
    "earthquake_tremor": ("Earthquake tremor", "רעידת אדמה"), "traffic_signal_failure": ("Traffic signals down", "תקלת רמזורים"),
    "hospital_it_outage": ("Hospital IT outage", "תקלת מחשוב בבי״ח"),
}

# how a live incident category maps to the archive's kinds (words in the title refine it)
CATEGORY = {"cyber": ["cyberattack", "ddos", "hospital_it_outage"], "communications": ["comms_outage"], "infrastructure": ["water_main_burst", "building_collapse", "comms_outage"],
            "security": ["suspicious_object", "security_attack"], "medical": ["hospital_it_outage", "road_crash_mci", "heat_grid_load"],
            "utilities": ["power_outage", "water_main_burst", "sewage_overflow"], "electricity": ["power_outage", "heat_grid_load"], "water": ["water_main_burst"], "sewage": ["sewage_overflow"],
            "flood": ["flash_flood"], "fire": ["wildfire", "building_fire"], "collapse": ["building_collapse"], "missile": ["rocket_impact", "interceptor_debris"],
            "paha": ["suspicious_object"], "assault": ["security_attack"], "falling_tree": ["storm_damage"], "transport": ["road_crash_mci", "traffic_signal_failure"],
            "municipal": ["storm_damage", "sewage_overflow"], "other": ["hazmat_leak", "gas_leak", "earthquake_tremor"]}
WORDS = {"rocket": "rocket_impact", "missile": "rocket_impact", "debris": "interceptor_debris", "outage": "power_outage", "power": "power_outage",
         "substation": "power_outage", "heat": "heat_grid_load", "water": "water_main_burst", "sewage": "sewage_overflow", "flood": "flash_flood",
         "wildfire": "wildfire", "forest": "wildfire", "fire": "building_fire", "collapse": "building_collapse", "crash": "road_crash_mci",
         "hazmat": "hazmat_leak", "ammonia": "hazmat_leak", "chlorine": "hazmat_leak", "gas": "gas_leak", "cyber": "cyberattack",
         "ransomware": "cyberattack", "ddos": "ddos", "cellular": "comms_outage", "fiber": "comms_outage", "communication": "comms_outage",
         "suspicious": "suspicious_object", "attack": "security_attack", "storm": "storm_damage", "tree": "storm_damage",
         "earthquake": "earthquake_tremor", "traffic light": "traffic_signal_failure", "signals": "traffic_signal_failure", "hospital": "hospital_it_outage",
         "dispatch": "comms_outage", "routing": "comms_outage"}


def ensure():
    """Keeps the past_events table in step with data/archive.json.

    Loads it into an empty table, and reloads it when the file holds a different number of events
    (e.g. the archive was regenerated larger). Returns how many past events were loaded (0 = already up to date).
    """
    if not FILE.exists():
        return 0
    rows = json.loads(FILE.read_text(encoding="utf-8"))
    have = db.session.scalar(select(func.count()).select_from(db.PastEvent)) or 0
    if have == len(rows):
        return 0
    if have:
        db.session.execute(delete(db.PastEvent))
    for row in rows:
        db.PastEvent.add(**row)
    return len(rows)


def label(kind, lang="en"):
    en, he = KINDS.get(kind, (kind, kind))
    return he if lang == "he" else en


def _p90(values):
    values = sorted(values)
    return values[min(len(values) - 1, int(round(0.9 * (len(values) - 1))))] if values else None


def summary(rows):
    times = [r.minutes_to_resolve for r in rows if r.minutes_to_resolve]
    arrive = [r.minutes_to_arrive for r in rows if r.minutes_to_arrive]
    return {"count": len(rows), "median": round(median(times)) if times else None, "p90": round(_p90(times)) if times else None,
            "mean": round(mean(times)) if times else None, "arrive": round(median(arrive)) if arrive else None,
            "injured": sum(r.injured or 0 for r in rows), "killed": sum(r.killed or 0 for r in rows)}


def stats(rows=None):
    rows = db.PastEvent.all("occurred_at") if rows is None else rows
    by_kind, by_sev = {}, {}
    for r in rows:
        by_kind.setdefault(r.kind, []).append(r)
        by_sev.setdefault(r.severity, []).append(r)
    kinds = sorted(({"kind": k, **summary(v)} for k, v in by_kind.items()), key=lambda x: -x["count"])
    sevs = [{"severity": s, **summary(by_sev[s])} for s in reversed(risk.LEVELS) if s in by_sev]
    return {"all": summary(rows), "kinds": kinds, "severities": sevs}


def kinds_for(incident):
    """The archive kinds that describe this incident, best first.

    Title words that agree with the category, then the category's kinds, then other title words,
    then words in the description (e.g. a security breach at a substation stays a security event).
    """
    def hits(text):
        text = (text or "").lower()
        return list(dict.fromkeys(k for w, k in WORDS.items() if w in text))
    title, body = hits(incident.title), hits(incident.description)
    cat = CATEGORY.get(incident.category or "", [])
    order = [k for k in title if k in cat] + cat + title + body
    return list(dict.fromkeys(order))


def _km(a_lat, a_lng, b_lat, b_lng):
    if None in (a_lat, a_lng, b_lat, b_lng):
        return None
    k = cos(radians((a_lat + b_lat) / 2))
    return sqrt((a_lat - b_lat) ** 2 + ((a_lng - b_lng) * k) ** 2) * 111


def similar(incident, n=6):
    """Closest past events and the time to resolve they suggest."""
    want = kinds_for(incident)
    hdrs = set(headers.needed(incident))
    level = risk.rank(incident.severity or "")
    scored = []
    for r in db.PastEvent.all():
        s = 0.0
        if r.kind in want:
            s += 50 - 6 * want.index(r.kind)  # the best-described kind counts most
        elif r.category == incident.category:
            s += 25
        s += 15 * len(hdrs & set(r.headers or [])) / max(1, len(hdrs))
        if level >= 0:
            s += max(0, 20 - 8 * abs(risk.rank(r.severity) - level))
        km = _km(incident.lat, incident.lng, r.lat, r.lng)
        if km is not None:
            s += 10 if km <= 15 else 6 if km <= 50 else 2 if km <= 120 else 0
        scored.append((s, r, km))
    scored.sort(key=lambda x: (-x[0], x[1].occurred_at), reverse=False)
    top = [x for x in scored if x[0] >= 40][:n] or scored[:n]
    matches = [{"row": r, "score": round(s), "km": None if km is None else round(km)} for s, r, km in top]
    rows = [m["row"] for m in matches]
    if rows:  # the expectation comes from the best-matching type with similar severity when there are enough of them
        best = [r for r in db.PastEvent.all() if r.kind == rows[0].kind and abs(risk.rank(r.severity) - risk.rank(rows[0].severity)) <= 1]
        rows = best if len(best) >= 3 else rows
    return {"matches": matches, "kinds": want, "expected": summary(rows) if rows else None}
