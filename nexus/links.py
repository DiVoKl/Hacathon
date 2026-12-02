"""Correlation engine and map geometry.

Proposes relationships between incidents from shared services, shared
infrastructure, timing, geography, category and service dependencies.
It never asserts causation: every result starts as "suggested".
"""

from datetime import datetime
from math import asin, cos, radians, sin, sqrt

THRESHOLD = 42

# Israel bounding box projected into a 0-100 square for the schematic map
BOUNDS = {"minlng": 34.1, "maxlng": 35.8, "minlat": 29.3, "maxlat": 33.5}
OUTLINE = [
    (33.35, 35.05), (33.25, 35.57), (32.9, 35.55), (32.7, 35.55), (32.4, 35.57), (31.9, 35.6),
    (31.5, 35.48), (31.2, 35.42), (30.9, 35.35), (29.55, 35.0), (29.45, 34.85), (30.6, 34.5),
    (31.0, 34.3), (31.3, 34.2), (31.6, 34.4), (32.0, 34.75), (32.5, 34.88), (33.0, 34.9),
]


def project(lat, lng):
    x = (lng - BOUNDS["minlng"]) / (BOUNDS["maxlng"] - BOUNDS["minlng"]) * 100
    y = (BOUNDS["maxlat"] - lat) / (BOUNDS["maxlat"] - BOUNDS["minlat"]) * 100
    return max(2, min(98, x)), max(2, min(98, y))


def outline():
    points = [project(lat, lng) for lat, lng in OUTLINE]
    return " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(points)) + " Z"


def distance(a, b):
    if a.lat is None or b.lat is None or a.lng is None or b.lng is None:
        return float("inf")
    dlat = radians(b.lat - a.lat)
    dlng = radians(b.lng - a.lng)
    h = sin(dlat / 2) ** 2 + cos(radians(a.lat)) * cos(radians(b.lat)) * sin(dlng / 2) ** 2
    return 2 * 6371 * asin(sqrt(h))


def _hours(a, b):
    if not a or not b:
        return 99
    try:
        ta = datetime.fromisoformat(a.replace("Z", "+00:00"))
        tb = datetime.fromisoformat(b.replace("Z", "+00:00"))
    except ValueError:
        return 99
    return (ta - tb).total_seconds() / 3600


def _shared(a, b):
    b = b or []
    return [x for x in (a or []) if x in b]


def _dependency(one, two, deps):
    for s in one.affected_services or []:
        for t in two.affected_services or []:
            if t in deps.get(s, ()):
                return f"{s} depends on {t}"
            if s in deps.get(t, ()):
                return f"{t} depends on {s}"
    return None


def _consequences(types, services, dependent):
    parts = []
    if "dependency" in types or "shared_infrastructure" in types:
        parts.append("Possible cascading failure across dependent services")
    if services:
        parts.append(f"Concurrent degradation of {services[0]} for both events")
    if "temporal" in types and "geographic" in types:
        parts.append("Single root cause may explain both reports — verify before allocating twice")
    return " · ".join(parts or ["Operational load may concentrate in the same region"])


def suggest(incidents, dependencies=()):
    active = [i for i in incidents if i.status != "resolved"]
    deps = {}
    for d in dependencies:
        deps.setdefault(d.service_code, set()).add(d.depends_on_service_code)

    out = []
    for ai, one in enumerate(active):
        for two in active[ai + 1:]:
            score, evidence, types = 0, [], []

            services = _shared(one.affected_services, two.affected_services)
            if services:
                score += 26
                types.append("shared_service")
                evidence.append(f"Shared affected service: {', '.join(services)}")

            infra = _shared(one.affected_infrastructure, two.affected_infrastructure)
            if infra:
                score += 26
                types.append("shared_infrastructure")
                evidence.append(f"Shared infrastructure asset: {', '.join(infra)}")

            hours = abs(_hours(one.detected_at, two.detected_at))
            if hours <= 0.75:
                score += 20
                types.append("temporal")
                evidence.append(f"Reports received within {max(1, round(hours * 60))} minutes of each other")

            km = distance(one, two)
            if km <= 15:
                score += 15
                types.append("geographic")
                evidence.append(f"Locations {km:.1f} km apart")

            if one.category == two.category:
                score += 10
                types.append("similar_characteristics")
                evidence.append(f"Same incident category ({one.category})")

            dependent = _dependency(one, two, deps)
            if dependent:
                score += 22
                types.append("dependency")
                evidence.append(f"Service dependency: {dependent}")

            confidence = min(95, score)
            if confidence >= THRESHOLD:
                out.append({
                    "source_incident_id": one.incident_code,
                    "target_incident_id": two.incident_code,
                    "confidence": confidence,
                    "relation_type": types[0] if types else "similar_characteristics",
                    "relation_types": types,
                    "evidence": " · ".join(evidence),
                    "consequences": _consequences(types, services, dependent),
                    "verification": "suggested",
                })
    return sorted(out, key=lambda r: -r["confidence"])


def pair(a, b):
    return "|".join(sorted([a or "", b or ""]))
