import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { base44 } from "@/api/base44Client";
import { useI18n } from "@/lib/i18n";
import { useOps } from "@/lib/OpsContext";

const TYPES = ["cyber", "network", "communications", "medical", "emergency", "infrastructure", "security", "vehicle", "equipment", "power"];
const CAPS = ["cyber_response", "forensics", "network_engineering", "telecom_field", "medical", "municipal", "infrastructure_repair", "security", "vehicles", "satcom", "power"];

const EMPTY = {
  name: "",
  type: "cyber",
  organization: "",
  capabilities: [],
  location_name: "",
  lat: 32.08,
  lng: 34.78,
  status: "available",
  deployment_minutes: 20,
};

export default function ResourceForm({ open, onOpenChange, resource }) {
  const { t } = useI18n();
  const { refresh } = useOps();
  const [values, setValues] = useState(EMPTY);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (open) setValues(resource ? { ...EMPTY, ...resource } : EMPTY);
  }, [open, resource]);

  const set = (k, v) => setValues((p) => ({ ...p, [k]: v }));

  const submit = async () => {
    if (!values.name.trim()) {
      toast.error(t("common.required"));
      return;
    }
    setSaving(true);
    try {
      const payload = { ...values, lat: Number(values.lat), lng: Number(values.lng), deployment_minutes: Number(values.deployment_minutes) };
      if (resource?.id) await base44.entities.Resource.update(resource.id, payload);
      else await base44.entities.Resource.create({ ...payload, is_simulated: false });
      await refresh();
      toast.success(t("common.saved"));
      onOpenChange(false);
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-lg">
        <DialogHeader>
          <DialogTitle className="text-base">{resource ? t("common.edit") : t("res.new")}</DialogTitle>
        </DialogHeader>
        <div className="grid gap-2.5 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <Label className="text-[11px]">{t("common.name")}</Label>
            <Input value={values.name} onChange={(e) => set("name", e.target.value)} className="mt-1" />
          </div>
          <div>
            <Label className="text-[11px]">{t("common.type")}</Label>
            <Select value={values.type} onValueChange={(v) => set("type", v)}>
              <SelectTrigger className="mt-1"><SelectValue /></SelectTrigger>
              <SelectContent>{TYPES.map((x) => <SelectItem key={x} value={x}>{x}</SelectItem>)}</SelectContent>
            </Select>
          </div>
          <div>
            <Label className="text-[11px]">{t("common.organization")}</Label>
            <Input value={values.organization} onChange={(e) => set("organization", e.target.value)} className="mt-1" />
          </div>
          <div>
            <Label className="text-[11px]">{t("common.location")}</Label>
            <Input value={values.location_name} onChange={(e) => set("location_name", e.target.value)} className="mt-1" />
          </div>
          <div>
            <Label className="text-[11px]">{t("res.deployment_time")} ({t("common.minutes")})</Label>
            <Input type="number" value={values.deployment_minutes} onChange={(e) => set("deployment_minutes", e.target.value)} className="mt-1" />
          </div>
          <div>
            <Label className="text-[11px]">{t("common.status")}</Label>
            <Select value={values.status} onValueChange={(v) => set("status", v)}>
              <SelectTrigger className="mt-1"><SelectValue /></SelectTrigger>
              <SelectContent>
                {["available", "assigned", "en_route", "operational", "unavailable"].map((s) => (
                  <SelectItem key={s} value={s}>{t(`resstat.${s}`)}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="sm:col-span-2">
            <Label className="text-[11px]">{t("res.capabilities")}</Label>
            <div className="mt-1 flex flex-wrap gap-1">
              {CAPS.map((c) => {
                const on = values.capabilities.includes(c);
                return (
                  <button
                    key={c}
                    type="button"
                    onClick={() => set("capabilities", on ? values.capabilities.filter((x) => x !== c) : [...values.capabilities, c])}
                    className={`rounded border px-2 py-1 text-[11px] ${on ? "border-primary/50 bg-primary/15 text-primary" : "border-border text-muted-foreground hover:bg-accent"}`}
                  >
                    {c}
                  </button>
                );
              })}
            </div>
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