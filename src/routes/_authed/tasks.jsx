import { useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { Plus, LayoutGrid, Table2, AlertTriangle } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import SeverityBadge, { StatusBadge } from "@/components/command/SeverityBadge";
import TaskBoard from "@/components/tasks/TaskBoard";
import TaskForm from "@/components/tasks/TaskForm";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";
import { isActiveTask, transitionTask } from "@/lib/tasks";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/_authed/tasks")({
  head: () => ({ meta: [{ title: "Tasks & Operations — NEXUS" }] }),
  component: TasksPage,
});

function TasksPage() {
  const { tasks, resources, refresh, permissions, user } = useOps();
  const { t } = useI18n();
  const [view, setView] = useState("board");
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(null);

  // Statuses that need evidence are completed in the form rather than by a bare drag.
  const EVIDENCE_STATUSES = ["blocked", "completed", "canceled"];

  const move = async (task, status) => {
    if (task.status === status) return;
    if (EVIDENCE_STATUSES.includes(status)) {
      setEditing({ ...task, _suggested: status });
      setFormOpen(true);
      return;
    }
    const result = await transitionTask({
      task,
      next: status,
      teams: resources,
      tasks,
      actor: user?.full_name || user?.email || "Operator",
    });
    if (!result.ok) {
      toast.error(t(result.error));
      return;
    }
    await refresh();
    toast.success(t("common.saved"));
  };

  const criticalOpen = tasks.filter(
    (x) => isActiveTask(x) && (x.status === "blocked" || !x.assigned_team || (x.due_at && new Date(x.due_at) < new Date()))
  );

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-end gap-2">
        <div>
          <h1 className="font-heading text-lg font-bold leading-tight">{t("task.title")}</h1>
          <p className="text-[11px] text-muted-foreground">{t("task.subtitle")}</p>
        </div>
        <div className="ms-auto flex items-center gap-1.5">
          <div className="flex rounded border border-border">
            <button
              onClick={() => setView("board")}
              className={cn("flex items-center gap-1 px-2 py-1 text-[11px]", view === "board" ? "bg-primary/15 text-primary" : "text-muted-foreground")}
            >
              <LayoutGrid className="h-3 w-3" /> {t("task.board")}
            </button>
            <button
              onClick={() => setView("table")}
              className={cn("flex items-center gap-1 px-2 py-1 text-[11px]", view === "table" ? "bg-primary/15 text-primary" : "text-muted-foreground")}
            >
              <Table2 className="h-3 w-3" /> {t("task.table")}
            </button>
          </div>
          {permissions.create ? (
            <Button size="sm" className="gap-1" onClick={() => { setEditing(null); setFormOpen(true); }}>
              <Plus className="h-3.5 w-3.5" /> {t("task.new")}
            </Button>
          ) : null}
        </div>
      </div>

      {criticalOpen.length ? (
        <div className="flex items-center gap-2 rounded-lg border border-sev-high/40 bg-sev-high/10 px-3 py-1.5 text-[11.5px] text-sev-high">
          <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
          {criticalOpen.length} {t("dash.ai_tasks").replace("{count}", "")}
        </div>
      ) : null}

      {view === "board" ? (
        <TaskBoard tasks={tasks} onMove={move} onSelect={(task) => { setEditing(task); setFormOpen(true); }} />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-border bg-card/60">
          <table className="w-full min-w-[820px] text-start">
            <thead>
              <tr className="border-b border-border text-[9.5px] uppercase tracking-[0.12em] text-muted-foreground">
                <th className="px-2.5 py-2 text-start">{t("common.name")}</th>
                <th className="px-2.5 py-2 text-start">{t("inc.code")}</th>
                <th className="px-2.5 py-2 text-start">{t("common.priority")}</th>
                <th className="px-2.5 py-2 text-start">{t("task.assignee")}</th>
                <th className="px-2.5 py-2 text-start">{t("common.due")}</th>
                <th className="px-2.5 py-2 text-start">{t("common.status")}</th>
                <th className="px-2.5 py-2 text-start">{t("common.progress")}</th>
              </tr>
            </thead>
            <tbody>
              {tasks.map((task) => (
                <tr
                  key={task.id || task.title}
                  onClick={() => { setEditing(task); setFormOpen(true); }}
                  className="cursor-pointer border-b border-border/50 last:border-0 hover:bg-accent/60"
                >
                  <td className="max-w-[280px] px-2.5 py-1.5">
                    <div className="truncate text-[12px] font-medium">{task.title}</div>
                    <div className="truncate text-[10px] text-muted-foreground">{task.assigned_org}</div>
                  </td>
                  <td className="tnum px-2.5 py-1.5 font-mono text-[10px] text-muted-foreground">{task.incident_code || "—"}</td>
                  <td className="px-2.5 py-1.5"><SeverityBadge level={task.priority} /></td>
                  <td className="max-w-[140px] truncate px-2.5 py-1.5 text-[11px] text-muted-foreground">{task.assigned_team || t("common.unassigned")}</td>
                  <td className="whitespace-nowrap px-2.5 py-1.5 text-[10px] text-muted-foreground">
                    {task.due_at ? new Date(task.due_at).toLocaleString("en-GB", { timeZone: "Asia/Jerusalem", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }) : "—"}
                  </td>
                  <td className="px-2.5 py-1.5"><StatusBadge status={task.status} prefix="taskstat" /></td>
                  <td className="tnum px-2.5 py-1.5 text-[11px]">{task.completion || 0}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {formOpen ? (
        <TaskForm open={formOpen} onOpenChange={setFormOpen} task={editing} pendingStatus={editing?._suggested} />
      ) : null}
    </div>
  );
}