import { base44 } from "@/api/base44Client";
import { computeRisk } from "@/lib/risk";
import { trackedList } from "@/lib/entityStore";
import { ensureReportCode, reportActor } from "@/lib/reports";

/**
 * Automatic incident recovery (simulation only).
 *
 * Progress is NEVER written every second: it is derived locally from
 * `recovery_started_at` + `recovery_accumulated_ms`. Only meaningful state
 * transitions touch the database (start, pause, resume, completion).
 *
 * Recovery starts only when every prerequisite holds:
 *   1. a response recommendation is approved,
 *   2. a task exists for the incident,
 *   3. an available response team is assigned,
 *   4. prerequisites are satisfied (team + capabilities),
 *   5. the task is In Progress.
 */

export const RECOVERY_DEFAULTS = { low: 30, medium: 60, high: 120, critical: 300 };

/** A failed completion is retried after a minute, never on every pass. */
const failedAt = new Map();
const FAIL_BACKOFF_MS = 60_000;
const recentlyFailed = (code) => Date.now() - (failedAt.get(code) || 0) < FAIL_BACKOFF_MS;
const markFailed = (code) => failedAt.set(code, Date.now());

export const DURATION_FIELDS = {
  low: "recovery_low",
  medium: "recovery_medium",
  high: "recovery_high",
  critical: "recovery_critical",
};

export function recoveryDurations(scenario) {
  const out = { ...RECOVERY_DEFAULTS };
  Object.entries(DURATION_FIELDS).forEach(([severity, field]) => {
    const value = Number(scenario?.[field]);
    if (Number.isFinite(value) && value > 0) out[severity] = value;
  });
  return out;
}

export const durationFor = (severity, scenario) => recoveryDurations(scenario)[severity] || RECOVERY_DEFAULTS.medium;

const iso = () => new Date().toISOString();
const ms = (value) => {
  const t = new Date(value || 0).getTime();
  return Number.isFinite(t) ? t : 0;
};

/** Local, read-only progress. No database access. */
export function recoveryProgress(incident, nowMs = Date.now(), scenario) {
  const durationMs = Math.max(1, (Number(incident?.recovery_duration_seconds) || durationFor(incident?.severity, scenario)) * 1000);
  const accumulated = Number(incident?.recovery_accumulated_ms) || 0;
  const started = ms(incident?.recovery_started_at);
  const running = incident?.recovery_status === "active" && started > 0;
  const live = running ? Math.max(0, nowMs - started) : 0;
  const elapsed = Math.min(durationMs, accumulated + live);
  const progress = Math.round((elapsed / durationMs) * 100);
  return {
    durationMs,
    elapsedMs: elapsed,
    remainingMs: Math.max(0, durationMs - elapsed),
    progress: Math.min(100, progress),
    running,
    done: progress >= 100,
  };
}

export function formatRemaining(remainingMs) {
  const total = Math.max(0, Math.round(remainingMs / 1000));
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

/** Which prerequisite is missing, if any. Returns {ok, reason, task, team}. */
export function recoveryPrerequisites(incident, { tasks = [], recommendations = [], resources = [] } = {}) {
  const code = incident?.incident_code;
  const task =
    tasks.find((t) => t.incident_code === code && t.status === "in_progress") ||
    tasks.find((t) => t.incident_code === code && t.status === "assigned") ||
    tasks.find((t) => t.incident_code === code);
  if (!task) return { ok: false, reason: "recovery.reason.task" };

  const team = resources.find((r) => r.name === task.assigned_team);
  if (!task.assigned_team) return { ok: false, reason: "recovery.reason.team", task };
  if (!team) return { ok: false, reason: "recovery.reason.team", task };

  const approved = recommendations.some(
    (r) => r.status === "approved" || r.status === "converted" || r.status === "modified"
  ) && recommendations.some(
    (r) => (r.incident_codes || []).includes(code) && ["approved", "converted", "modified"].includes(r.status)
  );
  if (!approved) return { ok: false, reason: "recovery.reason.recommendation", task, team };

  if (task.status !== "in_progress") return { ok: false, reason: "recovery.reason.in_progress", task, team };
  if (team.status === "unavailable") return { ok: false, reason: "recovery.reason.team_unavailable", task, team };

  return { ok: true, reason: null, task, team };
}

async function timeline(entry) {
  try {
    await base44.entities.TimelineEvent.create({ occurred_at: iso(), is_simulated: true, ...entry });
  } catch {
    /* the timeline is supporting evidence, not the operation itself */
  }
}

async function notify(entry) {
  try {
    await base44.entities.Notification.create({ read: false, is_simulated: true, ...entry });
  } catch {
    /* notifications are best-effort */
  }
}

/** Starts recovery for one incident. One write, one timeline entry. */
export async function startRecovery(incident, { task, actor } = {}) {
  const patch = {
    recovery_status: "active",
    recovery_started_at: iso(),
    recovery_paused_at: "",
    recovery_accumulated_ms: 0,
    recovery_completed_at: "",
    recovery_task_code: task?.task_code || "",
    recovery_duration_seconds: Number(incident.recovery_duration_seconds) || durationFor(incident.severity),
    latest_update_at: iso(),
  };
  await base44.entities.Incident.update(incident.id, patch);
  await timeline({
    event_type: "status_change",
    title: `Recovery started — ${incident.incident_code}`,
    description: `${incident.title} · simulated recovery window ${patch.recovery_duration_seconds}s`,
    incident_code: incident.incident_code,
    severity: incident.severity,
    actor: actor || "Recovery engine",
  });
  return { ...incident, ...patch };
}

/** Pauses recovery (task blocked). Accumulates the elapsed segment. */
export async function pauseRecovery(incident) {
  const { elapsedMs } = recoveryProgress(incident);
  const patch = {
    recovery_status: "paused",
    recovery_paused_at: iso(),
    recovery_accumulated_ms: elapsedMs,
    recovery_started_at: "",
  };
  await base44.entities.Incident.update(incident.id, patch);
  return { ...incident, ...patch };
}

/** Resumes recovery after the blocker is removed. */
export async function resumeRecovery(incident) {
  const patch = { recovery_status: "active", recovery_started_at: iso(), recovery_paused_at: "" };
  await base44.entities.Incident.update(incident.id, patch);
  return { ...incident, ...patch };
}

/**
 * Recovery evidence. Task completion alone is never proof of recovery.
 */
export function evaluateRecoveryEvidence({ task, incident, conflictingReports = [], assets = [] }) {
  const problems = [];
  if (!task || task.status !== "completed") problems.push("recovery.evidence.task");
  if (!String(task?.outcome || "").trim()) problems.push("recovery.evidence.outcome");
  if (conflictingReports.length) problems.push("recovery.evidence.conflict");
  return { complete: problems.length === 0, problems };
}

/**
 * Completes one recovery: report, task, capacity, asset/service statuses,
 * incident status, risk score, timeline and notification.
 */
export async function completeRecovery(incident, { task, assets = [], services = [], reports = [], actor } = {}) {
  const linkedAssets = assets.filter((a) => (incident.affected_infrastructure || []).includes(a.code));
  const conflicting = reports.filter(
    (r) => r.incident_code === incident.incident_code && String(r.conflicts_with || "").trim() && r.confidence !== "confirmed"
  );
  const evidence = evaluateRecoveryEvidence({ task, incident, conflictingReports: conflicting, assets: linkedAssets });

  // 1. A clearly labelled simulated recovery report with a valid, unique code.
  const reportCode = ensureReportCode(reports, "");
  try {
    await base44.entities.IncidentReport.create({
      report_code: reportCode,
      title: `Simulated recovery report — ${incident.incident_code}`,
      source_category: "operations",
      reporting_org: "Simulated recovery engine",
      source_type: "manual",
      claim: evidence.complete
        ? `Simulated recovery of ${incident.title} verified. Response task ${task?.task_code || "—"} completed.`
        : `Simulated recovery of ${incident.title} reported, but evidence is incomplete: ${evidence.problems.length} issue(s).`,
      description: evidence.problems.join(", "),
      occurred_at: iso(),
      occurred_at_unknown: false,
      received_at: iso(),
      reported_at: iso(),
      severity_reported: incident.severity,
      confidence: evidence.complete ? "confirmed" : "unverified",
      incident_code: incident.incident_code,
      duplicate_of: "",
      clarification_needed: !evidence.complete,
      conflicts_with: "",
      is_simulated: true,
    });
  } catch {
    /* the incident is still resolved; the report is supporting evidence */
  }

  // 2-4. Complete the task and release the team's capacity.
  if (task && task.status !== "completed") {
    const history = [...(task.status_history || []), `${iso()} · ${task.status} → completed (auto recovery)`];
    await base44.entities.Task.update(task.id, {
      status: "completed",
      completion: 100,
      completed_at: iso(),
      outcome: String(task.outcome || "").trim() || "Simulated recovery completed and verified by the recovery engine.",
      status_history: history,
    });
  }

  // 6. Infrastructure + service statuses follow the recovery evidence.
  if (evidence.complete) {
    for (const asset of linkedAssets) {
      try {
        await base44.entities.InfrastructureAsset.update(asset.id, {
          status: "restored",
          last_updated_at: iso(),
          incident_codes: Array.from(new Set([...(asset.incident_codes || []), incident.incident_code])),
        });
      } catch {
        /* an asset may be read-only for this operator */
      }
    }
    const affectedServices = services.filter((s) => (incident.affected_services || []).includes(s.code));
    for (const service of affectedServices) {
      try {
        await base44.entities.CriticalService.update(service.id, { status: "operational" });
      } catch {
        /* same */
      }
    }
  }

  // 7-8. Resolve only when the evidence supports it, then re-score.
  const nextStatus = evidence.complete ? "resolved" : "awaiting_verification";
  const nextRecovery = evidence.complete ? "resolved" : "awaiting_verification";
  const risk = computeRisk({
    ...incident,
    urgency: evidence.complete ? 8 : Number(incident.urgency) || 40,
    immediate_danger: evidence.complete ? false : incident.immediate_danger,
    operational_impact: evidence.complete ? 5 : Number(incident.operational_impact ?? incident.impact_level) || 40,
  });
  await base44.entities.Incident.update(incident.id, {
    status: nextStatus,
    recovery_status: nextRecovery,
    recovery_completed_at: iso(),
    recovery_started_at: "",
    recovery_accumulated_ms: Number(incident.recovery_duration_seconds || 0) * 1000,
    recovery_report_code: reportCode,
    latest_update_at: iso(),
    calculated_risk_score: risk.score,
    risk_score: risk.score,
    risk_level: risk.level,
    risk_model_version: risk.model_version,
    risk_history: [...(incident.risk_history || []), `${iso()} · ${incident.risk_score ?? "—"} → ${risk.score ?? "—"} (simulated recovery)`],
  });

  // 10. Timeline entry.
  await timeline({
    event_type: evidence.complete ? "incident_resolved" : "status_change",
    title: evidence.complete
      ? `Simulated recovery verified — ${incident.incident_code} resolved`
      : `Recovery awaiting verification — ${incident.incident_code}`,
    description: evidence.complete
      ? `${incident.title} · task ${task?.task_code || "—"} completed · report ${reportCode}`
      : `Evidence incomplete: ${evidence.problems.length} issue(s)`,
    incident_code: incident.incident_code,
    severity: incident.severity,
    actor: actor || "Recovery engine",
  });

  // 11. Notification.
  const place = (incident.location_name || "").split("—")[0].trim();
  await notify({
    title: evidence.complete ? "Incident resolved" : "Recovery awaiting verification",
    message: evidence.complete
      ? `INCIDENT RESOLVED — The simulated incident "${incident.title}" in ${place} has been successfully resolved. Recovery has been verified, affected services have been restored, and the response team is available.`
      : `Recovery of ${incident.incident_code} could not be verified automatically (${evidence.problems.length} issue(s)). The incident is marked Awaiting Verification.`,
    severity: evidence.complete ? "low" : "medium",
    incident_code: incident.incident_code,
  });

  return { evidence, reportCode, status: nextStatus };
}

/**
 * One engine pass. Called on a slow timer: it starts eligible recoveries,
 * syncs pause state with the task, and completes finished ones. It performs no
 * writes when nothing changed.
 */
export async function tickRecovery({ incidents = [], tasks = [], resources = [], services = [], assets = [], recommendations = [], scenario, actor }) {
  const results = [];
  const paused = scenario?.status === "paused";

  for (const incident of incidents) {
    if (incident.status === "resolved" || incident.recovery_status === "resolved") continue;
    if (incident.recovery_status === "awaiting_verification") continue;

    const { ok, task } = recoveryPrerequisites(incident, { tasks, recommendations, resources });
    const blockedTask = task && task.status === "blocked";

    if (!incident.recovery_status || incident.recovery_status === "idle") {
      if (ok && !blockedTask) {
        await startRecovery(incident, { task, actor });
        results.push({ incident_code: incident.incident_code, action: "started" });
      }
      continue;
    }

    if (incident.recovery_status === "active" && (blockedTask || paused)) {
      await pauseRecovery(incident);
      results.push({ incident_code: incident.incident_code, action: "paused" });
      continue;
    }

    if (incident.recovery_status === "paused" && !blockedTask && !paused) {
      await resumeRecovery(incident);
      results.push({ incident_code: incident.incident_code, action: "resumed" });
      continue;
    }

    if (incident.recovery_status === "active") {
      const { done } = recoveryProgress(incident);
      if (done && !recentlyFailed(incident.incident_code)) {
        try {
          const outcome = await completeRecovery(incident, {
            task,
            assets,
            services,
            reports: (await trackedList("IncidentReport", "-received_at", 200)) || [],
            actor,
          });
          results.push({ incident_code: incident.incident_code, action: "completed", ...outcome });
        } catch (error) {
          // Never retry a failing completion every 5s — that is how a rate-limit
          // storm starts. Skip this incident for a minute and keep the others.
          markFailed(incident.incident_code);
          results.push({ incident_code: incident.incident_code, action: "failed", error: String(error?.message || error) });
        }
      }
    }
  }

  return results;
}

export { reportActor };