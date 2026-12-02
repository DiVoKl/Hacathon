import { Link } from "@tanstack/react-router";
import { NAV_ITEMS } from "@/lib/nav";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { useOps } from "@/lib/OpsContext";
import { isActiveTask } from "@/lib/tasks";

export default function SidebarNav({ path, onNavigate }) {
  const { t } = useI18n();
  const { incidents, tasks, recommendations } = useOps();
  const openIncidents = incidents.filter((i) => i.status !== "resolved").length;
  const pendingDecisions = recommendations.filter((r) => r.status === "pending").length;
  const openTasks = tasks.filter(isActiveTask).length;

  const badgeFor = (key) => {
    if (key === "nav.incidents") return openIncidents || null;
    if (key === "nav.tasks") return openTasks || null;
    if (key === "nav.assistant") return pendingDecisions || null;
    return null;
  };

  return (
    <nav className="flex-1 space-y-0.5 overflow-y-auto p-2 scroll-thin">
      {NAV_ITEMS.map((item) => {
        const active = item.exact ? path === item.to : path === item.to || path.startsWith(`${item.to}/`);
        const Icon = item.icon;
        const badge = badgeFor(item.key);
        return (
          <Link
            key={item.to}
            to={item.to}
            onClick={onNavigate}
            className={cn(
              "group flex items-center gap-2.5 rounded-md px-2.5 py-2 text-[12.5px] transition-colors",
              active
                ? "bg-primary/12 font-semibold text-primary ring-1 ring-inset ring-primary/25"
                : "text-muted-foreground hover:bg-accent hover:text-foreground"
            )}
          >
            <Icon className={cn("h-4 w-4 shrink-0", active ? "text-primary" : "text-muted-foreground/80")} />
            <span className="truncate">{t(item.key)}</span>
            {badge ? (
              <span
                className={cn(
                  "tnum ms-auto rounded px-1.5 py-px text-[10px] font-semibold",
                  active ? "bg-primary/20 text-primary" : "bg-muted text-muted-foreground"
                )}
              >
                {badge}
              </span>
            ) : null}
          </Link>
        );
      })}
    </nav>
  );
}