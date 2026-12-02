import { Link } from "@tanstack/react-router";
import { Sparkles, ArrowRight } from "lucide-react";
import Panel from "@/components/command/Panel";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";
import { buildAssessment } from "@/lib/metrics";
import { cn } from "@/lib/utils";
import { DOT } from "@/components/command/SeverityBadge";

export default function AiAssessmentPanel() {
  const ops = useOps();
  const { t } = useI18n();
  const items = buildAssessment(ops);

  return (
    <Panel
      title={t("dash.ai")}
      icon={Sparkles}
      className="border-primary/25 bg-gradient-to-b from-primary/[0.06] to-transparent"
      bodyClassName="flex flex-col gap-2 p-3"
      action={
        <Link to="/assistant" className="flex items-center gap-1 text-[10px] font-medium text-primary hover:underline">
          {t("dash.ai_ask")} <ArrowRight className="h-3 w-3 rtl:rotate-180" />
        </Link>
      }
    >
      <ul className="space-y-2">
        {items.map((item, idx) => (
          <li key={idx} className="flex gap-2">
            <span className={cn("mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full", DOT[item.tone] || DOT.info)} />
            <p className="text-[12px] leading-snug text-foreground/90">{t(item.key, item.vars)}</p>
          </li>
        ))}
      </ul>
      <p className="mt-auto border-t border-border/60 pt-2 text-[9.5px] uppercase tracking-[0.1em] text-muted-foreground">
        {t("dash.ai_rule_based")}
      </p>
    </Panel>
  );
}