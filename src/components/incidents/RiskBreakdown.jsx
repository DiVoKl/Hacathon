import { RISK_FACTOR_KEYS, RISK_WEIGHTS, computeRisk, effectiveScore } from "@/lib/risk";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const LABEL_KEY = {
  service_criticality: "inc.service_crit",
  operational_impact: "inc.impact",
  urgency: "inc.urgency",
};

export default function RiskBreakdown({ incident, compact }) {
  const { t } = useI18n();
  const { breakdown, provisional, missing, danger, explanation } = computeRisk(incident);
  const effective = effectiveScore(incident);
  const score = effective.score;
  const level = effective.level;
  const legacy = effective.model_version === "legacy";

  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap items-baseline gap-2">
        <span
          className={cn(
            "tnum font-heading text-2xl font-bold leading-none",
            level === "critical" ? "text-sev-critical" : level === "high" ? "text-sev-high" : level === "medium" ? "text-sev-medium" : level === "provisional" ? "text-sev-info" : "text-sev-low"
          )}
        >
          {score == null ? "—" : score}
        </span>
        <span className="text-[10px] uppercase tracking-[0.12em] text-muted-foreground">
          / 100 · {t(`sev.${level}`)}
        </span>
        {danger ? (
          <span className="rounded border border-sev-critical/50 bg-sev-critical/15 px-1.5 py-0.5 text-[9.5px] font-semibold uppercase tracking-[0.08em] text-sev-critical">
            {t("risk.danger")}
          </span>
        ) : null}
      </div>

      {legacy ? (
        <p className="rounded border border-border bg-muted/40 px-1.5 py-1 text-[9.5px] leading-snug text-muted-foreground">
          {t("risk.legacy")}
        </p>
      ) : null}

      {provisional ? (
        <p className="rounded border border-sev-info/40 bg-sev-info/10 px-1.5 py-1 text-[9.5px] leading-snug text-sev-info">
          {t("risk.provisional")}: {missing.map((k) => t(LABEL_KEY[k])).join(", ")}
        </p>
      ) : null}

      {effective.overridden ? (
        <p className="rounded border border-sev-medium/40 bg-sev-medium/10 px-1.5 py-1 text-[9.5px] leading-snug text-sev-medium">
          {t("risk.override")}: {effective.score} · {t("risk.calculated")}: {effective.calculated == null ? "—" : effective.calculated}
          {incident.override_reason ? ` — ${incident.override_reason}` : ""}
        </p>
      ) : null}

      <ul className={cn("space-y-1", compact && "space-y-0.5")}>
        {breakdown.map((b) => (
          <li key={b.key} className="flex items-center gap-2">
            <span className="w-[104px] shrink-0 truncate text-[10px] text-muted-foreground">{t(LABEL_KEY[b.key])}</span>
            <span className="relative h-1.5 flex-1 overflow-hidden rounded-full bg-muted">
              <span
                className={cn("absolute inset-y-0 start-0 rounded-full", b.known ? "bg-primary/70" : "bg-muted-foreground/30")}
                style={{ width: `${b.known ? b.raw : 100}%` }}
              />
            </span>
            <span className={cn("tnum w-9 shrink-0 text-end text-[10px] font-medium", !b.known && "text-muted-foreground")}>
              {b.known ? b.raw : "—"}
            </span>
            <span className="tnum w-10 shrink-0 text-end text-[9.5px] text-muted-foreground">
              ×{Math.round(RISK_WEIGHTS[b.key] * 100)}%
            </span>
            <span className="tnum w-8 shrink-0 text-end text-[10px] font-semibold text-primary">
              {b.known ? b.contribution : "—"}
            </span>
          </li>
        ))}
      </ul>
      <p className="text-[9px] leading-snug text-muted-foreground">{explanation}</p>
      <p className="text-[9px] leading-snug text-muted-foreground">
        {RISK_FACTOR_KEYS.map((k) => `${t(LABEL_KEY[k])} ${Math.round(RISK_WEIGHTS[k] * 100)}%`).join(" · ")} · {incident.risk_model_version || "v2-3factor"}
      </p>
    </div>
  );
}