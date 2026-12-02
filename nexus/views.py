"""Pages and form actions. Every POST is CSRF-checked and permission-checked on the server."""

import hmac
import threading
import time
from collections import Counter

from flask import Blueprint, abort, current_app, flash, g, jsonify, redirect, render_template, request, session, url_for

from . import brief, db, links, ops, risk, rules, seed, sim
from .auth import ROLES, can, need
from .guard import client, limiter
from .lang import t

bp = Blueprint("views", __name__)

SEVERITIES = ["low", "medium", "high", "critical"]
STATUSES = ["reported", "investigating", "confirmed", "responding", "contained", "awaiting_verification", "resolved"]
CATEGORIES = ["cyber", "communications", "infrastructure", "security", "medical", "utilities", "transport", "other"]
CONFIDENCE = ["unverified", "corroborated", "confirmed"]
SOURCES = ["soc", "municipality", "hospital", "field_team", "sensor", "manual"]
REPORT_CATEGORIES = ["communications", "operations", "soc", "security_field", "other"]
REPORTED = ["unknown", "low", "medium", "high", "critical"]
RESOURCE_TYPES = ["cyber", "network", "communications", "medical", "emergency", "infrastructure", "security", "vehicle", "equipment", "power"]
RESOURCE_STATUSES = ["available", "assigned", "en_route", "operational", "unavailable"]
TASK_STATUSES = ops.TASK_STATUSES
EVENT_TYPES = ["incident_reported", "severity_change", "status_change", "correlation", "recommendation", "decision",
               "resource_deployed", "task_created", "task_completed", "incident_resolved", "service_change", "simulation"]
QUESTIONS = [f"ai.q{n}" for n in range(1, 9)]

# ---------------------------------------------------------------- live updates

revision = {"n": int(time.time())}
_engine = {"at": 0.0, "lock": threading.Lock()}


def bump():
    revision["n"] += 1


def engine(force=False):
    """Runs the simulation clock and the recovery engine at most every 3 seconds."""
    if not _engine["lock"].acquire(blocking=False):
        return
    try:
        if not force and time.monotonic() - _engine["at"] < 3:
            return
        _engine["at"] = time.monotonic()
        scenario = sim.scenario()
        changed = False
        if sim.due(scenario):
            sim.advance(scenario)
            changed = True
        if ops.recover(scenario):
            changed = True
        if ops.watch(scenario):
            changed = True
        if changed:
            db.session.commit()
            bump()
    except Exception:
        db.session.rollback()
        raise
    finally:
        _engine["lock"].release()


# ---------------------------------------------------------------- form helpers

def field(key, size=300, default=""):
    return (request.form.get(key) or default).strip()[:size]


def choice(key, allowed, default):
    value = request.form.get(key)
    return value if value in allowed else default


def number(key, low=0, high=100, default=None):
    raw = (request.form.get(key) or "").strip()
    if raw == "":
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return max(low, min(high, value))


def listing(key):
    values = request.form.getlist(key)
    if len(values) == 1 and "," in values[0]:
        values = values[0].split(",")
    return [v.strip()[:80] for v in values if v.strip()][:30]


def actor():
    return g.user.label


def done(message="common.saved", target=None, category="ok"):
    db.session.commit()
    bump()
    if message:
        flash(t(message), category)
    return redirect(target or request.referrer or url_for("views.home"))


def refuse(error, target=None):
    db.session.rollback()
    flash(t(str(error)), "error")
    return redirect(target or request.referrer or url_for("views.home"))


@bp.app_context_processor
def helpers():
    return {"SEVERITIES": SEVERITIES, "STATUSES": STATUSES, "CATEGORIES": CATEGORIES, "CONFIDENCE": CONFIDENCE}


# ---------------------------------------------------------------- preferences (also on sign-in pages)

@bp.route("/language", methods=["POST"])
def language():
    session["lang"] = "he" if session.get("lang", "en") == "en" else "en"
    return redirect(request.referrer or url_for("views.home"))


@bp.route("/theme", methods=["POST"])
def theme():
    session["theme"] = "light" if session.get("theme", "dark") == "dark" else "dark"
    return redirect(request.referrer or url_for("views.home"))


@bp.route("/api/pulse")
def pulse():
    engine()
    return jsonify(revision=revision["n"])


@bp.route("/notices/read", methods=["POST"])
def notices_read():
    for n in db.Notice.all(read=False):
        n.read = True
    return done(None)


# ---------------------------------------------------------------- command center

@bp.route("/")
def home():
    engine()
    p = ops.picture()
    opened = min((i.detected_at for i in p.incidents if i.detected_at), default=None)
    lang = session.get("lang", "en")
    scenario = sim.scenario()
    return render_template(
        "home.html", p=p, k=rules.kpis(p), notes=rules.assessment(p), opened=opened,
        summary=brief.summary(p, lang), questions=brief.questions(p, scenario, lang), keep=brief.continuity(p)[:6],
        soon=brief.next30(p, scenario, lang)[:6], expected={x["service"].code for x in brief.impacted(p, lang)},
        feed=rules.ranked(p.incidents)[:8], pending=[r for r in p.recommendations if r.status == "pending"][:4],
        urgent=[x for x in brief.task_order(p.tasks) if x.status in rules.ACTIVE_TASK and x.priority in ("critical", "high")][:6],
        mapdata=mapdata(p, layers={"incidents", "infrastructure"}),
    )


# ---------------------------------------------------------------- source reports

@bp.route("/reports")
def reports():
    p = ops.picture()
    q = request.args.get("q", "").strip().lower()
    category = request.args.get("category", "all")
    clarify = request.args.get("clarify") == "1"
    rows = [r for r in p.reports
            if (category == "all" or r.source_category == category)
            and (not clarify or r.clarification_needed)
            and (not q or q in f"{r.report_code} {r.title} {r.claim} {r.reporting_org} {r.area} {r.incident_code}".lower())]
    return render_template("reports.html", p=p, rows=rows, q=q, category=category, clarify=clarify,
                           categories=REPORT_CATEGORIES, reported=REPORTED)


@bp.route("/reports", methods=["POST"])
@need("create")
def report_add():
    if ops.duplicate(request.form.get("report_code")):
        return refuse("report.duplicate")
    values = {k: field(k, 2000) for k in ("report_code", "title", "reporting_org", "claim", "description", "occurred_at",
                                         "area", "component", "service_code", "incident_code", "conflicts_with")}
    values.update(source_category=choice("source_category", REPORT_CATEGORIES, "other"),
                  severity_reported=choice("severity_reported", REPORTED, "unknown"),
                  confidence=choice("confidence", CONFIDENCE, "unverified"),
                  occurred_at_unknown=bool(request.form.get("occurred_at_unknown")),
                  clarification_needed=bool(request.form.get("clarification_needed")))
    try:
        ops.add_report(values, g.user)
    except ops.Refused as error:
        return refuse(error)
    return done()


@bp.route("/reports/<int:rid>/resolve", methods=["POST"])
@need("approve")
def report_resolve(rid):
    """Settles a conflict: this report is confirmed, the reports it contradicts are marked superseded."""
    chosen = db.session.get(db.Report, rid) or abort(404)
    rivals = [r for r in db.Report.all() if r.id != chosen.id and (
        (chosen.conflicts_with and r.reporting_org == chosen.conflicts_with and (not chosen.incident_code or r.incident_code == chosen.incident_code))
        or (r.conflicts_with and r.conflicts_with == chosen.reporting_org and r.incident_code == chosen.incident_code))]
    chosen.update(confidence="confirmed", clarification_needed=False)
    for r in rivals:
        note = f"Superseded by {chosen.report_code} ({actor()})."
        r.update(clarification_needed=False, description=f"{r.description} {note}".strip())
    if chosen.incident_code:
        inc = db.Incident.one(incident_code=chosen.incident_code)
        if inc and inc.confidence == "unverified":
            inc.confidence = "corroborated"
    ops.event(event_type="status_change", title=f"Conflicting reports resolved: {chosen.report_code} confirmed",
              description=f"{chosen.claim} · superseded: {', '.join(r.report_code for r in rivals) or '—'}",
              incident_code=chosen.incident_code, severity="medium", actor=actor())
    return done()


@bp.route("/api/reports", methods=["POST"])
def intake():
    """Machine intake for pre-detected events: SOC, municipal, infrastructure and telecom systems.

    Authorization: Bearer <token>   (Settings shows the token to administrators)
    Body: one JSON object or a list of up to 50, with reporting_org and claim required.
    """
    if not limiter.hit(f"intake:{client()}", 120, 60):
        return jsonify(error="rate limited"), 429
    sent = request.headers.get("Authorization", "")[7:].strip()
    if not sent or not hmac.compare_digest(sent, current_app.config["INGEST_TOKEN"]):
        return jsonify(error="invalid token"), 401
    body = request.get_json(silent=True)
    rows = body if isinstance(body, list) else [body] if isinstance(body, dict) else None
    if not rows or len(rows) > 50:
        return jsonify(error="send one report object or a list of up to 50"), 400
    allowed = ("report_code", "title", "reporting_org", "claim", "description", "occurred_at", "area", "component",
               "service_code", "incident_code", "conflicts_with")
    made, errors = [], []
    for n, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append({"index": n, "error": "not an object"})
            continue
        values = {k: str(row.get(k) or "")[:2000] for k in allowed}
        values.update(
            source_category=row.get("source_category") if row.get("source_category") in REPORT_CATEGORIES else "other",
            severity_reported=row.get("severity_reported") if row.get("severity_reported") in REPORTED else "unknown",
            confidence=row.get("confidence") if row.get("confidence") in CONFIDENCE else "unverified",
            occurred_at_unknown=not row.get("occurred_at"), clarification_needed=bool(row.get("clarification_needed")))
        if values["report_code"] and ops.duplicate(values["report_code"]):
            errors.append({"index": n, "error": "duplicate report_code"})
            continue
        try:
            with db.session.begin_nested():
                made.append(ops.add_report(values).report_code)
        except ops.Refused as error:
            errors.append({"index": n, "error": t(str(error))})
    if made:
        ops.event(event_type="incident_reported", title=f"{len(made)} source reports received via intake",
                  description=", ".join(made), severity="medium", actor="External intake")
    db.session.commit()
    bump()
    return jsonify(created=made, errors=errors), 201 if made else 400


# ---------------------------------------------------------------- incidents

@bp.route("/incidents")
def incidents():
    p = ops.picture()
    a = request.args
    q = a.get("q", "").strip().lower()
    filters = {k: a.get(k, "all") for k in ("severity", "status", "category", "confidence")}
    resolved = a.get("resolved") == "1"
    rows = [i for i in p.incidents
            if (resolved or i.status != "resolved")
            and all(v == "all" or getattr(i, k) == v for k, v in filters.items())
            and (not q or q in f"{i.incident_code} {i.title} {i.reporting_org} {i.region} {i.location_name}".lower())]
    rows.sort(key=lambda i: -risk.score(i))
    return render_template("incidents.html", rows=rows, q=q, f=filters, resolved=resolved)


def _incident_values(existing=None):
    values = {
        "title": field("title"), "title_he": field("title_he"), "description": field("description", 4000),
        "category": choice("category", CATEGORIES, "other"), "reporting_org": field("reporting_org"),
        "source_type": choice("source_type", SOURCES, "manual"), "location_name": field("location_name"),
        "region": field("region", 60), "lat": number("lat", 29, 34, 32.08), "lng": number("lng", 34, 36, 34.78),
        "severity": choice("severity", SEVERITIES, "high"), "confidence": choice("confidence", CONFIDENCE, "unverified"),
        "status": choice("status", STATUSES, "reported"), "assigned_team": field("assigned_team"),
        "estimated_resolution": field("estimated_resolution", 60), "affected_services": listing("affected_services"),
        "required_capabilities": listing("required_capabilities"),
        "service_criticality": number("service_criticality"), "impact_level": number("impact_level"),
        "urgency": number("urgency"), "population_affected": number("population_affected", 0, 100_000_000),
        "immediate_danger": bool(request.form.get("immediate_danger")),
    }
    if existing is not None and existing.operational_impact is not None:
        values["operational_impact"] = values["impact_level"]
    return values


@bp.route("/incidents/new", methods=["GET", "POST"])
@need("create")
def incident_new():
    p = ops.picture()
    if request.method == "POST":
        values = _incident_values()
        if not values["title"]:
            return refuse("common.required")
        row = ops.save_incident(values, actor=g.user)
        score = risk.compute(row)
        ops.event(event_type="incident_reported", title=f"Incident reported: {row.title}",
                  description=f"{row.incident_code} · risk {score['score']} · {row.status}",
                  incident_code=row.incident_code, severity=row.severity, actor=actor())
        return done(target=url_for("views.incident", code=row.incident_code))
    return render_template("incidentform.html", p=p, i=None, sources=SOURCES)


@bp.route("/incidents/<code>")
def incident(code):
    p = ops.picture()
    i = next((x for x in p.incidents if x.incident_code == code), None) or abort(404)
    scenario = sim.scenario()
    ok, reason, _ = ops.prerequisites(i, p)
    return render_template(
        "incident.html", p=p, i=i, r=risk.compute(i), e=risk.effective(i),
        services=[next((s.name for s in p.services if s.code == c), c) for c in i.affected_services or []],
        assets=[next((a.name for a in p.assets if a.code == c), c) for c in i.affected_infrastructure or []],
        related=[r for r in p.relationships if code in (r.source_incident_id, r.target_incident_id) and r.verification != "rejected"],
        sources=[r for r in p.reports if r.incident_code == code], suited=rules.suited(i, p.resources, 6),
        history=[e for e in p.timeline if e.incident_code == code][:20],
        recovery=ops.progress(i, scenario), reason=None if ok else reason, clockfmt=ops.clock,
    )


@bp.route("/incidents/<code>/edit", methods=["GET", "POST"])
@need("edit")
def incident_edit(code):
    i = db.Incident.one(incident_code=code) or abort(404)
    if request.method == "POST":
        values = _incident_values(i)
        if not values["title"]:
            return refuse("common.required")
        ops.save_incident(values, i)
        ops.event(event_type="status_change", title=f"Incident updated: {i.title}",
                  description=f"{i.incident_code} · risk {i.risk_score} · {i.status}", incident_code=i.incident_code,
                  severity=i.severity, actor=actor())
        return done(target=url_for("views.incident", code=code))
    return render_template("incidentform.html", p=ops.picture(), i=i, sources=SOURCES)


@bp.route("/incidents/<code>/act", methods=["POST"])
@need("edit")
def incident_act(code):
    i = db.Incident.one(incident_code=code) or abort(404)
    status = choice("status", STATUSES, i.status)
    team = field("assigned_team")
    if team != (i.assigned_team or "") and not can("assign"):
        abort(403)
    patch = {"status": status, "assigned_team": team}
    value = number("priority_override")
    reason = field("override_reason", 500)
    if value is not None and value != i.priority_override:
        if not can("approve"):
            abort(403)
        if not reason:
            return refuse("risk.override")
        patch.update(risk.override(i, value, reason))
    elif value is None and i.priority_override is not None:
        patch.update(priority_override=None, override_reason="")
    ops.save_incident(patch, i)
    ops.event(event_type="status_change", title=f"Status → {status}", description=i.title, incident_code=code,
              severity=i.severity, actor=actor())
    return done()


@bp.route("/incidents/<code>/resolve", methods=["POST"])
@need("edit")
def incident_resolve(code):
    i = db.Incident.one(incident_code=code) or abort(404)
    ops.resolve(i, actor())
    return done()


@bp.route("/incidents/<code>/report", methods=["POST"])
@need("create")
def incident_report(code):
    i = db.Incident.one(incident_code=code) or abort(404)
    try:
        ops.add_report({"incident_code": code, "reporting_org": field("reporting_org") or i.reporting_org,
                        "source_category": "other", "claim": field("claim", 2000), "confidence": "unverified"}, g.user)
    except ops.Refused as error:
        return refuse(error)
    return done()


# ---------------------------------------------------------------- map

def mapdata(p, layers, severity="all", status="all", category="all", q="", kinds=None):
    def place(item):
        if item.lat is None or item.lng is None:
            return None
        x, y = links.project(item.lat, item.lng)
        return round(x, 2), round(y, 2)

    out = {"outline": links.outline(), "incidents": [], "units": [], "assets": []}
    if "incidents" in layers:
        for i in p.incidents:
            if i.status == "resolved" or (severity != "all" and i.severity != severity) or (status != "all" and i.status != status) \
                    or (category != "all" and i.category != category) or (q and q not in f"{i.incident_code} {i.title} {i.location_name}".lower()):
                continue
            spot = place(i)
            if spot:
                out["incidents"].append({"i": i, "x": spot[0], "y": spot[1], "score": risk.score(i)})
    if "teams" in layers:
        out["units"] = [{"r": r, "x": s[0], "y": s[1]} for r in p.resources if (s := place(r))]
    if "infrastructure" in layers:
        out["assets"] = [{"a": a, "x": s[0], "y": s[1]} for a in p.assets
                         if (kinds is None or a.category in kinds or not a.category) and (s := place(a))]
    return out


@bp.route("/map", endpoint="map")
def atlas():
    p = ops.picture()
    a = request.args
    layers = set(a.getlist("layer")) if "layer" in a else {"incidents", "infrastructure"}
    geo = seed.geo()
    kinds = set(a.getlist("kind")) if "kind" in a else set(geo["asset_categories"])
    data = mapdata(p, layers, a.get("severity", "all"), a.get("status", "all"), a.get("category", "all"), a.get("q", "").lower(), kinds)
    return render_template("map.html", p=p, m=data, layers=layers, kinds=kinds, geo=geo, a=a)


# ---------------------------------------------------------------- correlation

@bp.route("/correlation")
def correlation():
    p = ops.picture()
    rels = sorted([r for r in p.relationships if r.verification != "rejected"],
                  key=lambda r: (r.verification != "confirmed", -(r.confidence or 0)))
    nodes = sorted({c for r in rels for c in (r.source_incident_id, r.target_incident_id)})
    byid = {i.incident_code: i for i in p.incidents}
    graph = []
    from math import cos, pi, sin
    for n, code in enumerate(nodes):
        angle = 2 * pi * n / max(1, len(nodes)) - pi / 2
        graph.append({"code": code, "x": 50 + 38 * cos(angle), "y": 50 + 38 * sin(angle), "i": byid.get(code)})
    spot = {g_["code"]: g_ for g_ in graph}
    return render_template("correlation.html", rels=rels, graph=graph, spot=spot, byid=byid)


@bp.route("/correlation/run", methods=["POST"])
@need("edit")
def correlation_run():
    count = ops.correlate(actor())
    db.session.commit()
    bump()
    flash(t("corr.new", count=count))
    return redirect(url_for("views.correlation"))


@bp.route("/relations/<int:rid>", methods=["POST"])
@need("approve")
def relation(rid):
    rel = db.session.get(db.Relationship, rid) or abort(404)
    verdict = choice("verification", ("confirmed", "rejected", "suggested"), None) or abort(400)
    ops.verify(rel, verdict, actor())
    return done()


# ---------------------------------------------------------------- assistant

@bp.route("/assistant", methods=["GET", "POST"])
def assistant():
    result = None
    if request.method == "POST":
        asked = [q.strip() for q in request.form.getlist("question") if q.strip()]
        question = (asked[-1] if asked else "")[:400]  # a suggested-question button wins over the text box
        if len(question) < 2:
            return refuse("common.required")
        p = ops.picture()
        result = brief.answer(p, question, session.get("lang", "en"), sim.scenario())
        if can("create"):
            ops.store_advice(result["recommendations"], question, actor())
            db.session.commit()
            bump()
    p = ops.picture()
    pending = [r for r in p.recommendations if r.status == "pending"]
    pick = request.args.get("compare", type=int)
    compare = next((r for r in pending if r.id == pick), pending[0] if pending else None)
    fastest = min([int(r.deployment_minutes or 30) for r in p.resources if r.status == "available"] + [60])
    return render_template("assistant.html", result=result, pending=pending, compare=compare, fastest=fastest,
                           decided=[r for r in p.recommendations if r.status != "pending"][:6], questions=QUESTIONS)


@bp.route("/recommendations/<int:rid>/decide", methods=["POST"])
@need("approve")
def decide(rid):
    rec = db.session.get(db.Recommendation, rid) or abort(404)
    if rec.status != "pending":
        return refuse("common.error")
    try:
        ops.decide(rec, request.form.get("decision"), field("rationale", 2000), field("action", 4000), actor(), g.user)
    except ops.Refused as error:
        return refuse(error)
    return done("ai.decided", url_for("views.assistant"))


# ---------------------------------------------------------------- tasks

def _task_values():
    due = field("due_at", 32)
    return {
        "title": field("title"), "description": field("description", 4000), "incident_code": field("incident_code", 40),
        "priority": choice("priority", SEVERITIES, "high"), "assigned_org": field("assigned_org"),
        "assigned_team": field("assigned_team"), "due_at": due + ":00Z" if len(due) == 16 else due,
        "completion": number("completion", 0, 100, 0), "blocker": field("blocker", 500), "outcome": field("outcome", 1000),
        "cancel_reason": field("cancel_reason", 500), "assignment_note": field("assignment_note", 500),
    }


@bp.route("/tasks")
def tasks():
    p = ops.picture()
    view = request.args.get("view", "board")
    loads = Counter(x.assigned_team for x in p.tasks if x.status in rules.ACTIVE_TASK and x.assigned_team)
    return render_template("tasks.html", p=p, view=view, columns=TASK_STATUSES, loads=loads,
                           ordered=brief.task_order(p.tasks), late=brief.overdue)


@bp.route("/tasks/new", methods=["GET", "POST"])
@need("create")
def task_new():
    if request.method == "POST":
        values = _task_values()
        values["status"] = choice("status", TASK_STATUSES, "new")
        if not values["title"]:
            return refuse("common.required")
        if values["assigned_team"] and not can("assign"):
            abort(403)
        try:
            row = ops.add_task(values, actor(), g.user)
        except ops.Refused as error:
            return refuse(error)
        return done(target=url_for("views.task", tid=row.id))
    return render_template("task.html", p=ops.picture(), task=None, statuses=TASK_STATUSES,
                           preset=request.args.get("incident", ""))


@bp.route("/tasks/<int:tid>", methods=["GET", "POST"])
def task(tid):
    row = db.session.get(db.Task, tid) or abort(404)
    if request.method == "POST":
        if not can("edit"):
            abort(403)
        values = _task_values()
        if values["assigned_team"] != (row.assigned_team or "") and not can("assign"):
            abort(403)
        if not values["title"]:
            return refuse("common.required")
        nxt = choice("status", TASK_STATUSES, row.status)
        try:
            ops.move_task(row, nxt, values, actor())
        except ops.Refused as error:
            return refuse(error)
        return done(target=url_for("views.task", tid=tid))
    p = ops.picture()
    unit = next((r for r in p.resources if r.name == row.assigned_team), None)
    return render_template("task.html", p=p, task=row, statuses=TASK_STATUSES, preset="",
                           want=request.args.get("status"), load=ops.workload(row.assigned_team, row.id),
                           cap=ops.capacity(unit) if unit else None)


@bp.route("/tasks/<int:tid>/move", methods=["POST"])
@need("edit")
def task_move(tid):
    row = db.session.get(db.Task, tid) or abort(404)
    nxt = choice("status", TASK_STATUSES, None) or abort(400)
    try:
        ops.move_task(row, nxt, {}, actor())
    except ops.Refused:
        db.session.rollback()
        # the step needs more information (team, blocker, outcome…): open the full form
        return redirect(url_for("views.task", tid=tid, status=nxt))
    return done()


# ---------------------------------------------------------------- resources

@bp.route("/resources")
def resources():
    p = ops.picture()
    return render_template("resources.html", p=p, short=rules.shortages(p), live=rules.active(p.incidents),
                           types=RESOURCE_TYPES, statuses=RESOURCE_STATUSES, edit=request.args.get("edit", type=int))


def _resource_values():
    return {"name": field("name"), "type": choice("type", RESOURCE_TYPES, "equipment"), "organization": field("organization"),
            "capabilities": listing("capabilities"), "location_name": field("location_name"),
            "lat": number("lat", 29, 34), "lng": number("lng", 34, 36), "status": choice("status", RESOURCE_STATUSES, "available"),
            "capacity": number("capacity", 1, 100), "deployment_minutes": number("deployment_minutes", 0, 1440)}


@bp.route("/resources/new", methods=["POST"])
@need("create")
def resource_new():
    values = _resource_values()
    if not values["name"]:
        return refuse("common.required")
    db.Resource.add(**values, is_simulated=False, created_by=g.user.id)
    return done()


@bp.route("/resources/<int:rid>", methods=["POST"])
@need("edit")
def resource_edit(rid):
    row = db.session.get(db.Resource, rid) or abort(404)
    values = _resource_values()
    if not values["name"]:
        return refuse("common.required")
    row.update(**values)
    return done(target=url_for("views.resources"))


@bp.route("/resources/<int:rid>/deploy", methods=["POST"])
@need("assign")
def resource_deploy(rid):
    unit = db.session.get(db.Resource, rid) or abort(404)
    target = db.Incident.one(incident_code=field("incident_code", 40)) or abort(400)
    ops.deploy(unit, target, actor())
    return done()


@bp.route("/resources/<int:rid>/release", methods=["POST"])
@need("assign")
def resource_release(rid):
    ops.release(db.session.get(db.Resource, rid) or abort(404), actor())
    return done()


# ---------------------------------------------------------------- timeline and SITREPs

@bp.route("/timeline")
def timeline():
    p = ops.picture()
    kind = request.args.get("type", "all")
    q = request.args.get("q", "").strip().lower()
    rows = [e for e in p.timeline if (kind == "all" or e.event_type == kind)
            and (not q or q in f"{e.title} {e.description} {e.incident_code} {e.actor}".lower())]
    return render_template("timeline.html", rows=rows, kind=kind, q=q, types=EVENT_TYPES)


@bp.route("/sitreps", methods=["GET", "POST"])
def sitreps():
    if request.method == "POST":
        if not can("create"):
            abort(403)
        p = ops.picture()
        live = rules.active(p.incidents)
        row = db.Sitrep.add(title=f"SITREP — {db.now()[:16].replace('T', ' ')}", content=rules.sitrep(p, session.get("lang", "en")),
                            generated_at=db.now(), generated_by=actor(), source="rule_based", incident_count=len(live),
                            critical_count=len([i for i in live if i.severity == "critical"]), created_by=g.user.id)
        db.session.commit()
        bump()
        return redirect(url_for("views.sitreps", id=row.id))
    rows = db.Sitrep.all("-generated_at")[:20]
    pick = request.args.get("id", type=int)
    return render_template("sitreps.html", rows=rows, current=next((r for r in rows if r.id == pick), rows[0] if rows else None))


# ---------------------------------------------------------------- simulation

@bp.route("/simulation")
def simulation():
    engine()
    p = ops.picture()
    scenario = sim.scenario()
    steps = db.Step.all("-created_at")[:30] if scenario else []
    return render_template(
        "simulation.html", s=scenario, steps=steps, total=len(sim.STEPS), titles=[x[0] for x in sim.STEPS],
        clock=sim.clock(scenario), live=[i for i in p.incidents if i.is_simulated and i.status != "resolved"],
        recs=[r for r in p.recommendations if r.is_simulated and r.status == "pending"],
        recovering=[i for i in p.incidents if i.is_simulated and i.recovery_status not in (None, "", "idle")],
        progress=lambda i: ops.progress(i, scenario), clockfmt=ops.clock, durations=ops.durations(scenario),
    )


@bp.route("/simulation/<action>", methods=["POST"])
@need("edit")
def simulation_act(action):
    current = sim.scenario()
    if action == "start":
        sim.start()
        return done("sim.running", url_for("views.simulation"))
    if current is None:
        abort(400)
    if action == "advance":
        finished = sim.advance(current)
        return done("sim.complete" if finished else None, url_for("views.simulation"))
    if action == "pause":
        current.status = "paused" if current.status == "running" else "running"
        current.stepped_at = db.now()
        return done(None, url_for("views.simulation"))
    if action == "reset":
        sim.reset()
        return done("sim.reset", url_for("views.simulation"))
    if action == "speed":
        current.speed = number("speed", 0.5, 8, 1)
        return done(None, url_for("views.simulation"))
    if action == "durations":
        for sev in ops.DURATIONS:
            setattr(current, f"recovery_{sev}", number(sev, 5, 86400, ops.DURATIONS[sev]))
        return done(target=url_for("views.simulation"))
    abort(404)


# ---------------------------------------------------------------- settings

@bp.route("/settings")
def settings():
    users = db.User.all("email") if can("admin") else []
    secret = session.get("newtotp")
    from .auth import totp_uri
    return render_template("settings.html", roles=ROLES, users=users, secret=secret,
                           uri=totp_uri(secret, g.user.email) if secret else None, empty=db.Incident.one() is None,
                           ingest=current_app.config["INGEST_TOKEN"] if can("admin") else None)


@bp.route("/settings/seed", methods=["POST"])
@need("admin")
def settings_seed():
    if request.form.get("reload") == "1":
        seed.wipe()
        ops._seen.clear()
    count = seed.load()
    db.session.commit()
    bump()
    flash(t("set.seeded") if count else f"{t('common.total')}: {len(db.Incident.all())}")
    return redirect(url_for("views.settings"))
