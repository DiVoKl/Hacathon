"""Teams in the field: where every team is right now, counts per type and city, and help from neighbouring cities.

A team's position follows its deployment (timing): at its waiting base, getting ready, driving to the event
(placed along the way by elapsed time against the expected travel time), on site, or driving back after it
finished. When a city has no free team that fits an event, the closest neighbouring cities are offered and
one of them can lend a team.
"""

from datetime import datetime, timezone

from . import db, headers, regions, timing
from .db import now

STATES = ("base", "ready", "en_route", "on_site", "returning", "off")
NEIGHBOURS = 3


def _ms(value):
    s = timing._parse(value)
    return int(s.timestamp() * 1000) if s else None


def _now_ms():
    return int(datetime.now(timezone.utc).timestamp() * 1000)


def _mix(a, b, f):
    f = max(0.0, min(1.0, f))
    return round(a + (b - a) * f, 5)


def position(unit, runs=None, at_ms=None):
    """Where the team is now, plus the leg it is on so the map can keep moving it between page loads."""
    t = at_ms or _now_ms()
    rows = runs if runs is not None else [x for x in db.Timing.all() if x.team == unit.name]
    mine = sorted((x for x in rows if x.team == unit.name), key=lambda x: x.deployed_at or "")
    home = {"lat": unit.lat, "lng": unit.lng}
    out = {"state": "off" if unit.status == "unavailable" else "base", "lat": unit.lat, "lng": unit.lng,
           "incident": "", "leg": None, "home": home}
    active = next((x for x in reversed(mine) if x.state in ("en_route", "on_site")), None)
    if active is not None and active.lat is not None:
        if active.state == "on_site":
            return dict(out, state="on_site", lat=active.lat, lng=active.lng, incident=active.incident_code)
        sent = _ms(active.deployed_at) or t
        ready = 0 if active.demo else (active.est_readiness or 0) * 60000
        drive = timing.DEMO["travel"] * 1000 if active.demo else max(60000, (active.est_travel or 0) * 60000)
        blat, blng = active.base_lat if active.base_lat is not None else unit.lat, active.base_lng if active.base_lng is not None else unit.lng
        if t < sent + ready:
            return dict(out, state="ready", lat=blat, lng=blng, incident=active.incident_code,
                        leg={"from": [blat, blng], "to": [active.lat, active.lng], "start": sent + ready, "ms": drive})
        f = (t - sent - ready) / drive
        return dict(out, state="en_route", lat=_mix(blat, active.lat, f), lng=_mix(blng, active.lng, f), incident=active.incident_code,
                    leg={"from": [blat, blng], "to": [active.lat, active.lng], "start": sent + ready, "ms": drive})
    last = next((x for x in reversed(mine) if x.state == "done" and x.finished_at and x.lat is not None), None)
    if last is not None and unit.status == "available":
        start = _ms(last.finished_at)
        back = timing.DEMO["back"] * 1000 if last.demo else max(60000, (last.est_return or 0) * 60000)
        if start and t < start + back:
            f = (t - start) / back
            return dict(out, state="returning", lat=_mix(last.lat, unit.lat, f), lng=_mix(last.lng, unit.lng, f), incident=last.incident_code,
                        leg={"from": [last.lat, last.lng], "to": [unit.lat, unit.lng], "start": start, "ms": back})
    busy = {"assigned": "en_route", "en_route": "en_route", "on_site": "on_site", "operational": "on_site"}.get(unit.status)
    if busy:  # out without a timed deployment (sent to check a report, or set by hand)
        inc = db.Incident.one(incident_code=unit.assigned_incident_code) if unit.assigned_incident_code else None
        if busy == "on_site" and inc is not None and inc.lat is not None:
            return dict(out, state="on_site", lat=inc.lat, lng=inc.lng, incident=inc.incident_code)
        return dict(out, state=busy, incident=unit.assigned_incident_code or "")
    return out


def _age(stamp):
    s = timing._parse(stamp)
    return (datetime.now(timezone.utc) - s).total_seconds() if s else 0


def advance(actor="Field team"):
    """Demo pace: a team sent 5 s ago arrives; one on site for 5 s finishes its part and drives back. Returns True on change."""
    from . import ops

    changed = False
    for run in db.Timing.all("deployed_at"):
        if not run.demo or run.state not in ("en_route", "on_site"):
            continue
        unit = db.Resource.one(name=run.team)
        incident = db.Incident.one(incident_code=run.incident_code)
        if unit is None or incident is None or incident.status == "resolved":
            timing.cancel(run.team, run.incident_code)
            changed = True
            continue
        if run.state == "en_route" and _age(run.deployed_at) >= timing.DEMO["travel"]:
            if unit.assigned_incident_code == run.incident_code:
                ops.arrive(unit, actor)
            else:
                timing.cancel(run.team, run.incident_code)  # taken off the event on the way
            changed = True
        elif run.state == "on_site" and _age(run.arrived_at) >= timing.DEMO["work"]:
            gone, _ = ops.finish(incident, run.team, actor, "Demo pace: done in the field.")
            if not gone:  # another team already cleared what this one covers: it closes its tasks and goes back
                stamp = now()
                for t in ops._open_tasks(run.team, run.incident_code):
                    t.update(status="completed", completion=100, completed_at=stamp, outcome="Nothing left for this team.",
                             status_history=list(t.status_history or []) + [f"{stamp} · {t.status} → completed (nothing left)"])
                run.update(state="done", finished_at=stamp, act_work=timing.minutes(run.arrived_at, stamp))
                if unit.assigned_incident_code == run.incident_code:
                    unit.update(status="available", assigned_incident_code="", deployed_at="", arrived_at="", lent_to="")
            changed = True
    return changed


def moving():
    """Any team at demo pace still on the way, on site, or driving back (pages then refresh quickly)."""
    for run in db.Timing.all():
        if run.demo and (run.state in ("en_route", "on_site") or (run.state == "done" and _age(run.finished_at) < timing.DEMO["back"] + 2)):
            return True
    return False


def snapshot():
    """Every team with its position, home city and state."""
    runs = db.Timing.all()
    out = []
    for unit in db.Resource.all("name"):
        if unit.lat is None:
            continue
        p = position(unit, runs)
        out.append({"unit": unit, "pos": p, "home": regions.of(unit.lat, unit.lng), "where": regions.of(p["lat"], p["lng"])})
    return out


def counts(rows):
    """Per team type and per city: total, free, getting ready, on the way, on site, driving back, unavailable."""
    def blank():
        return {"total": 0, "free": 0, "ready": 0, "en_route": 0, "on_site": 0, "returning": 0, "off": 0, "field": 0, "lent_in": 0, "lent_out": 0}
    kinds, cities = {}, {}
    for x in rows:
        state = x["pos"]["state"]
        for box in (kinds.setdefault(x["unit"].type or "other", blank()), cities.setdefault(x["home"], blank())):
            box["total"] += 1
            box["free" if state == "base" else state] += 1
            box["field"] += 1 if state in ("ready", "en_route", "on_site", "returning") else 0
        if x["unit"].lent_to:
            cities[x["home"]]["lent_out"] += 1
            cities.setdefault(x["unit"].lent_to, blank())["lent_in"] += 1
    return kinds, cities


def spots(rows):
    """Which teams are at (or heading to) each event location."""
    out = {}
    for x in rows:
        if x["pos"]["incident"] and x["pos"]["state"] in ("ready", "en_route", "on_site"):
            out.setdefault(x["pos"]["incident"], []).append(x)
    return out


# ---------------------------------------------------------------- neighbouring cities

def neighbours(code, limit=NEIGHBOURS):
    """Closest other cities (by distance between the main cities)."""
    me = regions.get(code)
    if me is None:
        return []
    from .verify import km
    others = [r for r in regions.all_() if r["code"] != code]
    return sorted(others, key=lambda r: km(me["lat"], me["lng"], r["lat"], r["lng"]))[:limit]


def help_for(incident, limit=6):
    """Free teams that fit the event: in its own city first; when there are none, from the neighbouring cities."""
    here = regions.of(incident.lat, incident.lng)
    free = [u for u in db.Resource.all() if u.status == "available" and u.lat is not None and headers.matches(u, incident)
            and timing.in_reach(u, incident)]  # only teams that can be on site within 45 minutes
    local = [u for u in free if regions.of(u.lat, u.lng) == here]
    near = []
    if not local:
        codes = [r["code"] for r in neighbours(here)]
        near = [u for u in free if regions.of(u.lat, u.lng) in codes]
    if not local and not near:
        # nobody in the closest cities either: widen the circle city by city until a fitting team is found
        for r in neighbours(here, limit=99)[NEIGHBOURS:]:
            near = [u for u in free if regions.of(u.lat, u.lng) == r["code"]]
            if near:
                break
    pick = local or near
    rows = [{"unit": u, "city": regions.of(u.lat, u.lng), "e": timing.estimate(u, incident.lat, incident.lng, headers.matches(u, incident))}
            for u in pick]
    found = sorted({x["city"] for x in rows}, key=lambda c: [r["code"] for r in neighbours(here, 99)].index(c) if c != here else -1)
    return {"region": here, "local": bool(local), "rows": sorted(rows, key=lambda r: r["e"]["arrival"])[:limit],
            "neighbours": [r["code"] for r in neighbours(here)] if local else (found or [r["code"] for r in neighbours(here)])}


def lend(unit, incident, actor):
    """A neighbouring city lends one of its teams: it is sent to the event and marked as on loan."""
    from . import ops
    home = regions.of(unit.lat, unit.lng)
    there = regions.of(incident.lat, incident.lng)
    ops.deploy(unit, incident, actor)
    if home != there:
        unit.lent_to = there
        run = next((x for x in db.Timing.all(incident_code=incident.incident_code) if x.team == unit.name and x.state in ("en_route", "on_site")), None)
        if run is not None:
            run.lent_from = home
        ops.event(event_type="resource_deployed", title=f"{_name(home)} lends {unit.name} to {_name(there)}",
                  description=f"{incident.incident_code} · {incident.title}", incident_code=incident.incident_code,
                  severity="medium", actor=actor, is_simulated=incident.is_simulated)
        ops.notify(title=f"Team lent from {_name(home)}", message=f"{unit.name} ({unit.organization}) from {_name(home)} is on its way to "
                   f"{incident.incident_code} in {_name(there)}.", severity="low", incident_code=incident.incident_code)
    return home, there


def _name(code):
    r = regions.get(code)
    return r["en"] if r else (code or "—")
