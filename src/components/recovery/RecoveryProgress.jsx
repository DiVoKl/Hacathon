import useNow from "@/hooks/use-now";
import { recoveryProgress, formatRemaining } from "@/lib/recovery";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/** Live countdown + progress bar, derived locally from stored timestamps. */
export default function RecoveryProgress({ incident, className }) {
  const now = useNow(1000);
  const { t } = useI18n();

  const started = incident?.recovery_status === "active" || incident?.recovery_status === "paused";
  const settled = incident?.recovery_status === "resolved" || incident?.recovery_status === "awaiting_verification";
  if (!started && !settled) return null;

  const state = recoveryProgress(incident, now);
  const progress = settled ? 100 : state.progress;
  const paused = incident.recovery_status === "paused";

  return (
    <div className={cn("rounded border border-border bg-card/60 p-2", className)}>
      <div className="flex items-center justify-between text-[10px]">
        <span className="font-semibold uppercase tracking-[0.12em] text-muted-foreground">{t("recovery.title")}</span>
        <span className="tnum font-bold">{progress}%</span>
      </div>
      <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-muted">
        <div
          className="h-full rounded-full transition-[width] duration-500"
          style={{ width: `${progress}%`, background: progress >= 100 ? "hsl(var(--sev-ok))" : paused ? "hsl(var(--sev-medium))" : "hsl(var(--primary))" }}
        />
      </div>
      <div className="mt-1 flex items-center justify-between text-[10px]">
        <span className={cn("text-muted-foreground", paused && "font-semibold text-sev-medium")}>
          {paused ? t("recovery.paused") : settled ? t(`recovery.${incident.recovery_status}`) : t("recovery.remaining")}
        </span>
        <span className="tnum font-semibold">
          {settled ? "00:00" : formatRemaining(state.remainingMs)}
        </span>
      </div>
      {incident.recovery_status === "awaiting_verification" ? (
        <p className="mt-1 text-[9.5px] text-sev-medium">{t("recovery.awaiting_hint")}</p>
      ) : null}
    </div>
  );
}