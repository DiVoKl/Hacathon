import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export default function DecisionCompare({ rec, fastest, onSelect }) {
  const { t } = useI18n();
  if (!rec) {
    return (
      <div className="rounded-lg border border-dashed border-border p-4 text-center text-[11.5px] text-muted-foreground">
        {t("sim.compare_hint")}
      </div>
    );
  }

  const options = [
    {
      key: "approved",
      label: "A",
      title: rec.title,
      impact: rec.expected_benefit,
      resources: rec.required_resources,
      time: `${fastest || 30}–${(fastest || 30) + 30} ${t("common.minutes")}`,
      risks: rec.risks,
      tradeoff: rec.alternative,
    },
    {
      key: "modified",
      label: "B",
      title: rec.alternative || t("ai.alternative"),
      impact: t("dash.ai_resources"),
      resources: rec.required_resources,
      time: `${(fastest || 30) + 20}–${(fastest || 30) + 60} ${t("common.minutes")}`,
      risks: rec.risks,
      tradeoff: rec.title,
    },
    {
      key: "inaction",
      label: "C",
      title: t("dec.inaction"),
      impact: t("dash.ai_top", { title: rec.title, score: rec.confidence }),
      resources: "—",
      time: "—",
      risks: t("ai.risks"),
      tradeoff: rec.expected_benefit,
    },
  ];

  return (
    <div className="grid gap-2 md:grid-cols-3">
      {options.map((o) => (
        <div
          key={o.key}
          className={cn(
            "flex flex-col rounded-lg border bg-card/70 p-2.5",
            o.key === "inaction" ? "border-sev-critical/35" : "border-border"
          )}
        >
          <div className="flex items-center gap-1.5">
            <span className="grid h-5 w-5 place-items-center rounded bg-primary/15 text-[10px] font-bold text-primary">{o.label}</span>
            <span className="text-[10px] uppercase tracking-[0.1em] text-muted-foreground">{t("dec.option")} {o.label}</span>
          </div>
          <h4 className="mt-1.5 text-[12px] font-semibold leading-tight">{o.title}</h4>
          <dl className="mt-2 space-y-1.5 text-[10.5px] leading-snug">
            <Item label={t("dec.impact")} value={o.impact} />
            <Item label={t("dec.resources")} value={o.resources} />
            <Item label={t("dec.response_time")} value={o.time} />
            <Item label={t("dec.risks")} value={o.risks} tone="warn" />
            <Item label={t("dec.tradeoff")} value={o.tradeoff} />
          </dl>
          {o.key !== "inaction" ? (
            <button
              onClick={() => onSelect?.(o.key, o)}
              className="mt-auto pt-2 text-[10.5px] font-semibold text-primary hover:underline"
            >
              {t("dec.select")} →
            </button>
          ) : null}
        </div>
      ))}
    </div>
  );
}

function Item({ label, value, tone }) {
  if (!value) return null;
  return (
    <div>
      <dt className="text-[9px] uppercase tracking-[0.1em] text-muted-foreground">{label}</dt>
      <dd className={cn(tone === "warn" ? "text-sev-medium" : "text-foreground/85")}>{value}</dd>
    </div>
  );
}