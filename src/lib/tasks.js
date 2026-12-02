import { base44 } from "@/api/base44Client";
import { logEvent } from "@/lib/incidentOps";

/**
 * Task lifecycle (R061-R070).
 * New → Assigned → In Progress → Blocked → Completed | Canceled.
 * Reopening a completed/canceled task is a recorded transition, never a delete.
 */
export const TASK_STATUSES = ["new", "assigned", "in_progress", "blocked", "completed", "canceled"];
export const ACTIVE_TASK_STATUSES = ["new", "assigned", "in_progress", "blocked"];

export const isActiveTask = (task) => ACTIVE_TASK_STATUSES.includes(task?.status);
export const isClosedTask = (task) => task?.status === "completed" || task?.status === "canceled";

/** A team with no declared capacity is treated as capacity 1 (documented default). */
export function teamCapacity(team) {
  const n = Number(team?.capacity);
  return Number.isFinite(n) && n > 0 ? n : 1;
}

/** Active tasks currently held by a team, excluding the task being edited. */
export function teamWorkload(tasks = [], teamName, excludeId) {
  if (!teamName) return 0;
  return tasks.filter((t) => t.assigned_team === teamName && t.id !== excludeId && isActiveTask(t)).length;
}

export function nextTaskCode(tasks = []) {
  const year = new Date().getFullYear();
  const max = tasks.reduce((m, t) => {
    const n = Number(String(t.task_code || "").split("-").pop());
    return Number.isFinite(n) && n > m ? n : m;
  }, 0);
  return `TSK-${year}-${String(max + 1).padStart(3, "0")}`;
}

const fail = (error) => ({ ok: false, error, patch: {} });

/**
 * Validates a lifecycle transition and returns the fields to persist.
 * `teams` = Resource rows, `tasks` = current task rows (for capacity).
 */
export function validateTransition({ task = {}, next, patch = {}, teams = [], tasks = [] }) {
  const from = task.status || "new";
  if (from === next) return { ok: true, error: null, patch: {} };
  if (!TASK_STATUSES.includes(next)) return fail("task.error.transition");

  const reopening = isClosedTask(task) && ["new", "assigned", "in_progress"].includes(next);
  const teamName = String(patch.assigned_team ?? task.assigned_team ?? "").trim();
  const note = String(patch.assignment_note ?? "").trim();

  if (next === "new" && !reopening) return fail("task.error.transition");

  if (next === "assigned" || next === "in_progress") {
    if (!teamName) return fail("task.error.team");
    const team = teams.find((t) => t.name === teamName);
    if (teams.length && !team) return fail("task.error.team");
    if (next === "assigned" && team) {
      const used = teamWorkload(tasks, teamName, task.id);
      if (used >= teamCapacity(team) && !note) return fail("task.error.capacity");
    }
  }

  if (next === "blocked" && !String(patch.blocker ?? task.blocker ?? "").trim()) return fail("task.error.blocker");
  if (next === "completed" && !String(patch.outcome ?? "").trim()) return fail("task.error.outcome");
  if (next === "canceled" && !String(patch.cancel_reason ?? "").trim()) return fail("task.error.cancel");

  const now = new Date().toISOString();
  const history = [...(task.status_history || [])];
  if (reopening) {
    const previous = `${now} · reopened from ${from}${task.completed_at ? ` (completed at ${task.completed_at})` : ""}${
      task.outcome ? ` · previous outcome: ${task.outcome}` : ""
    }${task.cancel_reason ? ` · cancel reason: ${task.cancel_reason}` : ""}`;
    history.push(previous);
  }
  history.push(`${now} · ${from} → ${next}`);

  const nextPatch = { ...patch, status: next, status_history: history };
  if (next === "completed") {
    nextPatch.completed_at = now;
    nextPatch.completion = 100;
  }
  if (reopening) {
    nextPatch.completed_at = "";
    nextPatch.completion = 0;
  }
  return { ok: true, error: null, patch: nextPatch };
}

/** Applies a validated transition, records the timeline entry and returns the row. */
export async function transitionTask({ task, next, patch = {}, teams = [], tasks = [], actor }) {
  const result = validateTransition({ task, next, patch, teams, tasks });
  if (!result.ok) return result;

  const updated = await base44.entities.Task.update(task.id, result.patch);
  await logEvent({
    event_type: next === "completed" ? "task_completed" : "task_created",
    title: `Task ${task.title}: ${task.status || "new"} → ${next}`,
    description: result.patch.outcome || result.patch.blocker || result.patch.cancel_reason || "",
    incident_code: task.incident_code,
    severity: task.priority,
    actor,
  });
  return { ok: true, error: null, task: updated };
}