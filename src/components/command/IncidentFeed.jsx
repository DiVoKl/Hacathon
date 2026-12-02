import { Link } from "@tanstack/react-router";
import { Siren, ArrowRight } from "lucide-react";
import Panel from "@/components/command/Panel";
import IncidentRow from "@/components/command/IncidentRow";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";
import { effectiveScore } from "@/lib/risk";

export default function IncidentFeed() {
  const { incidents } = useOps();
  const { t } = useI18n();
  const ranked = incidents
    .filter((i) => i.status !== "resolved")
    .sort((a, b) => effectiveScore(b).score - effectiveScore(a).score)
    .slice(0, 6);

  return (
    <Panel
      title={t("dash.feed")}
      icon={Siren}
      bodyClassName="p-0 overflow-y-auto scroll-thin"
      action={
        <Link to="/incidents" className="flex items-center gap-1 text-[10px] font-medium text-primary hover:underline">
          {t("common.view_all")} <ArrowRight className="h-3 w-3 rtl:rotate-180" />
        </Link>
      }
    >
      {ranked.length === 0 ? (
        <p className="p-6 text-center text-xs text-muted-foreground">{t("inc.no_incidents")}</p>
      ) : (
        ranked.map((i) => <IncidentRow key={i.id || i.incident_code} incident={i} />)
      )}
    </Panel>
  );
}