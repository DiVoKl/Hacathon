"""Demonstration dataset: loads data/seed.json into an empty database.

Timestamps in the file are relative to its "base" moment and are shifted to
the present, so a freshly loaded scenario always looks current.
"""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from types import SimpleNamespace

from . import db, headers, risk
from .ops import criticality

FILE = Path(__file__).parent / "data" / "seed.json"
TIMES = ("detected_at", "occurred_at", "decided_at", "due_at", "latest_update_at", "received_at", "reported_at")


def data():
    return json.loads(FILE.read_text(encoding="utf-8"))


def geo():
    return data()["geo"]


def _shifter(base):
    offset = datetime.now(timezone.utc) - datetime.fromisoformat(base.replace("Z", "+00:00"))

    def shift(row):
        row = dict(row)
        for key in TIMES:
            if row.get(key):
                moved = datetime.fromisoformat(row[key].replace("Z", "+00:00")) + offset
                row[key] = moved.isoformat(timespec="seconds").replace("+00:00", "Z")
        return row

    return shift


def _companies(d):
    """Managing companies with their routine times, plus past deployments the averages are learned from."""
    from datetime import datetime, timedelta, timezone
    from . import timing

    for c in d.get("companies", []):
        if not db.Company.one(name=c["name"]):
            db.Company.add(**c, learned={}, arrival={})
    timing.ensure_all()
    base = datetime.now(timezone.utc).replace(microsecond=0)
    for h in d.get("history", []):
        sent = base - timedelta(days=h["days"], hours=3)
        comp = timing.company(h["company"])
        est_travel = round(h["km"] / timing.SPEED_KMH * 60)
        db.Timing.add(team=h["team"], company=comp.name, incident_code="", category=h["category"], headers=h["headers"],
                      state="done", km=h["km"], traffic=1.0, deployed_at=sent.isoformat().replace("+00:00", "Z"),
                      arrived_at=(sent + timedelta(minutes=h["arrival"])).isoformat().replace("+00:00", "Z"),
                      finished_at=(sent + timedelta(minutes=h["arrival"] + h["work"])).isoformat().replace("+00:00", "Z"),
                      est_readiness=comp.readiness_minutes, est_travel=est_travel,
                      est_work=sum(timing.baseline(comp, x) for x in h["headers"]), est_return=est_travel,
                      act_arrival=h["arrival"], act_work=h["work"])
    for comp in db.Company.all():
        timing.learn(comp)


def load(force=False):
    """Returns the number of incidents written; 0 when data already exists."""
    if db.Incident.one() is not None and not force:
        return 0
    d = data()
    shift = _shifter(d["base"])

    for o in d["organizations"]:
        db.Organization.add(**o)
    for s in d["services"]:
        db.Service.add(code=s["id"], name=s["name"], name_he=s.get("name_he", ""), status=s["status"],
                       criticality=s.get("criticality"), region=s.get("region", ""))
    typecat = {"power": "electricity", "communications": "communications", "medical": "healthcare", "dispatch": "ems",
               "water": "water", "transport": "transportation"}
    for a in d["assets"]:
        db.Asset.add(code=a["id"], name=a["name"], type=a["type"], region=a.get("region", ""), lat=a["lat"], lng=a["lng"],
                     service_code=a.get("service_id", ""), status=a["status"], category=typecat.get(a["type"], ""),
                     city="beer_sheva" if a.get("region") == "South" else "")
    cities = {c["code"]: c for c in d["geo"]["cities"]}
    kinds = d["geo"]["category_to_type"]
    for n, a in enumerate(d["geo"]["asset_seed"]):
        a = dict(a)
        city = cities.get(a["city"], {})
        named = "lat" in a  # named sites carry their real (approximate) position and current status
        lat = a.pop("lat", None)
        lng = a.pop("lng", None)
        status = a.pop("status", "operational")
        db.Asset.add(**a, city_he=city.get("he", ""), type=kinds.get(a["category"], "government"), region=city.get("region", ""),
                     lat=lat if named else round(city.get("lat", 31.5) + ((n % 3) - 1) * 0.012, 5),
                     lng=lng if named else round(city.get("lng", 34.9) + ((n % 4) - 1.5) * 0.012, 5),
                     status=status, incident_codes=[], last_updated_at=db.now(), is_simulated=not named)
    for x in d["dependencies"]:
        db.Dependency.add(service_code=x["service_id"], depends_on_service_code=x["depends_on_service_id"],
                          dependency_type=x["dependency_type"], strength=x["strength"])
    for r in d["resources"]:
        db.Resource.add(name=r["name"], type=r["type"], organization=r["organization"], capabilities=r["capabilities"],
                        location_name=r["location_name"], lat=r["lat"], lng=r["lng"], status=r["status"],
                        assigned_incident_code=r.get("assigned_incident_id") or "", deployment_minutes=r.get("deployment_minutes"),
                        capacity=r.get("capacity"))
    _companies(d)
    from . import hemel
    hemel.ensure_all()
    for i in d["incidents"]:
        row = criticality(shift(i))
        if row.get("status") == "resolved" and not row.get("resolved_at"):
            row["resolved_at"] = row.get("latest_update_at") or db.now()
        if row.get("assigned_team") and row.get("detected_at"):
            # demo history: the team picked the incident up a few minutes after it was detected
            picked = datetime.fromisoformat(row["detected_at"].replace("Z", "+00:00")) + timedelta(minutes=4 + len(row["assigned_team"]) % 7)
            row["work_first_at"] = picked.isoformat(timespec="seconds").replace("+00:00", "Z")
            if row.get("status") == "resolved":
                row["work_ms"] = max(0, (datetime.fromisoformat(row["resolved_at"].replace("Z", "+00:00")) - picked).total_seconds() * 1000)
            else:
                row["work_started_at"] = row["work_first_at"]
        score = risk.compute(row)
        if row.get("status") == "resolved":
            # closed in the demo history: every header was cleared by the team that worked it
            row["cleared"] = [{"header": h, "team": row.get("assigned_team") or "—", "at": row["resolved_at"], "by": "demo"}
                              for h in headers.needed(SimpleNamespace(**{"required_capabilities": row.get("required_capabilities"), "category": row.get("category")}))]
            row["headers"] = []
        row["severity"] = score["level"]  # severity is the level of the 10-metric score
        db.Incident.add(**row, risk_score=score["score"], risk_level=score["level"],
                        risk_model_version=score["model_version"], calculated_risk_score=score["score"])
    for r in d["relationships"]:
        db.Relationship.add(**r)
    assets = {a.code: a for a in db.Asset.all()}
    for i in db.Incident.all():  # infrastructure knows which events touch it
        for code in i.affected_infrastructure or []:
            if code in assets:
                assets[code].incident_codes = sorted(set((assets[code].incident_codes or []) + [i.incident_code]))
    for n, t in enumerate(d["tasks"], start=1):
        row = shift(t)
        row.setdefault("task_code", f"TSK-{datetime.now(timezone.utc).year}-{n:03d}")
        if row.get("status") == "pending":
            row["status"] = "new"
        db.Task.add(**row)
    for r in d["recommendations"]:
        db.Recommendation.add(**r)
    for e in d["timeline"]:
        db.Event.add(**shift(e))
    for n in d["notifications"]:
        db.Notice.add(**n)
    for x in d["decisions"]:
        db.Decision.add(**shift(x))
    from . import verify

    places = {i.incident_code: i for i in db.Incident.all()}
    loose = []
    for n, r in enumerate(d.get("reports", [])):
        row = shift(r)
        linked = places.get(row.get("incident_code"))
        if row.get("lat") is None and linked is not None:
            # reports about a known incident sit around it (a few hundred metres apart)
            row["lat"] = round(linked.lat + ((n % 3) - 1) * 0.004, 5)
            row["lng"] = round(linked.lng + ((n % 2) - 0.5) * 0.008, 5)
            row.setdefault("location_name", linked.location_name)
        row.setdefault("kind", linked.category if linked is not None and linked.category in verify.KINDS else "other")
        row.setdefault("verdict", "pending")
        report = db.Report.add(**row)
        if not report.incident_code:
            loose.append(report)
    for report in loose:  # unlinked reports go through the same duplicate check as live intake
        verify.link_duplicate(report)
    from . import timing

    for unit in db.Resource.all():  # teams already out in the demo: their estimate starts when work began
        inc = places.get(unit.assigned_incident_code)
        if inc is not None and inc.status != "resolved":
            sent = inc.work_first_at or inc.detected_at
            unit.deployed_at = sent
            timing.start(unit, inc, sent)
    return len(d["incidents"])


def wipe():
    """Removes every operational record (accounts are kept) so the demo can be reloaded."""
    from sqlalchemy import delete

    for model in (db.Organization, db.Service, db.Asset, db.Dependency, db.Incident, db.Relationship, db.Report, db.Resource,
                  db.Task, db.Recommendation, db.Decision, db.Event, db.Notice, db.Sitrep, db.Scenario, db.Step,
                  db.Request, db.Completion, db.Company, db.Timing, db.Lesson):
        db.session.execute(delete(model))
