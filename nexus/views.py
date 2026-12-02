"""Pages and form actions. Every POST is CSRF-checked and permission-checked on the server."""

import hmac
import threading
import time
from collections import Counter
from types import SimpleNamespace

from flask import Blueprint, abort, current_app, flash, g, jsonify, redirect, render_template, request, session, url_for

from . import archive, brief, db, dispatch, expert, headers, hemel, links, ops, regions, risk, rules, seed, sim, store, timing, verify
from . import field as crews
from .auth import ROLES, can, need
from .guard import client, limiter
from .lang import t

bp = Blueprint("views", __name__)

SEVERITIES = list(risk.LEVELS)
STATUSES = ["reported", "investigating", "confirmed", "responding", "contained", "awaiting_verification", "resolved"]
CATEGORIES = ["cyber", "communications", "electricity", "water", "sewage", "flood", "municipal", "falling_tree", "collapse",
              "paha", "assault", "missile", "fire", "medical", "security", "transport", "infrastructure", "utilities", "other"]
CONFIDENCE = ["unverified", "corroborated", "confirmed"]
SOURCES = ["soc", "municipality", "hospital", "field_team", "sensor", "manual"]
REPORT_CATEGORIES = ["communications", "operations", "soc", "security_field", "other"]
REPORTED = ["unknown", "low", "medium", "high", "critical"]
RESOURCE_TYPES = ["cyber", "network", "communications", "medical", "emergency", "infrastructure", "security", "vehicle", "equipment", "power"]
RESOURCE_STATUSES = ["available", "assigned", "en_route", "on_site", "operational", "unavailable"]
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
        scenario = sim.scenario()
        gap = 1 if sim.running(scenario) or (timing.demo() and crews.moving()) else 3  # driven every second while things move
        if not force and time.monotonic() - _engine["at"] < gap:
            return
        _engine["at"] = time.monotonic()
        changed = False
        for _ in range(max(1, int(gap / sim.delay(scenario))) if scenario else 1):  # at 16x two steps per 1-second pass
            if not sim.due(scenario):
                break
            sim.advance(scenario)
            changed = True
        if ops.recover(scenario):
            changed = True
        if ops.watch(scenario):
            changed = True
        if ops.track_all():
            changed = True
        if ops.summarize_all():
            changed = True
        if dispatch.run():  # autonomous dispatch: free fitting teams to the most critical events first
            changed = True
        if timing.demo() and crews.advance():  # demo pace: teams arrive, work and leave in seconds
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
    ops.track_all()
    ops.summarize_all()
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

def regionstats(p, lang):
    """Per region: active and critical incidents, worst severity, open tasks, teams, reports."""
    rank = {name: n + 1 for n, name in enumerate(risk.LEVELS)}
    out = {r["code"]: {"incidents": 0, "critical": 0, "worst": "", "tasks": 0, "teams": 0, "free": 0, "reports": 0} for r in regions.all_()}
    where = {}
    for i in p.incidents:
        code = regions.of(i.lat, i.lng)
        where[i.incident_code] = code
        if code and i.status != "resolved":
            s = out[code]
            s["incidents"] += 1
            s["critical"] += 1 if i.severity == "critical" else 0
            if rank.get(i.severity, 0) > rank.get(s["worst"], 0):
                s["worst"] = i.severity
    for x in p.tasks:
        if x.status in rules.ACTIVE_TASK and where.get(x.incident_code):
            out[where[x.incident_code]]["tasks"] += 1
    for r in p.resources:
        code = regions.of(r.lat, r.lng)
        if code:
            out[code]["teams"] += 1
            out[code]["free"] += 1 if r.status == "available" else 0
    for r in p.reports:
        if where.get(r.incident_code):
            out[where[r.incident_code]]["reports"] += 1
    return out


@bp.route("/")
def home():
    """Landing page: the national map divided into regions."""
    engine()
    p = ops.picture()
    lang = session.get("lang", "en")
    stats = regionstats(p, lang)
    m = mapdata(p, layers={"incidents", "teams", "infrastructure"})
    live = geodata(m, True)
    live["cities"] = []  # the region labels name the cities
    live["regions"] = [{
        "code": r["code"], "name": regions.name(r, lang), "places": ", ".join(regions.places(r, lang)),
        "polygon": r["polygon"], "lat": regions.centre(r)[0], "lng": regions.centre(r)[1], "href": url_for("views.city", code=r["code"]) if r["code"] in CITYMAPS else url_for("views.command", region=r["code"]),
        **stats[r["code"]],
    } for r in regions.all_()]
    live["text"].update(incidents=t("rg.incidents"), critical=t("top.critical"), tasks=t("rg.tasks"),
                        teams=t("rg.teams"), open=t("rg.open"))
    order = sorted(regions.all_(), key=lambda r: (-stats[r["code"]]["critical"], -stats[r["code"]]["incidents"], r["en"]))
    return render_template("national.html", p=p, m=m, live=live, stats=stats, order=order, rname=regions.name,
                           rplaces=regions.places, k=rules.kpis(p), summary=brief.summary(p, lang))


@bp.route("/command")
def command():
    engine()
    code = request.args.get("region") or None
    region = regions.get(code) if code else None
    if code and region is None:
        abort(404)
    p = ops.picture(code)
    opened = min((i.detected_at for i in p.incidents if i.detected_at), default=None)
    lang = session.get("lang", "en")
    scenario = sim.scenario()
    return render_template(
        "home.html", p=p, k=rules.kpis(p), notes=rules.assessment(p), opened=opened,
        summary=brief.summary(p, lang), questions=brief.questions(p, scenario, lang), keep=brief.continuity(p)[:6],
        soon=brief.next30(p, scenario, lang)[:6], expected={x["service"].code for x in brief.impacted(p, lang)},
        feed=rules.ranked(p.incidents)[:8], pending=[r for r in p.recommendations if r.status == "pending"][:4],
        urgent=[x for x in brief.task_order(p.tasks) if x.status in rules.ACTIVE_TASK and x.priority in ("critical", "high")][:6],
        mapdata=(home_map := mapdata(p, layers={"incidents", "infrastructure"})), live=geodata(home_map, focus=region),
        region=region, rname=regions.name, rplaces=regions.places, empty=db.Incident.one() is None,
        hm=hemel.of(code) if region else None, hmdue=hemel.overdue(hemel.of(code), p) if region else False,
    )


# ---------------------------------------------------------------- city map

CITYMAPS = {"beer_sheva"}  # cities with a full city map (named infrastructure); clicking them on the national map opens it
STATUS_TONE = {"operational": "ok", "restored": "ok", "at_risk": "medium", "degraded": "high", "disrupted": "critical", "under_repair": "info"}


@bp.route("/city/<code>")
def city(code):
    """A city's own map: its named infrastructure, every report, the events and the teams around it."""
    region = regions.get(code) or abort(404)
    engine()
    p = ops.picture(code)
    lang = session.get("lang", "en")
    geo = seed.geo()
    near = lambda x: x.lat is not None and verify.km(region["lat"], region["lng"], x.lat, x.lng) <= 30
    assets = [a for a in db.Asset.all() if a.city == code or (regions.of(a.lat, a.lng) == code and near(a))]
    reps = [r for r in db.Report.all("-received_at") if r.lat is not None and regions.of(r.lat, r.lng) == code]
    incs = [i for i in db.Incident.all() if i.lat is not None and regions.of(i.lat, i.lng) == code]
    units = [u for u in db.Resource.all() if u.lat is not None and (near(u) or u.assigned_incident_code in {i.incident_code for i in incs})]
    cat = lambda c: geo["category_label"].get(c, {}).get(lang, c)
    stat = lambda s: geo["status_label"].get(s, {}).get(lang, s)
    title = lambda i: i.title_he if lang == "he" and i.title_he else i.title
    data = {
        "lang": lang, "center": [region["lat"], region["lng"]], "polygon": region["polygon"],
        "assets": [{"code": a.code, "name": a.name_he if lang == "he" and a.name_he else a.name, "category": a.category, "catlabel": cat(a.category),
                    "status": a.status, "statuslabel": stat(a.status), "owner": a.owner_org or "", "about": a.description or "",
                    "incidents": a.incident_codes or [], "lat": a.lat, "lng": a.lng} for a in assets],
        "reports": [{"id": r.id, "code": r.report_code, "claim": r.claim, "org": r.reporting_org, "kind": r.kind, "verdict": r.verdict or "pending",
                     "verdictlabel": t("rep." + (r.verdict or "pending")), "merged": len(r.merged or []), "incident": r.incident_code or "",
                     "lat": r.lat, "lng": r.lng, "time": lang_clock(r.received_at)} for r in reps],
        "incidents": [{"code": i.incident_code, "title": title(i), "severity": i.severity, "sevlabel": t("sev." + i.severity), "score": risk.score(i),
                       "state": ops.state(i, p.tasks), "statelabel": t("hs." + ops.state(i, p.tasks)), "team": i.assigned_team or t("common.unassigned"),
                       "place": i.location_name or "", "lat": i.lat, "lng": i.lng} for i in incs],
        "units": _liveunits([{"r": u} for u in units]),
        "text": {"infra": t("cm.infra"), "reports": t("cm.reports"), "incidents": t("cm.incidents"), "teams": t("map.teams"),
                 "open": t("cm.open"), "events": t("cm.events"), "merged": t("cm.merged"), "owner": t("cm.owner")},
    }
    groups = {}
    for a in sorted(assets, key=lambda a: (a.category, a.name)):
        groups.setdefault(a.category, []).append(a)
    h = hemel.of(code)
    return render_template("city.html", region=region, rname=regions.name(region, lang), data=data, groups=groups, cat=cat, stat=stat,
                           tone=STATUS_TONE, incs=sorted([i for i in incs if i.status != "resolved"], key=lambda i: -risk.score(i)),
                           closed=[i for i in incs if i.status == "resolved"], reps=reps, h=h, hdue=hemel.overdue(h, p),
                           state=lambda i: ops.state(i, p.tasks), title=title,
                           down=[a for a in assets if a.status not in ("operational", "restored")])


def lang_clock(stamp):
    from .lang import clock
    return clock(stamp) if stamp else ""


# ---------------------------------------------------------------- city command teams (Hemel)

@bp.route("/hemel")
def hemels():
    p = ops.picture()
    lang = session.get("lang", "en")
    hemel.ensure_all()
    rows = sorted(db.Hemel.all(), key=lambda h: regions.name(regions.get(h.region), lang) if regions.get(h.region) else h.region)
    stats = hemel.stats(p)
    due = {h.region: hemel.overdue(h, ops.picture(h.region)) for h in rows}
    return render_template("hemels.html", rows=rows, stats=stats, due=due, rname=lambda c: regions.name(regions.get(c), lang) if regions.get(c) else c)


@bp.route("/hemel/<code>", methods=["GET", "POST"])
def hemelview(code):
    region = regions.get(code) or abort(404)
    h = hemel.of(code)
    if request.method == "POST":
        if not can("edit"):
            abort(403)
        h.update(commander=field("commander"), deputy=field("deputy"), phone=field("phone", 40), shift=field("shift", 40),
                 members=[m.strip()[:80] for m in (request.form.get("members") or "").splitlines() if m.strip()][:30],
                 on_duty=bool(request.form.get("on_duty")), notes=field("notes", 1000))
        ops.event(event_type="status_change", title=f"{h.name} crew updated", description=f"commander {h.commander}", severity="low", actor=actor())
        return done(target=url_for("views.hemelview", code=code))
    p = ops.picture(code)
    lang = session.get("lang", "en")
    live = sorted(rules.active(p.incidents), key=lambda i: (ops.state(i, p.tasks) != "unhandled", -risk.score(i)))
    local, national = hemel.partners(code)
    asks = [x for x in db.Request.all("-sent_at") if x.hemel == code][:15]
    reports = [s for s in db.Sitrep.all("-generated_at") if s.region == code][:6]
    return render_template("hemel.html", h=h, region=region, rname=regions.name(region, lang), places=regions.places(region, lang), p=p,
                           live=live, state=lambda i: ops.state(i, p.tasks), timers=ops.timers, local=local, national=national,
                           asks=asks, reports=reports, due=hemel.overdue(h, p), every=hemel.REPORT_EVERY,
                           free=[u for u in p.resources if u.status == "available"])


@bp.route("/hemel/<code>/report", methods=["POST"])
@need("create")
def hemel_report(code):
    regions.get(code) or abort(404)
    h = hemel.of(code)
    row = hemel.report(h, ops.picture(code), actor(), session.get("lang", "en"))
    ops.event(event_type="status_change", title=f"{h.name} filed a situation report", description=row.title, severity="low", actor=actor())
    return done("hm.reported", url_for("views.sitreps", id=row.id))


@bp.route("/hemel/<code>/contact", methods=["POST"])
@need("create")
def hemel_contact(code):
    """Partner coordination: the Hemel sends a message to a partner organisation (optionally about one of its events)."""
    regions.get(code) or abort(404)
    h = hemel.of(code)
    target = field("target")
    if not db.Organization.one(name=target):
        return refuse("ver.badtarget")
    message = field("message", 2000)
    if len(message) < 3:
        return refuse("common.required")
    inc = db.Incident.one(incident_code=field("incident_code", 40)) if field("incident_code", 40) else None
    row = verify.ask("contact", target, "organization", message, actor(), incident=inc)
    row.hemel = code
    ops.event(event_type="status_change", title=f"{h.name} → {target}", description=message, incident_code=inc.incident_code if inc else "",
              severity="low", actor=actor())
    return done("ver.sent", url_for("views.hemelview", code=code) + "#coord")


# ---------------------------------------------------------------- source reports

@bp.route("/reports")
def reports():
    p = ops.picture()
    q = request.args.get("q", "").strip().lower()
    category = request.args.get("category", "all")
    clarify = request.args.get("clarify") == "1"
    kind = request.args.get("kind", "all")
    state = request.args.get("state", "all")
    rows = [r for r in p.reports
            if (category == "all" or r.source_category == category)
            and (kind == "all" or r.kind == kind)
            and (state == "all" or (state == "merged" and (r.merged or r.duplicate_of)) or (state != "merged" and r.verdict == state and not r.duplicate_of))
            and (not clarify or r.clarification_needed)
            and (not q or q in f"{r.report_code} {r.title} {r.claim} {r.reporting_org} {r.area} {r.incident_code}".lower())]
    open_requests = [x for x in db.Request.all("-sent_at") if x.status == "sent"]
    cities = seed.geo()["cities"]
    return render_template("reports.html", p=p, rows=rows, q=q, category=category, clarify=clarify, kind=kind, state=state,
                           categories=REPORT_CATEGORIES, reported=REPORTED, kinds=verify.KINDS, open_requests=open_requests,
                           cities=cities, copies=lambda r: verify.times(r) - 1,
                           db_report=lambda code: db.Report.one(report_code=code) if code else None)


@bp.route("/reports/<int:rid>")
def report(rid):
    row = db.session.get(db.Report, rid) or abort(404)
    p = ops.picture()
    primary = db.Report.one(report_code=row.duplicate_of) if row.duplicate_of else None
    group = [primary] + verify.copies(primary) if primary else [row] + verify.copies(row)
    near = verify.nearest(row.lat, row.lng, 6) if row.lat is not None else []
    asks = [x for x in db.Request.all("-sent_at") if x.report_code == row.report_code or (row.incident_code and x.incident_code == row.incident_code)]
    spot = {"lang": session.get("lang", "en"), "report": {"code": row.report_code, "lat": row.lat, "lng": row.lng, "kind": t("cat." + row.kind),
            "claim": row.claim, "verdict": row.verdict},
            "others": [{"code": r.report_code, "lat": r.lat, "lng": r.lng, "claim": r.claim} for r in group if r.id != row.id and r.lat is not None]
                      + [{"code": m["report_code"], "lat": m["lat"], "lng": m["lng"], "claim": m["claim"]} for m in (row.merged or []) if m.get("lat") is not None],
            "teams": [{"name": x["unit"].name, "lat": x["unit"].lat, "lng": x["unit"].lng, "km": x["km"], "eta": x["eta"]} for x in near]}
    return render_template("report.html", r=row, p=p, primary=primary, group=group, near=near, asks=asks, spot=spot,
                           parties=sorted({o.name for o in p.organizations}), teams=[u.name for u in p.resources])


@bp.route("/reports/<int:rid>/verdict", methods=["POST"])
@need("edit")
def report_verdict(rid):
    row = db.session.get(db.Report, rid) or abort(404)
    verdict = choice("verdict", ("real", "false", "pending"), None) or abort(400)
    reason = field("reason", 500)
    if verdict == "false" and not reason:
        return refuse("rep.reasonneeded")
    verify.set_verdict(row, verdict, reason, actor())
    ops.event(event_type="status_change", title=f"Report {row.report_code} marked {verdict}", description=reason or row.claim,
              incident_code=row.incident_code, severity="low" if verdict == "false" else "medium", actor=actor())
    if verdict == "false" and row.incident_code and verify.incident_all_false(row.incident_code):
        inc = db.Incident.one(incident_code=row.incident_code)
        if inc and inc.status != "resolved":
            flash(t("rep.allfalse"), "error")
    return done()


@bp.route("/reports/<int:rid>/split", methods=["POST"])
@need("edit")
def report_split(rid):
    """Undo a merge: the folded report becomes its own record again."""
    row = db.session.get(db.Report, rid) or abort(404)
    restored = verify.split(row, field("code", 40), actor())
    if restored is None:
        abort(400)
    ops.event(event_type="status_change", title=f"Report {restored.report_code} split out of {row.report_code} (separate event)",
              description=restored.claim, incident_code=restored.incident_code, severity="low", actor=actor())
    return done("rep.splitdone", url_for("views.report", rid=restored.id))


@bp.route("/reports/<int:rid>/separate", methods=["POST"])
@need("edit")
def report_separate(rid):
    row = db.session.get(db.Report, rid) or abort(404)
    was = verify.separate(row, actor())
    ops.event(event_type="status_change", title=f"Report {row.report_code} is a separate event (not a duplicate of {was})",
              description=row.claim, severity="low", actor=actor())
    return done()


@bp.route("/reports/<int:rid>/verify", methods=["POST"])
@need("edit")
def report_verify(rid):
    row = db.session.get(db.Report, rid) or abort(404)
    team = field("team")
    if not db.Resource.one(name=team):
        abort(400)
    req = verify.ask("verify", team, "team", field("message", 1000) or t("ver.default", claim=row.claim, place=row.location_name or "—"),
                     actor(), report=row)
    ops.event(event_type="resource_deployed", title=f"Field check: {team} sent to verify {row.report_code}",
              description=f"ETA {int(req.eta_minutes or 0)} min · {req.distance_km} km", incident_code=row.incident_code,
              severity="medium", actor=actor())
    return done("ver.sent", url_for("views.report", rid=rid))


@bp.route("/requests", methods=["POST"])
@need("edit")
def request_new():
    kind = choice("kind", ("contact", "verify"), "contact")
    target = field("target")
    target_kind = "team" if db.Resource.one(name=target) else "organization"
    if not target or (target_kind == "organization" and not db.Organization.one(name=target)):
        return refuse("ver.badtarget")
    report = db.Report.one(report_code=field("report_code", 40)) if field("report_code", 40) else None
    incident = db.Incident.one(incident_code=field("incident_code", 40)) if field("incident_code", 40) else None
    message = field("message", 1000)
    if not message:
        return refuse("common.required")
    verify.ask(kind, target, target_kind, message, actor(), report=report, incident=incident)
    ops.event(event_type="decision", title=f"Contacted {target}", description=message,
              incident_code=(incident.incident_code if incident else (report.incident_code if report else "")), severity="low", actor=actor())
    return done("ver.contacted")


@bp.route("/requests/<int:qid>/answer", methods=["POST"])
@need("edit")
def request_answer(qid):
    req = db.session.get(db.Request, qid) or abort(404)
    if req.status != "sent":
        return refuse("common.error")
    verdict = choice("verdict", ("real", "false", ""), "")
    text = field("answer", 2000)
    if not text and not verdict:
        return refuse("common.required")
    result = verify.answer(req, text, verdict, actor())
    ops.event(event_type="status_change", title=f"Answer from {req.target}" + (f": event {result}" if result else ""),
              description=text, incident_code=req.incident_code, severity="medium", actor=actor())
    if result == "false" and req.incident_code:
        inc = db.Incident.one(incident_code=req.incident_code)
        if inc and inc.verdict == "false":
            ops.notify(title=f"False alarm: {inc.incident_code}", message=f"{req.target} found no event. {text}", severity="low",
                       incident_code=inc.incident_code)
    return done("ver.answered")


@bp.route("/requests/<int:qid>/cancel", methods=["POST"])
@need("edit")
def request_cancel(qid):
    req = db.session.get(db.Request, qid) or abort(404)
    req.status = "cancelled"
    unit = db.Resource.one(name=req.target)
    if req.kind == "verify" and unit and unit.status == "en_route" and not unit.assigned_incident_code:
        unit.status = "available"
    return done()


@bp.route("/reports", methods=["POST"])
@need("create")
def report_add():
    if ops.duplicate(request.form.get("report_code")):
        return refuse("report.duplicate")
    values = {k: field(k, 2000) for k in ("report_code", "title", "reporting_org", "claim", "description", "occurred_at",
                                         "area", "component", "service_code", "incident_code", "conflicts_with")}
    picked = request.form.get("city")
    city = next((c for c in seed.geo()["cities"] if c["code"] == picked), None)
    values.update(kind=choice("kind", verify.KINDS, "other"), lat=number("lat", 29, 34), lng=number("lng", 34, 36),
                  location_name=field("location_name"))
    if city and (values["lat"] is None or values["lng"] is None):
        values.update(lat=city["lat"], lng=city["lng"], location_name=values["location_name"] or city["en"])
    values.update(source_category=choice("source_category", REPORT_CATEGORIES, "other"),
                  severity_reported=choice("severity_reported", REPORTED, "unknown"),
                  confidence=choice("confidence", CONFIDENCE, "unverified"),
                  occurred_at_unknown=bool(request.form.get("occurred_at_unknown")),
                  clarification_needed=bool(request.form.get("clarification_needed")))
    try:
        row = ops.add_report(values, g.user)
    except ops.Refused as error:
        return refuse(error)
    if getattr(row, "merged_from", None):
        return done("rep.mergedin", url_for("views.report", rid=row.id))
    return done(target=url_for("views.report", rid=row.id))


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
    made, errors, duplicates = [], [], []
    for n, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append({"index": n, "error": "not an object"})
            continue
        values = {k: str(row.get(k) or "")[:2000] for k in allowed}
        try:
            values["lat"] = float(row["lat"]) if row.get("lat") not in (None, "") else None
            values["lng"] = float(row["lng"]) if row.get("lng") not in (None, "") else None
        except (TypeError, ValueError):
            values["lat"] = values["lng"] = None
        values["location_name"] = str(row.get("location_name") or "")[:200]
        values["kind"] = row.get("kind") if row.get("kind") in verify.KINDS else "other"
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
                rep = ops.add_report(values)
                folded = getattr(rep, "merged_from", None)
                if folded:
                    duplicates.append({"report_code": folded["report_code"], "merged_into": rep.report_code, "match": folded["note"],
                                       "added": folded["filled"]})
                else:
                    made.append(rep.report_code)
        except ops.Refused as error:
            errors.append({"index": n, "error": t(str(error))})
    if made:
        ops.event(event_type="incident_reported", title=f"{len(made)} source reports received via intake",
                  description=", ".join(made), severity="medium", actor="External intake")
    db.session.commit()
    bump()
    return jsonify(created=made, merged=duplicates, errors=errors), 201 if made or duplicates else 400


# ---------------------------------------------------------------- incidents

@bp.route("/incidents")
def incidents():
    p = ops.picture()
    a = request.args
    q = a.get("q", "").strip().lower()
    filters = {k: a.get(k, "all") for k in ("severity", "status", "category", "confidence")}
    hstate = a.get("state", "all")
    resolved = a.get("resolved") == "1" or hstate in ("handled", "false")
    rows = [i for i in p.incidents
            if (resolved or i.status != "resolved")
            and all(v == "all" or getattr(i, k) == v for k, v in filters.items())
            and (hstate == "all" or ops.state(i, p.tasks) == hstate)
            and (not q or q in f"{i.incident_code} {i.title} {i.reporting_org} {i.region} {i.location_name}".lower())]
    rows.sort(key=lambda i: -risk.score(i))
    return render_template("incidents.html", rows=rows, q=q, f=dict(filters, state=hstate), resolved=resolved, timers=ops.timers,
                           STATES=ops.STATES)


def _incident_values(existing=None):
    values = {
        "title": field("title"), "title_he": field("title_he"), "description": field("description", 4000),
        "category": choice("category", CATEGORIES, "other"), "reporting_org": field("reporting_org"),
        "source_type": choice("source_type", SOURCES, "manual"), "location_name": field("location_name"),
        "region": field("region", 60), "lat": number("lat", 29, 34, 32.08), "lng": number("lng", 34, 36, 34.78),
        "confidence": choice("confidence", CONFIDENCE, "unverified"),
        "status": choice("status", STATUSES, "reported"), "assigned_team": field("assigned_team"),
        "estimated_resolution": field("estimated_resolution", 60), "affected_services": listing("affected_services"),
        "required_capabilities": listing("required_capabilities"),
        "service_criticality": number("service_criticality"), "impact_level": number("impact_level"),
        "urgency": number("urgency"), "population_affected": number("population_affected", 0, 100_000_000),
        "immediate_danger": bool(request.form.get("immediate_danger")),
        "headers": [h for h in request.form.getlist("headers") if h in headers.ORDER] or None,
        "metrics": {k: v for k in risk.METRICS if (v := number(f"m_{k}", 1, 100)) is not None},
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
        try:
            draft = SimpleNamespace(required_capabilities=values["required_capabilities"], category=values["category"],
                                    headers=values["headers"], cleared=[])
            if headers.check_team(values["assigned_team"], draft):
                raise ops.Refused("hdr.nomatch")
            row = ops.save_incident(values, actor=g.user)
        except ops.Refused as error:
            return refuse(error)
        score = risk.compute(row)
        ops.event(event_type="incident_reported", title=f"Incident reported: {row.title}",
                  description=f"{row.incident_code} · risk {score['score']} · {row.status}",
                  incident_code=row.incident_code, severity=row.severity, actor=actor())
        return done(target=url_for("views.incident", code=row.incident_code))
    return render_template("incidentform.html", p=p, i=None, sources=SOURCES, METRICS=risk.METRICS,
                           guess=risk.estimate({"category": "other", "service_criticality": 70, "impact_level": 60, "urgency": 60, "population_affected": 50000}))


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
        recovery=ops.progress(i, scenario), reason=None if ok else reason, clockfmt=ops.clock, tm=ops.timers(i),
        hopen=headers.open_(i), hdone=headers.cleared(i), teams=headers.names(i.assigned_team), workers=ops.workers(i),
        near=verify.nearest(i.lat, i.lng, 4), asks=[x for x in db.Request.all("-sent_at") if x.incident_code == code],
        parties=sorted({o.name for o in p.organizations}), allteams=[u.name for u in p.resources],
        eligible=[r for r in p.resources if headers.matches(r, i) and timing.in_reach(r, i)], covers=lambda name: headers.matches(db.Resource.one(name=name), i) if db.Resource.one(name=name) else [],
        dones=sorted(db.Completion.all(incident_code=code), key=lambda d: d.finished_at or "", reverse=True),
        hm=hemel.for_incident(i),
        plans=_plans(i, p), upper=timing.upper(i, [db.Resource.one(name=n) for n in ops.workers(i)]),
        helpx=crews.help_for(i) if i.status != "resolved" and i.lat is not None else None,
        rname=lambda c: regions.name(regions.get(c), session.get("lang", "en")) if regions.get(c) else (c or "—"),
        past=archive.similar(i),
    )


def _plans(i, p):
    """Response-time breakdown for the teams on the event (live state) and the best fitting free teams."""
    runs = {x.team: x for x in db.Timing.all(incident_code=i.incident_code) if x.state in ("en_route", "on_site")}
    names = ops.workers(i)
    rows = []
    for unit in [db.Resource.one(name=n) for n in names]:
        if unit is None or any(x["unit"].name == unit.name for x in rows) or i.lat is None:
            continue
        e = timing.estimate(unit, i.lat, i.lng, headers.matches(unit, i) or None)
        run = runs.get(unit.name)
        rows.append({"unit": unit, "e": e, "run": run, "on": unit.name in names})
    return [x for x in rows if x["on"]]  # free teams are offered by the "send a team" panel (own city first, then neighbours)


@bp.route("/incidents/<code>/data")
def incident_data(code):
    """How this event is saved: its row in the incidents table and every row in other tables that points to it."""
    i = db.Incident.one(incident_code=code) or abort(404)
    return render_template("data.html", i=i, rec=store.record(i))


@bp.route("/incidents/<code>/data.json")
def incident_json(code):
    i = db.Incident.one(incident_code=code) or abort(404)
    out = jsonify(store.export(i))
    out.headers["Content-Disposition"] = f'attachment; filename="{code}.json"'
    return out


@bp.route("/dispatch", methods=["GET", "POST"])
def dispatchview():
    """Autonomous dispatch: the queue (most critical event first), the team chosen for each need, and the on/off switch."""
    if request.method == "POST":
        if not can("assign"):
            abort(403)
        if request.form.get("mode") in ("on", "off"):
            dispatch.switch(request.form["mode"] == "on")
            if request.form["mode"] == "on":
                dispatch.run()  # first pass right away
            return done("dsp.auto_on" if request.form["mode"] == "on" else "dsp.auto_off", url_for("views.dispatchview"))
        only = {int(x) for x in request.form.getlist("row") if x.isdigit()} or None
        sent = dispatch.apply(dispatch.plan(), actor(), only)
        if sent:
            flash(t("dsp.sent", n=sent), "ok")
            return done(None, url_for("views.dispatchview"))
        return done("dsp.none", url_for("views.dispatchview"), "error")
    engine()
    result = dispatch.plan()
    return render_template("dispatch.html", rows=result["rows"], waiting=result["waiting"], why=dispatch.why, on=dispatch.enabled(),
                           queue=dispatch.queue(), free=len(dispatch.pool()), REACH=timing.REACH,
                           recent=[e for e in db.Event.all("-occurred_at") if e.actor == dispatch.ACTOR][:8])


@bp.route("/history")
def history():
    """Historical archive: past events in Israel with filters and time-to-resolve statistics."""
    rows = db.PastEvent.all("-occurred_at")
    f = {k: request.args.get(k, "") for k in ("kind", "city", "severity", "year", "q")}
    if f["kind"]:
        rows = [r for r in rows if r.kind == f["kind"]]
    if f["city"]:
        rows = [r for r in rows if r.city == f["city"]]
    if f["severity"]:
        rows = [r for r in rows if r.severity == f["severity"]]
    if f["year"].isdigit():
        rows = [r for r in rows if r.year == int(f["year"])]
    if f["q"]:
        q = f["q"].lower()
        rows = [r for r in rows if q in f"{r.title} {r.title_he} {r.cause} {r.city_name} {r.code}".lower()]
    every = db.PastEvent.all()
    page = max(1, int(request.args.get("page", "1"))) if request.args.get("page", "1").isdigit() else 1
    pages = max(1, -(-len(rows) // 100))
    page = min(page, pages)
    return render_template("history.html", rows=rows, shown=rows[(page - 1) * 100:page * 100], page=page, pages=pages, f=f, st=archive.stats(rows), kindname=archive.label,
                           kinds=sorted({r.kind for r in every}), cities=sorted({(r.city, r.city_name) for r in every}, key=lambda x: x[1]),
                           years=sorted({r.year for r in every}, reverse=True), levels=list(reversed(risk.LEVELS)))


@bp.route("/history.json")
def history_json():
    out = jsonify([r.data() for r in db.PastEvent.all("occurred_at")])
    out.headers["Content-Disposition"] = 'attachment; filename="archive.json"'
    return out


@bp.route("/history/<code>")
def past_event(code):
    r = db.PastEvent.one(code=code) or abort(404)
    same = [x for x in db.PastEvent.all("-occurred_at") if x.kind == r.kind and x.id != r.id][:8]
    return render_template("past.html", r=r, same=same, kindname=archive.label, st=archive.summary([r] + same))


@bp.route("/data")
def data_overview():
    """The database at a glance: each table, its columns and how it links to an event."""
    return render_template("tables.html", tables=store.overview(), events=db.Incident.all("-id"))


@bp.route("/incidents/<code>/edit", methods=["GET", "POST"])
@need("edit")
def incident_edit(code):
    i = db.Incident.one(incident_code=code) or abort(404)
    if request.method == "POST":
        values = _incident_values(i)
        if not values["title"]:
            return refuse("common.required")
        try:
            if headers.check_team(values["assigned_team"], i, i.assigned_team):
                raise ops.Refused("hdr.nomatch")
            ops.save_incident(values, i)
        except ops.Refused as error:
            return refuse(error)
        ops.event(event_type="status_change", title=f"Incident updated: {i.title}",
                  description=f"{i.incident_code} · risk {i.risk_score} · {i.status}", incident_code=i.incident_code,
                  severity=i.severity, actor=actor())
        return done(target=url_for("views.incident", code=code))
    return render_template("incidentform.html", p=ops.picture(), i=i, sources=SOURCES, METRICS=risk.METRICS, guess=risk.estimate(i))


@bp.route("/incidents/<code>/act", methods=["POST"])
@need("edit")
def incident_act(code):
    i = db.Incident.one(incident_code=code) or abort(404)
    status = choice("status", STATUSES, i.status)
    team = ", ".join(n for raw in request.form.getlist("assigned_team") for n in headers.names(raw))
    if team != (i.assigned_team or "") and not can("assign"):
        abort(403)
    if headers.check_team(team, i, i.assigned_team):
        return refuse("hdr.nomatch")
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
    try:
        ops.save_incident(patch, i)
    except ops.Refused as error:
        return refuse(error)
    ops.event(event_type="status_change", title=f"Status → {status}", description=i.title, incident_code=code,
              severity=i.severity, actor=actor())
    return done()


@bp.route("/incidents/<code>/resolve", methods=["POST"])
@need("edit")
def incident_resolve(code):
    i = db.Incident.one(incident_code=code) or abort(404)
    try:
        ops.resolve(i, actor())
    except ops.Refused as error:
        return refuse(error)
    return done()


@bp.route("/incidents/<code>/verify", methods=["POST"])
@need("edit")
def incident_verify(code):
    i = db.Incident.one(incident_code=code) or abort(404)
    team = field("team")
    if not db.Resource.one(name=team):
        abort(400)
    req = verify.ask("verify", team, "team", field("message", 1000) or t("ver.default", claim=i.title, place=i.location_name or "—"),
                     actor(), incident=i)
    ops.event(event_type="resource_deployed", title=f"Field check: {team} sent to verify {code}",
              description=f"ETA {int(req.eta_minutes or 0)} min · {req.distance_km} km", incident_code=code, severity="medium", actor=actor())
    return done("ver.sent")


@bp.route("/incidents/<code>/dismiss", methods=["POST"])
@need("approve")
def incident_dismiss(code):
    i = db.Incident.one(incident_code=code) or abort(404)
    reason = field("reason", 500)
    if not reason:
        return refuse("rep.reasonneeded")
    verify.dismiss(i, reason, actor())
    ops.track(i)
    ops.event(event_type="incident_resolved", title=f"False alarm: {code} closed", description=reason, incident_code=code,
              severity="low", actor=actor())
    return done("ver.dismissed")


@bp.route("/incidents/<code>/confirm", methods=["POST"])
@need("approve")
def incident_confirm(code):
    i = db.Incident.one(incident_code=code) or abort(404)
    verify.confirm(i, actor(), field("reason", 500))
    ops.event(event_type="status_change", title=f"{code} confirmed as a real event", description=i.title, incident_code=code,
              severity="medium", actor=actor())
    return done()


@bp.route("/field")
def fieldview():
    """Teams in the field: counts per type and per city, live map, and which teams are at each event."""
    p = ops.picture()
    lang = session.get("lang", "en")
    rows = crews.snapshot()
    kinds, cities = crews.counts(rows)
    m = mapdata(p, layers={"incidents", "teams"})
    names = {r["code"]: regions.name(r, lang) for r in regions.all_()}
    places = {i.incident_code: i for i in p.incidents}
    return render_template("field.html", m=m, rows=rows, kinds=kinds, cities=cities, spots=crews.spots(rows), names=names, demo=timing.demo(), pace=timing.DEMO,
                           places=places, live=geodata(m, True), neighbours={c: [names[r["code"]] for r in crews.neighbours(c)] for c in names})


@bp.route("/field/pace", methods=["POST"])
@need("assign")
def field_pace():
    on = timing.set_demo(request.form.get("mode") == "on")
    return done("fld.demo_on" if on else "fld.demo_off", url_for("views.fieldview"))


@bp.route("/incidents/<code>/send", methods=["POST"])
@need("assign")
def incident_send(code):
    """Send a free team; from another city it goes as a loan (the neighbouring city lends it)."""
    i = db.Incident.one(incident_code=code) or abort(404)
    unit = db.Resource.one(name=request.form.get("team", "").strip()) or abort(400)
    if unit.status != "available":
        return refuse("fld.busy")
    try:
        home, there = crews.lend(unit, i, actor())
    except ops.Refused as error:
        return refuse(error)
    return done("fld.lent" if home != there else "fld.sent", url_for("views.incident", code=code))


@bp.route("/done")
def completions():
    """Handled / not handled across all events, plus every completion report (team and event)."""
    p = ops.picture()
    a = request.args
    kind = a.get("kind", "all")
    q = a.get("q", "").strip().lower()
    states = {i.incident_code: ops.state(i, p.tasks) for i in p.incidents}
    counts = {s: sum(1 for v in states.values() if v == s) for s in ops.STATES}
    waiting = sorted((i for i in p.incidents if states[i.incident_code] in ("unhandled", "handling")),
                     key=lambda i: (states[i.incident_code] != "unhandled", -risk.score(i)))
    rows = [d for d in db.Completion.all() if (kind == "all" or d.kind == kind)
            and (not q or q in f"{d.code} {d.incident_code} {d.incident_title} {d.team} {d.organization}".lower())]
    rows.sort(key=lambda d: d.finished_at or "", reverse=True)
    return render_template("done.html", counts=counts, waiting=waiting, states=states, rows=rows, kind=kind, q=q,
                           teams=len(p.resources), free=len([u for u in p.resources if u.status == "available" and not u.assigned_incident_code]),
                           timers=ops.timers, total=len(p.incidents))


@bp.route("/incidents/<code>/finish", methods=["POST"])
@need("edit")
def incident_finish(code):
    """A team reports it finished: the headers it covers are removed from the problem."""
    i = db.Incident.one(incident_code=code) or abort(404)
    team = field("team")
    if team not in ops.workers(i):
        abort(400)
    gone, closed = ops.finish(i, team, actor(), field("note", 1000))
    if not gone:
        return refuse("hdr.nothing")
    return done("hdr.closed" if closed else "hdr.removed")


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


def geodata(m, big=False, focus=None):
    """Marker data for the live map (Leaflet). Text only — the browser builds the DOM with textContent."""
    lang = session.get("lang", "en")
    geo = seed.geo()
    return {
        "big": big, "lang": lang, "outline": [list(pt) for pt in links.OUTLINE],
        "focus": {"bounds": regions.bounds(focus), "polygon": focus["polygon"]} if focus else None,
        "cities": [{"name": c["he"] if lang == "he" else c["en"], "lat": c["lat"], "lng": c["lng"]} for c in geo["cities"]],
        "incidents": [{
            "code": x["i"].incident_code, "title": (x["i"].title_he if lang == "he" and x["i"].title_he else x["i"].title),
            "severity": x["i"].severity, "sevlabel": t(f"sev.{x['i'].severity}"), "status": t(f"stat.{x['i'].status}"),
            "score": x["score"], "place": x["i"].location_name or x["i"].region or "", "team": x["i"].assigned_team or t("common.unassigned"),
            "lat": x["i"].lat, "lng": x["i"].lng, "sim": bool(x["i"].is_simulated),
        } for x in m["incidents"]],
        "assets": [{
            "name": (x["a"].name_he if lang == "he" and x["a"].name_he else x["a"].name), "category": x["a"].category or "",
            "catlabel": geo["category_label"].get(x["a"].category or "", {}).get(lang, x["a"].type or ""),
            "status": geo["status_label"].get(x["a"].status, {}).get(lang, x["a"].status), "statuscode": x["a"].status,
            "city": (x["a"].city_he if lang == "he" and x["a"].city_he else (x["a"].city or "").replace("_", " ")),
            "lat": x["a"].lat, "lng": x["a"].lng, "sim": bool(x["a"].is_simulated),
        } for x in m["assets"]],
        "units": _liveunits(m["units"]),
        "text": {"risk": t("common.risk_score"), "team": t("common.team"), "status": t("common.status"),
                 "simulated": t("map.simulated_asset"), "active": t("map.active_markers"), "legend": t("map.legend"),
                 "infra": t("map.infrastructure"), "teams": t("map.teams"), "home": t("fld.home"),
                 "sev": {s: t(f"sev.{s}") for s in SEVERITIES}},
    }


def _liveunits(rows):
    """Teams at their live position, with the leg they are on so the map keeps them moving."""
    runs = db.Timing.all()
    out = []
    for x in rows:
        u = x["r"]
        p = crews.position(u, runs)
        out.append({"name": u.name, "status": u.status, "state": p["state"], "statuslabel": t(f"fld.{p['state']}"),
                    "lat": p["lat"], "lng": p["lng"], "leg": p["leg"], "incident": p["incident"], "org": u.organization,
                    "lent": bool(u.lent_to), "kind": u.type})
    return out


@bp.route("/map", endpoint="map")
def atlas():
    p = ops.picture()
    a = request.args
    layers = set(a.getlist("layer")) if "layer" in a else {"incidents", "infrastructure"}
    geo = seed.geo()
    kinds = set(a.getlist("kind")) if "kind" in a else set(geo["asset_categories"])
    data = mapdata(p, layers, a.get("severity", "all"), a.get("status", "all"), a.get("category", "all"), a.get("q", "").lower(), kinds)
    return render_template("map.html", p=p, m=data, layers=layers, kinds=kinds, geo=geo, a=a, live=geodata(data, True))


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
        result = expert.answer(p, question, session.get("lang", "en"), sim.scenario())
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
                           decided=[r for r in p.recommendations if r.status != "pending"][:6], questions=QUESTIONS,
                           kb=expert.scenarios(), learned=db.Lesson.all("-id")[:8], nlessons=len(db.Lesson.all()),
                           examples=expert.examples(session.get("lang", "en")))


@bp.route("/assistant/teach", methods=["POST"])
@need("create")
def teach():
    """Staff teach the expert a lesson; it is quoted in later answers about that scenario."""
    body = field("body", 2000)
    if len(body) < 5:
        return refuse("common.required")
    key = request.form.get("scenario", "")
    s = expert.scenario(key)
    expert.teach(key if s else "", (s["categories"][0] if s and s["categories"] else ""), field("title", 300), body, actor())
    return done("ai.taught", url_for("views.assistant"))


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


def taskmap(p):
    """Open headers per problem and headers per team, so the task form can filter teams live."""
    return {
        "incidents": {i.incident_code: headers.open_(i) for i in p.incidents},
        "labels": {h: f"{headers.ICON.get(h, '')} {t('hdr.' + h)}" for h in headers.ORDER},
        "text": {"pick": t("hdr.pick"), "none": t("hdr.noeligible"), "fits": t("hdr.fits"), "closed": t("hdr.allclear"),
                 "far": t("tm.far"), "min": t("common.minutes"), "busy": t("res.busyelse")},
        # minutes to the scene; -1 = working another event (cannot join until released)
        "reach": {i.incident_code: {u.name: (0 if u.assigned_incident_code == i.incident_code else -1 if u.assigned_incident_code else timing.reach(u, i))
                                    for u in p.resources}
                  for i in p.incidents if i.status != "resolved"},
        "limit": timing.REACH,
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
    p = ops.picture()
    return render_template("task.html", p=p, task=None, unit=None, teamstate=None, teamreach=None, statuses=TASK_STATUSES, preset=request.args.get("incident", ""),
                           tmap=taskmap(p), theads=headers.team)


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
    from . import field as crews
    inc = db.Incident.one(incident_code=row.incident_code) if row.incident_code else None
    teamstate = crews.position(unit) if unit else None
    return render_template("task.html", p=p, task=row, statuses=TASK_STATUSES, preset="", unit=unit, teamstate=teamstate,
                           teamreach=timing.reach(unit, inc) if unit and inc else None,
                           want=request.args.get("status"), load=ops.workload(row.assigned_team, row.id),
                           cap=ops.capacity(unit) if unit else None, tmap=taskmap(p), theads=headers.team)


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

@bp.route("/teams")
def teams_alias():
    return redirect(url_for("views.resources"))


@bp.route("/resources")
def resources():
    p = ops.picture()
    return render_template("resources.html", p=p, short=rules.shortages(p), live=rules.active(p.incidents),
                           fits=lambda u, i: bool(headers.matches(u, i)) and timing.in_reach(u, i), reach=timing.reach, REACH=timing.REACH, theads=headers.team,
                           jobs={u.name: [x for x in p.tasks if x.assigned_team == u.name and x.status in rules.ACTIVE_TASK] for u in p.resources},
                           companies=[c.name for c in db.Company.all("name")], runs={x.team: x for x in db.Timing.all() if x.state in ("en_route", "on_site")},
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
    timing.company(values["organization"])
    return done()


@bp.route("/resources/<int:rid>", methods=["POST"])
@need("edit")
def resource_edit(rid):
    row = db.session.get(db.Resource, rid) or abort(404)
    values = _resource_values()
    if not values["name"]:
        return refuse("common.required")
    row.update(**values)
    timing.company(values["organization"])
    return done(target=url_for("views.resources"))


@bp.route("/resources/<int:rid>/delete", methods=["POST"])
@need("approve")
def resource_delete(rid):
    """Removes a unit. Refused while it is deployed or still holds open tasks; history keeps its name."""
    unit = db.session.get(db.Resource, rid) or abort(404)
    busy = [x for x in db.Task.all() if x.assigned_team == unit.name and x.status in rules.ACTIVE_TASK]
    if unit.assigned_incident_code or busy:
        return refuse("res.inuse", url_for("views.resources"))
    name = unit.name
    db.session.delete(unit)
    ops.event(event_type="resource_deployed", title=f"Resource removed: {name}",
              description=f"{unit.type} · {unit.organization or '—'}", severity="low", actor=actor())
    return done("res.deleted", url_for("views.resources"))


@bp.route("/resources/<int:rid>/deploy", methods=["POST"])
@need("assign")
def resource_deploy(rid):
    unit = db.session.get(db.Resource, rid) or abort(404)
    target = db.Incident.one(incident_code=field("incident_code", 40)) or abort(400)
    try:
        ops.deploy(unit, target, actor())
    except ops.Refused as error:
        return refuse(error)
    return done()


@bp.route("/resources/<int:rid>/arrive", methods=["POST"])
@need("assign")
def resource_arrive(rid):
    """The team reports it reached the scene: actual arrival time is recorded."""
    unit = db.session.get(db.Resource, rid) or abort(404)
    try:
        ops.arrive(unit, actor())
    except ops.Refused as error:
        return refuse(error)
    return done("tm.arrived", request.form.get("back") or url_for("views.resources"))


@bp.route("/companies")
def companies():
    """Managing companies: routine time per task type, readiness, learned averages and the timing history."""
    timing.ensure_all()
    rows = db.Company.all("name")
    units = db.Resource.all("name")
    history = sorted(db.Timing.all(), key=lambda x: x.deployed_at or "", reverse=True)
    return render_template("companies.html", rows=rows, units=units, history=history, ROUTINE=timing.ROUTINE,
                           routine=timing.routine, baseline=timing.baseline, jam=timing.traffic(),
                           types=lambda c, mine: [h for h in headers.ORDER if h in (c.routine or {}) or h in (c.learned or {})
                                                  or any(h in headers.team(u) for u in mine)])


@bp.route("/companies/<int:cid>", methods=["POST"])
@need("edit")
def company_edit(cid):
    row = db.session.get(db.Company, cid) or abort(404)
    values = {"readiness_minutes": number("readiness_minutes", 0, 1440) or 0, "contact": field("contact")}
    plan = dict(row.routine or {})
    for h in headers.ORDER:
        value = number(f"r_{h}", 1, 10000)
        if value is not None:
            plan[h] = value
        elif f"r_{h}" in request.form:
            plan.pop(h, None)
    row.update(**values, routine=plan)
    timing.learn(row)  # learned averages use the baseline as one sample
    return done(target=url_for("views.companies"))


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
        speeds=sim.SPEEDS, delay=sim.delay(scenario) if scenario else sim.BASE,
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
        current.speed = number("speed", 0.5, max(sim.SPEEDS), 1)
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
    ops.summarize_all()
    db.session.commit()
    bump()
    flash(t("set.seeded") if count else f"{t('common.total')}: {len(db.Incident.all())}")
    return redirect(url_for("views.settings"))
