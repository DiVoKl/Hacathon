import { cn } from "@/lib/utils";

const TONES = {
  default: "text-foreground",
  critical: "text-sev-critical",
  high: "text-sev-high",
  medium: "text-sev-medium",
  ok: "text-sev-ok",
  info: "text-sev-info",
};

export default function KpiCard({ label, value, suffix, sub, tone = "default", icon: Icon, onClick }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={!onClick}
      className={cn(
        "group relative flex flex-col gap-1 rounded-lg border border-border bg-card/70 p-3 text-start transition-colors",
        onClick ? "hover:border-primary/50 hover:bg-card" : "cursor-default"
      )}
    >
      <div className="flex items-center gap-1.5">
        {Icon ? <Icon className={cn("h-3 w-3", TONES[tone])} /> : null}
        <span className="truncate text-[9.5px] font-medium uppercase tracking-[0.13em] text-muted-foreground">
          {label}
        </span>
      </div>
      <div className="flex items-baseline gap-1">
        <span className={cn("tnum font-heading text-2xl font-bold leading-none", TONES[tone])}>{value}</span>
        {suffix ? <span className="text-[11px] font-medium text-muted-foreground">{suffix}</span> : null}
      </div>
      {sub ? <span className="truncate text-[10px] text-muted-foreground/80">{sub}</span> : null}
    </button>
  );
}