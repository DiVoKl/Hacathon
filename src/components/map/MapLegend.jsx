import { useI18n } from "@/lib/i18n";
import { SEV_COLOR } from "@/components/command/SeverityBadge";
import { ASSET_CATEGORY_LABEL, ASSET_CATEGORIES } from "@/lib/israelGeo";

const SEVERITIES = ["low", "medium", "high", "critical"];

export default function MapLegend({ categories = ASSET_CATEGORIES }) {
  const { t, lang } = useI18n();
  return (
    <div className="pointer-events-none absolute bottom-2 start-2 z-[500] max-w-[190px] rounded border border-border bg-background/95 p-2 text-[9.5px] shadow-lg backdrop-blur">
      <div className="mb-1 text-[9px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">{t("map.legend")}</div>
      <div className="space-y-0.5">
        {SEVERITIES.map((s) => (
          <div key={s} className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full" style={{ background: SEV_COLOR[s] }} />
            <span>{t(`sev.${s}`)}</span>
          </div>
        ))}
        <div className="flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-[hsl(var(--sev-ok))]" />
          <span>{t("stat.resolved")}</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="h-2 w-2 rotate-45 border border-[hsl(var(--sev-info))]" />
          <span>{t("map.infrastructure")}</span>
        </div>
      </div>
      <div className="mt-1.5 border-t border-border/60 pt-1 text-[8.5px] text-muted-foreground">
        {t("map.legend_hint")}
      </div>
    </div>
  );
}