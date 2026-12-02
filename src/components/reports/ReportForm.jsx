import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useI18n } from "@/lib/i18n";
import { useOps } from "@/lib/OpsContext";
import { logEvent } from "@/lib/incidentOps.js";
import { REPORT_CATEGORIES, REPORTED_SEVERITIES, createReport, findDuplicate, reportActor, validateReport } from "@/lib/reports";

const EMPTY = {
  report_code: "",
  title: "",
  source_category: "communications",
  reporting_org: "",
  claim: "",
  description: "",
  occurred_at: "",
  occurred_at_unknown: false,
  area: "",
  component: "",
  service_code: "",
  severity_reported: "unknown",
  confidence: "unverified",
  incident_code: "",
  conflicts_with: "",
  clarification_needed: false,
};

export default function ReportForm({ open, onOpenChange }) {
  const { t } = useI18n();
  const { reports, incidents, refresh, user } = useOps();
  const [values, setValues] = useState(EMPTY);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (open) setValues(EMPTY);
  }, [open]);

  const set = (k, v) => setValues((p) => ({ ...p, [k]: v }));

  const submit = async () => {
    const errors = validateReport(values);
    const firstError = Object.values(errors)[0];
    if (firstError) {
      toast.error(t(firstError));
      return;
    }
    if (findDuplicate(reports, values)) {
      toast.error(t("report.duplicate"));
      return;
    }

    setSaving(true);
    try {
      const record = await createReport({ values, user, reports });
      await logEvent({
        event_type: "incident_reported",
        title: `Report ${record.report_code} received — ${record.reporting_org}`,
        description: record.claim,
        incident_code: record.incident_code,
        severity: record.severity_reported,
        actor: reportActor(user),
      });
      await refresh();
      toast.success(t("common.saved"));
      onOpenChange(false);
    } catch (error) {
      // The dialog stays open with the entered values so the operator can retry.
      toast.error(error?.message || t("common.save_failed"));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[88vh] max-w-xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="text-base">{t("report.new")}</DialogTitle>
        </DialogHeader>

        <div className="grid gap-2.5 sm:grid-cols-2">
          <div>
            <Label className="text-[11px]">{t("report.category")}</Label>
            <Select value={values.source_category} onValueChange={(v) => set("source_category", v)}>
              <SelectTrigger className="mt-1"><SelectValue /></SelectTrigger>
              <SelectContent>
                {REPORT_CATEGORIES.map((c) => <SelectItem key={c} value={c}>{t(`repcat.${c}`)}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div>
            <Label className="text-[11px]">{t("report.org")}</Label>
            <Input value={values.reporting_org} onChange={(e) => set("reporting_org", e.target.value)} className="mt-1" />
          </div>

          <div className="sm:col-span-2">
            <Label className="text-[11px]">{t("report.claim")}</Label>
            <Textarea value={values.claim} onChange={(e) => set("claim", e.target.value)} rows={3} className="mt-1" />
          </div>

          <div className="sm:col-span-2">
            <Label className="text-[11px]">{t("common.description")}</Label>
            <Textarea value={values.description} onChange={(e) => set("description", e.target.value)} rows={2} className="mt-1" />
          </div>

          <div>
            <Label className="text-[11px]">{t("report.occurred")}</Label>
            <Input
              type="datetime-local"
              value={values.occurred_at}
              disabled={values.occurred_at_unknown}
              onChange={(e) => set("occurred_at", e.target.value)}
              className="mt-1"
            />
            <label className="mt-1 flex items-center gap-1.5 text-[10px] text-muted-foreground">
              <input
                type="checkbox"
                checked={values.occurred_at_unknown}
                onChange={(e) => set("occurred_at_unknown", e.target.checked)}
                className="h-3 w-3 accent-[hsl(var(--primary))]"
              />
              {t("report.unknown_time")}
            </label>
          </div>
          <div>
            <Label className="text-[11px]">{t("report.code")}</Label>
            <Input
              value={values.report_code}
              onChange={(e) => set("report_code", e.target.value)}
              placeholder="auto"
              className="mt-1 font-mono text-[11px]"
            />
          </div>

          <div>
            <Label className="text-[11px]">{t("report.area")}</Label>
            <Input value={values.area} onChange={(e) => set("area", e.target.value)} placeholder={t("report.unknown")} className="mt-1" />
          </div>
          <div>
            <Label className="text-[11px]">{t("report.component")}</Label>
            <Input value={values.component} onChange={(e) => set("component", e.target.value)} placeholder={t("report.unknown")} className="mt-1" />
          </div>
          <div>
            <Label className="text-[11px]">{t("report.service")}</Label>
            <Input value={values.service_code} onChange={(e) => set("service_code", e.target.value)} placeholder={t("report.unknown")} className="mt-1" />
          </div>
          <div>
            <Label className="text-[11px]">{t("report.severity_reported")}</Label>
            <Select value={values.severity_reported} onValueChange={(v) => set("severity_reported", v)}>
              <SelectTrigger className="mt-1"><SelectValue /></SelectTrigger>
              <SelectContent>
                {REPORTED_SEVERITIES.map((s) => (
                  <SelectItem key={s} value={s}>{s === "unknown" ? t("report.unknown") : t(`sev.${s}`)}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div>
            <Label className="text-[11px]">{t("report.linked")}</Label>
            <Select value={values.incident_code || "none"} onValueChange={(v) => set("incident_code", v === "none" ? "" : v)}>
              <SelectTrigger className="mt-1"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="none">{t("report.unlinked")}</SelectItem>
                {incidents.map((i) => <SelectItem key={i.incident_code} value={i.incident_code}>{i.incident_code}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div>
            <Label className="text-[11px]">{t("report.conflicts")}</Label>
            <Input value={values.conflicts_with} onChange={(e) => set("conflicts_with", e.target.value)} placeholder="RPT-…" className="mt-1 font-mono text-[11px]" />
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