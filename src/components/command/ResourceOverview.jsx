import { Link } from "@tanstack/react-router";
import { Boxes, ArrowRight } from "lucide-react";
import Panel from "@/components/command/Panel";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const STATUS_TONE = {
  available: "bg-sev-ok",
  assigned: "bg-sev-info",
  en_route: "bg-sev-medium",
  operational: "bg-sev-critical",
  unavailable: "bg-muted-foreground/40",
};

export default function ResourceOverview() {
  const { resources } = useOps();
  const { t } = useI18n();
  const statuses = ["available", "assigned", "en_route", "operational", "unavailable"];
  const total = resources.length || 1;

  return (
    <Panel
      title={t("dash.resources")}
      icon={Boxes}
      action={
        <Link to="/resources" className="flex items-center gap-1 text-[10px] font-medium text-primary hover:underline">
          {t("common.view_all")} <ArrowRight className="h-3 w-3 rtl:rotate-180" />
        </Link>
      }
      bodyClassName="p-3"
    >
      <div className="flex h-2 overflow-hidden rounded-full bg-muted">
        {statuses.map((s) => {
          const count = resources.filter((r) => r.status === s).length;
          if (!count) return null;
          return <div key={s} className={cn("h-full", STATUS_TONE[s])} style={{ width: `${(count / total) * 100}%` }} />;
        })}
      </div>
      <ul className="mt-3 space-y-1.5">
        {statuses.map((s) => {
          const count = resources.filter((r) => r.status === s).length;
          return (
            <li key={s} className="flex items-center gap-2 text-[11px]">
              <span className={cn("h-1.5 w-1.5 rounded-full", STATUS_TONE[s])} />
              <span className="text-muted-foreground">{t(`resstat.${s}`)}</span>
              <span className="tnum ms-auto font-semibold">{count}</span>
            </li>
          );
        })}
      </ul>
    </Panel>
  );
}