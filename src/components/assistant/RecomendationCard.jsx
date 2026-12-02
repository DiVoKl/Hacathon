import { useState } from "react";
import { Check, X, Pencil, ListPlus, Sparkles, ChevronDown } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const STATUS_TONE = {
  pending: "border-sev-medium/45 bg-sev-medium/10 text-sev-medium",
  approved: "border-sev-ok/45 bg-sev-ok/10 text-sev-ok",
  rejected: "border-sev-critical/45 bg-sev-critical/10 text-sev-critical",
  modified: "border-sev-info/45 bg-sev-info/10 text-sev-info",
  converted: "border-primary/45 bg-primary/10 text-primary",
};

export default function RecommendationCard({ rec, onDecide, canDecide, onCompare, compact }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const [mode, setMode] = useState("modify");
  const [rationale, setRationale] = useState("");
  const [action, setAction] = useState(rec.action || "");

  const submit = async () => {
    await onDecide(rec, mode, rationale, mode === "modify" ? action : undefined);
    setOpen(false);
    setRationale("");
  };

  return (
    <article className="rounded-lg border border-border bg-card/70 p-3">
      <div className="flex items-start gap-2">
        <Sparkles className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary" />
        <div className="min-w-0 flex-1">
          <h3 className="text-[12.5px] font-semibold leading-tight">{rec.title}</h3>
          <div className="mt-1 flex flex-wrap items-center gap-1">
            <span className={cn("rounded border px-1.5 py-px text-[9px] font-semibold uppercase tracking-[0.08em]", STATUS_TONE[rec.status] || STATUS_TONE.pending)}>
              {rec.status}
            </span>
            <span className="tnum rounded bg-muted px-1.5 py-px text-[9.5px] text-muted-foreground">
              {t("ai.confidence")} {rec.confidence}%
            </span>
            {(rec.incident_codes || []).map((c) => (
              <span key={c} className="tnum rounded bg-muted px-1.5 py-px font-mono text-[9px] text-muted-foreground">{c}</span>
            ))}
            <span className="text-[9px] uppercase tracking-[0.1em] text-muted-foreground/70">{rec.source === "ai" ? t("ai.live") : t("ai.rule_based")}</span>
          </div>
        </div>
      </div>

      <p className="mt-2 text-[12px] leading-relaxed text-foreground/90">{rec.action}</p>

      {!compact ? (
        <dl className="mt-2 space-y-1 text-[11px]">
          <Row label={t("ai.reasoning")} value={rec.reasoning} />
          <Row label={t("ai.benefit")} value={rec.expected_benefit} />
          <Row label={t("ai.resources")} value={rec.required_resources} />
          <Row label={t("ai.risks")} value={rec.risks} tone="warn" />
          <Row label={t("ai.alternative")} value={rec.alternative} />
        </dl>
      ) : null}

      {canDecide ? (
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          <Button size="sm" className="h-7 gap-1 px-2 text-[10.5px]" onClick={() => onDecide(rec, "approved", "Approved as recommended")}>
            <Check className="h-3 w-3" /> {t("ai.approve")}
          </Button>
          <Button size="sm" variant="outline" className="h-7 gap-1 px-2 text-[10.5px]" onClick={() => onDecide(rec, "converted", "Converted into operational task")}>
            <ListPlus className="h-3 w-3" /> {t("common.convert_task")}
          </Button>
          <Button size="sm" variant="outline" className="h-7 gap-1 px-2 text-[10.5px]" onClick={() => { setMode("modify"); setOpen(true); }}>
            <Pencil className="h-3 w-3" /> {t("common.modify")}
          </Button>
          <Button size="sm" variant="ghost" className="h-7 gap-1 px-2 text-[10.5px]" onClick={() => onDecide(rec, "rejected", "Rejected by commander")}>
            <X className="h-3 w-3" /> {t("common.reject")}
          </Button>
          {onCompare ? (
            <Button size="sm" variant="ghost" className="h-7 gap-1 px-2 text-[10.5px] text-primary" onClick={() => onCompare(rec)}>
              <ChevronDown className="h-3 w-3" /> {t("dec.compare")}
            </Button>
          ) : null}
        </div>
      ) : null}

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle className="text-base">{t("common.modify")}</DialogTitle>
          </DialogHeader>
          <div className="space-y-2">
            <div>
              <Label className="text-[11px]">{t("ai.recommendation")}</Label>
              <Textarea value={action} onChange={(e) => setAction(e.target.value)} rows={3} className="mt-1" />
            </div>
            <div>
              <Label className="text-[11px]">{t("inc.override_reason")}</Label>
              <Input value={rationale} onChange={(e) => setRationale(e.target.value)} className="mt-1" placeholder="Documented reasoning" />
            </div>
          </div>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setOpen(false)}>{t("common.cancel")}</Button>
            <Button onClick={submit} disabled={!rationale.trim()}>{t("common.save")}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </article>
  );
}

function Row({ label, value, tone }) {
  if (!value) return null;
  return (
    <div className="flex gap-1.5">
      <dt className="w-[104px] shrink-0 text-[9.5px] uppercase tracking-[0.1em] text-muted-foreground">{label}</dt>
      <dd className={cn("min-w-0 flex-1 leading-snug", tone === "warn" ? "text-sev-medium" : "text-foreground/85")}>{value}</dd>
    </div>
  );
}