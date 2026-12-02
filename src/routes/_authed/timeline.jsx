import { useMemo, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { History, Lock } from "lucide-react";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Input } from "@/components/ui/input";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";
import { formatClock } from "@/lib/demoData";
import { cn } from "@/lib/utils";
import { DOT } from "@/components/command/SeverityBadge";

export const Route = createFileRoute("/_authed/timeline")({
  head: () => ({ meta: [{ title: "Crisis Timeline — NEXUS" }] }),
  component: TimelinePage,
});

const TYPES = [
  "incident_reported",
  "severity_change",
  "status_change",
  "correlation",
  "recommendation",
  "decision",
  "resource_deployed",
  "task_created",
  "task_completed",
  "incident_resolved",
  "service_change",
];

function TimelinePage() {
  const { timeline } = useOps();
  const { t, locale } = useI18n();
  const [type, setType] = useState("all");
  const [q, setQ] = useState("");

  const rows = useMemo(
    () =>
      [...timeline]
        .filter((e) => (type === "all" ? true : e.event_type === type))
        .filter((e) => (q ? `${e.title} ${e.description} ${e.incident_code || ""}`.toLowerCase().includes(q.toLowerCase()) : true))
        .sort((a, b) => new Date(b.occurred_at) - new Date(a.occurred_at)),
    [timeline, type, q]
  );

  const grouped = useMemo(() => {
    const map = new Map();
    rows.forEach((e) => {
      const key = new Date(e.occurred_at).toLocaleDateString(locale, { timeZone: "Asia/Jerusalem", day: "2-digit", month: "short", year: "numeric" });
      if (!map.has(key)) map.set(key, []);
      map.get(key).push(e);
    });
    return [...map.entries()];
  }, [rows, locale]);

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-end gap-2">
        <div>
          <h1 className="font-heading text-lg font-bold leading-tight">{t("tl.title")}</h1>
          <p className="text-[11px] text-muted-foreground">{t("tl.subtitle")}</p>
        </div>
        <span className="ms-auto flex items-center gap-1 rounded border border-border bg-card/60 px-2 py-1 text-[10px] text-muted-foreground">
          <Lock className="h-3 w-3" /> {t("tl.immutable")}
        </span>
      </div>

      <div className="flex flex-wrap gap-1.5 rounded-lg border border-border bg-card/60 p-2">
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("common.search")} className="h-8 min-w-[180px] flex-1 text-[12px]" />
        <Select value={type} onValueChange={setType}>
          <SelectTrigger className="h-8 w-auto min-w-[150px] text-[11px]"><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">{`${t("common.all")} · ${t("common.type")}`}</SelectItem>
            {TYPES.map((x) => <SelectItem key={x} value={x}>{x.replace(/_/g, " ")}</SelectItem>)}
          </SelectContent>
        </Select>
        <span className="tnum ms-auto flex items-center text-[10px] text-muted-foreground">{rows.length} {t("common.results")}</span>
      </div>

      <div className="rounded-lg border border-border bg-card/60 p-3">
        {grouped.length === 0 ? (
          <p className="p-6 text-center text-xs text-muted-foreground">{t("common.no_data")}</p>
        ) : (
          grouped.map(([date, events]) => (
            <div key={date} className="mb-4 last:mb-0">
              <h3 className="mb-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">{date}</h3>
              <ol className="relative ms-2 border-s border-border/70">
                {events.map((e) => (
                  <li key={e.id || `${e.occurred_at}-${e.title}`} className="relative ps-4 pb-3 last:pb-0">
                    <span
                      className={cn(
                        "absolute -start-[3.5px] top-1.5 h-1.5 w-1.5 rounded-full ring-2 ring-card",
                        DOT[e.severity] || DOT.info
                      )}
                    />
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="tnum font-mono text-[10px] text-primary">{formatClock(e.occurred_at, locale)}</span>
                      <span className="text-[12px] font-medium leading-tight">{e.title}</span>
                      {e.incident_code ? (
                        <span className="tnum rounded bg-muted px-1 py-px font-mono text-[9px] text-muted-foreground">{e.incident_code}</span>
                      ) : null}
                      {e.is_simulated ? (
                        <span className="rounded border border-sev-medium/45 px-1 text-[8.5px] uppercase tracking-[0.08em] text-sev-medium">sim</span>
                      ) : null}
                    </div>
                    {e.description ? <p className="mt-0.5 text-[11px] leading-snug text-muted-foreground">{e.description}</p> : null}
                    <p className="mt-0.5 flex items-center gap-1 text-[9.5px] uppercase tracking-[0.1em] text-muted-foreground/70">
                      <History className="h-2.5 w-2.5" /> {e.actor || "NEXUS"} · {e.event_type?.replace(/_/g, " ")}
                    </p>
                  </li>
                ))}
              </ol>
            </div>
          ))
        )}
      </div>
    </div>
  );
}