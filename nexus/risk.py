"""Operational-priority indicator, model v2 (three documented factors).

A prototype priority indicator for decision support, not a validated
probability of attack. See docs/scoring.md for the full description.

    score = round( sum(value_i * weight_i) / sum(weight_i over KNOWN factors) )

Unknown factors are excluded from both sides, so a missing input never drags
the score towards zero; the result is then flagged provisional instead.
"""

from math import isfinite

from .db import now

VERSION = "v2-3factor"
WEIGHTS = {"service_criticality": 0.45, "operational_impact": 0.35, "urgency": 0.20}
KEYS = list(WEIGHTS)
THRESHOLDS = [("critical", 80), ("high", 60), ("medium", 30), ("low", 0)]


def _get(item, key):
    return item.get(key) if isinstance(item, dict) else getattr(item, key, None)


def level(score):
    if score is None:
        return "provisional"
    for name, low in THRESHOLDS:
        if score >= low:
            return name
    return "low"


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
    return max(0.0, min(100.0, number))


def _round(x):
    # JavaScript-style rounding (half up), so scores match the documented fixtures
    return int(x + 0.5) if x >= 0 else -int(-x + 0.5)


def compute(item):
    impact = _get(item, "operational_impact")
    if impact is None or impact == "":
        impact = _get(item, "impact_level")
    raw = {
        "service_criticality": factor(_get(item, "service_criticality")),
        "operational_impact": factor(impact),
        "urgency": factor(_get(item, "urgency")),
    }
    missing = [k for k in KEYS if raw[k] is None]
    known = sum(WEIGHTS[k] for k in KEYS if raw[k] is not None)
    breakdown = [
        {
            "key": k,
            "raw": raw[k],
            "known": raw[k] is not None,
            "weight": WEIGHTS[k],
            "contribution": None if raw[k] is None else round(raw[k] * WEIGHTS[k], 1),
        }
        for k in KEYS
    ]
    score = None
    if known > 0:
        score = _round(sum(raw[k] * WEIGHTS[k] for k in KEYS if raw[k] is not None) / known)
    provisional = bool(missing)
    lvl = "provisional" if provisional else level(score)
    danger = bool(_get(item, "immediate_danger"))
    return {
        "score": score,
        "level": lvl,
        "provisional": provisional,
        "missing": missing,
        "danger": danger,
        "breakdown": breakdown,
        "known_weight": known,
        "model_version": VERSION,
        "explanation": _explain(breakdown, score, lvl, provisional, missing, danger, known),
    }


def _fmt(n):
    return str(int(n)) if n is not None and float(n).is_integer() else str(n)


def _explain(breakdown, score, lvl, provisional, missing, danger, known):
    parts = []
    for b in breakdown:
        if not b["known"]:
            parts.append(f"{b['key']}=unknown (excluded)")
        else:
            pct = _round(b["weight"] / (known or 1) * 100)
            parts.append(f"{b['key']}={_fmt(b['raw'])} ×{pct}% → {_fmt(b['contribution'])}")
    head = "no factor known — no numeric score" if score is None else f"score {score}/100"
    tail = f"provisional: missing {', '.join(missing)}" if provisional else f"category {lvl}"
    note = " · immediate danger to people flagged for urgent assessment" if danger else ""
    return f"{head} ({' · '.join(parts)}) — {tail}{note}"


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
    )
    if previous not in (None, "") and factor_raw(previous) != r["score"]:
        impact = values.get("operational_impact")
        if impact in (None, ""):
            impact = values.get("impact_level")
        patch["risk_history"] = list(values.get("risk_history") or []) + [
            f"{now()} · score {_fmt(previous)} → {'—' if r['score'] is None else r['score']}"
            f" · impact {impact if impact not in (None, '') else 'unknown'}"
            f" · urgency {values.get('urgency') if values.get('urgency') not in (None, '') else 'unknown'}"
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
