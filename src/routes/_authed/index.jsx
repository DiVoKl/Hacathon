import { createFileRoute, Link } from "@tanstack/react-router";
import { Activity, Siren, ShieldAlert, Radio, Boxes, Gavel, UserX, Gauge, MapPin, Clock } from "lucide-react";
import Panel from "@/components/command/Panel";
import KpiCard from "@/components/command/KpiCard";
import MiniMap from "@/components/command/MiniMap";
import IncidentFeed from "@/components/command/IncidentFeed";
import AiAssessmentPanel from "@/components/command/AiAssessmentPanel";
import PendingDecisions from "@/components/command/PendingDecisions";
import CriticalTasks from "@/components/command/CriticalTasks";
import ResourceOverview from "@/components/command/ResourceOverview";
import TimelineFeed from "@/components/command/TimelineFeed";
import RelationOverview from "@/components/command/RelationOverview";
import ServiceDependencyPanel from "@/components/command/ServiceDependencyPanel";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";
import { computeKpis } from "@/lib/metrics";
import { formatClock } from "@/lib/demoData";

export const Route = createFileRoute("/_authed/")({
  head: () => ({ meta: [{ title: "Command Center — NEXUS" }] }),
  component: CommandCenter,
});

function CommandCenter() {
  const ops = useOps();
  const { t, locale } = useI18n();
  const kpis = computeKpis(ops);
  const opened = [...ops.incidents].sort((a, b) => new Date(a.detected_at) - new Date(b.detected_at))[0];

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
        <div className="min-w-0">
          <h1 className="font-heading text-lg font-bold leading-tight tracking-tight">{t("dash.cop")}</h1>
          <p className="truncate text-[11px] text-muted-foreground">{t("dash.subtitle")}</p>
        </div>
        <div className="ms-auto flex flex-wrap items-center gap-1.5 text-[10px] text-muted-foreground">
          {opened ? (
            <span className="flex items-center gap-1 rounded border border-border bg-card/60 px-1.5 py-1">
              <Clock className="h-3 w-3 text-primary" />
              {t("dash.since")} <span className="tnum font-mono font-semibold text-foreground">{formatClock(opened.detected_at, locale)}</span>
            </span>
          ) : null}
          <span className="flex items-center gap-1 rounded border border-border bg-card/60 px-1.5 py-1">
            <MapPin className="h-3 w-3 text-primary" />
            {ops.services.filter((s) => s.status !== "operational").length}/{ops.services.length} {t("dash.kpi_services").toLowerCase()}
          </span>
          <Link
            to="/simulation"
            className="rounded border border-primary/40 bg-primary/10 px-2 py-1 font-semibold text-primary hover:bg-primary/20"
          >
            {t("nav.simulation")}
          </Link>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 xl:grid-cols-8">
        <KpiCard label={t("dash.kpi_active")} value={kpis.activeCount} icon={Siren} tone="info" />
        <KpiCard label={t("dash.kpi_critical")} value={kpis.criticalCount} icon={ShieldAlert} tone="critical" />
        <KpiCard label={t("dash.kpi_risk")} value={kpis.crisisRisk} suffix="/100" icon={Activity} tone={kpis.crisisRisk >= 80 ? "critical" : kpis.crisisRisk >= 60 ? "high" : "medium"} />
        <KpiCard label={t("dash.kpi_services")} value={kpis.affectedServices} icon={Radio} tone="high" />
        <KpiCard label={t("dash.kpi_teams")} value={kpis.availableTeams} icon={Boxes} tone="ok" />
        <KpiCard label={t("dash.kpi_decisions")} value={kpis.pendingDecisions} icon={Gavel} tone="medium" />
        <KpiCard label={t("dash.kpi_unassigned")} value={kpis.unassigned} icon={UserX} tone="high" />
        <KpiCard label={t("dash.kpi_readiness")} value={`${kpis.readiness}`} suffix="%" icon={Gauge} tone={kpis.readiness >= 50 ? "ok" : "medium"} />
      </div>

      <div className="grid gap-2.5 xl:grid-cols-3">
        <Panel
          title={t("dash.map")}
          icon={MapPin}
          className="xl:col-span-2"
          bodyClassName="p-2"
          action={
            <Link to="/map" className="text-[10px] font-medium text-primary hover:underline">
              {t("map.title")}
            </Link>
          }
        >
          <div className="h-[268px]">
            <MiniMap incidents={ops.incidents} assets={ops.assets} />
          </div>
        </Panel>
        <AiAssessmentPanel />
      </div>

      <div className="grid gap-2.5 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <IncidentFeed />
        </div>
        <div className="space-y-2.5">
          <PendingDecisions />
          <ResourceOverview />
        </div>
      </div>

      <div className="grid gap-2.5 lg:grid-cols-3">
        <CriticalTasks />
        <TimelineFeed />
        <ServiceDependencyPanel />
      </div>

      <RelationOverview />
    </div>
  );
}