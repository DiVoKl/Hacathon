"""Timing model: how long a team takes, from its waiting base to the job and back.

    outer circle = readiness (equipment, people, fuel) + travel + traffic delay + execution + return to base
    inner circle = execution on site only, until the event is handled (no return trip)

Each team belongs to a managing company. The company holds the routine (baseline) execution time per
task type (the headers: electricity, cyber, water…) and its readiness time. Every deployment is stored
as a Timing row: the estimate when the team is sent, its live state, and the actual times when it
finishes. After every finish the company's averages are recalculated and used for the next estimates.
"""

from datetime import datetime, timezone

from . import db, headers
from .db import now

SPEED_KMH = 50
REACH = 45  # a team may join a task only if it can be on site within this many minutes
ROUTINE = {"cyber": 120, "network": 90, "communications": 90, "electricity": 120, "water": 150, "infrastructure": 180,
           "medical": 45, "security": 60, "emergency": 60, "municipal": 90, "logistics": 45}
LOCAL = "Asia/Jerusalem"


def _local(at=None):
    stamp = _parse(at) or datetime.now(timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        return stamp.astimezone(ZoneInfo(LOCAL))
    except Exception:  # no time-zone data installed: Israel is UTC+2 (winter)
        from datetime import timedelta
        return stamp.astimezone(timezone(timedelta(hours=2)))


def _parse(value):
    if not value:
        return None
    try:
        s = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return s if s.tzinfo else s.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def minutes(start, end):
    a, b = _parse(start), _parse(end)
    return max(0.0, (b - a).total_seconds() / 60) if a and b else None


def traffic(at=None):
    """Traffic multiplier on travel time by local hour: rush hours Sun–Thu 07–09 and 16–19, quiet at night."""
    t = _local(at)
    workday = t.weekday() in (6, 0, 1, 2, 3)  # Sunday … Thursday
    if workday and (7 <= t.hour < 9 or 16 <= t.hour < 19):
        return 1.6
    if t.hour >= 22 or t.hour < 6:
        return 0.8
    return 1.0


# ---------------------------------------------------------------- companies

def company(name):
    """The managing company of a team; created on first use with the default routine times."""
    name = (name or "").strip() or "Unassigned"
    row = db.Company.one(name=name)
    if row is None:
        row = db.Company.add(name=name, readiness_minutes=10, routine={}, learned={}, arrival={})
    return row


def ensure_all():
    made = 0
    for unit in db.Resource.all():
        if not db.Company.one(name=(unit.organization or "").strip() or "Unassigned"):
            company(unit.organization)
            made += 1
    return made


def routine(comp, header):
    """Execution minutes for one task type: the learned average once there is history, else the baseline."""
    learned = (comp.learned or {}).get(header) if comp else None
    if learned and learned.get("n"):
        return learned["avg"]
    return float((comp.routine or {}).get(header) or ROUTINE.get(header, 60)) if comp else float(ROUTINE.get(header, 60))


def baseline(comp, header):
    return float((comp.routine or {}).get(header) or ROUTINE.get(header, 60))


# ---------------------------------------------------------------- estimates

def km(unit, lat, lng):
    from .verify import km as dist
    return dist(lat, lng, unit.lat, unit.lng) if unit is not None else None


def readiness(unit, comp=None):
    if unit.deployment_minutes is not None:
        return float(unit.deployment_minutes)
    comp = comp or company(unit.organization)
    return float(comp.readiness_minutes or 10)


def estimate(unit, lat, lng, work_headers=None, at=None):
    """Full breakdown for one team going to one place. All values in minutes."""
    comp = company(unit.organization)
    distance = km(unit, lat, lng)
    free = (distance or 0) / SPEED_KMH * 60
    jam = traffic(at)
    factor = float((comp.arrival or {}).get("factor") or 1.0)  # learned: how this company's real travel compares to the estimate
    travel = free * factor
    delay = travel * (jam - 1)
    ready = readiness(unit, comp)
    hs = list(work_headers) if work_headers is not None else headers.team(unit)
    work = sum(routine(comp, h) for h in hs) if hs else 60.0
    from datetime import timedelta
    leave = (_parse(at) or datetime.now(timezone.utc)) + timedelta(minutes=ready + travel + delay + work)
    back_jam = traffic(leave.isoformat())  # traffic when the team drives back
    back = free * factor * back_jam
    outer = ready + travel + delay + work + back
    return {"company": comp.name, "km": round(distance, 1) if distance is not None else None, "readiness": round(ready),
            "travel": round(travel), "traffic": round(delay), "jam": jam, "work": round(work), "return": round(back),
            "arrival": round(ready + travel + delay), "outer": round(outer), "inner": round(work), "headers": hs,
            "learned": bool(factor != 1.0 or any((comp.learned or {}).get(h, {}).get("n") for h in hs))}


def arrival(unit, lat, lng):
    """Minutes until the team is on site (readiness + travel + traffic)."""
    return estimate(unit, lat, lng)["arrival"]


# ---------------------------------------------------------------- deployments

# ---------------------------------------------------------------- demo pace

DEMO = {"travel": 5, "work": 5, "back": 5}  # seconds: drive to the event, do the work, drive back


def demo():
    """Demo pace on: teams drive, work and return in seconds so the whole cycle can be watched on the map."""
    from flask import current_app

    row = db.Setting.one(key="field_demo")
    if row is None:
        return bool(current_app.config.get("FIELDDEMO", True))
    return row.value == "on"


def set_demo(on):
    row = db.Setting.one(key="field_demo") or db.Setting.add(key="field_demo")
    row.value = "on" if on else "off"
    return on


def _active(team, code):
    return next((x for x in db.Timing.all(incident_code=code) if x.team == team and x.state in ("en_route", "on_site")), None)


def start(unit, incident, at=None):
    """A team is sent: store the estimate (future)."""
    if _active(unit.name, incident.incident_code):
        return None
    work = [h for h in headers.matches(unit, incident)] or headers.team(unit)
    e = estimate(unit, incident.lat, incident.lng, work, at)
    return db.Timing.add(
        team=unit.name, company=e["company"], incident_code=incident.incident_code, category=incident.category, headers=work,
        state="en_route", km=e["km"], traffic=e["jam"], deployed_at=at or now(), base_lat=unit.lat, base_lng=unit.lng,
        lat=incident.lat, lng=incident.lng, est_readiness=e["readiness"],
        est_travel=e["travel"] + e["traffic"], est_work=e["work"], est_return=e["return"], est_outer=e["outer"],
        est_inner=e["inner"], is_simulated=incident.is_simulated, demo=demo())


def arrive(unit, incident, at=None):
    """The team reports it is on site (present)."""
    stamp = at or now()
    row = _active(unit.name, incident.incident_code) or start(unit, incident)
    if row.state == "on_site":
        return row
    row.update(state="on_site", arrived_at=stamp, act_arrival=minutes(row.deployed_at, stamp))
    unit.update(arrived_at=stamp, status="on_site")
    return row


def end(unit_name, incident, gone, started=None, at=None):
    """The team finished: actual times (past), then the company's averages are recalculated."""
    stamp = at or now()
    unit = db.Resource.one(name=unit_name)
    row = _active(unit_name, incident.incident_code)
    if row is None:
        if unit is None:
            return None
        row = start(unit, incident, started)
    arrived = row.arrived_at or ""
    row.update(state="done", finished_at=stamp, headers=list(gone) or row.headers,
               act_work=minutes(arrived or row.deployed_at, stamp))
    learn(company(row.company))
    return row


def cancel(unit_name, code):
    row = _active(unit_name, code)
    if row is not None:
        row.update(state="cancelled", finished_at=now())


def close(code):
    """The event closed: deployments still open on it are cancelled (not counted as learning data)."""
    for row in db.Timing.all(incident_code=code):
        if row.state in ("en_route", "on_site"):
            row.update(state="cancelled", finished_at=now())


# ---------------------------------------------------------------- learning

def learn(comp):
    """Recalculate the company's averages from every finished deployment.

    Execution time per task type: the baseline counts as one sample, so a single odd job cannot swing it.
    Arrival: the ratio of actual to estimated arrival, used to correct the next estimates.
    """
    done = [x for x in db.Timing.all(company=comp.name) if x.state == "done" and not x.demo]  # demo-pace runs teach nothing
    learned = {}
    for h in set(h for x in done for h in x.headers or []):
        samples = [x.act_work / max(1, len(x.headers)) for x in done if h in (x.headers or []) and x.act_work is not None]
        if samples:
            learned[h] = {"avg": round((baseline(comp, h) + sum(samples)) / (len(samples) + 1), 1), "n": len(samples)}
    arrivals = [x for x in done if x.act_arrival is not None and x.arrived_at]
    if arrivals:
        est = sum(max(1.0, (x.est_readiness or 0) + (x.est_travel or 0)) for x in arrivals)
        act = sum(x.act_arrival for x in arrivals)
        factor = (1 + act / est * len(arrivals)) / (len(arrivals) + 1)  # estimate counts as one sample with ratio 1
        arrival = {"factor": round(min(3.0, max(0.3, factor)), 2), "avg": round(act / len(arrivals), 1), "n": len(arrivals)}
    else:
        arrival = {}
    comp.update(learned=learned, arrival=arrival)
    return comp


def upper(incident, units):
    """The longest outer circle among the teams on an event: the event is handled no later than this."""
    rows = [estimate(u, incident.lat, incident.lng, headers.matches(u, incident) or None) for u in units if u is not None]
    return max((r["outer"] for r in rows), default=None)


def reach(unit, incident):
    """Minutes until the team could be on site at the incident (None when either has no position)."""
    if unit is None or incident is None or unit.lat is None or incident.lat is None:
        return None
    return arrival(unit, incident.lat, incident.lng)


def in_reach(unit, incident):
    """Already working this incident, or able to arrive within REACH minutes."""
    if unit is None or incident is None:
        return True
    if unit.assigned_incident_code and unit.assigned_incident_code == incident.incident_code:
        return True
    minutes = reach(unit, incident)
    return minutes is None or minutes <= REACH
