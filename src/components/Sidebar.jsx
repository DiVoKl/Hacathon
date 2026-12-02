import { useRouterState } from "@tanstack/react-router";
import { ShieldAlert } from "lucide-react";
import SidebarNav from "@/components/SidebarNav";
import { useI18n } from "@/lib/i18n";
import { useOps } from "@/lib/OpsContext";

export default function Sidebar() {
  const { t } = useI18n();
  const { usingDemo, user } = useOps();
  const path = useRouterState({ select: (s) => s.location.pathname });

  return (
    <aside className="hidden w-[236px] shrink-0 flex-col border-e border-border bg-card/40 lg:flex">
      <div className="flex h-[60px] shrink-0 items-center gap-2.5 border-b border-border px-3.5">
        <div className="grid h-8 w-8 place-items-center rounded bg-primary/15 ring-1 ring-primary/40">
          <ShieldAlert className="h-4 w-4 text-primary" />
        </div>
        <div className="min-w-0 leading-tight">
          <div className="font-heading text-[15px] font-extrabold tracking-[0.06em]">NEXUS</div>
          <div className="truncate text-[9px] uppercase tracking-[0.16em] text-muted-foreground">
            {t("app.subtitle")}
          </div>
        </div>
      </div>
      <SidebarNav path={path} />
      <div className="shrink-0 border-t border-border p-3">
        <div className="flex items-center gap-1.5 text-[9.5px] uppercase tracking-[0.14em] text-muted-foreground">
          <span className={`h-1.5 w-1.5 rounded-full ${usingDemo ? "bg-sev-medium" : "bg-sev-ok"}`} />
          {usingDemo ? t("app.demo_data") : t("app.live_data")}
        </div>
        <div className="mt-1 truncate text-[10.5px] text-muted-foreground/70">{user?.full_name || user?.email}</div>
      </div>
    </aside>
  );
}