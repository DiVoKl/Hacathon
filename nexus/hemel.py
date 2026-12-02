"""City command bases (חמ״ל): one per city, responsible for its events, its partners and its reports.

    handling     — every open event in the city, the unhandled ones first
    coordination — the city's partner organisations (local first, then national) and the messages sent to them
    reporting    — a city situation report on demand; a reminder when the last one is older than an hour
"""

from datetime import datetime, timezone

from . import db, regions, rules
from .db import now

REPORT_EVERY = 60  # minutes between city reports while events are open

CREWS = {  # cities with a configured crew; the rest start with a generic duty crew
    "beer_sheva": {"commander": "Head of Emergency & Security Division, Beer Sheva Municipality", "deputy": "Municipal duty officer",
                   "phone": "106", "shift": "24/7 (emergency footing)",
                   "members": ["Operations officer", "IEC liaison", "Mei Sheva liaison", "Soroka liaison", "Police liaison",
                               "Welfare officer", "Spokesperson / reporting officer"]},
}
PHONES = {"tel_aviv": "03-0000106", "jerusalem": "02-0000106", "haifa": "04-0000106", "beer_sheva": "08-0000106"}


def ensure_all():
    """One base for every city; created with a default crew the city can edit."""
    made = 0
    org = db.Organization.one(name="Municipal emergency operations center (Hemel)")
    if org is not None:
        org.name = "Municipal emergency operations center (Base)"  # renamed: Hemel → Base
    for r in regions.all_():
        old = db.Hemel.one(region=r["code"])
        if old is not None and r["code"] in CREWS and old.commander == f"{r['en']} duty officer":
            old.update(**CREWS[r["code"]])  # still the generic crew: give it the configured one
        if old is not None and (old.name or "").startswith("Hemel "):
            old.name = "Base " + old.name[len("Hemel "):]  # renamed: Hemel → Base
        if old is None:
            crew = {"commander": f"{r['en']} duty officer", "deputy": f"{r['en']} deputy duty officer", "phone": PHONES.get(r["code"], "106"),
                    "shift": "24/7", "members": ["Operations officer", "Partner liaison", "Reporting officer"]}
            crew.update(CREWS.get(r["code"], {}))
            db.Hemel.add(region=r["code"], name=f"Base {r['en']}", on_duty=True, last_report_at="", notes="", **crew)
            made += 1
    return made


def of(code):
    ensure_all()
    return db.Hemel.one(region=code)


def for_incident(incident):
    code = regions.of(incident.lat, incident.lng) if incident is not None else None
    return of(code) if code else None


def _district(code):
    from . import seed
    return next((c.get("region", "") for c in seed.geo()["cities"] if c["code"] == code), "")


def partners(code):
    """Local partners (same district or named after the city) first, then national bodies."""
    r = regions.get(code)
    district = _district(code)
    local, national = [], []
    for o in db.Organization.all("name"):
        if o.name.startswith("Resident") or o.name.startswith("Social media"):
            continue
        if (o.region or "") == district or (r and r["en"].split()[0].lower() in o.name.lower()):
            local.append(o)
        elif (o.region or "") == "National":
            national.append(o)
    return local, national


def minutes_since(stamp):
    try:
        s = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (datetime.now(timezone.utc) - (s if s.tzinfo else s.replace(tzinfo=timezone.utc))).total_seconds() / 60


def overdue(h, p):
    """A report is due when events are open and the last report is older than REPORT_EVERY minutes (or never)."""
    if not rules.active(p.incidents):
        return False
    age = minutes_since(h.last_report_at) if h.last_report_at else None
    return age is None or age > REPORT_EVERY


def report(h, p, who, lang="en"):
    """A city situation report, stored with the national ones and tagged with the city."""
    r = regions.get(h.region)
    live = rules.active(p.incidents)
    body = rules.sitrep(p, lang)
    head = f"**{h.name}** · {regions.name(r, lang) if r else h.region} · commander {h.commander}\n\n"
    stamp = now()
    from .timing import _local
    row = db.Sitrep.add(title=f"SITREP — {h.name} — {_local(stamp).strftime('%Y-%m-%d %H:%M')}", content=head + body, generated_at=stamp,
                        generated_by=who, region=h.region, source="hemel", incident_count=len(live),
                        critical_count=len([i for i in live if i.severity == "critical"]))
    h.last_report_at = stamp
    return row


def stats(p):
    """Per city: open events, not handled, free teams, last report — for the overview."""
    from . import ops
    ensure_all()
    out = {}
    for h in db.Hemel.all():
        mine = [i for i in p.incidents if i.status != "resolved" and regions.of(i.lat, i.lng) == h.region]
        teams = [u for u in p.resources if regions.of(u.lat, u.lng) == h.region]
        out[h.region] = {"open": len(mine), "unhandled": sum(1 for i in mine if ops.state(i, p.tasks) == "unhandled"),
                         "teams": len(teams), "free": sum(1 for u in teams if u.status == "available"),
                         "worst": max((i.severity for i in mine), key=lambda s: ["low", "moderate", "medium", "high", "severe", "critical"].index(s) if s in ["low", "moderate", "medium", "high", "severe", "critical"] else -1, default="")}
    return out
