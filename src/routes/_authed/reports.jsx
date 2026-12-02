import { useMemo, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { AlertTriangle, Inbox, Plus, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import ReportForm from "@/components/reports/ReportForm";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";
import { REPORT_CATEGORIES } from "@/lib/reports";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/_authed/reports")({
  head: () => ({ meta: [{ title: "Source reports — NEXUS" }] }),
  component: ReportsPage,
});

function formatTime(value) {
  if (!value) return null;
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return null;
  return d.toLocaleString("en-GB", {
    timeZone: "Asia/Jerusalem",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function ReportsPage() {
  const { reports = [], incidents = [], permissions } = useOps();
  const { t } = useI18n();
  const [formOpen, setFormOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("all");
  const [onlyClarify, setOnlyClarify] = useState(false);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return reports.filter((r) => {
      if (category !== "all" && r.source_category !== category) return false;
      if (onlyClarify && !r.clarification_needed) return false;
      if (!q) return true;
      return [r.report_code, r.reporting_org, r.claim, r.title, r.component, r.area]
        .filter(Boolean)
        .some((v) => String(v).toLowerCase().includes(q));
    });
  }, [reports, query, category, onlyClarify]);

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-end gap-2">
        <div>
          <h1 className="font-heading text-lg font-bold leading-tight">{t("report.title")}</h1>
          <p className="text-[11px] text-muted-foreground">{t("report.subtitle")}</p>
        </div>
        <div className="ms-auto flex items-center gap-1.5">
          <span className="tnum rounded border border-border px-2 py-1 text-[10px] text-muted-foreground">
            {filtered.length} / {reports.length}
          </span>
          {permissions.create ? (
            <Button size="sm" className="gap-1" onClick={() => setFormOpen(true)}>
              <Plus className="h-3.5 w-3.5" /> {t("report.new")}
            </Button>
          ) : null}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-1.5">
        <div className="relative min-w-[180px] flex-1">
          <Search className="pointer-events-none absolute start-2 top-1/2 h-3 w-3 -translate-y-1/2 text-muted-foreground" />
          <Input value={query} onChange={(e) => setQuery(e.target.value)} className="h-8 ps-7 text-[11px]" placeholder={t("report.claim")} />
        </div>
        <Select value={category} onValueChange={setCategory}>
          <SelectTrigger className="h-8 w-[150px] text-[11px]"><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">{t("common.all")}</SelectItem>
            {REPORT_CATEGORIES.map((c) => <SelectItem key={c} value={c}>{t(`repcat.${c}`)}</SelectItem>)}
          </SelectContent>
        </Select>
        <button
          onClick={() => setOnlyClarify((v) => !v)}
          className={cn(
            "flex h-8 items-center gap-1 rounded border px-2 text-[11px]",
            onlyClarify ? "border-sev-medium/50 bg-sev-medium/10 text-sev-medium" : "border-border text-muted-foreground"
          )}
        >
          <AlertTriangle className="h-3 w-3" /> {t("report.clarification")}
        </button>
      </div>

      {filtered.length === 0 ? (
        <div className="flex flex-col items-center gap-1.5 rounded-lg border border-dashed border-border bg-card/40 px-4 py-10 text-center">
          <Inbox className="h-5 w-5 text-muted-foreground" />
          <p className="text-[12px] font-medium">{t("report.empty")}</p>
          <p className="text-[10.5px] text-muted-foreground">
            {reports.length ? t("common.all") : t("report.subtitle")}
          </p>
        </div>
      ) : (
        <div className="space-y-1.5">
          {filtered.map((r) => {
            const occurred = formatTime(r.occurred_at);
            const received = formatTime(r.received_at || r.reported_at);
            return (
              <article key={r.id || r.report_code} className="rounded-lg border border-border bg-card/60 p-2.5">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="tnum rounded bg-muted px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground">
                    {r.report_code}
                  </span>
                  <span className="rounded border border-primary/30 bg-primary/10 px-1.5 py-0.5 text-[9.5px] font-medium text-primary">
                    {t(`repcat.${r.source_category || "other"}`)}
                  </span>
                  <span className="truncate text-[11px] text-muted-foreground">{r.reporting_org}</span>
                  {r.clarification_needed ? (
                    <span className="flex items-center gap-1 rounded border border-sev-medium/50 bg-sev-medium/10 px-1.5 py-0.5 text-[9.5px] font-semibold text-sev-medium">
                      <AlertTriangle className="h-2.5 w-2.5" /> {t("report.clarification")}
                    </span>
                  ) : null}
                  {r.is_simulated ? (
                    <span className="rounded border border-border px-1.5 py-0.5 text-[9px] uppercase tracking-[0.1em] text-muted-foreground">
                      {t("sim.label")}
                    </span>
                  ) : null}
                  <span className="tnum ms-auto font-mono text-[10px] text-muted-foreground">
                    {r.incident_code || t("report.unlinked")}
                  </span>
                </div>

                <p className="mt-1.5 text-[12px] leading-snug">{r.claim}</p>

                <dl className="mt-1.5 grid gap-x-3 gap-y-0.5 text-[10px] text-muted-foreground sm:grid-cols-2 lg:grid-cols-4">
                  <div className="flex gap-1">
                    <dt className="font-medium">{t("report.occurred")}:</dt>
                    <dd className={cn(!occurred && "italic")}>{occurred || t("report.unknown")}</dd>
                  </div>
                  <div className="flex gap-1">
                    <dt className="font-medium">{t("report.received")}:</dt>
                    <dd>{received || "—"}</dd>
                  </div>
                  <div className="flex gap-1">
                    <dt className="font-medium">{t("report.area")}:</dt>
                    <dd className={cn(!r.area && "italic")}>{r.area || t("report.unknown")}</dd>
                  </div>
                  <div className="flex gap-1">
                    <dt className="font-medium">{t("report.component")}:</dt>
                    <dd className={cn(!r.component && "italic")}>{r.component || t("report.unknown")}</dd>
                  </div>
                  <div className="flex gap-1">
                    <dt className="font-medium">{t("report.service")}:</dt>
                    <dd className={cn(!r.service_code && "italic")}>{r.service_code || t("report.unknown")}</dd>
                  </div>
                  <div className="flex gap-1">
                    <dt className="font-medium">{t("report.severity_reported")}:</dt>
                    <dd>{r.severity_reported === "unknown" || !r.severity_reported ? t("report.unknown") : t(`sev.${r.severity_reported}`)}</dd>
                  </div>
                  {r.conflicts_with ? (
                    <div className="flex gap-1 text-sev-medium">
                      <dt className="font-medium">{t("report.conflicts")}:</dt>
                      <dd className="font-mono">{r.conflicts_with}</dd>
                    </div>
                  ) : null}
                </dl>
              </article>
            );
          })}
        </div>
      )}

      {formOpen ? <ReportForm open={formOpen} onOpenChange={setFormOpen} /> : null}
    </div>
  );
}