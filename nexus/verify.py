"""Report verification: event types, duplicates, false reports, contacting parties and field checks.

- Every report has an event type (sewage, flood, missile impact…) and a verdict: pending, real or false.
- A new report of the same type within DUP_METERS and DUP_MINUTES of an earlier one is the same
  event (a duplicate), not a different event on a nearby street.
- The command center can contact any team or organization, and can ask the team nearest to the
  scene to check it. The team's answer marks the report (and its incident) real or false.
"""

from datetime import datetime, timezone
from math import asin, cos, radians, sin, sqrt

from . import db, headers
from .db import now

KINDS = ["communications", "cyber", "electricity", "water", "sewage", "flood", "municipal", "falling_tree",
         "collapse", "paha", "assault", "missile", "fire", "medical", "security", "transport", "infrastructure",
         "utilities", "other"]
DUP_METERS = 250  # farther than this is another place (e.g. the next street)
DUP_MINUTES = 60
SPEED_KMH = 50  # average driving speed used for the arrival estimate


def km(lat1, lng1, lat2, lng2):
    if None in (lat1, lng1, lat2, lng2):
        return None
    d1, d2 = radians(lat2 - lat1), radians(lng2 - lng1)
    h = sin(d1 / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(d2 / 2) ** 2
    return 2 * 6371 * asin(sqrt(h))


def _when(report):
    value = report.occurred_at or report.received_at
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- duplicates

def match(report):
    """The earlier report describing the same event, with distance (m) and time gap (min), or None."""
    if report.lat is None or report.lng is None:
        return None
    mine = _when(report) or datetime.now(timezone.utc)
    best = None
    for other in db.Report.all():
        if other.id == report.id or other.duplicate_of or other.verdict == "false" or other.kind != report.kind:
            continue
        if other.lat is None or other.lng is None:
            continue
        if (other.received_at or "") > (report.received_at or "~"):
            continue  # the report already in the system is always the main record
        theirs = _when(other)
        meters = km(report.lat, report.lng, other.lat, other.lng) * 1000
        minutes = abs((mine - theirs).total_seconds()) / 60 if theirs else None
        if meters <= DUP_METERS and minutes is not None and minutes <= DUP_MINUTES:
            if best is None or meters < best[1]:
                best = (other, meters, minutes)
    return best


def link_duplicate(report):
    """If a new report is the same event as an earlier one, merge it in and remove it.

    Returns (main report, merge entry) or None when the report is a new event.
    """
    if (report.conflicts_with or "").strip():
        return None  # a contradicting account needs conflict resolution, not merging
    found = match(report)
    if not found:
        return None
    primary, meters, minutes = found
    return primary, merge(report, primary, meters, minutes)


SEVERITY = ["unknown", "low", "medium", "high", "critical"]
KEEP = ("report_code", "title", "source_category", "reporting_org", "source_type", "claim", "description", "occurred_at",
        "received_at", "occurred_at_unknown", "area", "component", "service_code", "severity_reported", "confidence",
        "incident_code", "clarification_needed", "conflicts_with", "reported_at", "lat", "lng", "location_name", "kind",
        "verdict", "verdict_reason", "verdict_by", "is_simulated")


def merge(dup, primary, meters, minutes, who="Duplicate check"):
    """Folds a duplicate into the main report: adds only what the main report lacks, then removes the duplicate.

    The full duplicate and the main report's previous values are kept in `primary.merged`, so the merge
    can be undone exactly ("not the same event").
    """
    before, filled = {}, []

    def take(field, value):
        before[field] = getattr(primary, field)
        setattr(primary, field, value)
        filled.append(field)

    for field in ("area", "component", "service_code", "location_name", "incident_code"):
        if not (getattr(primary, field) or "").strip() and (getattr(dup, field) or "").strip():
            take(field, getattr(dup, field))
    if dup.occurred_at and (primary.occurred_at_unknown or not primary.occurred_at):
        take("occurred_at", dup.occurred_at)
        take("occurred_at_unknown", False)
    elif dup.occurred_at and primary.occurred_at and dup.occurred_at < primary.occurred_at:
        take("occurred_at", dup.occurred_at)  # the earliest sighting is when it happened
    if SEVERITY.index(dup.severity_reported or "unknown") > SEVERITY.index(primary.severity_reported or "unknown"):
        take("severity_reported", dup.severity_reported)
    extra = (dup.description or "").strip()
    if dup.claim and dup.claim.strip() != (primary.claim or "").strip():
        extra = f"{dup.claim.strip()} {extra}".strip()
    if extra and extra not in (primary.description or ""):
        take("description", f"{primary.description or ''}\n[{dup.reporting_org}] {extra}".strip())
    if dup.clarification_needed and not primary.clarification_needed:
        take("clarification_needed", True)
    if primary.confidence == "unverified" and dup.reporting_org != primary.reporting_org:
        take("confidence", "corroborated")  # a second, independent source saw the same thing

    entry = {k: getattr(dup, k) for k in KEEP}
    entry.update(meters=int(round(meters)), minutes=int(round(minutes)), merged_at=now(), by=who,
                 note=f"same type · {int(round(meters))} m · {int(round(minutes))} min apart", filled=filled, before=before)
    primary.merged = list(primary.merged or []) + [entry]
    db.session.delete(dup)
    db.session.flush()
    return entry


def split(primary, code, who):
    """Undo a merge: the folded report becomes its own record again and the main report gets its old values back."""
    entries = list(primary.merged or [])
    entry = next((e for e in entries if e["report_code"] == code), None)
    if entry is None:
        return None
    for field, old in (entry.get("before") or {}).items():
        setattr(primary, field, old)
    primary.merged = [e for e in entries if e["report_code"] != code]
    values = {k: entry.get(k) for k in KEEP}
    if db.Report.one(report_code=values["report_code"]):
        values["report_code"] = f"{values['report_code']}-B"
    values["match_note"] = f"checked by {who}: separate event (was merged into {primary.report_code})"
    restored = db.Report.add(**values)
    return restored


def times(report):
    """How many sources reported this event (itself + merged + legacy linked duplicates)."""
    return 1 + len(report.merged or []) + len(copies(report))


def copies(report):
    return [r for r in db.Report.all() if r.duplicate_of == report.report_code]


def separate(report, actor):
    """Legacy duplicate rows (linked, not merged): undo the link and never re-match it."""
    primary = report.duplicate_of
    report.duplicate_of = ""
    report.match_note = f"checked by {actor}: separate event (was matched to {primary})"
    return primary


# ---------------------------------------------------------------- verdicts

def set_verdict(report, verdict, reason, who):
    """real / false on a report, carried to its duplicates (they are the same event)."""
    for r in [report] + copies(report):
        r.verdict, r.verdict_reason, r.verdict_by = verdict, reason, who
        r.clarification_needed = False
        if verdict == "real":
            r.confidence = "confirmed"
    return report


def incident_all_false(code):
    rows = [r for r in db.Report.all() if r.incident_code == code]
    return bool(rows) and all(r.verdict == "false" for r in rows)


def dismiss(incident, reason, who):
    """Close an incident as a false alarm: no team has to finish anything for an event that did not happen."""
    stamp = now()
    headers.ensure(incident)
    open_ = headers.open_(incident)
    incident.cleared = headers.cleared(incident) + [{"header": h, "team": "false alarm", "at": stamp, "by": who} for h in open_]
    incident.headers = []
    for unit in db.Resource.all():
        if unit.assigned_incident_code == incident.incident_code:
            unit.update(status="available", assigned_incident_code="")
    incident.update(status="resolved", resolved_at=incident.resolved_at or stamp, verdict="false", verdict_reason=reason,
                    assigned_team="", latest_update_at=stamp)
    for r in db.Report.all():
        if r.incident_code == incident.incident_code and r.verdict != "false":
            r.verdict, r.verdict_reason, r.verdict_by = "false", reason, who
    from . import ops  # late import: ops imports verify
    ops.track(incident)
    ops.summary(incident, who)
    return incident


def confirm(incident, who, reason=""):
    incident.update(verdict="real", verdict_reason=reason, confidence="confirmed", latest_update_at=now())
    return incident


# ---------------------------------------------------------------- teams near a place

def place_of(item):
    return getattr(item, "lat", None), getattr(item, "lng", None)


def eta(unit, distance=None, lat=None, lng=None):
    """Minutes until the team is on site: readiness + travel + traffic, corrected by its company's learned arrival times."""
    from . import timing
    if lat is not None and lng is not None:
        return timing.arrival(unit, lat, lng)
    ready = timing.readiness(unit)
    return int(round(ready + (distance or 0) / SPEED_KMH * 60 * timing.traffic()))


def nearest(lat, lng, limit=5, only_free=True):
    """Teams closest to a point, with distance (km) and estimated arrival (minutes)."""
    rows = []
    for unit in db.Resource.all():
        if only_free and unit.status not in ("available", "operational"):
            continue
        d = km(lat, lng, unit.lat, unit.lng)
        if d is not None:
            rows.append({"unit": unit, "km": round(d, 1), "eta": eta(unit, d, lat, lng)})
    return sorted(rows, key=lambda x: x["km"])[:limit]


# ---------------------------------------------------------------- requests

def ask(kind, target, target_kind, message, who, report=None, incident=None):
    """Sends a contact or a field-check request. A team sent to check is marked en route."""
    lat, lng = place_of(report) if report is not None and report.lat is not None else place_of(incident) if incident is not None else (None, None)
    unit = db.Resource.one(name=target) if target_kind == "team" else None
    distance = km(lat, lng, unit.lat, unit.lng) if unit else None
    row = db.Request.add(
        kind=kind, target=target, target_kind=target_kind, message=message, status="sent", sent_at=now(), sent_by=who,
        report_code=report.report_code if report is not None else "", is_simulated=bool(getattr(incident or report, "is_simulated", False)),
        incident_code=(report.incident_code if report is not None else "") or (incident.incident_code if incident is not None else ""),
        distance_km=round(distance, 1) if distance is not None else None, eta_minutes=eta(unit, distance, lat, lng) if unit and distance is not None else None,
    )
    if kind == "verify" and unit and unit.status == "available":
        unit.status = "en_route"
    return row


def answer(req, text, verdict, who):
    """Records the reply. For a field check, the verdict decides whether the event is real or false."""
    req.update(status="answered", answer=text, verdict=verdict if req.kind == "verify" else "", answered_at=now(), answered_by=who)
    unit = db.Resource.one(name=req.target) if req.target_kind == "team" else None
    if req.kind == "verify" and unit and unit.status == "en_route" and not unit.assigned_incident_code:
        unit.status = "available"
    if req.kind != "verify" or verdict not in ("real", "false"):
        return None
    source = f"{req.target} (field check)"
    report = db.Report.one(report_code=req.report_code) if req.report_code else None
    incident = db.Incident.one(incident_code=req.incident_code) if req.incident_code else None
    if report is not None:
        set_verdict(report, verdict, text, source)
    if incident is not None and incident.status != "resolved":
        if verdict == "real":
            confirm(incident, source, text)
        elif report is None or incident_all_false(incident.incident_code):
            dismiss(incident, text or "Field check found no event", source)
    return verdict
