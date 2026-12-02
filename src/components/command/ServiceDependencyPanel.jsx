import { Link } from "@tanstack/react-router";
import { Radio, ArrowRight } from "lucide-react";
import Panel from "@/components/command/Panel";
import { StatusBadge } from "@/components/command/SeverityBadge";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";

export default function ServiceDependencyPanel() {
  const { services, dependencies } = useOps();
  const { t } = useI18n();

  const dependentsOf = (code) => dependencies.filter((d) => d.depends_on_service_code === code).map((d) => d.service_code);
  const nameOf = (code) => services.find((s) => s.code === code)?.name || code;

  const ranked = [...services].sort((a, b) => {
    const w = { unavailable: 0, degraded: 1, at_risk: 2, operational: 3 };
    return (w[a.status] ?? 9) - (w[b.status] ?? 9) || (b.criticality || 0) - (a.criticality || 0);
  });

  return (
    <Panel
      title={t("sit.services")}
      icon={Radio}
      bodyClassName="p-0"
      action={
        <Link to="/sitreps" className="flex items-center gap-1 text-[10px] font-medium text-primary hover:underline">
          {t("nav.sitreps")} <ArrowRight className="h-3 w-3 rtl:rotate-180" />
        </Link>
      }
    >
      <ul>
        {ranked.map((s) => {
          const dependents = dependentsOf(s.code);
          return (
            <li key={s.code || s.name} className="border-b border-border/50 px-3 py-1.5 last:border-0">
              <div className="flex items-center gap-1.5">
                <span className="truncate text-[11.5px] font-medium">{s.name}</span>
                <StatusBadge status={s.status} prefix="svcstat" className="ms-auto shrink-0" />
              </div>
              {dependents.length ? (
                <p className="mt-0.5 truncate text-[9.5px] text-muted-foreground">
                  {t("rel.dependency")}: {dependents.map(nameOf).join(" · ")}
                </p>
              ) : null}
            </li>
          );
        })}
      </ul>
    </Panel>
  );
}