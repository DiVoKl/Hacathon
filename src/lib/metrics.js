import { computeRisk, effectiveScore } from "@/lib/risk";

export function activeIncidents(incidents) {
  return incidents.filter((i) => i.status !== "resolved");
}

export function computeKpis({ incidents, tasks, resources, services, recommendations }) {
  const active = activeIncidents(incidents);
  const scores = active.map((i) => effectiveScore(i).score).sort((a, b) => b - a);
  const crisisRisk = scores.length
    ? Math.round(0.6 * scores[0] + 0.4 * (scores.reduce((a, b) => a + b, 0) / scores.length))
    : 0;
  const critical = active.filter((i) => i.severity === "critical" || effectiveScore(i).score >= 80);
  const affectedServices = services.filter((s) => s.status !== "operational");
  const available = resources.filter((r) => r.status === "available");
  const pending = recommendations.filter((r) => r.status === "pending");
  const unassigned = active.filter((i) => !i.assigned_team);
  const readiness = resources.length ? Math.round((available.length / resources.length) * 100) : 0;
  const openTasks = tasks.filter((t) => ["new", "assigned", "in_progress", "blocked"].includes(t.status));

  return {
    activeCount: active.length,
    criticalCount: critical.length,
    crisisRisk,
    affectedServices: affectedServices.length,
    availableTeams: available.length,
    pendingDecisions: pending.length,
    unassigned: unassigned.length,
    readiness,
    openTasks: openTasks.length,
  };
}

export function buildAssessment({ incidents, tasks, resources, recommendations }) {
  const active = activeIncidents(incidents);
  const ranked = [...active].sort((a, b) => effectiveScore(b).score - effectiveScore(a).score);
  const items = [];
  if (ranked[0]) {
    items.push({ key: "dash.ai_top", vars: { title: ranked[0].title, score: effectiveScore(ranked[0]).score }, tone: "critical" });
  }
  const critical = active.filter((i) => i.severity === "critical");
  if (critical.length > 1) items.push({ key: "dash.ai_critical_count", vars: { count: critical.length }, tone: "high" });
  const unassigned = active.filter((i) => !i.assigned_team);
  if (unassigned.length) items.push({ key: "dash.ai_unassigned", vars: { count: unassigned.length }, tone: "high" });
  const available = resources.filter((r) => r.status === "available").length;
  items.push({ key: "dash.ai_resources", vars: { count: available, total: resources.length }, tone: available < 4 ? "medium" : "ok" });
  const pending = recommendations.filter((r) => r.status === "pending").length;
  if (pending) items.push({ key: "dash.ai_pending", vars: { count: pending }, tone: "medium" });
  const stuck = tasks.filter((t) => t.status === "blocked" || (!t.assigned_team && ["new", "assigned", "in_progress"].includes(t.status))).length;
  if (stuck) items.push({ key: "dash.ai_tasks", vars: { count: stuck }, tone: "medium" });
  return items;
}

export function recommendedResources(incident, resources) {
  if (!incident) return [];
  const needed = incident.required_capabilities || [];
  const free = resources.filter((r) => r.status === "available");
  if (!needed.length) return free.slice(0, 3);
  return free
    .filter((r) => (r.capabilities || []).some((c) => needed.includes(c)))
    .slice(0, 3);
}

export function findConflicts(resources) {
  const byCapability = {};
  resources.forEach((r) => {
    if (r.status === "available" && r.assigned_incident_id) {
      (r.capabilities || []).forEach((c) => {
        byCapability[c] = (byCapability[c] || 0) + 1;
      });
    }
  });
  return Object.entries(byCapability).filter(([, n]) => n > 1).map(([capability, count]) => ({ capability, count }));
}

export function riskBreakdownFor(incident) {
  return computeRisk(incident);
}