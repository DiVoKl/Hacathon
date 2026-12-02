import { useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { Network, Check, X, RefreshCw } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import CorrelationGraph from "@/components/correlation/CorrelationGraph";
import SeverityBadge from "@/components/command/SeverityBadge";
import IncidentDrawer from "@/components/incidents/IncidentDrawer";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";
import { suggestRelationships } from "@/lib/correlation";
import { base44 } from "@/api/base44Client";
import { logEvent } from "@/lib/incidentOps";

export const Route = createFileRoute("/_authed/correlation")({
  head: () => ({ meta: [{ title: "Incident Correlation — NEXUS" }] }),
  component: CorrelationPage,
});

const pairKey = (a, b) => [a, b].sort().join("|");

function CorrelationPage() {
  const { incidents, relationships, dependencies, refresh, user, permissions } = useOps();
  const { t } = useI18n();
  const [selected, setSelected] = useState(null);
  const [running, setRunning] = useState(false);

  const runEngine = async () => {
    setRunning(true);
    try {
      const suggested = suggestRelationships(incidents, dependencies);
      const existing = new Set(relationships.map((r) => pairKey(r.source_incident_id, r.target_incident_id)));
      const fresh = suggested.filter((s) => !existing.has(pairKey(s.source_incident_id, s.target_incident_id)));
      if (fresh.length) {
        await base44.entities.IncidentRelationship.bulkCreate(fresh.map((f) => ({ ...f, verification: "suggested", is_simulated: false })));
        await logEvent({
          event_type: "correlation",
          title: `${fresh.length} new incident relationships suggested`,
          description: fresh.map((f) => `${f.source_incident_id} ↔ ${f.target_incident_id}`).join(", "),
          severity: "medium",
          actor: user?.full_name || user?.email || "NEXUS engine",
        });
        await refresh();
      }
      toast.success(t("corr.new", { count: fresh.length }));
    } finally {
      setRunning(false);
    }
  };

  const verify = async (rel, verification) => {
    await base44.entities.IncidentRelationship.update(rel.id, {
      verification,
      verified_by: user?.full_name || user?.email || "Commander",
    });
    await logEvent({
      event_type: "correlation",
      title: `Relationship ${verification}: ${rel.source_incident_id} ↔ ${rel.target_incident_id}`,
      description: rel.evidence,
      severity: verification === "confirmed" ? "high" : "low",
      actor: user?.full_name || user?.email || "Commander",
    });
    await refresh();
  };

  const sorted = [...relationships]
    .filter((r) => r.verification !== "rejected")
    .sort((a, b) => (b.verification === "confirmed") - (a.verification === "confirmed") || b.confidence - a.confidence);

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-end gap-2">
        <div>
          <h1 className="font-heading text-lg font-bold leading-tight">{t("corr.title")}</h1>
          <p className="text-[11px] text-muted-foreground">{t("corr.subtitle")}</p>
        </div>
        {permissions.edit ? (
          <Button size="sm" className="ms-auto gap-1" onClick={runEngine} disabled={running}>
            <RefreshCw className={`h-3.5 w-3.5 ${running ? "animate-spin" : ""}`} /> {t("corr.run")}
          </Button>
        ) : null}
      </div>

      <div className="grid gap-2.5 lg:grid-cols-[1fr_400px]">
        <div className="rounded-lg border border-border bg-card/60 p-2">
          <div className="mb-1.5 flex items-center gap-1.5 px-1">
            <Network className="h-3.5 w-3.5 text-primary" />
            <span className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">{t("corr.graph")}</span>
          </div>
          <CorrelationGraph
            className="h-[calc(100vh-290px)] min-h-[380px]"
            incidents={incidents}
            relationships={relationships}
            onSelectNode={setSelected}
          />
        </div>

        <div className="max-h-[calc(100vh-230px)] overflow-y-auto rounded-lg border border-border bg-card/60 scroll-thin">
          <div className="sticky top-0 border-b border-border bg-card px-3 py-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
            {t("corr.list")} · {sorted.length}
          </div>
          {sorted.length === 0 ? (
            <p className="p-6 text-center text-xs text-muted-foreground">{t("corr.none")}</p>
          ) : (
            <ul>
              {sorted.map((rel) => (
                <li key={rel.id || pairKey(rel.source_incident_id, rel.target_incident_id)} className="border-b border-border/50 p-2.5 last:border-0">
                  <div className="flex items-center gap-1.5">
                    <span className="tnum font-mono text-[10px] font-medium">{rel.source_incident_id}</span>
                    <span className="text-muted-foreground">↔</span>
                    <span className="tnum font-mono text-[10px] font-medium">{rel.target_incident_id}</span>
                    <span
                      className={`tnum ms-auto rounded px-1.5 py-px text-[10px] font-semibold ${
                        rel.confidence >= 75 ? "bg-sev-critical/15 text-sev-critical" : rel.confidence >= 55 ? "bg-sev-high/15 text-sev-high" : "bg-sev-medium/15 text-sev-medium"
                      }`}
                    >
                      {rel.confidence}%
                    </span>
                  </div>
                  <div className="mt-1 flex items-center gap-1.5">
                    <SeverityBadge level={rel.verification === "confirmed" ? "low" : "medium"} label={t(`relstat.${rel.verification}`)} />
                    <span className="text-[10px] text-muted-foreground">{t(`rel.${rel.relation_type}`)}</span>
                  </div>
                  <p className="mt-1 text-[11px] leading-snug text-foreground/85">{rel.evidence}</p>
                  {rel.consequences ? (
                    <p className="mt-0.5 text-[10.5px] leading-snug text-sev-medium">{rel.consequences}</p>
                  ) : null}
                  {permissions.edit ? (
                    <div className="mt-1.5 flex gap-1">
                      <Button size="sm" variant="outline" className="h-6 gap-1 px-2 text-[10px]" onClick={() => verify(rel, "confirmed")}>
                        <Check className="h-3 w-3" /> {t("corr.confirm")}
                      </Button>
                      <Button size="sm" variant="ghost" className="h-6 gap-1 px-2 text-[10px]" onClick={() => verify(rel, "rejected")}>
                        <X className="h-3 w-3" /> {t("corr.reject")}
                      </Button>
                    </div>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <IncidentDrawer incident={selected} open={!!selected} onOpenChange={(o) => !o && setSelected(null)} />
    </div>
  );
}