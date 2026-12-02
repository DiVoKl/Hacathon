import { Link } from "@tanstack/react-router";
import { History, ArrowRight } from "lucide-react";
import Panel from "@/components/command/Panel";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";
import { formatClock } from "@/lib/demoData";
import { cn } from "@/lib/utils";
import { DOT } from "@/components/command/SeverityBadge";

export default function TimelineFeed() {
  const { timeline } = useOps();
  const { t, locale } = useI18n();
  const events = [...timeline]
    .sort((a, b) => new Date(b.occurred_at) - new Date(a.occurred_at))
    .slice(0, 6);

  return (
    <Panel
      title={t("dash.timeline")}
      icon={History}
      bodyClassName="p-0"
      action={
        <Link to="/timeline" className="flex items-center gap-1 text-[10px] font-medium text-primary hover:underline">
          {t("common.view_all")} <ArrowRight className="h-3 w-3 rtl:rotate-180" />
        </Link>
      }
    >
      {events.length === 0 ? (
        <p className="p-5 text-center text-xs text-muted-foreground">{t("common.no_data")}</p>
      ) : (
        <ol className="relative ms-4 border-s border-border/70 py-2">
          {events.map((e, idx) => (
            <li key={e.id || idx} className="relative ps-3 pe-3 py-1.5">
              <span
                className={cn(
                  "absolute -start-[3.5px] top-2.5 h-1.5 w-1.5 rounded-full ring-2 ring-card",
                  DOT[e.severity] || DOT.info
                )}
              />
              <div className="flex items-baseline gap-1.5">
                <span className="tnum font-mono text-[10px] text-muted-foreground">{formatClock(e.occurred_at, locale)}</span>
                <span className="truncate text-[11.5px] font-medium leading-tight">{e.title}</span>
              </div>
            </li>
          ))}
        </ol>
      )}
    </Panel>
  );
}