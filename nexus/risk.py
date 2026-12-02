"""Severity score, model v3: ten metrics, each 1–100, overall score = their plain average.

    score = round( (m1 + m2 + … + m10) / 10 )

The ten metrics (spec): harm to human life, geographic scope, impact on the population,
infrastructure & essential services, response & resources needed, urgency, response time,
duration & consequences, public order, environmental impact.

A metric the operator has not entered is estimated from the incident's other fields (danger flag,
category, population, service criticality, urgency…) and shown as "estimated", so every incident
always has a full score. Six levels on the 1–100 axis:

    low < 25 ≤ moderate < 40 ≤ medium < 55 ≤ high < 70 ≤ severe < 85 ≤ critical

A prototype decision-support indicator, not a validated probability. See docs/scoring.md.
"""

from math import isfinite
from types import SimpleNamespace

from .db import now

VERSION = "v3-10metric"
METRICS = ["life", "scope", "population", "infrastructure", "resources", "urgency", "response", "duration", "order", "environment"]
KEYS = METRICS
LEVELS = ["low", "moderate", "medium", "high", "severe", "critical"]
THRESHOLDS = [("critical", 85), ("severe", 70), ("high", 55), ("medium", 40), ("moderate", 25), ("low", 0)]

# category hints for the estimate (1-100)
LIFE = {"medical": 70, "missile": 85, "fire": 75, "collapse": 80, "assault": 65, "flood": 70, "security": 45, "paha": 50,
        "falling_tree": 40, "electricity": 35, "utilities": 35, "water": 30, "sewage": 25, "transport": 45, "communications": 25,
        "cyber": 20, "infrastructure": 35, "municipal": 20}
ORDER = {"missile": 80, "assault": 75, "paha": 70, "security": 65, "fire": 45, "collapse": 45, "flood": 45, "transport": 40,
         "communications": 35, "cyber": 30, "electricity": 35, "utilities": 35}
ENV = {"sewage": 75, "water": 55, "flood": 70, "fire": 65, "missile": 50, "collapse": 35, "falling_tree": 30,
       "utilities": 30, "electricity": 25, "infrastructure": 25}


def _get(item, key):
    return item.get(key) if isinstance(item, dict) else getattr(item, key, None)


def level(score):
    if score is None:
        return "provisional"
    for name, low in THRESHOLDS:
        if score >= low:
            return name
    return "low"


def rank(name):
    """Order of a level, low = 0 … critical = 5 (unknown = -1)."""
    return LEVELS.index(name) if name in LEVELS else -1


def factor(value):
    """A factor is known only when it is a real number; it is clamped to 0-100."""
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not isfinite(number):
        return None
    return max(1.0, min(100.0, number))


def _round(x):
    # JavaScript-style rounding (half up), so scores match the documented fixtures
    return int(x + 0.5) if x >= 0 else -int(-x + 0.5)


def _num(item, key):
    v = factor(_get(item, key))
    return v


def _scope(pop, services):
    if pop is not None:
        for limit, value in ((1_000, 15), (10_000, 30), (100_000, 50), (1_000_000, 70)):
            if pop < limit:
                return value
        return 90
    return min(90, 20 + 15 * len(services or []))


def estimate(item):
    """A value for every metric from the fields the incident already has."""
    from . import headers
    cat = _get(item, "category") or "other"
    danger = bool(_get(item, "immediate_danger"))
    impact = _num(item, "operational_impact") or _num(item, "impact_level")
    urgency = _num(item, "urgency")
    crit = _num(item, "service_criticality")
    pop = factor_raw(_get(item, "population_affected"))
    need = headers.needed(SimpleNamespace(required_capabilities=_get(item, "required_capabilities"), category=cat))
    out = {
        "life": 90 if danger else LIFE.get(cat, 25),
        "scope": _scope(pop, _get(item, "affected_services")),
        "population": impact or 40,
        "infrastructure": crit or 40,
        "resources": min(95, 20 + 15 * max(1, len(need))),
        "urgency": urgency or 40,
        "response": _num(item, "escalation_probability") or urgency or 40,
        "duration": _num(item, "cascade_potential") or _num(item, "infrastructure_dependency") or impact or 40,
        "order": ORDER.get(cat, 20),
        "environment": ENV.get(cat, 10),
    }
    return {k: factor(v) for k, v in out.items()}


def compute(item):
    entered = _get(item, "metrics") or {}
    guess = estimate(item)
    breakdown = []
    for k in METRICS:
        mine = factor(entered.get(k)) if isinstance(entered, dict) else None
        value = mine if mine is not None else guess[k]
        breakdown.append({"key": k, "raw": value, "known": True, "entered": mine is not None, "weight": 1 / len(METRICS),
                          "contribution": round(value / len(METRICS), 1)})
    score = _round(sum(b["raw"] for b in breakdown) / len(METRICS))
    lvl = level(score)
    estimated = [b["key"] for b in breakdown if not b["entered"]]
    danger = bool(_get(item, "immediate_danger"))
    return {
        "score": score, "level": lvl, "provisional": False, "missing": [], "estimated": estimated, "danger": danger,
        "breakdown": breakdown, "known_weight": 1, "model_version": VERSION,
        "explanation": _explain(breakdown, score, lvl, estimated, danger),
    }


def _fmt(n):
    return str(int(n)) if n is not None and float(n).is_integer() else str(n)


def _explain(breakdown, score, lvl, estimated, danger):
    parts = " + ".join(f"{b['key']} {_fmt(b['raw'])}{'*' if not b['entered'] else ''}" for b in breakdown)
    note = f" · * estimated ({len(estimated)})" if estimated else ""
    danger_ = " · immediate danger to people flagged" if danger else ""
    return f"score {score}/100 = ({parts}) / 10 — level {lvl}{note}{danger_}"


def effective(item):
    """Displayed priority: a manager override wins, the calculated value stays visible."""
    calc = compute(item)
    stored = factor_raw(_get(item, "risk_score"))
    override = _get(item, "priority_override")
    if override is not None and override != "":
        value = float(override)
        return {
            "score": _round(value),
            "calculated": calc["score"],
            "stored": stored,
            "overridden": True,
            "provisional": calc["provisional"],
            "level": level(value),
            "model_version": _get(item, "risk_model_version") or "legacy",
        }
    # a persisted score keeps its historical value until the record is saved again
    return {
        "score": _round(stored) if stored is not None else (calc["score"] or 0),
        "calculated": calc["score"],
        "stored": stored,
        "overridden": False,
        "provisional": calc["provisional"],
        "level": _get(item, "risk_level") or calc["level"],
        "model_version": _get(item, "risk_model_version") or "legacy",
    }


def factor_raw(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if isfinite(number) else None


def score(item):
    return effective(item)["score"]


def apply(values):
    """Fields to persist after an edit; a moved score is written to the history."""
    r = compute(values)
    previous = values.get("risk_score")
    patch = dict(values)
    patch.update(
        risk_score=r["score"],
        risk_level=r["level"],
        risk_model_version=r["model_version"],
        calculated_risk_score=r["score"],
        severity=r["level"],  # severity is the level of the score (6 levels)
    )
    if previous not in (None, "") and factor_raw(previous) != r["score"]:
        patch["risk_history"] = list(values.get("risk_history") or []) + [
            f"{now()} · score {_fmt(previous)} → {r['score']} ({r['level']})"
            f" · {len(METRICS) - len(r['estimated'])}/10 metrics entered"
        ]
    return patch


def override(item, value, reason):
    calc = compute(item)
    entry = f"{now()} · override {calc['score'] if calc['score'] is not None else '—'} → {_fmt(value)} · reason: {reason}"
    return {
        "priority_override": float(value),
        "override_reason": reason,
        "calculated_risk_score": calc["score"],
        "risk_history": list(_get(item, "risk_history") or []) + [entry],
    }


def upgrade(incident):
    """Bring an incident scored by an older model onto the 10-metric model (score, level, severity)."""
    if incident.risk_model_version == VERSION:
        return False
    r = compute(incident)
    incident.risk_history = list(incident.risk_history or []) + [
        f"{now()} · model {incident.risk_model_version or 'legacy'} → {VERSION}: score {_fmt(incident.risk_score)} → {r['score']} ({r['level']})"]
    incident.risk_score = incident.calculated_risk_score = r["score"]
    incident.risk_level = incident.severity = r["level"]
    incident.risk_model_version = VERSION
    return True
