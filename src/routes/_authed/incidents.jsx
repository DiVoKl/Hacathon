import { useMemo, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { Plus, Search, Filter } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import SeverityBadge, { StatusBadge } from "@/components/command/SeverityBadge";
import IncidentDrawer from "@/components/incidents/IncidentDrawer";
import IncidentForm from "@/components/incidents/IncidentForm";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";
import { effectiveScore } from "@/lib/risk";
import { timeAgo } from "@/lib/demoData";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/_authed/incidents")({
  head: () => ({ meta: [{ title: "Incident Management — NEXUS" }] }),
  component: IncidentsPage,
});

const SEVERITIES = ["low", "medium", "high", "critical"];
const STATUSES = ["reported", "investigating", "confirmed", "responding", "contained", "resolved"];
const CATEGORIES = ["cyber", "communications", "infrastructure", "security", "medical", "utilities", "transport", "other"];
const CONFIDENCE = ["unverified", "corroborated", "confirmed"];

function IncidentsPage() {
  const { incidents, permissions } = useOps();
  const { t, locale } = useI18n();
  const [q, setQ] = useState("");
  const [severity, setSeverity] = useState("all");
  const [status, setStatus] = useState("all");
  const [category, setCategory] = useState("all");
  const [confidence, setConfidence] = useState("all");
  const [showResolved, setShowResolved] = useState(false);
  const [selected, setSelected] = useState(null);
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(null);

  const rows = useMemo(() => {
    return incidents
      .filter((i) => (showResolved ? true : i.status !== "resolved"))
      .filter((i) => (severity === "all" ? true : i.severity === severity))
      .filter((i) => (status === "all" ? true : i.status === status))
      .filter((i) => (category === "all" ? true : i.category === category))
      .filter((i) => (confidence === "all" ? true : i.confidence === confidence))
      .filter((i) =>
        q.trim()
          ? `${i.incident_code} ${i.title} ${i.reporting_org} ${i.region} ${i.location_name}`.toLowerCase().includes(q.toLowerCase())
          : true
      )
      .sort((a, b) => effectiveScore(b).score - effectiveScore(a).score);
  }, [incidents, q, severity, status, category, confidence, showResolved]);

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-end gap-2">
        <div>
          <h1 className="font-heading text-lg font-bold leading-tight">{t("inc.title")}</h1>
          <p className="text-[11px] text-muted-foreground">{t("inc.subtitle")}</p>
        </div>
        {permissions.create ? (
          <Button size="sm" className="ms-auto gap-1" onClick={() => { setEditing(null); setFormOpen(true); }}>
            <Plus className="h-3.5 w-3.5" /> {t("inc.new")}
          </Button>
        ) : null}
      </div>

      <div className="flex flex-wrap items-center gap-1.5 rounded-lg border border-border bg-card/60 p-2">
        <div className="relative min-w-[180px] flex-1">
          <Search className="absolute start-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("common.search")} className="h-8 ps-7 text-[12px]" />
        </div>
        <FilterSelect value={severity} onChange={setSeverity} placeholder={t("common.severity")} options={SEVERITIES} prefix="sev" />
        <FilterSelect value={status} onChange={setStatus} placeholder={t("common.status")} options={STATUSES} prefix="stat" />
        <FilterSelect value={category} onChange={setCategory} placeholder={t("common.category")} options={CATEGORIES} prefix="cat" />
        <FilterSelect value={confidence} onChange={setConfidence} placeholder={t("common.confidence")} options={CONFIDENCE} prefix="conf" />
        <label className="flex items-center gap-1.5 text-[11px] text-muted-foreground">
          <Switch checked={showResolved} onCheckedChange={setShowResolved} className="scale-90" />
          {t("stat.resolved")}
        </label>
        <span className="tnum ms-auto flex items-center gap-1 text-[10px] text-muted-foreground">
          <Filter className="h-3 w-3" /> {rows.length} {t("common.results")}
        </span>
      </div>

      <div className="overflow-x-auto rounded-lg border border-border bg-card/60">
        <table className="w-full min-w-[860px] border-collapse text-start">
          <thead>
            <tr className="border-b border-border text-[9.5px] uppercase tracking-[0.12em] text-muted-foreground">
              <Th>{t("inc.code")}</Th>
              <Th>{t("common.name")}</Th>
              <Th>{t("common.category")}</Th>
              <Th>{t("common.severity")}</Th>
              <Th className="text-end">{t("common.risk_score")}</Th>
              <Th>{t("common.status")}</Th>
              <Th>{t("common.team")}</Th>
              <Th>{t("common.updated")}</Th>
            </tr>
          </thead>
          <tbody>
            {rows.map((i) => {
              const score = effectiveScore(i);
              return (
                <tr
                  key={i.id || i.incident_code}
                  onClick={() => setSelected(i)}
                  className="cursor-pointer border-b border-border/50 transition-colors last:border-0 hover:bg-accent/60"
                >
                  <td className="tnum whitespace-nowrap px-2.5 py-1.5 font-mono text-[10px] text-muted-foreground">{i.incident_code}</td>
                  <td className="max-w-[280px] px-2.5 py-1.5">
                    <div className="truncate text-[12px] font-medium">{i.title}</div>
                    <div className="truncate text-[10px] text-muted-foreground">
                      {i.reporting_org} · {i.region}
                      {i.confidence === "unverified" ? ` · ${t("conf.unverified")}` : ""}
                    </div>
                  </td>
                  <td className="px-2.5 py-1.5 text-[11px] text-muted-foreground">{t(`cat.${i.category}`)}</td>
                  <td className="px-2.5 py-1.5"><SeverityBadge level={i.severity} /></td>
                  <td className="px-2.5 py-1.5 text-end">
                    <span className={cn("tnum text-[12px] font-bold", score.score >= 80 ? "text-sev-critical" : score.score >= 60 ? "text-sev-high" : score.score >= 30 ? "text-sev-medium" : "text-sev-low")}>
                      {score.score}
                    </span>
                    {score.overridden ? <span className="ms-1 text-[8px] uppercase text-sev-high">ovr</span> : null}
                  </td>
                  <td className="px-2.5 py-1.5"><StatusBadge status={i.status} /></td>
                  <td className="max-w-[140px] truncate px-2.5 py-1.5 text-[11px] text-muted-foreground">{i.assigned_team || t("common.unassigned")}</td>
                  <td className="whitespace-nowrap px-2.5 py-1.5 text-[10px] text-muted-foreground">{timeAgo(i.detected_at, locale)}</td>
                </tr>
              );
            })}
            {rows.length === 0 ? (
              <tr>
                <td colSpan={8} className="px-3 py-10 text-center text-xs text-muted-foreground">{t("inc.no_incidents")}</td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>

      <IncidentDrawer
        incident={selected}
        open={!!selected}
        onOpenChange={(o) => !o && setSelected(null)}
        onEdit={(i) => { setEditing(i); setFormOpen(true); }}
      />
      {formOpen ? (
        <IncidentForm
          open={formOpen}
          onOpenChange={setFormOpen}
          incident={editing}
          onSaved={() => setSelected(null)}
        />
      ) : null}
    </div>
  );
}

function Th({ children, className }) {
  return <th className={cn("px-2.5 py-2 text-start font-semibold", className)}>{children}</th>;
}

function FilterSelect({ value, onChange, placeholder, options, prefix }) {
  const { t } = useI18n();
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger className="h-8 w-auto min-w-[104px] text-[11px]">
        <SelectValue placeholder={placeholder} />
      </SelectTrigger>
      <SelectContent>
        <SelectItem value="all">{`${t("common.all")} · ${placeholder}`}</SelectItem>
        {options.map((o) => (
          <SelectItem key={o} value={o}>{t(`${prefix}.${o}`)}</SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}