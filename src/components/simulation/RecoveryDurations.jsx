import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { base44 } from "@/api/base44Client";
import { useI18n } from "@/lib/i18n";
import { DURATION_FIELDS, RECOVERY_DEFAULTS, recoveryDurations } from "@/lib/recovery";

const SEVERITIES = ["low", "medium", "high", "critical"];

/** Configurable simulated recovery durations (accelerated demo values). */
export default function RecoveryDurations({ scenario, onSaved }) {
  const { t } = useI18n();
  const [values, setValues] = useState(() => recoveryDurations(scenario));
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setValues(recoveryDurations(scenario));
  }, [scenario?.id, scenario?.recovery_low, scenario?.recovery_medium, scenario?.recovery_high, scenario?.recovery_critical]);

  const save = async () => {
    if (!scenario?.id) return;
    setSaving(true);
    try {
      const patch = {};
      SEVERITIES.forEach((severity) => {
        const value = Number(values[severity]);
        patch[DURATION_FIELDS[severity]] = Number.isFinite(value) && value > 0 ? value : RECOVERY_DEFAULTS[severity];
      });
      await base44.entities.SimulationScenario.update(scenario.id, patch);
      toast.success(t("common.saved"));
      onSaved?.();
    } catch (error) {
      toast.error(error?.message || t("common.save_failed"));
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="rounded-lg border border-border bg-card/70 p-3">
      <h2 className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
        {t("recovery.settings")}
      </h2>
      <div className="grid grid-cols-2 gap-2">
        {SEVERITIES.map((severity) => (
          <div key={severity}>
            <Label className="text-[10px]">{t(`sev.${severity}`)}</Label>
            <Input
              type="number"
              min="5"
              value={values[severity]}
              onChange={(e) => setValues((prev) => ({ ...prev, [severity]: e.target.value }))}
              className="mt-1 h-8 text-[12px]"
              disabled={!scenario}
            />
          </div>
        ))}
      </div>
      <Button size="sm" variant="outline" className="mt-2 h-8 w-full text-[11px]" onClick={save} disabled={saving || !scenario}>
        {t("recovery.save")}
      </Button>
    </section>
  );
}