import { useNavigate } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";
import SeverityBadge from "@/components/command/SeverityBadge";
import { useI18n } from "@/lib/i18n";
import { effectiveScore } from "@/lib/risk";
import { timeAgo } from "@/lib/demoData";
import { cn } from "@/lib/utils";

export default function IncidentRow({ incident, onSelect }) {
  const { t, locale } = useI18n();
  const navigate = useNavigate();
  const score = effectiveScore(incident);
  const handle = () => (onSelect ? onSelect(incident) : navigate({ to: "/incidents" }));

  return (
    <button
      type="button"
      onClick={handle}
      className="group flex w-full items-center gap-2.5 border-b border-border/50 px-3 py-2 text-start transition-colors last:border-0 hover:bg-accent/60"
    >
      <div className="flex w-9 shrink-0 flex-col items-center">
        <span
          className={cn(
            "tnum font-heading text-[13px] font-bold leading-none",
            score.score >= 80 ? "text-sev-critical" : score.score >= 60 ? "text-sev-high" : score.score >= 30 ? "text-sev-medium" : "text-sev-low"
          )}
        >
          {score.score}
        </span>
        <span className="text-[8px] uppercase tracking-[0.1em] text-muted-foreground">risk</span>
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-1.5">
          <span className="tnum shrink-0 font-mono text-[9.5px] text-muted-foreground">{incident.incident_code}</span>
          <SeverityBadge level={incident.severity} />
          {incident.confidence === "unverified" ? (
            <span className="rounded border border-dashed border-sev-medium/60 px-1 text-[8.5px] uppercase tracking-[0.08em] text-sev-medium">
              {t("conf.unverified")}
            </span>
          ) : null}
        </div>
        <div className="mt-0.5 truncate text-[12.5px] font-medium leading-tight group-hover:text-primary">
          {incident.title}
        </div>
        <div className="mt-0.5 flex items-center gap-1.5 text-[10px] text-muted-foreground">
          <span className="truncate">{incident.assigned_team || t("common.unassigned")}</span>
          <span>·</span>
          <span className="shrink-0">{timeAgo(incident.detected_at, locale)}</span>
        </div>
      </div>
      <ChevronRight className="h-3.5 w-3.5 shrink-0 text-muted-foreground/50 rtl:rotate-180" />
    </button>
  );
}