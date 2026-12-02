import { Link } from "@tanstack/react-router";
import { ListChecks, ArrowRight, AlertTriangle } from "lucide-react";
import Panel from "@/components/command/Panel";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";
import { StatusBadge } from "@/components/command/SeverityBadge";
import { isActiveTask } from "@/lib/tasks";

export default function CriticalTasks() {
  const { tasks } = useOps();
  const { t } = useI18n();
  const list = tasks
    .filter(isActiveTask)
    .sort((a, b) => {
      const w = { critical: 0, high: 1, medium: 2, low: 3 };
      return (w[a.priority] ?? 9) - (w[b.priority] ?? 9);
    })
    .slice(0, 5);

  return (
    <Panel
      title={t("dash.tasks")}
      icon={ListChecks}
      bodyClassName="p-0"
      action={
        <Link to="/tasks" className="flex items-center gap-1 text-[10px] font-medium text-primary hover:underline">
          {t("common.view_all")} <ArrowRight className="h-3 w-3 rtl:rotate-180" />
        </Link>
      }
    >
      {list.length === 0 ? (
        <p className="p-5 text-center text-xs text-muted-foreground">{t("dash.no_tasks")}</p>
      ) : (
        <ul>
          {list.map((task, idx) => {
            const overdue = task.due_at && new Date(task.due_at).getTime() < Date.now();
            return (
              <li key={task.id || idx} className="border-b border-border/50 px-3 py-2 last:border-0">
                <div className="flex items-start gap-1.5">
                  {overdue ? <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0 text-sev-critical" /> : null}
                  <div className="min-w-0">
                    <div className="truncate text-[12px] font-medium leading-tight">{task.title}</div>
                    <div className="mt-1 flex items-center gap-1.5">
                      <StatusBadge status={task.status} prefix="taskstat" />
                      <span className="truncate text-[10px] text-muted-foreground">
                        {task.assigned_team || t("common.unassigned")}
                      </span>
                    </div>
                  </div>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </Panel>
  );
}