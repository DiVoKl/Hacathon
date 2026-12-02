import { cn } from "@/lib/utils";
import { useI18n } from "@/lib/i18n";

const STYLES = {
  critical: "bg-sev-critical/15 text-sev-critical border-sev-critical/45",
  high: "bg-sev-high/15 text-sev-high border-sev-high/45",
  medium: "bg-sev-medium/15 text-sev-medium border-sev-medium/45",
  low: "bg-sev-low/15 text-sev-low border-sev-low/45",
  ok: "bg-sev-ok/15 text-sev-ok border-sev-ok/45",
  info: "bg-sev-info/15 text-sev-info border-sev-info/45",
  provisional: "bg-sev-info/10 text-sev-info border-sev-info/40 border-dashed",
  neutral: "bg-muted text-muted-foreground border-border",
};

export const DOT = {
  critical: "bg-sev-critical",
  high: "bg-sev-high",
  medium: "bg-sev-medium",
  low: "bg-sev-low",
  ok: "bg-sev-ok",
  info: "bg-sev-info",
  provisional: "bg-sev-info/60",
  neutral: "bg-muted-foreground",
};

export const SEV_COLOR = {
  critical: "hsl(var(--sev-critical))",
  high: "hsl(var(--sev-high))",
  medium: "hsl(var(--sev-medium))",
  low: "hsl(var(--sev-low))",
  ok: "hsl(var(--sev-ok))",
  info: "hsl(var(--sev-info))",
};

export default function SeverityBadge({ level = "low", label, className, dot = true }) {
  const { t } = useI18n();
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded border px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em]",
        STYLES[level] || STYLES.neutral,
        className
      )}
    >
      {dot && <span className={cn("h-1.5 w-1.5 rounded-full", DOT[level] || DOT.neutral)} />}
      {label || t(`sev.${level}`)}
    </span>
  );
}

export function StatusBadge({ status, prefix = "stat", className }) {
  const { t } = useI18n();
  const tone =
    status === "resolved" || status === "completed" || status === "operational"
      ? "ok"
      : status === "blocked" || status === "unavailable"
      ? "critical"
      : status === "in_progress" || status === "responding" || status === "degraded" || status === "en_route"
      ? "info"
      : status === "at_risk" || status === "confirmed"
      ? "medium"
      : "neutral";
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded border px-1.5 py-0.5 text-[10px] font-medium",
        STYLES[tone],
        className
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", DOT[tone])} />
      {t(`${prefix}.${status}`)}
    </span>
  );
}