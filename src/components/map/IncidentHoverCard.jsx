import useNow from "@/hooks/use-now";
import { recoveryProgress, formatRemaining } from "@/lib/recovery";
import { ASSET_CATEGORY_LABEL } from "@/lib/israelGeo";
import { useI18n } from "@/lib/i18n";
import { SEV_COLOR } from "@/components/command/SeverityBadge";
import { effectiveScore } from "@/lib/risk";

const short = (text, n = 110) => {
  const value = String(text || "").trim();
  return value.length > n ? `${value.slice(0, n)}…` : value;
};

/**
 * Compact incident card shown on hover / tap over a marker.
 * Everything here comes from already-loaded rows — no request is made.
 */
export default function IncidentHoverCard({ incident, assets = [], lang }) {
  const now = useNow(1000);
  const { t } = useI18n();
  const score = effectiveScore(incident);
  const recovery = recoveryProgress(incident, now);
  const asset = (assets || []).find((a) => (incident.affected_infrastructure || []).includes(a.code));
  const category = asset?.category;
  const started = incident.recovery_status === "active" || incident.recovery_status === "paused";
  const color = SEV_COLOR[incident.severity] || SEV_COLOR.info;

  return (
    <div className="w-[250px] text-start" dir={lang === "he" ? "rtl" : "ltr"}>
      <div className="flex items-center gap-1.5">
        <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: color }} />
        <span className="tnum font-mono text-[9px] text-muted-foreground">{incident.incident_code}</span>
        <span className="tnum ms-auto rounded px-1 text-[9px] font-bold" style={{ color }}>
          {score.score == null ? "—" : score.score}
        </span>
      </div>

      <div className="mt-0.5 text-[12px] font-semibold leading-tight">{incident.title}</div>
      <div className="text-[10px] text-muted-foreground">
        {incident.location_name || t("common.unknown")}
        {category ? ` · ${ASSET_CATEGORY_LABEL[category]?.[lang] || category}` : ""}
      </div>

      {incident.description ? (
        <p className="mt-1 text-[10px] leading-snug text-muted-foreground">{short(incident.description)}</p>
      ) : null}

      <div className="mt-1 grid grid-cols-2 gap-x-2 gap-y-0.5 text-[9.5px]">
        <span className="text-muted-foreground">{t("common.severity")}</span>
        <span className="font-medium">{t(`sev.${incident.severity}`)}</span>
        <span className="text-muted-foreground">{t("common.status")}</span>
        <span className="font-medium">{t(`stat.${incident.status}`)}</span>
        <span className="text-muted-foreground">{t("inc.assigned")}</span>
        <span className="truncate font-medium">{incident.assigned_team || t("common.unassigned")}</span>
      </div>

      {started ? (
        <div className="mt-1.5">
          <div className="flex items-center justify-between text-[9.5px] text-muted-foreground">
            <span>{t("recovery.progress")}</span>
            <span className="tnum font-semibold text-foreground">{recovery.progress}%</span>
          </div>
          <div className="mt-0.5 h-1.5 w-full overflow-hidden rounded-full bg-muted">
            <div
              className="h-full rounded-full transition-[width] duration-500"
              style={{ width: `${recovery.progress}%`, background: recovery.progress >= 100 ? "hsl(var(--sev-ok))" : "hsl(var(--primary))" }}
            />
          </div>
          <div className="mt-0.5 flex items-center justify-between text-[9.5px]">
            <span className="text-muted-foreground">{t("recovery.remaining")}</span>
            <span className="tnum font-semibold">
              {recovery.done ? "00:00" : formatRemaining(recovery.remainingMs)}
            </span>
          </div>
          {incident.recovery_status === "paused" ? (
            <div className="mt-0.5 text-[9px] font-semibold text-sev-medium">{t("recovery.paused")}</div>
          ) : null}
        </div>
      ) : null}

      <div className="mt-1 text-[9px] text-muted-foreground">
        {t("common.updated")}: {incident.latest_update_at ? new Date(incident.latest_update_at).toLocaleTimeString(lang === "he" ? "he-IL" : "en-GB", { hour: "2-digit", minute: "2-digit" }) : "—"}
      </div>
    </div>
  );
}