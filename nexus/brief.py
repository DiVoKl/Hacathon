"""Commander brief: forecast, continuity ranking, executive summary and the 7 operational questions.

Everything is derived from the live records (incidents, services, dependencies,
tasks, resources, recommendations). Nothing is invented; when data is missing
the text says so.
"""

from datetime import datetime, timedelta, timezone

from . import ops, risk, rules

RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}
WORSE = {"operational": 0, "at_risk": 1, "degraded": 2, "unavailable": 3}
DOWN = ("degraded", "unavailable")
CALM = ("contained", "resolved", "awaiting_verification")

W = {
    "en": {
        "top3": "{n} most critical incidents right now: {list}.",
        "top0": "No active incidents right now.",
        "svc": "{n} services expected to be impacted within the next hour: {list}.",
        "svc1": "1 service expected to be impacted within the next hour: {list}.",
        "svc0": "No further service impact expected within the hour.",
        "tasks": "{n} critical/high-priority tasks not yet assigned to a handler: {list}.",
        "tasks0": "Every critical and high-priority task has a handler.",
        "dep": "depends on {dep} ({status})",
        "hit": "{code} is still escalating",
        "escalate": "{code} ({title}) is likely to escalate — escalation probability {p}%.",
        "loose": "{code} is critical and still has no response team.",
        "cascade": "{svc} is expected to degrade: {why}.",
        "recover": "{code} is expected to finish recovery by {at}.",
        "due": "Task {code} \"{title}\" is due at {at}.",
        "overdue": "Task {code} \"{title}\" is overdue since {at}.",
        "quiet": "No change is expected in the next 30 minutes based on the current records.",
        "q1": "Are the events related?", "q2": "What is the most severe incident?", "q3": "Which service must keep running?",
        "q4": "What resources are available?", "q5": "Who is handling what?", "q6": "What is expected in 30 minutes?",
        "q7": "What needs a commander decision now?",
        "a1": "{n} relationships ({c} confirmed). Strongest: {a} ↔ {b} ({p}%, {v}).", "a1none": "No relationships detected yet.",
        "a2": "{code} — {title} (risk {score}).", "a3": "{name} — criticality {crit}, {deps} services depend on it, now {status}.",
        "a4": "{n} of {total} units available: {list}.", "a5": "{a} of {n} active incidents have a team; unassigned: {list}.",
        "a5all": "All {n} active incidents have a team.", "a7": "{n} decisions pending. First: {title}.",
        "a7none": "No pending decisions.", "a7loose": "{n} critical incidents need a team assigned.",
        "keep": "Protect {name} first: {why}.", "keepwhy": "criticality {crit}, {deps} dependent services",
        "missing": "{code} — {title}: source unverified.", "noteam": "{code} — no assigned response team.",
        "conflict": "Report {code} conflicts with {other}.", "deploy": "Deploy {unit} to {code} ({caps}).",
        "nofree": "{code} needs {caps}, but no matching unit is available — request external support.",
        "decide": "{title} — confidence {c}%.", "none": "None.",
    },
    "he": {
        "top3": "{n} האירועים הקריטיים ביותר כעת: {list}.", "top0": "אין אירועים פעילים כעת.",
        "svc": "{n} שירותים צפויים להיפגע בשעה הקרובה: {list}.",
        "svc1": "שירות אחד צפוי להיפגע בשעה הקרובה: {list}.", "svc0": "לא צפויה פגיעה נוספת בשירותים בשעה הקרובה.",
        "tasks": "{n} משימות בעדיפות קריטית/גבוהה טרם שויכו לגורם מטפל: {list}.", "tasks0": "לכל המשימות הקריטיות והגבוהות יש גורם מטפל.",
        "dep": "תלוי ב-{dep} ({status})", "hit": "{code} עדיין מסלים",
        "escalate": "{code} ({title}) צפוי להסלים — הסתברות הסלמה {p}%.", "loose": "{code} קריטי ועדיין ללא צוות מטפל.",
        "cascade": "{svc} צפוי להידרדר: {why}.", "recover": "{code} צפוי לסיים התאוששות עד {at}.",
        "due": "משימה {code} \"{title}\" אמורה להסתיים ב-{at}.", "overdue": "משימה {code} \"{title}\" באיחור מאז {at}.",
        "quiet": "על סמך הרשומות הנוכחיות לא צפוי שינוי ב-30 הדקות הקרובות.",
        "q1": "האם האירועים קשורים?", "q2": "מה האירוע החמור ביותר?", "q3": "איזה שירות חייב להמשיך לפעול?",
        "q4": "אילו משאבים זמינים?", "q5": "מי מטפל במה?", "q6": "מה צפוי לקרות בעוד חצי שעה?",
        "q7": "מה צריך להביא להחלטת מנהל האירוע?",
        "a1": "{n} קשרים ({c} מאושרים). החזק ביותר: {a} ↔ {b} ({p}%, {v}).", "a1none": "טרם זוהו קשרים.",
        "a2": "{code} — {title} (סיכון {score}).", "a3": "{name} — קריטיות {crit}, {deps} שירותים תלויים בו, כעת {status}.",
        "a4": "{n} מתוך {total} יחידות זמינות: {list}.", "a5": "ל-{a} מתוך {n} אירועים פעילים יש צוות; ללא צוות: {list}.",
        "a5all": "לכל {n} האירועים הפעילים יש צוות.", "a7": "{n} החלטות ממתינות. הראשונה: {title}.",
        "a7none": "אין החלטות ממתינות.", "a7loose": "{n} אירועים קריטיים ממתינים לשיוך צוות.",
        "keep": "יש להגן קודם על {name}: {why}.", "keepwhy": "קריטיות {crit}, {deps} שירותים תלויים",
        "missing": "{code} — {title}: המקור לא מאומת.", "noteam": "{code} — ללא צוות מטפל.",
        "conflict": "דיווח {code} סותר את {other}.", "deploy": "לפרוס את {unit} לאירוע {code} ({caps}).",
        "nofree": "{code} דורש {caps}, אך אין יחידה מתאימה זמינה — יש לבקש סיוע חיצוני.",
        "decide": "{title} — ודאות {c}%.", "none": "אין.",
    },
}


def _w(lang):
    return W.get(lang, W["en"])


def _time(value):
    if not value:
        return None
    try:
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)


def _hhmm(stamp):
    return stamp.astimezone().strftime("%H:%M")


def _status(status, lang):
    from .lang import TEXT

    return TEXT.get(lang, TEXT["en"]).get(f"svcstat.{status}") or status


def _name(service, lang):
    return service.name_he if lang == "he" and service.name_he else service.name


def overdue(task, now=None):
    due = _time(task.due_at)
    return bool(due and task.status in rules.ACTIVE_TASK and due < (now or datetime.now(timezone.utc)))


def task_order(tasks):
    """Priority first, then the earliest deadline, then the oldest."""
    far = datetime.max.replace(tzinfo=timezone.utc)
    return sorted(tasks, key=lambda x: (RANK.get(x.priority, 4), _time(x.due_at) or far, x.id or 0))


# ---------------------------------------------------------------- continuity

def continuity(p):
    """Services ranked by how much must keep running: criticality plus what depends on them."""
    live = rules.active(p.incidents)
    out = []
    for s in p.services:
        dependents = [d for d in p.dependencies if d.depends_on_service_code == s.code]
        weight = (s.criticality or 0) + sum(6 if d.dependency_type == "hard" else 2 for d in dependents)
        out.append({
            "service": s, "weight": weight, "dependents": [d.service_code for d in dependents],
            "incidents": [i.incident_code for i in live if s.code in (i.affected_services or [])],
        })
    return sorted(out, key=lambda x: -x["weight"])


# ---------------------------------------------------------------- forecast

def impacted(p, lang="en"):
    """Services still working that are expected to degrade within the hour, with the reason."""
    L = _w(lang)
    bycode = {s.code: s for s in p.services}
    live = rules.active(p.incidents)
    out = []
    for s in p.services:
        if s.status in DOWN:
            continue
        reasons = []
        for d in p.dependencies:
            dep = bycode.get(d.depends_on_service_code)
            if d.service_code == s.code and dep and dep.status in DOWN and d.dependency_type == "hard":
                reasons.append(L["dep"].format(dep=_name(dep, lang), status=_status(dep.status, lang)))
        for i in live:
            if s.code in (i.affected_services or []) and i.status not in CALM and (
                    i.severity == "critical" or (i.escalation_probability or 0) >= 70):
                reasons.append(L["hit"].format(code=i.incident_code))
        if reasons:
            out.append({"service": s, "why": "; ".join(reasons[:2])})
    return out


def next30(p, scenario=None, lang="en"):
    """What the records say is likely in the next 30 minutes, most urgent first."""
    L = _w(lang)
    now = datetime.now(timezone.utc)
    soon = now + timedelta(minutes=30)
    items = []
    for i in rules.ranked(p.incidents):
        if i.status in CALM:
            continue
        if i.severity == "critical" and not i.assigned_team:
            items.append(("critical", L["loose"].format(code=i.incident_code)))
        elif i.severity != "critical" and (i.escalation_probability or 0) >= 75:
            items.append(("high", L["escalate"].format(code=i.incident_code, title=i.title, p=int(i.escalation_probability))))
    for x in impacted(p, lang):
        items.append(("high", L["cascade"].format(svc=_name(x["service"], lang), why=x["why"])))
    for i in p.incidents:
        if i.recovery_status == "active":
            left = ops.progress(i, scenario)["remaining"]
            if left <= 30 * 60 * 1000:
                items.append(("ok", L["recover"].format(code=i.incident_code, at=_hhmm(now + timedelta(milliseconds=left)))))
    for x in task_order(p.tasks):
        due = _time(x.due_at)
        if not due or x.status not in rules.ACTIVE_TASK:
            continue
        if due < now:
            items.append(("high", L["overdue"].format(code=x.task_code, title=x.title, at=_hhmm(due))))
        elif due <= soon:
            items.append(("medium", L["due"].format(code=x.task_code, title=x.title, at=_hhmm(due))))
    return items or [("ok", L["quiet"])]


# ---------------------------------------------------------------- executive summary

def loose_tasks(p):
    return [x for x in task_order(p.tasks) if x.status in rules.ACTIVE_TASK and not x.assigned_team and x.priority in ("critical", "high")]


def summary(p, lang="en"):
    """The three headline lines: top critical, predicted service impact, unassigned critical work."""
    L = _w(lang)
    top = rules.ranked(p.incidents)[:3]
    svc = impacted(p, lang)
    loose = loose_tasks(p)
    return [
        {"kind": "critical", "icon": "⚠", "href": "/incidents",
         "text": L["top3"].format(n=len(top), list=", ".join(f"{i.incident_code} ({risk.score(i)})" for i in top)) if top else L["top0"]},
        {"kind": "high" if svc else "ok", "icon": "⌁", "href": "/command#continuity",
         "text": L["svc1" if len(svc) == 1 else "svc"].format(n=len(svc), list=", ".join(_name(x["service"], lang) for x in svc)) if svc else L["svc0"]},
        {"kind": "high" if loose else "ok", "icon": "☑", "href": "/tasks",
         "text": L["tasks"].format(n=len(loose), list=", ".join(x.task_code or x.title for x in loose[:4])) if loose else L["tasks0"]},
    ]


# ---------------------------------------------------------------- the 7 questions

def questions(p, scenario=None, lang="en"):
    L = _w(lang)
    live = rules.active(p.incidents)
    order = rules.ranked(p.incidents)
    rels = sorted([r for r in p.relationships if r.verification != "rejected"],
                  key=lambda r: (r.verification != "confirmed", -(r.confidence or 0)))
    free = [r for r in p.resources if r.status == "available"]
    loose = [i for i in live if not i.assigned_team]
    pending = [r for r in p.recommendations if r.status == "pending"]
    keep = continuity(p)
    crit_loose = [i for i in loose if i.severity == "critical"]

    a1 = (L["a1"].format(n=len(rels), c=len([r for r in rels if r.verification == "confirmed"]), a=rels[0].source_incident_id,
                         b=rels[0].target_incident_id, p=int(rels[0].confidence or 0), v=rels[0].verification) if rels else L["a1none"])
    a2 = L["a2"].format(code=order[0].incident_code, title=order[0].title, score=risk.score(order[0])) if order else L["top0"]
    a3 = (L["a3"].format(name=_name(keep[0]["service"], lang), crit=int(keep[0]["service"].criticality or 0),
                         deps=len(keep[0]["dependents"]), status=_status(keep[0]["service"].status, lang)) if keep else L["none"])
    a4 = L["a4"].format(n=len(free), total=len(p.resources), list=", ".join(r.name for r in free[:3]) or L["none"])
    a5 = (L["a5"].format(a=len(live) - len(loose), n=len(live), list=", ".join(i.incident_code for i in loose))
          if loose else L["a5all"].format(n=len(live)))
    a6 = next30(p, scenario, lang)[0][1]
    a7 = L["a7"].format(n=len(pending), title=pending[0].title) if pending else L["a7none"]
    if crit_loose:
        a7 += " " + L["a7loose"].format(n=len(crit_loose))
    links = ["/correlation", "/incidents", "/command#continuity", "/resources", "/tasks", "/command#forecast", "/assistant"]
    answers = [a1, a2, a3, a4, a5, a6, a7]
    return [{"q": L[f"q{n + 1}"], "a": answers[n], "href": links[n]} for n in range(7)]


# ---------------------------------------------------------------- assistant intents

KEYWORDS = {
    1: ("most critical", "most severe", "worst", "highest risk", "חמור", "קריטי ביותר"),
    2: ("connected", "related", "correlat", "linked", "קשור", "קשורים"),
    3: ("remain operational", "must", "keep running", "which service", "חייב", "חייבים"),
    4: ("deploy", "teams", "resources", "available", "units", "לפרוס", "צוותים", "משאבים"),
    5: ("30 min", "next", "forecast", "expect", "happen", "predict", "צפוי", "הקרובות", "חצי שעה"),
    6: ("missing", "unknown", "unverified", "information", "חסר", "מאומת"),
    7: ("decision", "approve", "immediate", "החלטה", "החלטות"),
    8: ("continuity", "maintain", "keep operating", "רציפות"),
}


def intent(question):
    from .lang import TEXT

    text = (question or "").strip().lower()
    for n in range(1, 9):
        if any(text == (TEXT[code].get(f"ai.q{n}") or "").strip().lower() for code in TEXT):
            return n
    for n in (5, 8, 2, 6, 7, 4, 3, 1):  # most specific first
        if any(k in text for k in KEYWORDS[n]):
            return n
    return 0


def answer(p, question, lang="en", scenario=None):
    """A question-specific assessment; falls back to the general picture."""
    L = _w(lang)
    base = rules.answer(p, question, lang)
    n = intent(question)
    live = rules.active(p.incidents)
    order = rules.ranked(p.incidents)
    lines, points = [], []

    if n == 1:
        lines = [rules.T[lang if lang in rules.T else "en"]["top"].format(code=order[0].incident_code, title=order[0].title, score=risk.score(order[0]))] if order else [L["top0"]]
        points = [f"{i.incident_code} — {i.title} (risk {risk.score(i)}, {i.severity})" for i in order[:3]]
    elif n == 2:
        rels = sorted([r for r in p.relationships if r.verification != "rejected"], key=lambda r: -(r.confidence or 0))
        lines = [questions(p, scenario, lang)[0]["a"]]
        points = [f"{r.source_incident_id} ↔ {r.target_incident_id} — {int(r.confidence or 0)}% · {r.verification} · {r.evidence}" for r in rels[:5]]
    elif n in (3, 8):
        keep = continuity(p)[:4]
        lines = [L["keep"].format(name=_name(keep[0]["service"], lang),
                                  why=L["keepwhy"].format(crit=int(keep[0]["service"].criticality or 0), deps=len(keep[0]["dependents"])))] if keep else [L["none"]]
        points = [L["a3"].format(name=_name(k["service"], lang), crit=int(k["service"].criticality or 0), deps=len(k["dependents"]), status=_status(k["service"].status, lang)) for k in keep]
        if n == 8:
            points += [f"{x['service'].name}: {x['why']}" for x in impacted(p, lang)]
    elif n == 4:
        for i in order[:4]:
            need = i.required_capabilities or []
            match = rules.suited(i, p.resources, 1)
            if match:
                points.append(L["deploy"].format(unit=match[0].name, code=i.incident_code, caps=", ".join(need) or "—"))
            elif not i.assigned_team:
                points.append(L["nofree"].format(code=i.incident_code, caps=", ".join(need) or "—"))
        lines = [questions(p, scenario, lang)[3]["a"]]
    elif n == 5:
        items = next30(p, scenario, lang)
        lines = [items[0][1]]
        points = [x[1] for x in items[1:8]]
    elif n == 6:
        points = [L["missing"].format(code=i.incident_code, title=i.title) for i in live if i.confidence == "unverified"]
        points += [L["noteam"].format(code=i.incident_code) for i in live if not i.assigned_team]
        points += [L["conflict"].format(code=r.report_code, other=r.conflicts_with) for r in p.reports if r.conflicts_with and r.clarification_needed]
        lines = [f"{len(points)} open information gaps." if lang != "he" else f"{len(points)} פערי מידע פתוחים."]
    elif n == 7:
        pending = [r for r in p.recommendations if r.status == "pending"]
        lines = [questions(p, scenario, lang)[6]["a"]]
        points = [L["decide"].format(title=r.title, c=int(r.confidence or 0)) for r in pending[:5]]

    if n:
        base["assessment"] = " ".join(lines)
        base["priorities"] = points or base["priorities"]
        base["intent"] = n
    return base
