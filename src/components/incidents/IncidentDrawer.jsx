import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import SeverityBadge, { StatusBadge } from "@/components/command/SeverityBadge";
import RiskBreakdown from "@/components/incidents/RiskBreakdown";
import RecoveryProgress from "@/components/recovery/RecoveryProgress";
import { useI18n } from "@/lib/i18n";
import { useOps } from "@/lib/OpsContext";
import { logEvent, saveIncident } from "@/lib/incidentOps";
import { effectiveScore } from "@/lib/risk";
import { createReport } from "@/lib/reports";
import { formatClock, timeAgo } from "@/lib/demoData";

const STATUSES = ["reported", "investigating", "confirmed", "responding", "contained", "awaiting_verification", "resolved"];

export default function IncidentDrawer({ incident, open, onOpenChange, onEdit }) {
  const { t, locale } = useI18n();
  const { services, assets, relationships, incidents, resources, reports, refresh, user, permissions } = useOps();
  const [status, setStatus] = useState(incident?.status || "reported");
  const [team, setTeam] = useState(incident?.assigned_team || "");
  const [override, setOverride] = useState(incident?.priority_override ?? "");
  const [reason, setReason] = useState(incident?.override_reason || "");
  const [claim, setClaim] = useState("");
  const [claimOrg, setClaimOrg] = useState("");

  useEffect(() => {
    setStatus(incident?.status || "reported");
    setTeam(incident?.assigned_team || "");
    setOverride(incident?.priority_override ?? "");
    setReason(incident?.override_reason || "");
  }, [incident?.id, incident?.incident_code]);

  if (!incident) return null;

  const serviceNames = (incident.affected_services || []).map((c) => services.find((s) => s.code === c)?.name || c);
  const assetNames = (incident.affected_infrastructure || []).map((c) => assets.find((a) => a.code === c)?.name || c);
  const related = relationships.filter(
    (r) => (r.source_incident_id === incident.incident_code || r.target_incident_id === incident.incident_code) && r.verification !== "rejected"
  );
  const suggested = resources.filter((r) => r.status === "available" && (r.capabilities || []).some((c) => (incident.required_capabilities || []).includes(c)));

  const persist = async (patch, event) => {
    if (!incident.id) {
      toast.error(t("common.error"));
      return;
    }
    await saveIncident({ ...incident, ...patch }, incident.id);
    if (event) await logEvent({ ...event, incident_code: incident.incident_code, actor: user?.full_name || user?.email || "Operator" });
    await refresh();
    toast.success(t("common.saved"));
  };

  const addReport = async () => {
    if (!claim.trim()) return;
    await createReport({
      values: {
        incident_code: incident.incident_code,
        reporting_org: claimOrg || incident.reporting_org,
        source_category: "other",
        claim,
        confidence: "unverified",
      },
      user,
      reports,
    });
    setClaim("");
    setClaimOrg("");
    toast.success(t("common.saved"));
    await refresh();
  };

  const score = effectiveScore(incident);

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="w-full overflow-y-auto p-0 scroll-thin sm:max-w-xl">
        <SheetHeader className="border-b border-border p-4">
          <div className="flex items-center gap-1.5">
            <span className="tnum font-mono text-[10px] text-muted-foreground">{incident.incident_code}</span>
            <SeverityBadge level={incident.severity} />
            <StatusBadge status={incident.status} />
            {incident.confidence === "unverified" ? (
              <span className="rounded border border-dashed border-sev-medium/60 px-1 text-[8.5px] uppercase text-sev-medium">
                {t("conf.unverified")}
              </span>
            ) : null}
          </div>
          <SheetTitle className="mt-1 text-start text-base leading-tight">{incident.title}</SheetTitle>
          <p className="text-[11px] text-muted-foreground">
            {incident.reporting_org} · {incident.location_name} · {timeAgo(incident.detected_at, locale)}
          </p>
        </SheetHeader>

        <div className="space-y-4 p-4">
          <p className="text-[12.5px] leading-relaxed text-foreground/90">{incident.description}</p>

          <section className="rounded-lg border border-border bg-card/60 p-3">
            <h3 className="mb-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">{t("inc.risk_explain")}</h3>
            <RiskBreakdown incident={incident} />

            <RecoveryProgress incident={incident} className="mt-2" />
            {incident.priority_override != null && incident.priority_override !== "" ? (
              <p className="mt-2 rounded border border-sev-high/40 bg-sev-high/10 p-2 text-[11px] text-sev-high">
                {t("inc.override")}: {incident.priority_override} — {incident.override_reason}
              </p>
            ) : null}
          </section>

          <div className="grid grid-cols-2 gap-2 text-[11.5px]">
            <Info label={t("inc.services")} value={serviceNames.join(", ") || "—"} />
            <Info label={t("inc.infra")} value={assetNames.join(", ") || "—"} />
            <Info label={t("inc.population")} value={Number(incident.population_affected || 0).toLocaleString(locale)} />
            <Info label={t("inc.eta")} value={incident.estimated_resolution || "—"} />
            <Info label={t("common.detected")} value={formatClock(incident.detected_at, locale)} />
            <Info label={t("common.region")} value={incident.region || "—"} />
          </div>

          {permissions.edit ? (
            <section className="space-y-2 rounded-lg border border-border bg-card/60 p-3">
              <h3 className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">{t("common.actions")}</h3>
              <div className="grid gap-2 sm:grid-cols-2">
                <div>
                  <Label className="text-[10px]">{t("common.status")}</Label>
                  <Select value={status} onValueChange={setStatus}>
                    <SelectTrigger className="mt-1 h-8"><SelectValue /></SelectTrigger>
                    <SelectContent>{STATUSES.map((s) => <SelectItem key={s} value={s}>{t(`stat.${s}`)}</SelectItem>)}</SelectContent>
                  </Select>
                </div>
                <div>
                  <Label className="text-[10px]">{t("inc.assigned")}</Label>
                  <Input value={team} onChange={(e) => setTeam(e.target.value)} className="mt-1 h-8" />
                </div>
                <div>
                  <Label className="text-[10px]">{t("inc.override")}</Label>
                  <Input type="number" min="0" max="100" value={override} onChange={(e) => setOverride(e.target.value)} className="mt-1 h-8" placeholder="—" />
                </div>
                <div>
                  <Label className="text-[10px]">{t("inc.override_reason")}</Label>
                  <Input value={reason} onChange={(e) => setReason(e.target.value)} className="mt-1 h-8" />
                </div>
              </div>
              <div className="flex flex-wrap gap-1.5">
                <Button
                  size="sm"
                  onClick={() =>
                    persist(
                      { status, assigned_team: team, priority_override: override === "" ? null : Number(override), override_reason: reason },
                      { event_type: "status_change", title: `Status → ${status}`, description: incident.title, severity: incident.severity }
                    )
                  }
                >
                  {t("common.save")}
                </Button>
                <Button size="sm" variant="outline" onClick={() => onEdit?.(incident)}>{t("common.edit")}</Button>
                {incident.status !== "resolved" ? (
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() =>
                      persist({ status: "resolved" }, { event_type: "incident_resolved", title: `Resolved: ${incident.title}`, severity: "ok" })
                    }
                  >
                    {t("stat.resolved")}
                  </Button>
                ) : null}
              </div>
              {suggested.length ? (
                <p className="text-[10.5px] text-muted-foreground">
                  {t("res.recommend")}: {suggested.map((r) => r.name).join(" · ")}
                </p>
              ) : null}
            </section>
          ) : null}

          <section className="rounded-lg border border-border bg-card/60 p-3">
            <h3 className="mb-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">{t("inc.reports")}</h3>
            {permissions.create ? (
              <div className="mb-2 space-y-1.5">
                <Input value={claimOrg} onChange={(e) => setClaimOrg(e.target.value)} placeholder={t("inc.report_org")} className="h-8 text-[12px]" />
                <Textarea value={claim} onChange={(e) => setClaim(e.target.value)} placeholder={t("inc.report_claim")} rows={2} className="text-[12px]" />
                <Button size="sm" variant="outline" onClick={addReport}>{t("inc.add_report")}</Button>
              </div>
            ) : null}
            <p className="text-[11px] text-muted-foreground">
              {incident.confidence === "unverified" ? t("inc.conflicting") : "—"}
            </p>
          </section>

          <section className="rounded-lg border border-border bg-card/60 p-3">
            <h3 className="mb-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">{t("inc.related")}</h3>
            {related.length ? (
              <ul className="space-y-1.5">
                {related.map((r, i) => {
                  const otherCode = r.source_incident_id === incident.incident_code ? r.target_incident_id : r.source_incident_id;
                  const other = incidents.find((x) => x.incident_code === otherCode);
                  return (
                    <li key={i} className="text-[11.5px]">
                      <span className="tnum font-mono text-[10px] text-muted-foreground">{otherCode}</span>{" "}
                      <span className="font-medium">{other?.title || "—"}</span>
                      <span className="ms-1 text-[10px] text-muted-foreground">
                        {r.confidence}% · {t(`rel.${r.relation_type}`)} · {t(`relstat.${r.verification}`)}
                      </span>
                    </li>
                  );
                })}
              </ul>
            ) : (
              <p className="text-[11px] text-muted-foreground">{t("corr.none")}</p>
            )}
          </section>
        </div>
      </SheetContent>
    </Sheet>
  );
}

function Info({ label, value }) {
  return (
    <div className="rounded border border-border/60 bg-background/40 px-2 py-1.5">
      <div className="text-[9px] uppercase tracking-[0.12em] text-muted-foreground">{label}</div>
      <div className="truncate text-[11.5px] font-medium" title={value}>{value}</div>
    </div>
  );
}