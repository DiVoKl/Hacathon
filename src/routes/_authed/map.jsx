import { useMemo, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import OperationalMap from "@/components/map/OperationalMap";
import MapFilters from "@/components/map/MapFilters";
import IncidentDrawer from "@/components/incidents/IncidentDrawer";
import SeverityBadge from "@/components/command/SeverityBadge";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";
import { effectiveScore } from "@/lib/risk";
import { ASSET_CATEGORIES } from "@/lib/israelGeo";

export const Route = createFileRoute("/_authed/map")({
  head: () => ({ meta: [{ title: "Operational Map — NEXUS" }] }),
  component: MapPage,
});

const SEVERITIES = ["low", "medium", "high", "critical"];
const STATUSES = ["reported", "investigating", "confirmed", "responding", "contained", "awaiting_verification", "resolved"];
const CATEGORIES = ["cyber", "communications", "infrastructure", "security", "medical", "utilities", "transport", "other"];

function MapPage() {
  const { incidents, resources, assets } = useOps();
  const { t } = useI18n();
  const [q, setQ] = useState("");
  const [severity, setSeverity] = useState("all");
  const [status, setStatus] = useState("all");
  const [category, setCategory] = useState("all");
  const [activeCategories, setActiveCategories] = useState(ASSET_CATEGORIES);
  const [selected, setSelected] = useState(null);

  const filtered = useMemo(
    () =>
      incidents
        .filter((i) => i.lat != null)
        .filter((i) => (severity === "all" ? true : i.severity === severity))
        .filter((i) => (status === "all" ? true : i.status === status))
        .filter((i) => (category === "all" ? true : i.category === category))
        .filter((i) => (q ? `${i.title} ${i.region} ${i.location_name}`.toLowerCase().includes(q.toLowerCase()) : true)),
    [incidents, severity, status, category, q]
  );

  const categoryCounts = useMemo(() => {
    const counts = {};
    assets.forEach((a) => {
      if (a.category) counts[a.category] = (counts[a.category] || 0) + 1;
    });
    return counts;
  }, [assets]);

  const toggleCategory = (value) =>
    setActiveCategories((prev) => (prev.includes(value) ? prev.filter((c) => c !== value) : [...prev, value]));

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="font-heading text-lg font-bold leading-tight">{t("map.title")}</h1>
          <p className="text-[11px] text-muted-foreground">{t("map.subtitle")}</p>
        </div>
        <p className="text-[10px] text-muted-foreground">{t("map.attribution")}</p>
      </div>

      <div className="space-y-1.5 rounded-lg border border-border bg-card/60 p-2">
        <div className="flex flex-wrap gap-1.5">
          <Input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder={t("common.search")}
            className="h-8 min-w-[160px] flex-1 text-[12px]"
          />
          <Select value={severity} onValueChange={setSeverity}>
            <SelectTrigger className="h-8 w-auto min-w-[100px] text-[11px]"><SelectValue placeholder={t("common.severity")} /></SelectTrigger>
            <SelectContent>
              <SelectItem value="all">{`${t("common.all")} · ${t("common.severity")}`}</SelectItem>
              {SEVERITIES.map((s) => <SelectItem key={s} value={s}>{t(`sev.${s}`)}</SelectItem>)}
            </SelectContent>
          </Select>
          <Select value={status} onValueChange={setStatus}>
            <SelectTrigger className="h-8 w-auto min-w-[100px] text-[11px]"><SelectValue placeholder={t("common.status")} /></SelectTrigger>
            <SelectContent>
              <SelectItem value="all">{`${t("common.all")} · ${t("common.status")}`}</SelectItem>
              {STATUSES.map((s) => <SelectItem key={s} value={s}>{t(`stat.${s}`)}</SelectItem>)}
            </SelectContent>
          </Select>
          <Select value={category} onValueChange={setCategory}>
            <SelectTrigger className="h-8 w-auto min-w-[100px] text-[11px]"><SelectValue placeholder={t("common.category")} /></SelectTrigger>
            <SelectContent>
              <SelectItem value="all">{`${t("common.all")} · ${t("common.category")}`}</SelectItem>
              {CATEGORIES.map((s) => <SelectItem key={s} value={s}>{t(`cat.${s}`)}</SelectItem>)}
            </SelectContent>
          </Select>
        </div>
        <MapFilters
          active={activeCategories}
          onToggle={toggleCategory}
          onAll={() => setActiveCategories(activeCategories.length === ASSET_CATEGORIES.length ? [] : ASSET_CATEGORIES)}
          counts={categoryCounts}
        />
      </div>

      <div className="grid gap-2.5 lg:grid-cols-[1fr_320px]">
        <OperationalMap
          className="h-[calc(100vh-300px)] min-h-[420px]"
          incidents={filtered}
          resources={resources}
          assets={assets}
          categories={activeCategories}
          onSelect={setSelected}
        />
        <div className="max-h-[calc(100vh-300px)] overflow-y-auto rounded-lg border border-border bg-card/60 scroll-thin">
          <div className="border-b border-border px-3 py-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
            {t("map.incidents")} · {filtered.length}
          </div>
          <ul>
            {filtered
              .slice()
              .sort((a, b) => (effectiveScore(b).score ?? 0) - (effectiveScore(a).score ?? 0))
              .map((i) => (
                <li key={i.id || i.incident_code}>
                  <button
                    onClick={() => setSelected(i)}
                    className="flex w-full flex-col gap-1 border-b border-border/50 px-3 py-2 text-start transition-colors last:border-0 hover:bg-accent/60"
                  >
                    <div className="flex items-center gap-1.5">
                      <SeverityBadge level={i.severity} />
                      <span className="tnum font-mono text-[9px] text-muted-foreground">{i.incident_code}</span>
                      <span className="tnum ms-auto text-[11px] font-bold">{effectiveScore(i).score ?? "—"}</span>
                    </div>
                    <span className="truncate text-[12px] font-medium">{i.title}</span>
                    <span className="truncate text-[10px] text-muted-foreground">{i.location_name}</span>
                  </button>
                </li>
              ))}
          </ul>
        </div>
      </div>

      <IncidentDrawer incident={selected} open={!!selected} onOpenChange={(o) => !o && setSelected(null)} />
    </div>
  );
}