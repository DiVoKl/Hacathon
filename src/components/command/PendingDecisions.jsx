import { Link } from "@tanstack/react-router";
import { Gavel, ArrowRight } from "lucide-react";
import Panel from "@/components/command/Panel";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";

export default function PendingDecisions() {
  const { recommendations } = useOps();
  const { t } = useI18n();
  const pending = recommendations.filter((r) => r.status === "pending").slice(0, 4);

  return (
    <Panel
      title={t("dash.decisions")}
      icon={Gavel}
      bodyClassName="p-0"
      action={
        <Link to="/assistant" className="flex items-center gap-1 text-[10px] font-medium text-primary hover:underline">
          {t("common.view_all")} <ArrowRight className="h-3 w-3 rtl:rotate-180" />
        </Link>
      }
    >
      {pending.length === 0 ? (
        <p className="p-5 text-center text-xs text-muted-foreground">{t("dash.no_decisions")}</p>
      ) : (
        <ul>
          {pending.map((r, idx) => (
            <li key={r.id || idx} className="border-b border-border/50 px-3 py-2 last:border-0">
              <div className="text-[12px] font-medium leading-tight">{r.title}</div>
              <div className="mt-1 flex items-center gap-2 text-[10px] text-muted-foreground">
                <span className="tnum rounded bg-muted px-1 py-px font-semibold">
                  {t("ai.confidence")} {r.confidence}%
                </span>
                <span className="truncate">{(r.incident_codes || []).join(" · ")}</span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}