"""The crisis expert: answers free-form questions in English or Hebrew, free and local (no paid model).

Three sources of knowledge:
  1. a scenario knowledge base (data/knowledge.json): how to handle a flood, a missile impact, a sewage failure…
  2. lessons it learns over time: one from every handled event (what happened, who handled it, how long),
     plus anything staff teach it
  3. the live picture: incidents, teams, their positions and timing estimates

A question is read for the things it names (incident code, team, company, city, scenario) and for what it
asks (where, status, who to send, how long, upper bound, how to handle). Anything else falls back to the
general situation answers.
"""

import json
import re
from difflib import SequenceMatcher
from pathlib import Path

from . import db, headers, regions, risk, timing
from .db import now

FILE = Path(__file__).parent / "data" / "knowledge.json"
_kb = {}

ASKS = {
    "where": ("where", "location", "located", "position", "איפה", "היכן", "מיקום", "נמצא"),
    "send": ("who should", "who to send", "send", "which team", "what team", "who can", "dispatch", "borrow", "מי ל", "את מי", "לשלוח", "איזה צוות", "מי יכול", "לשגר"),
    "upper": ("upper", "no later", "latest", "at most", "worst case", "max time", "maximum time", "longest", "לכל המאוחר", "מקסימום", "הכי ארוך", "גבול עליון"),
    "time": ("how long", "when", "eta", "arrive", "time", "finish", "minutes", "כמה זמן", "מתי", "יגיע", "זמן", "דקות", "יסיים"),
    "handle": ("how to", "how do", "what to do", "what should", "handle", "playbook", "steps", "procedure", "what do we do", "איך", "מה לעשות", "מה עושים", "טיפול", "נוהל", "שלבים"),
    "status": ("status", "state", "what is", "what's", "how is", "tell me", "about", "מצב", "סטטוס", "מה עם", "ספר", "מה המצב"),
    "why": ("why", "reason", "explain", "how come", "למה", "מדוע", "הסבר"),
    "near": ("closest", "nearest", "near", "קרוב", "הכי קרוב"),
}

# topic words for questions that name no single thing ("which teams are free?", "what tasks are overdue?")
TOPIC = {
    "tasks": ("task", "tasks", "operation", "משימה", "משימות"),
    "reports": ("report", "reports", "דיווח", "דיווחים"),
    "teams": ("team", "teams", "unit", "units", "crew", "צוות", "צוותים", "יחידות", "יחידה"),
    "events": ("event", "events", "incident", "incidents", "problem", "אירוע", "אירועים", "תקלה", "תקלות"),
    "services": ("service", "services", "שירות", "שירותים"),
    "hemel": ("hemel", "bases", "city base", "command base", "command team", "duty officer", "commander", 'חמ"ל', "חמל", "מפקד"),
    "sim": ("simulation", "scenario running", "exercise", "סימולציה", "תרגיל"),
    "learn": ("learn", "lesson", "experience", "past ", "before", "למדנו", "לקח", "ניסיון"),
    "timeline": ("last hour", "what happened", "recent", "latest", "timeline", "so far", "lately", "updates", "בשעה האחרונה", "מה קרה", "לאחרונה", "עדכונים", "ציר הזמן"),
}
FILTERS = {
    "free": ("available", "free", "idle", "פנוי", "פנויים", "זמין", "זמינים"),
    "busy": ("busy", "deployed", "working", "out", "בשטח", "עסוק", "בעבודה"),
    "overdue": ("overdue", "late", "behind", "באיחור", "מאחר"),
    "blocked": ("blocked", "stuck", "חסום", "חסומות", "תקוע"),
    "open": ("open", "active", "current", "now", "פתוח", "פתוחות", "פתוחים", "פעיל", "פעילים"),
    "unhandled": ("not handled", "unhandled", "nobody", "no one", "untouched", "need a team", "needs a team", "without a team", "no team",
                  "לא טופל", "לא מטופל", "אף אחד", "צריכים צוות", "בלי צוות", "ללא צוות"),
    "unverified": ("not verified", "unverified", "pending", "unconfirmed", "לא אומת", "לא מאומת", "ממתין"),
    "false": ("false", "fake", "שווא", "כוזב"),
    "merged": ("duplicate", "merged", "כפול", "מוזג"),
    "down": ("down", "degraded", "outage", "failing", "at risk", "broken", "מושבת", "פגוע", "לא עובד", "בסיכון"),
    "closed": ("closed", "resolved", "handled", "done", "נסגר", "טופל", "טופלו"),
    "count": ("how many", "number of", "count", "כמה", "מספר"),
}
KINDS = {
    "medical": ("medical", "ambulance", "mda", "רפואי", "מד\"א", "מדא", "אמבולנס"),
    "cyber": ("cyber", "סייבר"),
    "security": ("security", "police", "ביטחון", "משטרה", "אבטחה"),
    "communications": ("communication", "telecom", "comms", "תקשורת"),
    "network": ("network", "רשת"),
    "electricity": ("power", "electric", "חשמל"),
    "water": ("water", "מים"),
    "infrastructure": ("infrastructure", "repair", "תשתית", "תשתיות"),
    "emergency": ("rescue", "fire", "emergency", "חילוץ", "כיבוי", "חירום"),
    "municipal": ("municipal", "city crew", "עירוני", "עירייה"),
    "logistics": ("logistic", "vehicle", "לוגיסטיקה", "רכב"),
}
LEVELWORDS = {"critical": ("critical", "קריטי"), "severe": ("severe", "חמור"), "high": ("high", "גבוה")}


def kb():
    if not _kb:
        _kb.update(json.loads(FILE.read_text(encoding="utf-8")))
    return _kb


def scenarios():
    return kb()["scenarios"]


def scenario(key):
    return next((s for s in scenarios() if s["key"] == key), None)


def for_category(category):
    return next((s for s in scenarios() if category in s["categories"]), None)


# ---------------------------------------------------------------- reading the question

def _norm(text):
    return re.sub(r"\s+", " ", (text or "").lower().replace("״", '"').replace("׳", "'")).strip()


def _hit(text, w):
    """English words must start at a word boundary ("out" is not in "about"); Hebrew words may carry a prefix letter."""
    if w.isascii():
        return re.search(r"(?<![a-z0-9])" + re.escape(w), text) is not None
    return w in text


def _has(text, words):
    return any(_hit(text, w) for w in words)


def find_incident(text):
    m = re.search(r"inc[-\s]?(\d{4})[-\s]?(\d{2,4})", text) or re.search(r"\b(0\d{3})\b", text)
    rows = db.Incident.all()
    if m:
        tail = m.group(m.lastindex)
        hit = next((i for i in rows if i.incident_code.lower().endswith(tail.lower())), None)
        if hit:
            return hit
    for i in rows:  # by title words ("the Haifa electrical load")
        title = _norm(i.title)
        if len(title) > 8 and title[:25] in text:
            return i
    return None


def _code(text, prefix):
    """Full codes (TSK-2026-003) or short ones (tsk 3, task 3)."""
    m = re.search(rf"{prefix}[-\s]?\d{{4}}[-\s]?(\d{{1,4}})", text) or re.search(rf"\b{prefix}\w*\s*#?(\d{{1,4}})\b", text)
    return int(m.group(1)) if m else None


def _tail(code):
    m = re.search(r"(\d+)$", code or "")
    return int(m.group(1)) if m else None


def find_task(text):
    n = _code(text, "tsk") or _code(text, "task")
    return next((t for t in db.Task.all() if _tail(t.task_code) == n), None) if n else None


def find_report(text):
    n = _code(text, "rpt")
    return next((r for r in db.Report.all() if _tail(r.report_code) == n), None) if n else None


def _pick(text, table):
    """Keys whose words occur in the text, in the order they first appear."""
    hits = []
    for k, words in table.items():
        at = [text.find(w) for w in words if _hit(text, w)]
        if at:
            hits.append((min(at), k))
    return [k for _, k in sorted(hits)]


def find_team(text):
    best, score = None, 0.0
    for u in db.Resource.all():
        name = _norm(u.name)
        if name in text:
            return u
        words = [w for w in re.split(r"[\s—\-]+", name) if len(w) > 2]
        hits = sum(1 for w in words if w in text)
        ratio = hits / max(1, len(words))
        digits = re.findall(r"\d+", name)
        if digits and not any(re.search(rf"\b{d}\b", text) for d in digits):
            ratio *= 0.5  # "unit 2" vs "unit 4"
        if ratio > score:
            best, score = u, ratio
    return best if score >= 0.67 else None


def find_company(text):
    for c in db.Company.all():
        if len(c.name) > 2 and _norm(c.name) in text:
            return c
    return None


def find_city(text):
    for r in regions.all_():
        if r["en"].lower() in text or r["he"] in text:
            return r
    return None


def find_scenario(text):
    best, hits = None, 0
    for s in scenarios():
        n = sum(1 for w in s["words"] if _hit(text, _norm(w)))
        if n > hits:
            best, hits = s, n
    return best


def asks(text):
    return [k for k, words in ASKS.items() if _has(text, words)]


# ---------------------------------------------------------------- lessons (learning)

def learn_event(summary_row, incident):
    """Every closed event becomes a lesson: what it was, who handled it, how long it took."""
    if db.Lesson.one(incident_code=incident.incident_code, source="event", title=summary_row.code):
        return None
    s = for_category(incident.category)
    teams = [x["team"] for x in summary_row.teams or []]
    hours = round((summary_row.life_ms or 0) / 3_600_000, 1)
    if summary_row.outcome == "false":
        body = f"{incident.title}: closed as a false alarm ({summary_row.note or 'no reason given'}). Check the source before sending teams."
    else:
        body = (f"{incident.title} ({incident.location_name or incident.region or '—'}): handled in {hours} h by "
                f"{', '.join(teams) or 'the recovery engine'}; headers {', '.join(summary_row.headers or []) or '—'}; "
                f"first response after {round((summary_row.wait_ms or 0) / 60000)} min." + (f" Note: {summary_row.note}" if summary_row.note else ""))
    return db.Lesson.add(scenario=s["key"] if s else "", category=incident.category, source="event", title=summary_row.code,
                         body=body, incident_code=incident.incident_code, minutes=round((summary_row.life_ms or 0) / 60000),
                         teams=teams, by="Learned from event", is_simulated=incident.is_simulated)


def teach(scenario_key, category, title, body, who):
    return db.Lesson.add(scenario=scenario_key or "", category=category or "", source="staff", title=title[:300] or body[:60],
                         body=body, by=who)


def lessons(scenario_key=None, category=None, limit=4):
    rows = [x for x in db.Lesson.all() if (scenario_key and x.scenario == scenario_key) or (category and x.category == category)]
    rows.sort(key=lambda x: (x.source != "staff", -(x.id or 0)))
    return rows[:limit]


def averages(scenario_key=None, category=None):
    done = [x.minutes for x in lessons(scenario_key, category, 999) if x.source == "event" and x.minutes]
    return (round(sum(done) / len(done)), len(done)) if done else (None, 0)


# ---------------------------------------------------------------- answers

def _l(lang, en, he):
    return he if lang == "he" else en


def hhmm(stamp):
    """A stored UTC moment as local date + time."""
    if not stamp:
        return "—"
    from .timing import _local
    return _local(stamp).strftime("%d/%m %H:%M")


def heads(hs, lang):
    return ", ".join(tr("hdr." + h, lang) for h in hs) if hs else "—"


def n_(count, one, many):
    return one if count == 1 else many


def tr(key, lang):
    """Label from the app's translations (works outside a request)."""
    from .lang import TEXT
    return TEXT.get(lang, {}).get(key) or TEXT["en"].get(key) or key.split(".")[-1]


def _mins(m, lang):
    if m is None:
        return "—"
    h, rest = divmod(max(0, int(round(float(m)))), 60)
    if lang == "he":
        return f"{h} שע׳ {rest} דק׳" if h else f"{rest} דק׳"
    return f"{h}h {rest}m" if h else f"{rest}m"


def _upper(incident, lang):
    """Longest outer circle among the teams on the event; without teams, the fastest fitting team per open header."""
    from . import field, ops
    on = [db.Resource.one(name=n) for n in ops.workers(incident)]
    on = [u for u in on if u is not None and u.lat is not None]
    rows = []
    for u in on:
        e = timing.estimate(u, incident.lat, incident.lng, headers.matches(u, incident) or None)
        rows.append((u.name, e))
    covered = {h for u in on for h in headers.matches(u, incident)}
    for h in headers.open_(incident):
        if h in covered:
            continue
        options = [x for x in field.help_for(incident, 20)["rows"] if h in x["e"]["headers"]]
        if options:
            best = min(options, key=lambda x: x["e"]["outer"])
            rows.append((best["unit"].name + _l(lang, " (to send)", " (לשליחה)"), best["e"]))
            covered.update(best["e"]["headers"])
    if not rows:
        return None, []
    top = max(rows, key=lambda r: r[1]["outer"])
    return top, rows


def about_incident(i, wants, lang, p):
    from . import field, ops
    st = ops.state(i)
    r = risk.compute(i)
    lines, points = [], []
    head = _l(lang, f"{i.incident_code} — {i.title}: {tr('hs.' + st, lang).lower()} · severity {tr('sev.' + i.severity, lang).lower()} ({r['score']}/100) · status {tr('stat.' + i.status, lang).lower()}.",
              f"{i.incident_code} — {i.title_he or i.title}: {tr('hs.' + st, lang)} · חומרה {tr('sev.' + i.severity, lang)} ({r['score']}/100) · סטטוס {tr('stat.' + i.status, lang)}.")
    lines.append(head)
    opened = headers.open_(i)
    workers = ops.workers(i)
    if "send" in wants and i.status != "resolved":
        h = field.help_for(i)
        city = regions.get(h["region"])
        if h["rows"]:
            lines.append(_l(lang, f"Send ({'from ' + (city['en'] if city else '?') if h['local'] else 'no free team in ' + (city['en'] if city else 'the city') + ' — from the neighbouring cities'}):",
                            f"לשלוח ({'מ' + (city['he'] if city else '?') if h['local'] else 'אין צוות פנוי ב' + (city['he'] if city else 'עיר') + ' — מהערים השכנות'}):"))
            for x in h["rows"][:3]:
                c = regions.get(x["city"])
                points.append(_l(lang, f"{x['unit'].name} ({x['e']['company']}, {c['en'] if c else ''}) — on site in {_mins(x['e']['arrival'], lang)}, outer circle {_mins(x['e']['outer'], lang)}, covers {', '.join(x['e']['headers'])}",
                                 f"{x['unit'].name} ({x['e']['company']}, {c['he'] if c else ''}) — בשטח בעוד {_mins(x['e']['arrival'], lang)}, מעגל חיצוני {_mins(x['e']['outer'], lang)}"))
        else:
            lines.append(_l(lang, f"No free team that fits its open headers can be on site within {timing.REACH} minutes, here or in the neighbouring cities.",
                            f"אין צוות פנוי שמתאים לכותרות הפתוחות ויכול להגיע בתוך {timing.REACH} דקות, לא כאן ולא בערים השכנות."))
    if "why" in wants:
        top = sorted(r["breakdown"], key=lambda b: -b["raw"])[:3]
        lines.append(_l(lang, f"The score is the average of 10 metrics; the highest: " + ", ".join(f"{tr('mx.' + b['key'], lang)} {int(b['raw'])}" for b in top) + ".",
                        "הציון הוא ממוצע של 10 מדדים; הגבוהים: " + ", ".join(f"{tr('mx.' + b['key'], lang)} {int(b['raw'])}" for b in top) + "."))
        points += [f"{tr('mx.' + b['key'], lang)}: {int(b['raw'])}{'' if b['entered'] else ' *'}" for b in r["breakdown"]]
    if "near" in wants and i.lat is not None:
        rows = sorted(((u, timing.reach(u, i)) for u in db.Resource.all() if headers.matches(u, i) and u.lat is not None),
                      key=lambda x: x[1] if x[1] is not None else 9999)[:5]
        lines.append(_l(lang, f"Closest fitting teams (a team may join only within {timing.REACH} min):", f"הצוותים המתאימים הקרובים (מותר להצטרף רק בתוך {timing.REACH} דק׳):"))
        points += [f"{u.name} — {_mins(m, lang)} · {tr('resstat.' + u.status, lang)}" + ("" if m is not None and m <= timing.REACH else _l(lang, " · too far", " · רחוק מדי"))
                   for u, m in rows]
    if "upper" in wants or "time" in wants:
        top, rows = _upper(i, lang)
        if top:
            lines.append(_l(lang, f"Upper bound: handled no later than {_mins(top[1]['outer'], lang)} (longest outer circle: {top[0]}).",
                            f"גבול עליון: יטופל לכל המאוחר בתוך {_mins(top[1]['outer'], lang)} (המעגל החיצוני הארוך: {top[0]})."))
            points += [_l(lang, f"{n}: readiness {e['readiness']}′ + travel {e['travel']}′ + traffic {e['traffic']}′ + execution {e['work']}′ + return {e['return']}′ = {_mins(e['outer'], lang)} (inner {_mins(e['inner'], lang)})",
                          f"{n}: כוננות {e['readiness']}′ + נסיעה {e['travel']}′ + תנועה {e['traffic']}′ + ביצוע {e['work']}′ + חזרה {e['return']}′ = {_mins(e['outer'], lang)}") for n, e in rows]
        else:
            lines.append(_l(lang, "No team can be timed for it yet.", "אין עדיין צוות שאפשר לתזמן."))
    if not wants or "status" in wants or "where" in wants:
        lines.append(_l(lang, f"Open headers: {heads(opened, lang) if opened else 'none'} · teams: {', '.join(workers) or 'none'} · {i.location_name or i.region or ''}.",
                        f"כותרות פתוחות: {heads(opened, lang) if opened else 'אין'} · צוותים: {', '.join(workers) or 'אין'} · {i.location_name or i.region or ''}."))
    s = for_category(i.category)
    if "handle" in wants and s:
        lines.append(_l(lang, f"Playbook: {s['en']}.", f"נוהל: {s['he']}."))
        points += [s["first"][lang if lang == "he" else "en"]] + s["steps"][lang if lang == "he" else "en"]
    return lines, points, s


def about_team(u, wants, lang):
    from . import field
    pos = field.position(u)
    comp = timing.company(u.organization)
    city = regions.get(regions.of(u.lat, u.lng))
    here = regions.get(regions.of(pos["lat"], pos["lng"]))
    state = {"base": _l(lang, "at its base", "בבסיס"), "ready": _l(lang, "getting ready", "בהתארגנות"),
             "en_route": _l(lang, "on the way", "בדרך"), "on_site": _l(lang, "on site", "בשטח"),
             "returning": _l(lang, "driving back", "בדרך חזרה"), "off": _l(lang, "unavailable", "לא זמין")}[pos["state"]]
    lines = [_l(lang, f"{u.name} ({comp.name}, home {city['en'] if city else '—'}) is {state}" + (f" — {pos['incident']}" if pos["incident"] else "") + f", near {here['en'] if here else '—'} ({pos['lat']:.3f}, {pos['lng']:.3f}).",
                f"{u.name} ({comp.name}, בסיס {city['he'] if city else '—'}) {state}" + (f" — {pos['incident']}" if pos["incident"] else "") + f", ליד {here['he'] if here else '—'}.")]
    points = []
    run = next((x for x in db.Timing.all() if x.team == u.name and x.state in ("en_route", "on_site")), None)
    if run is not None:
        from .lang import clock
        if run.state == "en_route":
            points.append(_l(lang, f"Expected on site at {clock(run.deployed_at, (run.est_readiness or 0) + (run.est_travel or 0))}; outer circle {_mins(run.est_outer, lang)}.",
                             f"צפוי בשטח ב-{clock(run.deployed_at, (run.est_readiness or 0) + (run.est_travel or 0))}; מעגל חיצוני {_mins(run.est_outer, lang)}."))
        else:
            points.append(_l(lang, f"On site since {clock(run.arrived_at)}; execution estimate {_mins(run.est_work, lang)}.",
                             f"בשטח מאז {clock(run.arrived_at)}; הערכת ביצוע {_mins(run.est_work, lang)}."))
    hs = headers.team(u)
    points.append(_l(lang, f"Covers: {heads(hs, lang)} · readiness {int(timing.readiness(u))}′ · routine: " + ", ".join(f"{tr('hdr.' + h, lang)} {round(timing.routine(comp, h))}′" for h in hs),
                     f"מכסה: {heads(hs, lang)} · כוננות {int(timing.readiness(u))}′ · שגרה: " + ", ".join(f"{tr('hdr.' + h, lang)} {round(timing.routine(comp, h))}′" for h in hs)))
    if comp.arrival and comp.arrival.get("n"):
        points.append(_l(lang, f"{comp.name} arrives on average in {comp.arrival['avg']}′ (×{comp.arrival['factor']} of the estimate, {comp.arrival['n']} jobs).",
                         f"{comp.name} מגיעה בממוצע תוך {comp.arrival['avg']}′ ({comp.arrival['n']} עבודות)."))
    return lines, points


def about_scenario(s, lang, city=None):
    key = "he" if lang == "he" else "en"
    avg, n = averages(s["key"])
    lines = [_l(lang, f"{s['en']}: first — {s['first']['en']}", f"{s['he']}: קודם כול — {s['first']['he']}")]
    points = list(s["steps"][key])
    points.append(_l(lang, f"Dangers: {'; '.join(s['dangers']['en'])}", f"סכנות: {'; '.join(s['dangers']['he'])}"))
    points.append(_l(lang, f"Teams: {', '.join(s['headers'])} · partners: {', '.join(s['partners'])}", f"צוותים: {', '.join(s['headers'])} · שותפים: {', '.join(s['partners'])}"))
    points.append(_l(lang, f"Typical time: {_mins(s['minutes'], lang)}" + (f"; our events took {_mins(avg, lang)} on average ({n})" if n else ""),
                     f"זמן טיפוסי: {_mins(s['minutes'], lang)}" + (f"; אצלנו בממוצע {_mins(avg, lang)} ({n})" if n else "")))
    if city:
        free = [u for u in db.Resource.all() if u.status == "available" and regions.of(u.lat, u.lng) == city["code"]
                and set(headers.team(u)) & set(s["headers"])]
        points.append(_l(lang, f"Free fitting teams in {city['en']}: {', '.join(u.name for u in free) or 'none — ask the neighbouring cities'}",
                         f"צוותים פנויים מתאימים ב{city['he']}: {', '.join(u.name for u in free) or 'אין — לבקש מהערים השכנות'}"))
    return lines, points


def about_task(t, lang):
    from .brief import overdue
    late = overdue(t)
    lines = [_l(lang, f"{t.task_code} — {t.title}: {tr('taskstat.' + t.status, lang).lower()}" + (", OVERDUE" if late else "") + f" · priority {tr('sev.' + (t.priority or 'high'), lang).lower()} · {t.completion or 0:.0f}% done.",
                f"{t.task_code} — {t.title}: {tr('taskstat.' + t.status, lang)}" + (" · באיחור" if late else "") + f" · עדיפות {tr('sev.' + (t.priority or 'high'), lang)} · {t.completion or 0:.0f}% הושלם.")]
    points = [_l(lang, f"Event: {t.incident_code or '—'} · team: {t.assigned_team or 'unassigned'} · due: {hhmm(t.due_at)}",
                 f"אירוע: {t.incident_code or '—'} · צוות: {t.assigned_team or 'לא שובץ'} · יעד: {hhmm(t.due_at)}")]
    if t.blocker and t.status == "blocked":
        points.append(_l(lang, f"Blocked: {t.blocker}", f"חסום: {t.blocker}"))
    if t.outcome:
        points.append(_l(lang, f"Outcome: {t.outcome}", f"תוצאה: {t.outcome}"))
    points += [h for h in (t.status_history or [])[-3:]]
    return lines, points


def about_report(r, lang):
    v = {"real": _l(lang, "confirmed real", "אומת כאמיתי"), "false": _l(lang, "false report", "דיווח שווא"), "pending": _l(lang, "not verified yet", "טרם אומת")}.get(r.verdict or "pending", r.verdict)
    lines = [_l(lang, f"{r.report_code} from {r.reporting_org}: \"{r.claim}\" — {v}.", f"{r.report_code} מ{r.reporting_org}: \"{r.claim}\" — {v}.")]
    points = [_l(lang, f"Type: {r.kind or '—'} · place: {r.location_name or '—'} · linked event: {r.incident_code or 'none'} · received {hhmm(r.received_at)}",
                 f"סוג: {r.kind or '—'} · מקום: {r.location_name or '—'} · אירוע מקושר: {r.incident_code or 'אין'}")]
    if r.merged:
        points.append(_l(lang, f"Reported {len(r.merged) + 1} times (merged: {', '.join(m['report_code'] for m in r.merged)})",
                         f"דווח {len(r.merged) + 1} פעמים (מוזגו: {', '.join(m['report_code'] for m in r.merged)})"))
    if r.conflicts_with:
        points.append(_l(lang, f"Conflicts with {r.conflicts_with}", f"סותר את {r.conflicts_with}"))
    if r.verdict_reason:
        points.append(r.verdict_reason)
    return lines, points


def _incline(i, lang, tasks=None):
    from . import ops
    return (f"{i.incident_code} — {i.title_he if lang == 'he' and i.title_he else i.title} · {tr('sev.' + i.severity, lang)} {risk.score(i)}"
            f" · {tr('hs.' + ops.state(i, tasks), lang)} · {i.assigned_team or _l(lang, 'no team', 'אין צוות')}")


def topics(text, wants, lang, p, city):
    """Questions about a kind of thing rather than one record. Returns (lines, points) or None."""
    from . import ops, hemel, sim
    if _has(text, ("most critical", "most severe", "most urgent", "worst", "highest risk", "top priority", "biggest", "הכי קריטי", "החמור ביותר", "הכי חמור", "הכי דחוף")):
        return None  # "the most critical" = the ranked overall picture
    from .brief import overdue
    topic = _pick(text, TOPIC)
    flt = _pick(text, FILTERS)
    kinds = _pick(text, KINDS)
    levels = _pick(text, LEVELWORDS)
    where = city["code"] if city else None
    cname = (city["he"] if lang == "he" else city["en"]) if city else ""
    inside = lambda x: where is None or (x.lat is not None and regions.of(x.lat, x.lng) == where)
    if not topic and (levels or "unhandled" in flt) and not kinds:
        topic = ["events"]
    if not topic and ("free" in flt or "busy" in flt):
        topic = ["teams"]
    if not topic:
        return None
    if "timeline" in topic and "learn" not in topic:
        return timeline(lang, p, city, inside)
    if "events" in topic and "unhandled" in flt:
        topic = ["events"]  # "which events need a team" is about events
    t0 = topic[0]
    if "hemel" in topic:
        t0 = "hemel"
    if "learn" in topic:
        return None  # lessons: answered with the scenario they belong to
    if t0 == "events":
        rows = [i for i in p.incidents if inside(i)]
        rows = [i for i in rows if i.status == "resolved"] if "closed" in flt and "unhandled" not in flt else [i for i in rows if i.status != "resolved"]
        if "unhandled" in flt:
            rows = [i for i in rows if ops.state(i, p.tasks) == "unhandled"]
        if levels:
            rows = [i for i in rows if i.severity in levels]
        if kinds:
            rows = [i for i in rows if set(headers.open_(i)) & set(kinds)]
        rows.sort(key=lambda i: -risk.score(i))
        kindword = "not handled" if "unhandled" in flt else "closed" if "closed" in flt else "open"
        what = _l(lang, f"{kindword} {n_(len(rows), 'event', 'events')}", {"not handled": "אירועים שלא טופלו", "closed": "אירועים שנסגרו", "open": "אירועים פתוחים"}[kindword])
        if not rows and kindword == "not handled":
            return [_l(lang, "Every open event" + (f" in {cname}" if city else "") + " has a team working on it.", "לכל אירוע פתוח" + (f" ב{cname}" if city else "") + " יש צוות שמטפל בו.")], []
        lines = [_l(lang, f"{len(rows)} {what}" + (f" in {cname}" if city else "") + (f" ({', '.join(tr('sev.' + x, lang).lower() for x in levels)})" if levels else "") + ".",
                    f"{len(rows)} {what}" + (f" ב{cname}" if city else "") + ".")]
        return lines, [_incline(i, lang, p.tasks) for i in rows[:10]]
    if t0 == "teams":
        rows = [u for u in p.resources if inside(u)]
        if "free" in flt:
            rows = [u for u in rows if u.status == "available"]
        elif "busy" in flt:
            rows = [u for u in rows if u.status not in ("available", "unavailable")]
        if kinds:
            rows = [u for u in rows if set(headers.team(u)) & set(kinds)]
        from . import field
        label = _l(lang, ("free " if "free" in flt else "busy " if "busy" in flt else "") + (", ".join(kinds) + " " if kinds else "") + n_(len(rows), "team", "teams"),
                   "צוותים" + (" פנויים" if "free" in flt else " עסוקים" if "busy" in flt else "") + (f" ({heads(kinds, lang)})" if kinds else ""))
        lines = [_l(lang, f"{len(rows)} {label}" + (f" in {cname}" if city else "") + f" (of {len(p.resources)}).", f"{len(rows)} {label}" + (f" ב{cname}" if city else "") + f" (מתוך {len(p.resources)}).")]
        pts = []
        for u in rows[:12]:
            pos = field.position(u)
            home = regions.get(regions.of(u.lat, u.lng))
            pts.append(f"{u.name} ({u.organization}) — {tr('fld.' + pos['state'], lang)}" + (f" → {pos['incident']}" if pos["incident"] else "")
                       + f" · {home['he' if lang == 'he' else 'en'] if home else ''} · {heads(headers.team(u), lang)}")
        return lines, pts
    if t0 == "tasks":
        rows = [t for t in p.tasks if where is None or (db.Incident.one(incident_code=t.incident_code) and inside(db.Incident.one(incident_code=t.incident_code)))]
        if "overdue" in flt:
            rows = [t for t in rows if overdue(t)]
            what = _l(lang, n_(len(rows), "overdue task", "overdue tasks"), "משימות באיחור")
        elif "blocked" in flt:
            rows = [t for t in rows if t.status == "blocked"]
            what = _l(lang, n_(len(rows), "blocked task", "blocked tasks"), "משימות חסומות")
        elif "closed" in flt:
            rows = [t for t in rows if t.status == "completed"]
            what = _l(lang, n_(len(rows), "completed task", "completed tasks"), "משימות שהושלמו")
        else:
            rows = [t for t in rows if t.status in ("new", "assigned", "in_progress", "blocked")]
            what = _l(lang, n_(len(rows), "open task", "open tasks"), "משימות פתוחות")
        return ([f"{len(rows)} {what}" + (_l(lang, f" in {cname}", f" ב{cname}") if city else "") + "."],
                [f"{t.task_code} — {t.title} · {tr('taskstat.' + t.status, lang)} · {t.assigned_team or _l(lang, 'unassigned', 'לא שובץ')}"
                 + (f" · {t.incident_code}" if t.incident_code else "") + (_l(lang, " · OVERDUE", " · באיחור") if overdue(t) else "") for t in rows[:12]])
    if t0 == "reports":
        rows = [r for r in p.reports if inside(r)]
        if "false" in flt:
            rows, what = [r for r in rows if r.verdict == "false"], _l(lang, "false reports", "דיווחי שווא")
        elif "merged" in flt:
            rows, what = [r for r in rows if r.merged or r.duplicate_of], _l(lang, "reports with merged duplicates", "דיווחים עם כפולים שמוזגו")
        elif "unverified" in flt:
            rows, what = [r for r in rows if (r.verdict or "pending") == "pending" and not r.duplicate_of], _l(lang, "reports not verified yet", "דיווחים שטרם אומתו")
        else:
            what = _l(lang, "source reports", "דיווחי מקור")
        return ([f"{len(rows)} {what}" + (_l(lang, f" in {cname}", f" ב{cname}") if city else "") + "."],
                [f"{r.report_code} — {r.reporting_org}: {r.claim[:90]} · {r.verdict or 'pending'}" for r in rows[:12]])
    if t0 == "services":
        rows = [s for s in p.services if s.status != "operational"] if ("down" in flt or "open" in flt or not flt) else p.services
        return ([_l(lang, f"{len(rows)} of {len(p.services)} services are not fully operational.", f"{len(rows)} מתוך {len(p.services)} שירותים לא תקינים במלואם.")],
                [f"{s.name_he if lang == 'he' and s.name_he else s.name} — {_svc(s.status, lang)} · {_l(lang, 'criticality', 'קריטיות')} {int(s.criticality or 0)}" for s in sorted(rows, key=lambda s: -(s.criticality or 0))])
    if t0 == "hemel":
        hemel.ensure_all()
        if city:
            h = hemel.of(where)
            sub = ops.picture(where)
            due = hemel.overdue(h, sub)
            return ([_l(lang, f"{h.name}: commander {h.commander}, deputy {h.deputy or '—'}, ☎ {h.phone}, shift {h.shift}, {'on duty' if h.on_duty else 'off duty'}.",
                        f"חמ״ל {cname}: מפקד {h.commander}, סגן {h.deputy or '—'}, ☎ {h.phone}, משמרת {h.shift}, {'בתורנות' if h.on_duty else 'לא פעיל'}.")],
                    [_l(lang, f"Crew: {', '.join(h.members or []) or '—'}", f"צוות: {', '.join(h.members or []) or '—'}"),
                     _l(lang, f"{len(rules_active(sub))} open events · last report {hhmm(h.last_report_at) if h.last_report_at else 'never'}" + (" · REPORT DUE" if due else ""),
                        f"{len(rules_active(sub))} אירועים פתוחים · דיווח אחרון {hhmm(h.last_report_at) if h.last_report_at else 'אף פעם'}" + (" · נדרש דיווח" if due else ""))])
        rows = [h for h in db.Hemel.all() if hemel.overdue(h, ops.picture(h.region))]
        return ([_l(lang, f"{len(db.Hemel.all())} city bases; {len(rows)} owe a report.", f"{len(db.Hemel.all())} חמ״לים עירוניים; {len(rows)} צריכים לדווח.")],
                [f"{h.name} — {h.commander} · ☎ {h.phone}" for h in rows])
    if t0 == "sim":
        cur = sim.scenario()
        if cur is None or cur.status in ("idle", None, ""):
            return [_l(lang, "The simulation is not running.", "הסימולציה לא פועלת.")], []
        live = [i for i in p.incidents if i.is_simulated and i.status != "resolved"]
        return ([_l(lang, f"Simulation \"{cur.name}\" is {cur.status}: step {int(cur.tick or 0)}, clock {sim.clock(cur)}, {len(live)} simulated events open.",
                    f"הסימולציה \"{cur.name}\" במצב {cur.status}: שלב {int(cur.tick or 0)}, שעון {sim.clock(cur)}, {len(live)} אירועים מדומים פתוחים.")],
                [_incline(i, lang, p.tasks) for i in live[:8]])
    return None


def _svc(status, lang):
    from .brief import _status
    return _status(status, lang)


def timeline(lang, p, city, inside):
    """What happened in the last hour (from the crisis timeline)."""
    from .timing import minutes
    from .db import now as _now
    stamp = _now()
    codes = {i.incident_code for i in p.incidents if inside(i)} if city else None
    rows = [x for x in p.timeline if (minutes(x.occurred_at, stamp) or 9999) <= 60 and (codes is None or x.incident_code in codes)]
    rows.sort(key=lambda x: x.occurred_at or "", reverse=True)
    name = (city["he"] if lang == "he" else city["en"]) if city else ""
    if not rows:
        return [_l(lang, "Nothing was logged in the last hour" + (f" in {name}" if city else "") + ".", "לא נרשם דבר בשעה האחרונה" + (f" ב{name}" if city else "") + ".")], []
    return ([_l(lang, f"{len(rows)} {n_(len(rows), 'update', 'updates')} in the last hour" + (f" in {name}" if city else "") + ":", f"{len(rows)} עדכונים בשעה האחרונה" + (f" ב{name}" if city else "") + ":")],
            [f"{hhmm(x.occurred_at)[-5:]} · {x.title}" + (f" ({x.incident_code})" if x.incident_code else "") for x in rows[:10]])


def rules_active(p):
    from .rules import active
    return active(p.incidents)


def about_city(city, lang, p):
    from . import ops, hemel
    sub = ops.picture(city["code"])
    live = sorted(rules_active(sub), key=lambda i: -risk.score(i))
    name = city["he"] if lang == "he" else city["en"]
    free = [u for u in sub.resources if u.status == "available"]
    un = [i for i in live if ops.state(i, sub.tasks) == "unhandled"]
    h = hemel.of(city["code"])
    lines = [_l(lang, f"{name}: {len(live)} open {n_(len(live), 'event', 'events')} ({len(un)} not handled), {len(free)} of {len(sub.resources)} local teams free. {h.name}: {h.commander}, ☎ {h.phone}.",
                f"{name}: {len(live)} אירועים פתוחים ({len(un)} לא טופלו), {len(free)} מתוך {len(sub.resources)} צוותים מקומיים פנויים. חמ״ל: {h.commander}, ☎ {h.phone}.")]
    return lines, [_incline(i, lang, sub.tasks) for i in live[:8]]


# words that tie a question to the crisis picture; without one of them the general answer would be a guess
DOMAIN = ("incident", "event", "crisis", "emergency", "risk", "priorit", "threat", "attack", "outage", "fault", "damage", "situation",
          "team", "unit", "resource", "deploy", "task", "operation", "report", "service", "infrastructure", "continuity",
          "decision", "recommend", "escalat", "connected", "related", "correlat", "dispatch", "casualt", "injur", "evacuat",
          "critical", "severe", "command", "hemel", "region", "city", "response", "handle", "missing information", "unverified",
          "אירוע", "חירום", "סיכון", "איום", "מתקפה", "תקלה", "נזק", "מצב", "צוות", "משאב", "משימה", "דיווח", "שירות", "תשתית",
          "רציפות", "החלטה", "המלצה", "הסלמה", "קשור", "נפגע", "פינוי", "קריטי", "חמור", "חמ\"ל", "עיר", "טיפול", "מידע")
GENERAL = ("what should i do", "what should we do", "what now", "priorities", "overview", "summary", "big picture", "status report",
           "situation", "where do we stand", "מה לעשות", "מה עושים עכשיו", "סדרי עדיפויות", "תמונת מצב", "סיכום", "סקירה")


CITYASK = ("happening", "going on", "situation", "status", "overview", "update", "how is", "what about", "news", "state of",
           "קורה", "מצב", "סטטוס", "מה עם", "עדכון", "תמונת מצב")


def suggested(text):
    from .lang import TEXT
    return any(text == _norm(TEXT[code].get(f"ai.q{n}") or "") for code in TEXT for n in range(1, 9))


def general(question, text):
    """The overall picture is a fair answer only to questions about the crisis picture itself."""
    from .brief import intent
    from .lang import TEXT
    if any(text == _norm(TEXT[code].get(f"ai.q{n}") or "") for code in TEXT for n in range(1, 9)):
        return True  # one of the suggested questions
    if _has(text, GENERAL):
        return True
    return bool(intent(question)) and _has(text, DOMAIN)


def _missing_code(text):
    """A code that looks like one of ours but matches no record (e.g. INC-2026-9999, TSK 77)."""
    for prefix, rows, field in (("inc", db.Incident.all(), "incident_code"), ("tsk", db.Task.all(), "task_code"), ("rpt", db.Report.all(), "report_code")):
        n = _code(text, prefix)
        if n is not None and not any(_tail(getattr(r, field)) == n for r in rows):
            return f"{prefix.upper()} {n}"
    return None


def unknown(question, lang, why=None):
    """Honest answer when the system holds nothing about the question."""
    return {
        "question": question, "kind": "unknown", "intent": "unknown", "missing": [], "recommendations": [], "lessons": [], "sources": [],
        "assessment": (why + " " if why else "") + _l(lang, "There is not enough information in the system about this topic, so I can't answer it reliably.",
                                                       "אין במערכת מספיק מידע על הנושא הזה, ולכן אין לי תשובה אמינה."),
        "priorities": [_l(lang, "I can answer about: events and their status, severity and timing; teams (where, free, who to send); tasks; source reports; services; city bases; the last hour; the simulation; and how to handle 16 kinds of emergency.",
                          "אפשר לשאול על: אירועים ומצבם, חומרה וזמנים; צוותים (איפה, פנויים, את מי לשלוח); משימות; דיווחי מקור; שירותים; חמ״לים עירוניים; השעה האחרונה; הסימולציה; ואיך מטפלים ב-16 סוגי אירועי חירום.")],
    }


def answer(p, question, lang="en", scen=None):
    """Answer a free-form question; returns the same shape as brief.answer plus the sources used."""
    from . import brief
    text = _norm(question)
    wants = asks(text)
    city = find_city(text)
    task, rep = find_task(text), find_report(text)
    inc = None if task or rep else find_incident(text)
    team = None if task or rep or inc else find_team(text)
    comp, s = find_company(text), find_scenario(text)
    lines, points, used, kind = [], [], [], None
    topic = None
    if suggested(text):  # the assistant's own suggested questions keep their dedicated answers
        base = brief.answer(p, question, lang, scen)
        base.setdefault("question", question)
        base.update(kind="general", sources=[], lessons=[])
        return base
    lookup = "where" in wants and not city and not _pick(text, FILTERS)  # "where is X?" needs an X we know
    if task is not None:
        lines, points = about_task(task, lang)
        kind = "task"
    elif rep is not None:
        lines, points = about_report(rep, lang)
        kind = "report"
    elif inc is not None:
        lines, points, s2 = about_incident(inc, wants, lang, p)
        s = s or s2
        kind = "incident"
    elif team is not None:
        lines, points = about_team(team, wants, lang)
        kind = "team"
    elif not lookup and (topic := topics(text, wants, lang, p, city)) is not None:
        lines, points = topic
        kind = "topic"
    elif s is not None:
        lines, points = about_scenario(s, lang, city)
        kind = "scenario"
        if _pick(text, {"learn": TOPIC["learn"]}):
            got = lessons(s["key"], None, 6)
            if got:
                lines.insert(0, _l(lang, f"What we learned about {s['en'].lower()} ({len(got)}):", f"מה שלמדנו על {s['he']} ({len(got)}):"))
    elif _pick(text, {"learn": TOPIC["learn"]}) and db.Lesson.all():
        got = db.Lesson.all("-id")[:6]
        lines = [_l(lang, f"{len(db.Lesson.all())} lessons learned so far; the latest:", f"{len(db.Lesson.all())} לקחים נלמדו עד כה; האחרונים:")]
        points = [x.body for x in got]
        kind = "lessons"
    elif city is not None and (_has(text, CITYASK) or len(text.split()) <= 3):
        lines, points = about_city(city, lang, p)
        kind = "city"
    elif comp is not None:
        mine = [u.name for u in db.Resource.all() if u.organization == comp.name]
        lines = [_l(lang, f"{comp.name}: {len(mine)} teams ({', '.join(mine)}), readiness {int(comp.readiness_minutes or 0)}′.",
                    f"{comp.name}: {len(mine)} צוותים ({', '.join(mine)}), כוננות {int(comp.readiness_minutes or 0)}′.")]
        points = [f"{h}: {round(timing.routine(comp, h))}′" + (f" (learned from {comp.learned[h]['n']})" if (comp.learned or {}).get(h) else "") for h in sorted(set((comp.routine or {})) | set(comp.learned or {}))]
        kind = "company"
    if kind is None:
        missing = _missing_code(text)
        if missing:
            return unknown(question, lang, _l(lang, f"There is no {missing} in the system.", f"אין במערכת רשומה {missing}."))
        if lookup:
            return unknown(question, lang, _l(lang, "No team or event by that name was found in the system.", "לא נמצא במערכת צוות או אירוע בשם הזה."))
        if not general(question, text):
            return unknown(question, lang)
        base = brief.answer(p, question, lang, scen)
        base.setdefault("question", question)
        base.update(kind="general", sources=[], lessons=[])
        return base
    if s is not None:
        for x in lessons(s["key"], inc.category if inc is not None else None):
            used.append(x)
            x.used = (x.used or 0) + 1
    return {
        "question": question, "assessment": " ".join(lines), "priorities": points, "missing": [], "recommendations": [],
        "kind": kind, "intent": kind, "lessons": [{"title": x.title, "body": x.body, "source": x.source, "code": x.incident_code} for x in used],
        "sources": ([_l(lang, f"Knowledge base: {s['en']}", f"מאגר ידע: {s['he']}")] if s else []) + ([_l(lang, "Live picture", "תמונת מצב חיה")] if kind != "scenario" else []),
    }


def examples(lang="en"):
    """Example questions built from the live data, so they always name something that exists."""
    from . import ops
    live = [i for i in db.Incident.all() if i.status != "resolved"]
    team = next((u for u in db.Resource.all() if u.assigned_incident_code), None) or (db.Resource.all() or [None])[0]
    top = max(live, key=risk.score) if live else None
    out = []
    if team:
        out.append(_l(lang, f"Where is {team.name}?", f"איפה {team.name}?"))
    if top:
        out.append(_l(lang, f"Who should I send to {top.incident_code}?", f"את מי לשלוח ל-{top.incident_code}?"))
        out.append(_l(lang, f"What is the upper bound for {top.incident_code}?", f"מה הגבול העליון ל-{top.incident_code}?"))
    out.append(_l(lang, "How do we handle a flood in Beer Sheva?", "איך מטפלים בשיטפון בבאר שבע?"))
    out.append(_l(lang, "What to do after a missile impact?", "מה עושים אחרי פגיעת טיל?"))
    return out
