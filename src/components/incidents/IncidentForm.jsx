import { useMemo, useState } from "react";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useI18n } from "@/lib/i18n";
import { useOps } from "@/lib/OpsContext";
import { nextIncidentCode, saveIncident, logEvent } from "@/lib/incidentOps";
import { computeRisk } from "@/lib/risk";
import { cn } from "@/lib/utils";

const CATEGORIES = ["cyber", "communications", "infrastructure", "security", "medical", "utilities", "transport", "other"];
const SEVERITIES = ["low", "medium", "high", "critical"];
const STATUSES = ["reported", "investigating", "confirmed", "responding", "contained", "awaiting_verification", "resolved"];
const CONFIDENCE = ["unverified", "corroborated", "confirmed"];
const SOURCES = ["soc", "municipality", "hospital", "field_team", "sensor", "manual"];
// v2 scoring inputs only. The legacy factors stay on existing records but no
// longer drive the score, so they are not presented as scoring controls.
const FACTORS = ["service_criticality", "impact_level", "urgency"];
const FACTOR_LABEL = {
  service_criticality: "inc.service_crit",
  impact_level: "inc.impact",
  operational_impact: "inc.impact",
  urgency: "inc.urgency",
};

const EMPTY = {
  title: "",
  description: "",
  category: "cyber",
  reporting_org: "",
  source_type: "manual",
  location_name: "",
  region: "",
  lat: 32.08,
  lng: 34.78,
  severity: "high",
  confidence: "unverified",
  status: "reported",
  assigned_team: "",
  estimated_resolution: "",
  affected_services: [],
  service_criticality: 70,
  impact_level: 60,
  urgency: 60,
  population_affected: 50000,
  immediate_danger: false,
};

export default function IncidentForm({ open, onOpenChange, incident, onSaved }) {
  const { t } = useI18n();
  const { incidents, services, refresh, user } = useOps();
  const [values, setValues] = useState(() => (incident ? { ...EMPTY, ...incident } : EMPTY));
  const [saving, setSaving] = useState(false);

  const set = (key, v) => setValues((p) => ({ ...p, [key]: v }));
  const preview = useMemo(() => computeRisk(values), [values]);

  const submit = async () => {
    if (!values.title.trim()) {
      toast.error(t("common.required"));
      return;
    }
    setSaving(true);
    try {
      const payload = {
        ...values,
        incident_code: values.incident_code || nextIncidentCode(incidents),
        lat: Number(values.lat) || 32.08,
        lng: Number(values.lng) || 34.78,
      };
      await saveIncident(payload, incident?.id);
      await logEvent({
        event_type: incident ? "status_change" : "incident_reported",
        title: incident ? `Incident updated: ${payload.title}` : `Incident reported: ${payload.title}`,
        description: `${payload.incident_code} · risk ${preview.score} · ${payload.status}`,
        incident_code: payload.incident_code,
        severity: payload.severity,
        actor: user?.full_name || user?.email || "Operator",
      });
      await refresh();
      toast.success(t("common.saved"));
      onSaved?.();
      onOpenChange(false);
    } catch (error) {
      toast.error(error?.message || t("common.save_failed"));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] max-w-3xl overflow-y-auto scroll-thin">
        <DialogHeader>
          <DialogTitle className="text-base">{incident ? t("common.edit") : t("inc.new")}</DialogTitle>
        </DialogHeader>

        <div className="grid gap-3 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <Label className="text-[11px]">{t("common.name")}</Label>
            <Input value={values.title} onChange={(e) => set("title", e.target.value)} className="mt-1" />
          </div>
          <div className="sm:col-span-2">
            <Label className="text-[11px]">{t("common.description")}</Label>
            <Textarea value={values.description} onChange={(e) => set("description", e.target.value)} rows={3} className="mt-1" />
          </div>

          <Field label={t("common.category")}>
            <Select value={values.category} onValueChange={(v) => set("category", v)}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>{CATEGORIES.map((c) => <SelectItem key={c} value={c}>{t(`cat.${c}`)}</SelectItem>)}</SelectContent>
            </Select>
          </Field>
          <Field label={t("common.severity")}>
            <Select value={values.severity} onValueChange={(v) => set("severity", v)}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>{SEVERITIES.map((c) => <SelectItem key={c} value={c}>{t(`sev.${c}`)}</SelectItem>)}</SelectContent>
            </Select>
          </Field>
          <Field label={t("common.status")}>
            <Select value={values.status} onValueChange={(v) => set("status", v)}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>{STATUSES.map((c) => <SelectItem key={c} value={c}>{t(`stat.${c}`)}</SelectItem>)}</SelectContent>
            </Select>
          </Field>
          <Field label={t("common.confidence")}>
            <Select value={values.confidence} onValueChange={(v) => set("confidence", v)}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>{CONFIDENCE.map((c) => <SelectItem key={c} value={c}>{t(`conf.${c}`)}</SelectItem>)}</SelectContent>
            </Select>
          </Field>
          <Field label={t("inc.reporting_org")}>
            <Input value={values.reporting_org} onChange={(e) => set("reporting_org", e.target.value)} />
          </Field>
          <Field label={t("inc.source")}>
            <Select value={values.source_type} onValueChange={(v) => set("source_type", v)}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>{SOURCES.map((c) => <SelectItem key={c} value={c}>{c}</SelectItem>)}</SelectContent>
            </Select>
          </Field>
          <Field label={t("common.location")}>
            <Input value={values.location_name} onChange={(e) => set("location_name", e.target.value)} />
          </Field>
          <Field label={t("common.region")}>
            <Input value={values.region} onChange={(e) => set("region", e.target.value)} />
          </Field>
          <Field label="Lat">
            <Input type="number" step="0.001" value={values.lat} onChange={(e) => set("lat", e.target.value)} />
          </Field>
          <Field label="Lng">
            <Input type="number" step="0.001" value={values.lng} onChange={(e) => set("lng", e.target.value)} />
          </Field>
          <Field label={t("inc.assigned")}>
            <Input value={values.assigned_team} onChange={(e) => set("assigned_team", e.target.value)} />
          </Field>
          <Field label={t("inc.eta")}>
            <Input value={values.estimated_resolution} onChange={(e) => set("estimated_resolution", e.target.value)} />
          </Field>

          <div className="sm:col-span-2">
            <Label className="text-[11px]">{t("inc.services")}</Label>
            <div className="mt-1 flex flex-wrap gap-1">
              {services.map((s) => {
                const current = values.affected_services || [];
                const on = current.includes(s.code);
                return (
                  <button
                    key={s.code}
                    type="button"
                    onClick={() =>
                      set("affected_services", on ? current.filter((x) => x !== s.code) : [...current, s.code])
                    }
                    className={cn(
                      "rounded border px-2 py-1 text-[11px] transition-colors",
                      on ? "border-primary/50 bg-primary/15 text-primary" : "border-border text-muted-foreground hover:bg-accent"
                    )}
                  >
                    {s.name}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="sm:col-span-2">
            <div className="mb-1 flex items-center justify-between">
              <Label className="text-[11px]">{t("inc.risk_explain")}</Label>
              <span className="tnum text-[11px] font-semibold text-primary">
                {preview.score == null ? "—" : preview.score}/100 · {t(`sev.${preview.level}`)}
              </span>
            </div>
            <div className="grid gap-2 sm:grid-cols-2">
              {FACTORS.map((f) => (
                <div key={f}>
                  <div className="flex items-center justify-between text-[10px] text-muted-foreground">
                    <span>{t(FACTOR_LABEL[f])}</span>
                    <span className="tnum">{values[f] ?? "—"}</span>
                  </div>
                  <input
                    type="range"
                    min="0"
                    max="100"
                    value={values[f] ?? 0}
                    onChange={(e) => set(f, Number(e.target.value))}
                    className="mt-1 w-full accent-[hsl(var(--primary))]"
                  />
                </div>
              ))}
            </div>
            <label className="mt-2 flex items-center gap-1.5 text-[10.5px] text-muted-foreground">
              <input
                type="checkbox"
                checked={Boolean(values.immediate_danger)}
                onChange={(e) => set("immediate_danger", e.target.checked)}
                className="h-3 w-3 accent-[hsl(var(--primary))]"
              />
              {t("risk.danger")}
            </label>
            {preview.provisional ? (
              <p className="mt-1 rounded border border-sev-info/40 bg-sev-info/10 px-1.5 py-1 text-[9.5px] text-sev-info">
                {t("risk.provisional")}: {preview.missing.map((k) => t(FACTOR_LABEL[k] || `inc.${k}`)).join(", ")}
              </p>
            ) : null}
          </div>
        </div>

        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>{t("common.cancel")}</Button>
          <Button onClick={submit} disabled={saving}>{saving ? "…" : t("common.save")}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function Field({ label, children }) {
  return (
    <div>
      <Label className="text-[11px]">{label}</Label>
      <div className="mt-1">{children}</div>
    </div>
  );
}