"""Headers: the themes of a problem (electricity, cyber, communications…) and the teams that can work them.

- An incident carries the headers it needs. Each one stays open until a team that
  covers it finishes its part; when no header is left open, the incident resolves.
- A team's headers come from its skills (capabilities).
- Only a team sharing at least one open header with an incident may be assigned to it.
"""

from . import db
from .db import now

ORDER = ["cyber", "network", "communications", "electricity", "water", "infrastructure",
         "medical", "security", "emergency", "municipal", "logistics"]

SKILL = {
    "cyber_response": "cyber", "forensics": "cyber",
    "network_engineering": "network",
    "telecom_field": "communications", "satcom": "communications",
    "power": "electricity", "water": "water",
    "infrastructure_repair": "infrastructure",
    "medical": "medical",
    "security": "security", "survey": "security",
    "emergency": "emergency", "municipal": "municipal",
    "vehicles": "logistics",
}

CATEGORY = {"cyber": "cyber", "communications": "communications", "infrastructure": "infrastructure",
            "security": "security", "medical": "medical", "utilities": "electricity",
            "transport": "infrastructure", "other": "emergency", "electricity": "electricity", "water": "water",
            "sewage": "water", "flood": "emergency", "municipal": "municipal", "falling_tree": "municipal",
            "collapse": "infrastructure", "paha": "security", "assault": "security", "missile": "emergency",
            "fire": "emergency"}

ICON = {"cyber": "🛡", "network": "🖧", "communications": "📡", "electricity": "⚡", "water": "💧",
        "infrastructure": "🏗", "medical": "✚", "security": "🚓", "emergency": "🚒", "municipal": "🏛", "logistics": "🚚"}


def sort(items):
    return sorted(set(items), key=lambda h: ORDER.index(h) if h in ORDER else 99)


def of_skills(skills):
    return sort(SKILL[s] for s in skills or [] if s in SKILL)


def team(unit):
    return of_skills(unit.capabilities) if unit else []


def needed(incident):
    """Headers an incident needs, derived from its required skills (or its category)."""
    found = of_skills(incident.required_capabilities)
    return found or [CATEGORY.get(incident.category, "emergency")]


def open_(incident):
    """Headers still open. Records made before headers existed get theirs derived on the fly."""
    if incident.headers is None:
        cleared = {c["header"] for c in incident.cleared or []}
        return [h for h in needed(incident) if h not in cleared]
    return sort(incident.headers)


def cleared(incident):
    return list(incident.cleared or [])


def all_(incident):
    return sort(open_(incident) + [c["header"] for c in cleared(incident)])


def matches(unit, incident):
    """The headers of this incident that this team can clear (empty = may not be assigned)."""
    mine = set(team(unit))
    return [h for h in open_(incident) if h in mine]


def names(text):
    return [n.strip() for n in (text or "").split(",") if n.strip()]


def check_team(text, incident, previous=""):
    """Returns the first newly added team that is unknown or does not fit the incident, else None."""
    before = set(names(previous))
    for name in names(text):
        if name in before:
            continue
        unit = db.Resource.one(name=name)
        if unit is None or not matches(unit, incident):
            return name
    return None


def ensure(incident):
    if incident.headers is None:
        incident.headers = open_(incident)
        incident.cleared = cleared(incident)


def finish(incident, team_name, actor, by=None):
    """A team finished its part: its headers on this incident are removed.

    Returns the headers removed. The caller resolves the incident when none are left.
    """
    ensure(incident)
    unit = db.Resource.one(name=team_name)
    mine = set(team(unit)) if unit else set()
    gone = [h for h in open_(incident) if h in mine]
    if not gone:
        return []
    stamp = now()
    incident.headers = [h for h in open_(incident) if h not in gone]
    incident.cleared = cleared(incident) + [{"header": h, "team": team_name, "at": stamp, "by": by or actor} for h in gone]
    incident.assigned_team = ", ".join(n for n in names(incident.assigned_team) if n != team_name)
    if unit and unit.assigned_incident_code == incident.incident_code:
        unit.update(status="available", assigned_incident_code="")
    return gone


def clear_all(incident, who):
    """Used by the simulated recovery engine: every open header is closed by the recovery."""
    ensure(incident)
    stamp = now()
    rest = open_(incident)
    incident.cleared = cleared(incident) + [{"header": h, "team": who, "at": stamp, "by": who} for h in rest]
    incident.headers = []
    return rest
