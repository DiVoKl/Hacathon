import { useEffect, useState } from "react";
import { toast } from "sonner";
import { AlertTriangle } from "lucide-react";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { base44 } from "@/api/base44Client";
import { useI18n } from "@/lib/i18n";
import { useOps } from "@/lib/OpsContext";
import { logEvent } from "@/lib/incidentOps";
import { TASK_STATUSES, nextTaskCode, teamCapacity, teamWorkload, validateTransition } from "@/lib/tasks";

const PRIORITIES = ["low", "medium", "high", "critical"];

const EMPTY = {
  title: "",
  description: "",
  incident_code: "",
  priority: "high",
  assigned_org: "",
  assigned_team: "",
  due_at: "",
  status: "new",
  completion: 0,
  blocker: "",
  outcome: "",
  cancel_reason: "",
  assignment_note: "",
  dependencies: [],
};

export default function TaskForm({ open, onOpenChange, task, pendingStatus }) {
  const { t } = useI18n();
  const { incidents, resources, tasks, refresh, user } = useOps();
  const [values, setValues] = useState(EMPTY);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) return;
    if (task) {
      setValues({
        ...EMPTY,
        ...task,
        status: pendingStatus || task.status || "new",
        due_at: task.due_at ? task.due_at.slice(0, 16) : "",
      });
    } else {
      setValues(EMPTY);
    }
  }, [open, task, pendingStatus]);

  const set = (k, v) => setValues((p) => ({ ...p, [k]: v }));

  const team = resources.find((r) => r.name === values.assigned_team);
  const workload = teamWorkload(tasks, values.assigned_team, task?.id);
  const capacity = team ? teamCapacity(team) : null;
  const atCapacity = Boolean(team) && workload >= capacity;

  const submit = async () => {
    if (!values.title.trim()) {
      toast.error(t("common.required"));
      return;
    }
    setSaving(true);
    try {
      const payload = {
        ...values,
        due_at: values.due_at ? new Date(values.due_at).toISOString() : "",
        completion: values.status === "completed" ? 100 : Number(values.completion) || 0,
      };
      const actor = user?.full_name || user?.email || "Operator";

      if (task?.id) {
        const result = validateTransition({ task, next: payload.status, patch: payload, teams: resources, tasks });
        if (!result.ok) {
          toast.error(t(result.error));
          return;
        }
        await base44.entities.Task.update(task.id, { ...payload, ...result.patch });
        await logEvent({
          event_type: "task_created",
          title: `Task updated: ${payload.title} (${task.status || "new"} → ${payload.status})`,
          description: payload.outcome || payload.blocker || payload.cancel_reason || "",
          incident_code: payload.incident_code,
          severity: payload.priority,
          actor,
        });
      } else {
        if (payload.status === "assigned" && !payload.assigned_team) {
          toast.error(t("task.error.team"));
          return;
        }
        if (payload.status === "blocked" && !payload.blocker.trim()) {
          toast.error(t("task.error.blocker"));
          return;
        }
        if (atCapacity && !payload.assignment_note.trim()) {
          toast.error(t("task.error.capacity"));
          return;
        }
        await base44.entities.Task.create({
          ...payload,
          task_code: nextTaskCode(tasks),
          status_history: [`${new Date().toISOString()} · created as ${payload.status}`],
          is_simulated: false,
        });
        await logEvent({
          event_type: "task_created",
          title: `Task created: ${payload.title}`,
          description: payload.description,
          incident_code: payload.incident_code,
          severity: payload.priority,
          actor,
        });
      }

      await refresh();
      toast.success(t("common.saved"));
      onOpenChange(false);
    } catch (error) {
      toast.error(error?.message || t("common.save_failed"));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[88vh] max-w-lg overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="text-base">{task?.id ? t("common.edit") : t("task.new")}</DialogTitle>
        </DialogHeader>
        <div className="grid gap-2.5 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <Label className="text-[11px]">{t("common.name")}</Label>
            <Input value={values.title} onChange={(e) => set("title", e.target.value)} className="mt-1" />
          </div>
          <div className="sm:col-span-2">
            <Label className="text-[11px]">{t("common.description")}</Label>
            <Textarea value={values.description} onChange={(e) => set("description", e.target.value)} rows={2} className="mt-1" />
          </div>
          <div>
            <Label className="text-[11px]">{t("inc.code")}</Label>
            <Select value={values.incident_code || "none"} onValueChange={(v) => set("incident_code", v === "none" ? "" : v)}>
              <SelectTrigger className="mt-1"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="none">{t("common.none")}</SelectItem>
                {incidents.map((i) => <SelectItem key={i.incident_code} value={i.incident_code}>{i.incident_code}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div>
            <Label className="text-[11px]">{t("common.priority")}</Label>
            <Select value={values.priority} onValueChange={(v) => set("priority", v)}>
              <SelectTrigger className="mt-1"><SelectValue /></SelectTrigger>
              <SelectContent>{PRIORITIES.map((p) => <SelectItem key={p} value={p}>{t(`sev.${p}`)}</SelectItem>)}</SelectContent>
            </Select>
          </div>
          <div>
            <Label className="text-[11px]">{t("common.organization")}</Label>
            <Input value={values.assigned_org} onChange={(e) => set("assigned_org", e.target.value)} className="mt-1" />
          </div>
          <div>
            <Label className="text-[11px]">{t("task.assignee")}</Label>
            <Select value={values.assigned_team || "none"} onValueChange={(v) => set("assigned_team", v === "none" ? "" : v)}>
              <SelectTrigger className="mt-1"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="none">{t("common.unassigned")}</SelectItem>
                {resources.map((r) => (
                  <SelectItem key={r.id || r.name} value={r.name}>
                    {r.name} · {teamWorkload(tasks, r.name, task?.id)}/{teamCapacity(r)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div>
            <Label className="text-[11px]">{t("common.due")}</Label>
            <Input type="datetime-local" value={values.due_at} onChange={(e) => set("due_at", e.target.value)} className="mt-1" />
          </div>
          <div>
            <Label className="text-[11px]">{t("common.status")}</Label>
            <Select value={values.status} onValueChange={(v) => set("status", v)}>
              <SelectTrigger className="mt-1"><SelectValue /></SelectTrigger>
              <SelectContent>{TASK_STATUSES.map((s) => <SelectItem key={s} value={s}>{t(`taskstat.${s}`)}</SelectItem>)}</SelectContent>
            </Select>
          </div>

          {atCapacity ? (
            <div className="sm:col-span-2 rounded border border-sev-high/40 bg-sev-high/10 p-2">
              <p className="flex items-center gap-1.5 text-[11px] text-sev-high">
                <AlertTriangle className="h-3 w-3 shrink-0" />
                {values.assigned_team} — {t("task.workload")} {workload}/{capacity}. {t("task.error.capacity")}
              </p>
              <Label className="mt-1.5 block text-[11px]">{t("task.override_note")}</Label>
              <Input value={values.assignment_note} onChange={(e) => set("assignment_note", e.target.value)} className="mt-1" />
            </div>
          ) : null}

          {values.status === "blocked" ? (
            <div className="sm:col-span-2">
              <Label className="text-[11px]">{t("task.blocker")}</Label>
              <Textarea value={values.blocker} onChange={(e) => set("blocker", e.target.value)} rows={2} className="mt-1" />
            </div>
          ) : null}

          {values.status === "completed" ? (
            <div className="sm:col-span-2">
              <Label className="text-[11px]">{t("task.outcome")}</Label>
              <Textarea value={values.outcome} onChange={(e) => set("outcome", e.target.value)} rows={2} className="mt-1" />
            </div>
          ) : null}

          {values.status === "canceled" ? (
            <div className="sm:col-span-2">
              <Label className="text-[11px]">{t("task.cancel_reason")}</Label>
              <Textarea value={values.cancel_reason} onChange={(e) => set("cancel_reason", e.target.value)} rows={2} className="mt-1" />
            </div>
          ) : null}

          <div className="sm:col-span-2">
            <Label className="text-[11px]">{t("common.progress")} — {values.completion}%</Label>
            <input type="range" min="0" max="100" value={values.completion} onChange={(e) => set("completion", Number(e.target.value))} className="mt-1 w-full accent-[hsl(var(--primary))]" />
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>{t("common.cancel")}</Button>
          <Button onClick={submit} disabled={saving}>{saving ? "…" : t("common.save")}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}