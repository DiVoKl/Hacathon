"""Autonomous dispatch: free teams are sent to active events without anyone pressing a button.

Two strict rules:

1. Priority first. Active events (not resolved, not a false alarm) are served strictly in order of
   severity level (critical > severe > high > medium > moderate > low), then risk score, then people in
   immediate danger, then urgency, then who has waited longest. A less severe event never gets a team
   while a more severe one still has an uncovered need that a free team could take.

2. Relevance. Each need is matched to a team whose skills cover it:
     - an open header (electricity, water, medical, security...) that no team on the event covers yet;
     - a task without a team: the skill its own words name (power, rescue, traffic control...), otherwise
       any open header of its event.
   The team must also be free (not on another event), have capacity left, and be able to arrive within
   timing.REACH (45) minutes. Among the fitting teams: the organisation the task names, then the fastest
   arrival, then the team that clears the most open headers at once.

Every assignment goes through ops.deploy / ops.move_task, so Tasks & Operations, Team Management,
the timeline and the timing model stay in step, exactly as with a manual dispatch.
"""

from flask import current_app

from . import db, headers, ops, risk, rules, timing

ACTOR = "Auto-dispatch"

# what a task needs, read from its own words (English and Hebrew); empty = any skill the event needs
NEEDS = {
    "electricity": ("power", "generator", "electric", "feed", "transformer", "substation", "grid", "חשמל", "גנרטור"),
    "water": ("water", "pump", "sewage", "overflow", "pressure", "מים", "ביוב", "משאבה"),
    "communications": ("comms", "communication", "satellite", "cellular", "telecom", "radio", "fiber", "landline", "תקשורת", "לוויין", "סלולר"),
    "network": ("router", "network", "routing", "רשת", "ניתוב"),
    "cyber": ("cyber", "intrusion", "compromised", "malware", "forensic", "ddos", "סייבר"),
    "medical": ("casualt", "evacuate", "triage", "hospital", "ambulance", "admission", "patient", "פינוי", "נפגעים", "רפואי"),
    "emergency": ("rescue", "search", "trapped", "fire", "gas", "collapse", "hazmat", "חילוץ", "כיבוי", "גז"),
    "security": ("perimeter", "secure", "police", "traffic control", "traffic direction", "patrol", "guard", "unexploded", "אבטחה", "משטרה"),
    "municipal": ("residents", "assistance center", "welfare", "advisory", "public", "shelter", "תושבים", "עירייה", "הודעה לציבור"),
    "infrastructure": ("repair", "signal", "traffic light", "restoration plan", "תיקון", "תשתית", "רמזור"),
    "logistics": ("vehicle", "logistic", "supply", "לוגיסטיקה"),
}


# ---------------------------------------------------------------- on / off

def enabled():
    row = db.Setting.one(key="auto_dispatch")
    if row is None:
        return bool(current_app.config.get("AUTODISPATCH", True))
    return row.value == "on"


def switch(on):
    row = db.Setting.one(key="auto_dispatch") or db.Setting.add(key="auto_dispatch")
    row.value = "on" if on else "off"
    return on


# ---------------------------------------------------------------- ordering

def active(incident):
    return incident.status != "resolved" and incident.verdict != "false"


def priority(incident):
    """Sort key: most critical first. Severity level is the strict first rule."""
    level = risk.rank(incident.severity or risk.level(risk.score(incident)))
    return (-level, -risk.score(incident), not incident.immediate_danger, -(incident.urgency or 0), incident.detected_at or "~")


def light():
    """Only what the dispatcher reads: events and tasks (cheap enough for every engine pass)."""
    from types import SimpleNamespace
    return SimpleNamespace(incidents=db.Incident.all("-detected_at"), tasks=db.Task.all("-created_at"))


def queue(p=None):
    """Active events, most critical first."""
    p = p or light()
    return sorted([i for i in p.incidents if active(i)], key=priority)


def needs(task):
    text = f"{task.title} {task.description or ''}".lower()
    return {h for h, words in NEEDS.items() if any(w in text for w in words)}


def covered(incident):
    """Open headers already covered by a team on the event."""
    out = set()
    for name in ops.workers(incident):
        unit = db.Resource.one(name=name)
        if unit is not None:
            out |= set(headers.matches(unit, incident))
    return out


# ---------------------------------------------------------------- team choice

def pool():
    """Teams that are free right now, with their current workload (read once per pass)."""
    load = {}
    for t in db.Task.all():
        if t.assigned_team and t.status in rules.ACTIVE_TASK:
            load[t.assigned_team] = load.get(t.assigned_team, 0) + 1
    return [u for u in db.Resource.all("name") if u.status == "available" and not u.assigned_incident_code
            and load.get(u.name, 0) < ops.capacity(u)]


def candidates(incident, want, used, org="", free=None):
    """Free teams that cover `want` (a set of headers) for this event, best first."""
    opened = set(headers.open_(incident))
    out = []
    for u in pool() if free is None else free:
        if u.name in used:
            continue  # already chosen in this pass
        skills = set(headers.team(u))
        fit = skills & want & opened
        if not fit:
            continue  # rule 2: the team's specialisation must match the need
        minutes = timing.reach(u, incident)
        if minutes is None and incident.lat is not None:
            continue  # the team has no known position: its arrival cannot be checked
        if minutes is not None and minutes > timing.REACH:
            continue
        same_org = bool(org) and (u.organization or "") == org
        out.append({"team": u, "arrival": 999 if minutes is None else minutes, "fit": sorted(fit),
                    "clears": len(skills & opened), "same_org": same_org})
    out.sort(key=lambda x: (not x["same_org"], x["arrival"], -x["clears"], x["team"].name))
    return out


def plan(p=None):
    """What the dispatcher would do now: rows in the order they are served, plus needs no free team can take."""
    p = p or light()
    used, rows, waiting = set(), [], []
    free = pool()
    open_tasks = [t for t in p.tasks if t.status == "new" and not t.assigned_team]
    for rank, incident in enumerate(queue(p), 1):
        headers.ensure(incident)
        opened = set(headers.open_(incident))
        # (a) tasks of this event that still wait for a team
        for task in [t for t in open_tasks if t.incident_code == incident.incident_code]:
            want = (needs(task) & opened) or opened
            best = next(iter(candidates(incident, want, used, task.assigned_org or "", free)), None)
            item = {"rank": rank, "incident": incident, "task": task, "need": sorted(want), "kind": "task"}
            if best is None:
                waiting.append(item)
                continue
            used.add(best["team"].name)
            rows.append(dict(item, **best))
        # (b) open headers nobody on the event covers yet
        done = covered(incident) | {h for r in rows if r["incident"] is incident for h in headers.matches(r["team"], incident)}
        for h in headers.sort(opened - done):
            if h in done:
                continue
            best = next(iter(candidates(incident, {h}, used, free=free)), None)
            item = {"rank": rank, "incident": incident, "task": None, "need": [h], "kind": "header"}
            if best is None:
                waiting.append(item)
                continue
            used.add(best["team"].name)
            done |= set(headers.matches(best["team"], incident))
            rows.append(dict(item, **best))
    return {"rows": rows, "waiting": waiting}


def why(row):
    team = row["team"]
    level = row["incident"].severity or "—"
    return (f"#{row['rank']} {level} event · {team.name} has {', '.join(row['fit'])} · on site in {row['arrival']} min"
            + (" · same organisation" if row.get("same_org") else ""))


def apply(result, actor=ACTOR, only=None):
    """Carry out the plan (all of it, or only the row indexes in `only`). Returns how many teams were sent."""
    sent = []
    for n, row in enumerate(result["rows"]):
        if only is not None and n not in only:
            continue
        unit, incident, task = row["team"], row["incident"], row["task"]
        note = f"Auto-dispatch: {why(row)}"[:500]
        try:
            if task is not None:
                ops.move_task(task, "assigned", {"assigned_team": unit.name, "assigned_org": unit.organization or task.assigned_org,
                                                 "assignment_note": note}, actor)
            else:
                ops.deploy(unit, incident, actor)
                fresh = next((t for t in db.Task.all("-id", incident_code=incident.incident_code) if t.assigned_team == unit.name), None)
                if fresh is not None and not fresh.assignment_note:
                    fresh.assignment_note = note
        except ops.Refused:
            continue
        sent.append(f"{unit.name} → {incident.incident_code} ({', '.join(row['fit'])})")
    if sent:
        ops.event(event_type="resource_deployed", title=f"Auto-dispatch sent {len(sent)} team(s), most critical events first",
                  description="; ".join(sent)[:2000], severity="medium", actor=actor if isinstance(actor, str) else getattr(actor, "full_name", ACTOR))
    return len(sent)


def run():
    """One autonomous pass (called by the engine). Returns how many teams were sent."""
    if not enabled():
        return 0
    return apply(plan())
