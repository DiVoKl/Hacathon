import { useMemo, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { Plus, TriangleAlert, MapPin } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { StatusBadge } from "@/components/command/SeverityBadge";
import ResourceForm from "@/components/resources/ResourceForm";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";
import { base44 } from "@/api/base44Client";
import { logEvent, saveIncident } from "@/lib/incidentOps";

export const Route = createFileRoute("/_authed/resources")({
  head: () => ({ meta: [{ title: "Resource Management — NEXUS" }] }),
  component: ResourcesPage,
});

function ResourcesPage() {
  const { resources, incidents, refresh, permissions, user } = useOps();
  const { t } = useI18n();
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [deploying, setDeploying] = useState(null);
  const [targetCode, setTargetCode] = useState("");

  const active = incidents.filter((i) => i.status !== "resolved");

  const conflicts = useMemo(() => {
    const caps = new Set();
    active.forEach((i) => (i.required_capabilities || []).forEach((c) => caps.add(c)));
    return [...caps]
      .map((cap) => {
        const need = active.filter((i) => (i.required_capabilities || []).includes(cap) && !i.assigned_team).length;
        const free = resources.filter((r) => r.status === "available" && (r.capabilities || []).includes(cap)).length;
        return { cap, need, free };
      })
      .filter((c) => c.need > 0 && c.free < c.need);
  }, [active, resources]);

  const deploy = async () => {
    const incident = incidents.find((i) => i.incident_code === targetCode);
    if (!incident || !deploying) return;
    await base44.entities.Resource.update(deploying.id, { status: "assigned", assigned_incident_code: incident.incident_code });
    const patch = {
      assigned_team: incident.assigned_team ? `${incident.assigned_team}, ${deploying.name}` : deploying.name,
    };
    if (incident.is_simulated) {
      patch.impact_level = Math.max(10, (incident.impact_level || 60) - 12);
      patch.urgency = Math.max(10, (incident.urgency || 60) - 10);
      patch.escalation_probability = Math.max(5, (incident.escalation_probability || 50) - 15);
      patch.status = incident.status === "reported" || incident.status === "confirmed" ? "responding" : incident.status;
    }
    if (incident.id) await saveIncident({ ...incident, ...patch }, incident.id);
    await logEvent({
      event_type: "resource_deployed",
      title: `${deploying.name} deployed to ${incident.incident_code}`,
      description: incident.title,
      incident_code: incident.incident_code,
      severity: incident.severity,
      actor: user?.full_name || user?.email || "Operator",
    });
    await refresh();
    toast.success(t("common.saved"));
    setDeploying(null);
    setTargetCode("");
  };

  const release = async (resource) => {
    await base44.entities.Resource.update(resource.id, { status: "available", assigned_incident_code: "" });
    await refresh();
    toast.success(t("common.saved"));
  };

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-end gap-2">
        <div>
          <h1 className="font-heading text-lg font-bold leading-tight">{t("res.title")}</h1>
          <p className="text-[11px] text-muted-foreground">{t("res.subtitle")}</p>
        </div>
        {permissions.create ? (
          <Button size="sm" className="ms-auto gap-1" onClick={() => { setEditing(null); setFormOpen(true); }}>
            <Plus className="h-3.5 w-3.5" /> {t("res.new")}
          </Button>
        ) : null}
      </div>

      {conflicts.map((c) => (
        <div key={c.cap} className="flex items-start gap-2 rounded-lg border border-sev-high/40 bg-sev-high/10 px-3 py-2 text-[11.5px] text-sev-high">
          <TriangleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <div>
            <span className="font-semibold">{t("res.conflict")}: </span>
            {t("res.conflict_body", { count: c.need, capability: c.cap })} — {c.free} {t("resstat.available").toLowerCase()}
          </div>
        </div>
      ))}

      <div className="overflow-x-auto rounded-lg border border-border bg-card/60">
        <table className="w-full min-w-[900px] text-start">
          <thead>
            <tr className="border-b border-border text-[9.5px] uppercase tracking-[0.12em] text-muted-foreground">
              <th className="px-2.5 py-2 text-start">{t("common.name")}</th>
              <th className="px-2.5 py-2 text-start">{t("common.organization")}</th>
              <th className="px-2.5 py-2 text-start">{t("res.capabilities")}</th>
              <th className="px-2.5 py-2 text-start">{t("common.location")}</th>
              <th className="px-2.5 py-2 text-start">{t("common.status")}</th>
              <th className="px-2.5 py-2 text-start">{t("res.assignment")}</th>
              <th className="px-2.5 py-2 text-start">{t("common.actions")}</th>
            </tr>
          </thead>
          <tbody>
            {resources.map((r) => (
              <tr key={r.id || r.name} className="border-b border-border/50 last:border-0 hover:bg-accent/40">
                <td className="px-2.5 py-1.5">
                  <div className="text-[12px] font-medium">{r.name}</div>
                  <div className="text-[10px] text-muted-foreground">{r.type} · {r.deployment_minutes || 0} {t("common.minutes")}</div>
                </td>
                <td className="px-2.5 py-1.5 text-[11px] text-muted-foreground">{r.organization}</td>
                <td className="max-w-[220px] px-2.5 py-1.5">
                  <div className="flex flex-wrap gap-1">
                    {(r.capabilities || []).map((c) => (
                      <span key={c} className="rounded bg-muted px-1 py-px text-[9px] text-muted-foreground">{c}</span>
                    ))}
                  </div>
                </td>
                <td className="px-2.5 py-1.5 text-[11px] text-muted-foreground">
                  <span className="flex items-center gap-1"><MapPin className="h-2.5 w-2.5" />{r.location_name}</span>
                </td>
                <td className="px-2.5 py-1.5"><StatusBadge status={r.status} prefix="resstat" /></td>
                <td className="tnum px-2.5 py-1.5 font-mono text-[10px] text-muted-foreground">{r.assigned_incident_code || "—"}</td>
                <td className="px-2.5 py-1.5">
                  {permissions.assign ? (
                    r.status === "available" ? (
                      <Button size="sm" variant="outline" className="h-6 px-2 text-[10px]" onClick={() => { setDeploying(r); setTargetCode(""); }}>
                        {t("res.deploy")}
                      </Button>
                    ) : r.assigned_incident_code ? (
                      <Button size="sm" variant="ghost" className="h-6 px-2 text-[10px]" onClick={() => release(r)}>
                        {t("res.release")}
                      </Button>
                    ) : null
                  ) : (
                    <span className="text-[10px] text-muted-foreground">—</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Dialog open={!!deploying} onOpenChange={(o) => !o && setDeploying(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle className="text-base">{t("res.deploy")} — {deploying?.name}</DialogTitle>
          </DialogHeader>
          <Select value={targetCode} onValueChange={setTargetCode}>
            <SelectTrigger><SelectValue placeholder={t("inc.code")} /></SelectTrigger>
            <SelectContent>
              {active.map((i) => (
                <SelectItem key={i.incident_code} value={i.incident_code}>
                  {i.incident_code} · {i.title.slice(0, 48)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setDeploying(null)}>{t("common.cancel")}</Button>
            <Button onClick={deploy} disabled={!targetCode}>{t("res.deploy")}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {formOpen ? <ResourceForm open={formOpen} onOpenChange={setFormOpen} resource={editing} /> : null}
    </div>
  );
}