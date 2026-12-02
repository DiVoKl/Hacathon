import { distanceKm } from "@/lib/geo";

const THRESHOLD = 42;

/**
 * Correlation engine — proposes relationships between incidents from shared
 * services, shared infrastructure, timing, geography, characteristics and
 * service dependencies. Never asserts causation.
 */
export function suggestRelationships(incidents, serviceDependencies = []) {
  const list = incidents.filter((i) => i.status !== "resolved");
  const depMap = new Map();
  serviceDependencies.forEach((d) => {
    const from = d.service_code || d.service_id;
    const to = d.depends_on_service_code || d.depends_on_service_id;
    const set = depMap.get(from) || new Set();
    set.add(to);
    depMap.set(from, set);
  });

  const out = [];
  for (let a = 0; a < list.length; a += 1) {
    for (let b = a + 1; b < list.length; b += 1) {
      const one = list[a];
      const two = list[b];
      let score = 0;
      const evidence = [];
      const types = [];

      const sharedServices = intersect(one.affected_services, two.affected_services);
      if (sharedServices.length) {
        score += 26;
        types.push("shared_service");
        evidence.push(`Shared affected service: ${sharedServices.join(", ")}`);
      }

      const sharedInfra = intersect(one.affected_infrastructure, two.affected_infrastructure);
      if (sharedInfra.length) {
        score += 26;
        types.push("shared_infrastructure");
        evidence.push(`Shared infrastructure asset: ${sharedInfra.join(", ")}`);
      }

      const minutes = Math.abs(hoursBetween(one.detected_at, two.detected_at));
      if (minutes <= 0.75) {
        score += 20;
        types.push("temporal");
        evidence.push(`Reports received within ${Math.max(1, Math.round(minutes * 60))} minutes of each other`);
      }

      const km = distanceKm(one, two);
      if (km <= 15) {
        score += 15;
        types.push("geographic");
        evidence.push(`Locations ${km.toFixed(1)} km apart`);
      }

      if (one.category === two.category) {
        score += 10;
        types.push("similar_characteristics");
        evidence.push(`Same incident category (${one.category})`);
      }

      const dependent = dependencyLink(one, two, depMap);
      if (dependent) {
        score += 22;
        types.push("dependency");
        evidence.push(`Service dependency: ${dependent}`);
      }

      const confidence = Math.min(95, score);
      if (confidence >= THRESHOLD) {
        out.push({
          source_incident_id: one.id || one.incident_code,
          target_incident_id: two.id || two.incident_code,
          confidence,
          relation_type: types[0] || "similar_characteristics",
          relation_types: types,
          evidence: evidence.join(" · "),
          consequences: consequencesFor(types, sharedServices, dependent),
          verification: "suggested",
        });
      }
    }
  }
  return out.sort((x, y) => y.confidence - x.confidence);
}

function consequencesFor(types, sharedServices, dependent) {
  const parts = [];
  if (types.includes("dependency") || types.includes("shared_infrastructure")) {
    parts.push("Possible cascading failure across dependent services");
  }
  if (sharedServices.length) {
    parts.push(`Concurrent degradation of ${sharedServices[0]} for both events`);
  }
  if (types.includes("temporal") && types.includes("geographic")) {
    parts.push("Single root cause may explain both reports — verify before allocating twice");
  }
  if (!parts.length) parts.push("Operational load may concentrate in the same region");
  return parts.join(" · ");
}

function dependencyLink(one, two, depMap) {
  const a = one.affected_services || [];
  const b = two.affected_services || [];
  for (const s of a) {
    for (const t of b) {
      if (depMap.get(s)?.has(t)) return `${s} depends on ${t}`;
      if (depMap.get(t)?.has(s)) return `${t} depends on ${s}`;
    }
  }
  return null;
}

function intersect(a = [], b = []) {
  return a.filter((x) => b.includes(x));
}

function hoursBetween(a, b) {
  if (!a || !b) return 99;
  return (new Date(a).getTime() - new Date(b).getTime()) / 3600000;
}