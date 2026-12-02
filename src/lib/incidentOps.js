import { base44 } from "@/api/base44Client";
import { computeRisk } from "@/lib/risk";

/**
 * Calculates the v2 (3-factor) priority indicator and records the change when
 * the score moves, so the previous value and reason stay in history (R038).
 * Unknown factors stay unknown — computeRisk flags them instead of scoring 0.
 */
export function applyRisk(values) {
  const r = computeRisk(values);
  const previous = values.risk_score;
  const patch = {
    ...values,
    risk_score: r.score,
    risk_level: r.level,
    risk_model_version: r.model_version,
    calculated_risk_score: r.score,
  };
  if (previous !== null && previous !== undefined && previous !== "" && previous !== r.score) {
    patch.risk_history = [
      ...(values.risk_history || []),
      `${new Date().toISOString()} · score ${previous} → ${r.score == null ? "—" : r.score} · impact ${values.operational_impact ?? values.impact_level ?? "unknown"} · urgency ${values.urgency ?? "unknown"}`,
    ];
  }
  return patch;
}

export function nextIncidentCode(incidents = []) {
  const year = new Date().getFullYear();
  const max = incidents.reduce((m, i) => {
    const n = Number(String(i.incident_code || "").split("-").pop());
    return Number.isFinite(n) && n > m ? n : m;
  }, 150);
  return `INC-${year}-${max + 1}`;
}

export async function saveIncident(values, id) {
  const payload = applyRisk(values);
  if (id) return base44.entities.Incident.update(id, payload);
  return base44.entities.Incident.create({ ...payload, is_simulated: false });
}

export async function logEvent(event) {
  try {
    await base44.entities.TimelineEvent.create({ occurred_at: new Date().toISOString(), ...event });
  } catch {
    /* best effort */
  }
}

export async function createTasksFromRecommendation(rec, user) {
  const codes = rec.incident_codes || [];
  const rows = codes.map((code, idx) => ({
    title: `${rec.title}${codes.length > 1 ? ` (${code})` : ""}`,
    description: rec.action,
    incident_code: code,
    priority: idx === 0 ? "critical" : "high",
    assigned_org: "",
    assigned_team: "",
    status: "pending",
    completion: 0,
    source_recommendation_id: rec.id || "",
    is_simulated: rec.is_simulated || false,
  }));
  if (!rows.length) {
    rows.push({
      title: rec.title,
      description: rec.action,
      priority: "high",
      status: "pending",
      completion: 0,
      source_recommendation_id: rec.id || "",
    });
  }
  const created = await base44.entities.Task.bulkCreate(rows);
  await logEvent({
    event_type: "task_created",
    title: `Tasks created from recommendation: ${rec.title}`,
    description: rec.action,
    severity: "medium",
    actor: user?.full_name || user?.email || "Commander",
  });
  return created;
}
