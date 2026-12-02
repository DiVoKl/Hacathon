"""Operational actions: incidents, source reports, tasks, decisions, resources and recovery.

Every write goes through here, so validation and the audit timeline are applied
the same way no matter which page triggered the change.
"""

import logging
from datetime import datetime, timezone
from types import SimpleNamespace

from . import db, headers, links, risk, rules
from .db import now

log = logging.getLogger("nexus.ops")

TASK_STATUSES = ["new", "assigned", "in_progress", "blocked", "completed", "canceled"]
DECIDED = ("approved", "converted", "modified")
DURATIONS = {"low": 30, "medium": 60, "high": 120, "critical": 300}


class Refused(ValueError):
    """A business rule refused the change; the message is a translation key."""


def picture(region=None):
    """Every collection the pages and engines read, loaded once per request.

    With a region code, only what belongs to that region is kept: incidents, teams and
    assets by location (nearest main city), and everything linked to those incidents.
    """
    full = _picture()
    if not region:
        return full
    from . import regions

    inside = lambda item: regions.of(item.lat, item.lng) == region
    incidents = [i for i in full.incidents if inside(i)]
    codes = {i.incident_code for i in incidents}
    recs = [r for r in full.recommendations if codes.intersection(r.incident_codes or [])]
    rec_ids = {str(r.id) for r in recs}
    return SimpleNamespace(
        incidents=incidents,
        tasks=[t for t in full.tasks if t.incident_code in codes],
        resources=[r for r in full.resources if inside(r)],
        services=[s for s in full.services if any(s.code in (i.affected_services or []) for i in incidents)],
        assets=[a for a in full.assets if inside(a)],
        dependencies=full.dependencies,
        recommendations=recs,
        relationships=[r for r in full.relationships if r.source_incident_id in codes or r.target_incident_id in codes],
        timeline=[e for e in full.timeline if e.incident_code in codes],
        notices=[n for n in full.notices if n.incident_code in codes],
        decisions=[d for d in full.decisions if d.recommendation_id in rec_ids],
        organizations=full.organizations,
        reports=[r for r in full.reports if r.incident_code in codes],
    )


def _picture():
    return SimpleNamespace(
        incidents=db.Incident.all("-detected_at"),
        tasks=db.Task.all("-created_at"),
        resources=db.Resource.all("name"),
        services=db.Service.all("name"),
        assets=db.Asset.all("name"),
        dependencies=db.Dependency.all("service_code"),
        recommendations=db.Recommendation.all("-created_at"),
        relationships=db.Relationship.all("-confidence"),
        timeline=db.Event.all("-occurred_at"),
        notices=db.Notice.all("-created_at"),
        decisions=db.Decision.all("-decided_at"),
        organizations=db.Organization.all("name"),
        reports=db.Report.all("-received_at"),
    )


def event(**values):
    values.setdefault("occurred_at", now())
    return db.Event.add(**values)


def notify(**values):
    values.setdefault("read", False)
    return db.Notice.add(**values)


def _year():
    return datetime.now(timezone.utc).year


def _tail(code):
    try:
        return int(str(code or "").split("-")[-1])
    except ValueError:
        return None


def next_code(prefix, codes, start=0, width=3):
    top = max([n for n in (_tail(c) for c in codes) if n is not None] + [start])
    return f"{prefix}-{_year()}-{str(top + 1).zfill(width)}"


# ---------------------------------------------------------------- incidents

def criticality(values):
    """Service criticality of an incident = the most critical service it affects (when not given)."""
    if values.get("service_criticality") not in (None, ""):
        return values
    codes = values.get("affected_services") or []
    known = [s.criticality for s in db.Service.all() if s.code in codes and s.criticality is not None]
    if known:
        values["service_criticality"] = max(known)
    return values


def save_incident(values, incident=None, actor=None):
    """Create or update an incident; the risk score is recalculated on every save."""
    if values.get("headers") is None:
        values = {k: v for k, v in values.items() if k != "headers"}  # "not chosen" keeps the stored headers
    base = incident.data() if incident else {}
    base.update(values)
    patch = risk.apply(criticality(base))
    # close time is recorded by the system, never typed: set on closing, cleared on reopening
    was = incident.status if incident else None
    if "headers" in values and values["headers"] is not None:
        done_ = {c["header"] for c in (incident.cleared or [])} if incident else set()
        patch["headers"] = headers.sort(h for h in values["headers"] if h in headers.ORDER and h not in done_)
    if patch.get("status") == "resolved" and was != "resolved":
        # a problem closes only when every header has been cleared by the team that worked it
        draft = SimpleNamespace(headers=patch.get("headers"), cleared=patch.get("cleared") or [],
                                required_capabilities=patch.get("required_capabilities"), category=patch.get("category"))
        if headers.open_(draft):
            raise Refused("hdr.open")
    if patch.get("status") == "resolved" and was != "resolved":
        patch["resolved_at"] = now()
    elif patch.get("status") != "resolved":
        patch["resolved_at"] = ""
    if incident is None:
        if not patch.get("incident_code"):
            patch["incident_code"] = next_code("INC", [i.incident_code for i in db.Incident.all()], 150, 1)
        patch.setdefault("detected_at", now())
        patch["latest_update_at"] = now()
        patch.setdefault("is_simulated", False)
        row = db.Incident.add(**patch, created_by=getattr(actor, "id", None))
        headers.ensure(row)
        track(row)
        return row
    patch["latest_update_at"] = now()
    incident.update(**patch)
    track(incident)
    return incident


def finish(incident, team_name, actor):
    """A team finished its part: it removes its headers; with none left the incident resolves."""
    gone = headers.finish(incident, team_name, actor)
    if not gone:
        return [], False
    event(event_type="task_completed", title=f"{team_name} finished on {incident.incident_code}: {', '.join(gone)} cleared",
          description=f"Open headers left: {', '.join(headers.open_(incident)) or 'none'}", incident_code=incident.incident_code,
          severity="ok", actor=actor, is_simulated=incident.is_simulated)
    closed = False
    if not headers.open_(incident) and incident.status != "resolved":
        save_incident({"status": "resolved"}, incident)
        event(event_type="incident_resolved", title=f"Resolved: {incident.title}",
              description="All headers were cleared by the teams that worked them.", severity="ok",
              incident_code=incident.incident_code, actor=actor, is_simulated=incident.is_simulated)
        closed = True
    track(incident)
    return gone, closed


def workers(incident):
    """Teams on a problem: assigned to it directly, or holding an open task on it."""
    names = headers.names(incident.assigned_team)
    for t in db.Task.all(incident_code=incident.incident_code):
        if t.assigned_team and t.status in rules.ACTIVE_TASK and t.assigned_team not in names:
            names.append(t.assigned_team)
    return names


def fits(team_name, incident_code):
    """A team may work on an incident only if it covers one of the incident's open headers."""
    if not team_name or not incident_code:
        return True
    incident = db.Incident.one(incident_code=incident_code)
    unit = db.Resource.one(name=team_name)
    return incident is None or (unit is not None and bool(headers.matches(unit, incident)))


def resolve(incident, actor):
    if headers.open_(incident):
        raise Refused("hdr.open")
    save_incident({"status": "resolved"}, incident)
    event(event_type="incident_resolved", title=f"Resolved: {incident.title}", severity="ok",
          incident_code=incident.incident_code, actor=actor)


def _ms_between(start, end):
    a, b = _ms(start), _ms(end)
    return max(0, b - a) if a and b else 0


def handled(incident, tasks=None):
    """Someone is working on it: a team is assigned or one of its tasks is in progress."""
    if incident.status == "resolved":
        return False
    if (incident.assigned_team or "").strip():
        return True
    rows = tasks if tasks is not None else db.Task.all(incident_code=incident.incident_code)
    return any(t.incident_code == incident.incident_code and t.status == "in_progress" for t in rows)


def track(incident, tasks=None, at=None):
    """Starts, pauses or resumes the handling timer to match reality. Returns True when it changed."""
    stamp = at or now()
    working = handled(incident, tasks)
    if working and not incident.work_started_at:
        incident.work_started_at = stamp
        if not incident.work_first_at:
            incident.work_first_at = stamp
        return True
    if not working and incident.work_started_at:
        end = incident.resolved_at if incident.status == "resolved" and incident.resolved_at else stamp
        incident.work_ms = (incident.work_ms or 0) + _ms_between(incident.work_started_at, end)
        incident.work_started_at = ""
        return True
    return False


def timers(incident):
    """Both timers as numbers the page can keep ticking: lifecycle and handling (milliseconds)."""
    end = incident.resolved_at if incident.status == "resolved" and incident.resolved_at else None
    life = _ms_between(incident.detected_at, end or now())
    return {
        "life_from": incident.detected_at or "", "life_running": end is None, "life_ms": life,
        "work_from": incident.work_started_at or "", "work_acc": incident.work_ms or 0,
        "work_running": bool(incident.work_started_at),
        "work_ms": (incident.work_ms or 0) + (_ms_between(incident.work_started_at, now()) if incident.work_started_at else 0),
        "first": incident.work_first_at or "",
        "wait_ms": _ms_between(incident.detected_at, incident.work_first_at) if incident.work_first_at else None,
    }


def track_all():
    tasks = db.Task.all()
    changed = 0
    for i in db.Incident.all():
        if i.headers is None:
            headers.ensure(i)
            changed += 1
        changed += 1 if track(i, tasks) else 0
    return changed


# ---------------------------------------------------------------- source reports

def report_code(requested=""):
    taken = {(r.report_code or "").strip().lower() for r in db.Report.all()}
    wanted = (requested or "").strip()
    if wanted and wanted.lower() not in taken:
        return wanted
    n = (max([x for x in (_tail(c) for c in taken) if x is not None] + [0])) + 1
    code = f"RPT-{_year()}-{str(n).zfill(3)}"
    while code.lower() in taken:
        n += 1
        code = f"RPT-{_year()}-{str(n).zfill(3)}"
    return code


def duplicate(code):
    code = (code or "").strip().lower()
    if not code:
        return None
    return next((r for r in db.Report.all() if (r.report_code or "").lower() == code), None)


def add_report(values, actor=None):
    """A source report is not an incident: it keeps its own id, source and both times."""
    if not (values.get("reporting_org") or "").strip() or not (values.get("claim") or "").strip():
        raise Refused("report.error.required")
    occurred = (values.get("occurred_at") or "").strip()
    unknown = bool(values.get("occurred_at_unknown")) or not occurred
    if not unknown:
        try:
            occurred = datetime.fromisoformat(occurred.replace("Z", "+00:00")).astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        except ValueError:
            raise Refused("report.error.time")
    claim = values["claim"].strip()
    conflicts = (values.get("conflicts_with") or "").strip()
    stamp = now()
    return db.Report.add(
        report_code=report_code(values.get("report_code")),
        title=(values.get("title") or "").strip() or claim[:80],
        source_category=values.get("source_category") or "other",
        reporting_org=values["reporting_org"].strip(),
        source_type=values.get("source_category") or "other",
        claim=claim,
        description=(values.get("description") or "").strip(),
        occurred_at="" if unknown else occurred,
        occurred_at_unknown=unknown,
        received_at=stamp,
        reported_at=stamp,
        area=(values.get("area") or "").strip(),
        component=(values.get("component") or "").strip(),
        service_code=(values.get("service_code") or "").strip(),
        severity_reported=values.get("severity_reported") or "unknown",
        confidence=values.get("confidence") or "unverified",
        incident_code=(values.get("incident_code") or "").strip(),
        clarification_needed=bool(values.get("clarification_needed")) or bool(conflicts),
        conflicts_with=conflicts,
        is_simulated=bool(values.get("is_simulated")),
        created_by=getattr(actor, "id", None),
    )


# ---------------------------------------------------------------- tasks

def capacity(team):
    n = team.capacity if team else None
    return n if n and n > 0 else 1


def workload(team_name, exclude=None):
    if not team_name:
        return 0
    return len([t for t in db.Task.all() if t.assigned_team == team_name and t.id != exclude and t.status in rules.ACTIVE_TASK])


def transition(task, nxt, patch):
    """Validates a lifecycle step (new → assigned → in progress → blocked → completed | canceled).

    Reopening a closed task is recorded in the history, never a silent overwrite.
    Raises Refused with a translation key when a rule is broken.
    """
    current = task.status or "new"
    if current == nxt:
        return dict(patch)
    if nxt not in TASK_STATUSES:
        raise Refused("task.error.transition")
    closed = current in ("completed", "canceled")
    reopening = closed and nxt in ("new", "assigned", "in_progress")
    team = str(patch.get("assigned_team", task.assigned_team) or "").strip()
    note = str(patch.get("assignment_note") or "").strip()

    if nxt == "new" and not reopening:
        raise Refused("task.error.transition")
    if nxt in ("assigned", "in_progress"):
        if not team:
            raise Refused("task.error.team")
        unit = db.Resource.one(name=team)
        if db.Resource.all() and not unit:
            raise Refused("task.error.team")
        if nxt == "assigned" and unit and workload(team, task.id) >= capacity(unit) and not note:
            raise Refused("task.error.capacity")
        if team != (task.assigned_team or "") and not fits(team, patch.get("incident_code", task.incident_code)):
            raise Refused("hdr.nomatch")
    if nxt == "blocked" and not str(patch.get("blocker", task.blocker) or "").strip():
        raise Refused("task.error.blocker")
    if nxt == "completed" and not str(patch.get("outcome") or "").strip():
        raise Refused("task.error.outcome")
    if nxt == "canceled" and not str(patch.get("cancel_reason") or "").strip():
        raise Refused("task.error.cancel")

    stamp = now()
    history = list(task.status_history or [])
    if reopening:
        note = f"{stamp} · reopened from {current}"
        if task.completed_at:
            note += f" (completed at {task.completed_at})"
        if task.outcome:
            note += f" · previous outcome: {task.outcome}"
        if task.cancel_reason:
            note += f" · cancel reason: {task.cancel_reason}"
        history.append(note)
    history.append(f"{stamp} · {current} → {nxt}")
    out = dict(patch, status=nxt, status_history=history)
    if nxt == "completed":
        out.update(completed_at=stamp, completion=100)
    if reopening:
        out.update(completed_at="", completion=0)
    return out


def move_task(task, nxt, patch, actor):
    changes = transition(task, nxt, patch)
    previous = task.status or "new"
    task.update(**changes)
    if nxt == "completed" and previous != "completed" and task.incident_code and task.assigned_team:
        incident = db.Incident.one(incident_code=task.incident_code)
        if incident is not None:
            finish(incident, task.assigned_team, actor)
    event(
        event_type="task_completed" if nxt == "completed" else "task_created",
        title=f"Task {task.title}: {previous} → {nxt}",
        description=changes.get("outcome") or changes.get("blocker") or changes.get("cancel_reason") or "",
        incident_code=task.incident_code, severity=task.priority, actor=actor,
    )
    return task


def add_task(values, actor, user=None):
    status = values.get("status") or "new"
    team_name = (values.get("assigned_team") or "").strip()
    if status in ("assigned", "in_progress") and not team_name:
        raise Refused("task.error.team")
    if status == "blocked" and not (values.get("blocker") or "").strip():
        raise Refused("task.error.blocker")
    if status == "completed" and not (values.get("outcome") or "").strip():
        raise Refused("task.error.outcome")
    if status == "canceled" and not (values.get("cancel_reason") or "").strip():
        raise Refused("task.error.cancel")
    unit = db.Resource.one(name=team_name) if team_name else None
    if team_name and db.Resource.all() and not unit:
        raise Refused("task.error.team")
    if unit and workload(team_name) >= capacity(unit) and not (values.get("assignment_note") or "").strip():
        raise Refused("task.error.capacity")
    if team_name and not fits(team_name, values.get("incident_code")):
        raise Refused("hdr.nomatch")
    extra = {"completed_at": now(), "completion": 100} if status == "completed" else {}
    task = db.Task.add(
        **values, **extra,
        task_code=next_code("TSK", [t.task_code for t in db.Task.all()]),
        status_history=[f"{now()} · created as {status}"],
        is_simulated=False,
        created_by=getattr(user, "id", None),
    )
    event(event_type="task_created", title=f"Task created: {task.title}", description=task.description,
          incident_code=task.incident_code, severity=task.priority, actor=actor)
    return task


def tasks_from(rec, actor, user=None):
    codes = rec.incident_codes or []
    taken = [t.task_code for t in db.Task.all()]
    rows = []
    for idx, code in enumerate(codes or [None]):
        task_code = next_code("TSK", taken)
        taken.append(task_code)
        rows.append(db.Task.add(
            task_code=task_code,
            title=f"{rec.title} ({code})" if len(codes) > 1 else rec.title,
            description=rec.action,
            incident_code=code or "",
            priority="critical" if idx == 0 and code else "high",
            status="new",
            completion=0,
            status_history=[f"{now()} · created as new (from recommendation)"],
            source_recommendation_id=str(rec.id),
            is_simulated=rec.is_simulated,
            created_by=getattr(user, "id", None),
        ))
    event(event_type="task_created", title=f"Tasks created from recommendation: {rec.title}",
          description=rec.action, severity="medium", actor=actor, is_simulated=rec.is_simulated)
    return rows


# ---------------------------------------------------------------- decisions

def decide(rec, choice, rationale, action, actor, user=None):
    status = "rejected" if choice == "inaction" else choice
    if status not in ("approved", "rejected", "modified", "converted"):
        raise Refused("common.error")
    if status == "modified" and action:
        rec.action = action
    rec.status = status
    made = [] if status not in ("approved", "converted", "modified") else tasks_from(rec, actor, user)
    db.Decision.add(
        recommendation_id=str(rec.id), recommendation_title=rec.title, decision=status,
        rationale=rationale or "", modified_action=action or "", decided_by=actor,
        decided_at=now(), linked_task_ids=[t.task_code for t in made], is_simulated=rec.is_simulated,
        created_by=getattr(user, "id", None),
    )
    event(event_type="decision", title=f"Decision {status}: {rec.title}", description=rationale or "",
          severity="medium", actor=actor, is_simulated=rec.is_simulated)


def store_advice(advice, question, actor=None):
    for r in advice:
        db.Recommendation.add(**{k: v for k, v in r.items() if k != "status"}, status="pending", question=question, is_simulated=False)
    if advice:
        event(event_type="recommendation", title=f"{len(advice)} recommendations proposed for review",
              description=" · ".join(r["title"] for r in advice), severity="medium", actor=actor or "NEXUS assistant")


# ---------------------------------------------------------------- resources

def deploy(unit, incident, actor):
    if not headers.matches(unit, incident):
        raise Refused("hdr.nomatch")
    unit.update(status="assigned", assigned_incident_code=incident.incident_code)
    patch = {"assigned_team": f"{incident.assigned_team}, {unit.name}" if incident.assigned_team else unit.name}
    if incident.is_simulated:
        patch["impact_level"] = max(10, (incident.impact_level or 60) - 12)
        patch["urgency"] = max(10, (incident.urgency or 60) - 10)
        patch["escalation_probability"] = max(5, (incident.escalation_probability or 50) - 15)
        if incident.status in ("reported", "confirmed"):
            patch["status"] = "responding"
    save_incident(patch, incident)
    event(event_type="resource_deployed", title=f"{unit.name} deployed to {incident.incident_code}",
          description=incident.title, incident_code=incident.incident_code, severity=incident.severity, actor=actor)


def release(unit, actor=None):
    code = unit.assigned_incident_code
    unit.update(status="available", assigned_incident_code="")
    if actor:
        event(event_type="resource_deployed", title=f"{unit.name} released{f' from {code}' if code else ''}",
              description="Unit returned to the available pool.", incident_code=code or "", severity="low", actor=actor)


# ---------------------------------------------------------------- correlation

def correlate(actor, simulated=False):
    p = picture()
    incidents = [i for i in p.incidents if i.is_simulated] if simulated else p.incidents
    seen = {links.pair(r.source_incident_id, r.target_incident_id) for r in p.relationships}
    fresh = [s for s in links.suggest(incidents, p.dependencies) if links.pair(s["source_incident_id"], s["target_incident_id"]) not in seen]
    for f in fresh:
        db.Relationship.add(**f, is_simulated=simulated)
    if fresh or simulated:
        event(event_type="correlation", title=f"{len(fresh)} relationships suggested by the correlation engine",
              description=", ".join(f"{f['source_incident_id']} ↔ {f['target_incident_id']}" for f in fresh),
              severity="high" if simulated else "medium", actor=actor, is_simulated=simulated)
    return len(fresh)


def verify(rel, verdict, actor):
    rel.update(verification=verdict, verified_by=actor)
    event(event_type="correlation", title=f"Relationship {verdict}: {rel.source_incident_id} ↔ {rel.target_incident_id}",
          description=rel.evidence, severity="high" if verdict == "confirmed" else "low", actor=actor)


# ---------------------------------------------------------------- recovery (simulation only)

def durations(scenario):
    out = dict(DURATIONS)
    for sev in DURATIONS:
        value = getattr(scenario, f"recovery_{sev}", None) if scenario else None
        if value and value > 0:
            out[sev] = value
    return out


def _ms(value):
    if not value:
        return 0
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp() * 1000
    except ValueError:
        return 0


def progress(incident, scenario=None, at=None):
    """Recovery progress is derived from timestamps; nothing is written every second."""
    at = at if at is not None else datetime.now(timezone.utc).timestamp() * 1000
    length = (incident.recovery_duration_seconds or durations(scenario).get(incident.severity, 60)) * 1000
    length = max(1, length)
    started = _ms(incident.recovery_started_at)
    running = incident.recovery_status == "active" and started > 0
    elapsed = min(length, (incident.recovery_accumulated_ms or 0) + (max(0, at - started) if running else 0))
    pct = min(100, round(elapsed / length * 100))
    return {"percent": pct, "remaining": max(0, length - elapsed), "running": running, "done": pct >= 100}


def clock(ms):
    total = max(0, round(ms / 1000))
    return f"{total // 60:02d}:{total % 60:02d}"


def prerequisites(incident, p):
    """Recovery starts only with: a task, a team, an approved recommendation, an in-progress task."""
    code = incident.incident_code
    mine = [t for t in p.tasks if t.incident_code == code]
    task = next((t for t in mine if t.status == "in_progress"), None) or next((t for t in mine if t.status == "assigned"), None) or (mine[0] if mine else None)
    if not task:
        return False, "recovery.reason.task", None
    unit = next((r for r in p.resources if r.name == task.assigned_team), None)
    if not task.assigned_team or not unit:
        return False, "recovery.reason.team", task
    if not any(code in (r.incident_codes or []) and r.status in DECIDED for r in p.recommendations):
        return False, "recovery.reason.recommendation", task
    if task.status != "in_progress":
        return False, "recovery.reason.in_progress", task
    if unit.status == "unavailable":
        return False, "recovery.reason.team_unavailable", task
    return True, None, task


def _complete(incident, task, p, actor):
    linked = [a for a in p.assets if a.code in (incident.affected_infrastructure or [])]
    conflicting = [r for r in p.reports if r.incident_code == incident.incident_code and (r.conflicts_with or "").strip() and r.confidence != "confirmed"]
    # the engine completes the response task itself (below), so unresolved
    # conflicting source reports are what can still stop verification
    problems = ["recovery.evidence.conflict"] if conflicting else []
    ok = not problems

    code = report_code()
    stamp = now()
    db.Report.add(
        report_code=code, title=f"Simulated recovery report — {incident.incident_code}", source_category="operations",
        reporting_org="Simulated recovery engine", source_type="manual",
        claim=(f"Simulated recovery of {incident.title} verified. Response task {task.task_code if task else '—'} completed."
               if ok else f"Simulated recovery of {incident.title} reported, but evidence is incomplete: {len(problems)} issue(s)."),
        description=", ".join(problems), occurred_at=stamp, received_at=stamp, reported_at=stamp,
        severity_reported=incident.severity, confidence="confirmed" if ok else "unverified",
        incident_code=incident.incident_code, clarification_needed=not ok, is_simulated=True,
    )
    if task and task.status != "completed":
        task.update(status="completed", completion=100, completed_at=stamp,
                    outcome=(task.outcome or "").strip() or "Simulated recovery completed and verified by the recovery engine.",
                    status_history=list(task.status_history or []) + [f"{stamp} · {task.status} → completed (auto recovery)"])
    if ok:
        headers.clear_all(incident, "Recovery engine (simulated)")
        for asset in linked:
            asset.update(status="restored", last_updated_at=stamp,
                         incident_codes=sorted(set((asset.incident_codes or []) + [incident.incident_code])))
        for service in p.services:
            if service.code in (incident.affected_services or []):
                service.status = "operational"
        for unit in p.resources:
            if unit.assigned_incident_code == incident.incident_code:
                release(unit)

    score = risk.compute({**incident.data(),
                          "urgency": 8 if ok else (incident.urgency or 40),
                          "operational_impact": 5 if ok else (incident.operational_impact or incident.impact_level or 40),
                          "immediate_danger": False if ok else incident.immediate_danger})
    incident.update(
        resolved_at=stamp if ok else "",
        status="resolved" if ok else "awaiting_verification",
        recovery_status="resolved" if ok else "awaiting_verification",
        recovery_completed_at=stamp, recovery_started_at="",
        recovery_accumulated_ms=(incident.recovery_duration_seconds or 0) * 1000,
        recovery_report_code=code, latest_update_at=stamp,
        calculated_risk_score=score["score"], risk_score=score["score"], risk_level=score["level"],
        risk_model_version=score["model_version"],
        risk_history=list(incident.risk_history or []) + [f"{stamp} · {incident.risk_score} → {score['score']} (simulated recovery)"],
    )
    track(incident, at=stamp)
    event(event_type="incident_resolved" if ok else "status_change",
          title=f"Simulated recovery verified — {incident.incident_code} resolved" if ok else f"Recovery awaiting verification — {incident.incident_code}",
          description=f"{incident.title} · task {task.task_code if task else '—'} completed · report {code}" if ok else f"Evidence incomplete: {len(problems)} issue(s)",
          incident_code=incident.incident_code, severity=incident.severity, actor=actor, is_simulated=True)
    place = (incident.location_name or "").split("—")[0].strip()
    notify(title="Incident resolved" if ok else "Recovery awaiting verification",
           message=(f'The simulated incident "{incident.title}" in {place} has been resolved. Recovery was verified, affected services were restored and the response team is available.'
                    if ok else f"Recovery of {incident.incident_code} could not be verified automatically ({len(problems)} issue(s)). The incident is marked Awaiting Verification."),
           severity="low" if ok else "medium", incident_code=incident.incident_code, is_simulated=True)


def recover(scenario=None, actor="Recovery engine"):
    """One recovery pass. Writes only when something starts, pauses, resumes or completes."""
    p = picture()
    paused = scenario is not None and scenario.status == "paused"
    done = []
    for incident in p.incidents:
        if incident.status == "resolved" or incident.recovery_status in ("resolved", "awaiting_verification"):
            continue
        ok, _, task = prerequisites(incident, p)
        blocked = task is not None and task.status == "blocked"
        state = incident.recovery_status or "idle"
        if state == "idle":
            if ok and not blocked:
                length = incident.recovery_duration_seconds or durations(scenario).get(incident.severity, 60)
                incident.update(recovery_status="active", recovery_started_at=now(), recovery_paused_at="",
                                recovery_accumulated_ms=0, recovery_completed_at="",
                                recovery_task_code=task.task_code if task else "", recovery_duration_seconds=length,
                                latest_update_at=now())
                event(event_type="status_change", title=f"Recovery started — {incident.incident_code}",
                      description=f"{incident.title} · simulated recovery window {int(length)}s",
                      incident_code=incident.incident_code, severity=incident.severity, actor=actor, is_simulated=True)
                done.append((incident.incident_code, "started"))
        elif state == "active" and (blocked or paused):
            pr = progress(incident, scenario)
            length = (incident.recovery_duration_seconds or durations(scenario).get(incident.severity, 60)) * 1000
            incident.update(recovery_status="paused", recovery_paused_at=now(),
                            recovery_accumulated_ms=length - pr["remaining"], recovery_started_at="")
            done.append((incident.incident_code, "paused"))
        elif state == "paused" and not blocked and not paused:
            incident.update(recovery_status="active", recovery_started_at=now(), recovery_paused_at="")
            done.append((incident.incident_code, "resumed"))
        elif state == "active" and progress(incident, scenario)["done"]:
            try:
                with db.session.begin_nested():
                    _complete(incident, task, p, actor)
                done.append((incident.incident_code, "completed"))
            except Exception:  # one failing incident must not stop the others
                log.exception("recovery of %s failed", incident.incident_code)
    return done


# ---------------------------------------------------------------- deterioration watcher

_seen = {}


def watch(scenario=None):
    """Compares the picture with the previous pass and raises an alert for every deterioration.

    Watches: an incident moving to a higher risk level, a critical service getting
    worse, a service newly expected to be impacted, and a task becoming overdue.
    The first pass after start-up only records the baseline.
    """
    from . import brief

    p = picture()
    baseline = not _seen
    levels = {"low": 0, "medium": 1, "high": 2, "critical": 3}
    alerts = []

    for i in p.incidents:
        if i.status == "resolved":
            continue
        lvl = risk.level(risk.score(i))
        key = ("inc", i.incident_code)
        before = _seen.get(key)
        if before is not None and levels.get(lvl, 0) > levels.get(before, 0) and lvl in ("high", "critical"):
            alerts.append(dict(title=f"Deterioration: {i.incident_code} is now {lvl}",
                               message=f"{i.title} — priority {risk.score(i)}/100 (was {before}).",
                               severity=lvl, incident_code=i.incident_code, is_simulated=i.is_simulated))
        _seen[key] = lvl

    for s in p.services:
        key = ("svc", s.code)
        before = _seen.get(key)
        if before is not None and brief.WORSE.get(s.status, 0) > brief.WORSE.get(before, 0):
            alerts.append(dict(title=f"Service degrading: {s.name}",
                               message=f"{s.name} moved from {before} to {s.status} (criticality {int(s.criticality or 0)}).",
                               severity="critical" if (s.criticality or 0) >= 90 else "high"))
        _seen[key] = s.status

    expected = {x["service"].code: x for x in brief.impacted(p)}
    for code, x in expected.items():
        key = ("risk", code)
        if key not in _seen and not baseline:
            alerts.append(dict(title=f"Expected impact within the hour: {x['service'].name}",
                               message=f"{x['service'].name} is still running but is expected to degrade — {x['why']}.",
                               severity="high"))
        _seen[key] = True
    for key in [k for k in _seen if k[0] == "risk" and k[1] not in expected]:
        _seen.pop(key)

    for t in p.tasks:
        key = ("late", t.id)
        if brief.overdue(t):
            if key not in _seen and not baseline:
                alerts.append(dict(title=f"Task overdue: {t.task_code or t.title}",
                                   message=f"\"{t.title}\" passed its deadline ({t.assigned_team or 'no handler'}).",
                                   severity="high" if t.priority in ("critical", "high") else "medium",
                                   incident_code=t.incident_code, is_simulated=t.is_simulated))
            _seen[key] = True
        else:
            _seen.pop(key, None)

    if baseline:
        _seen["ready"] = True
        return []
    for a in alerts:
        notify(**a)
        event(event_type="severity_change" if a.get("incident_code") else "service_change", title=a["title"],
              description=a["message"], incident_code=a.get("incident_code", ""), severity=a["severity"],
              actor="NEXUS deterioration watch", is_simulated=a.get("is_simulated", False))
    return alerts
