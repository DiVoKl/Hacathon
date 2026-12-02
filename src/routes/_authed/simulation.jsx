import { useCallback, useEffect, useRef, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { Play, Pause, SkipForward, RotateCcw, FlaskConical, Gauge } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import DecisionCompare from "@/components/assistant/DecisionCompare";
import RecoveryDurations from "@/components/simulation/RecoveryDurations";
import SeverityBadge from "@/components/command/SeverityBadge";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";
import { STEPS, advanceScenario, getScenario, resetSimulation, startSimulation } from "@/lib/simulation";
import { effectiveScore } from "@/lib/risk";
import { base44 } from "@/api/base44Client";
import { cn } from "@/lib/utils";

// A tick only writes records — realtime events patch the shared cache, so these
// collections are merely marked stale rather than re-read.
const SIM_KEYS = ["incidents", "notifications", "timeline", "recommendations", "resources", "tasks", "relationships", "services", "decisions"];

export const Route = createFileRoute("/_authed/simulation")({
  head: () => ({ meta: [{ title: "Simulation Center — NEXUS" }] }),
  component: SimulationPage,
});

function SimulationPage() {
  const ops = useOps();
  const { t } = useI18n();
  const [scenario, setScenario] = useState(null);
  const [busy, setBusy] = useState(false);
  const scenarioRef = useRef(null);
  const ticking = useRef(false);
  const touch = ops.touch;

  const apply = useCallback((next) => {
    scenarioRef.current = next;
    setScenario(next);
  }, []);

  const load = useCallback(async () => {
    apply(await getScenario());
  }, [apply]);

  useEffect(() => {
    load();
  }, [load]);

  // Applies one scenario step from the value held in the ref, so the interval is
  // never rebuilt per tick and no scenario read is needed.
  const runStep = useCallback(
    async (current) => {
      const result = await advanceScenario(current);
      apply({
        ...current,
        tick: Number(current.tick || 0) + 1,
        status: result.done ? "completed" : "running",
      });
      touch(SIM_KEYS);
      return result;
    },
    [apply, touch]
  );

  useEffect(() => {
    if (scenario?.status !== "running") return undefined;
    const delay = Math.max(1500, 9000 / (scenario.speed || 1));
    const id = setInterval(async () => {
      const current = scenarioRef.current;
      if (!current || current.status !== "running" || ticking.current) return;
      if (Number(current.tick || 0) >= STEPS.length) return;
      ticking.current = true;
      try {
        await runStep(current);
      } finally {
        ticking.current = false;
      }
    }, delay);
    return () => clearInterval(id);
  }, [scenario?.status, scenario?.speed, runStep]);

  const simIncidents = ops.incidents.filter((i) => i.is_simulated && i.status !== "resolved");
  const simRecs = ops.recommendations.filter((r) => r.is_simulated && r.status === "pending");
  const tick = Number(scenario?.tick || 0);
  const clockMinutes = 10 * 60 + 20 + tick * 2;
  const clock = `${String(Math.floor(clockMinutes / 60)).padStart(2, "0")}:${String(clockMinutes % 60).padStart(2, "0")}`;

  const start = async () => {
    setBusy(true);
    ticking.current = true;
    try {
      const created = await startSimulation();
      await runStep(created);
      await ops.refresh();
      toast.success(t("sim.running"));
    } finally {
      ticking.current = false;
      setBusy(false);
    }
  };

  const advance = async () => {
    const current = scenarioRef.current;
    if (!current || ticking.current) return;
    setBusy(true);
    ticking.current = true;
    try {
      const res = await runStep(current);
      if (res.done) toast.success(t("sim.complete"));
    } finally {
      ticking.current = false;
      setBusy(false);
    }
  };

  const pause = async () => {
    const current = scenarioRef.current;
    if (!current) return;
    const status = current.status === "running" ? "paused" : "running";
    const updated = await base44.entities.SimulationScenario.update(current.id, { status });
    apply({ ...current, ...(updated || {}), status });
  };

  const reset = async () => {
    setBusy(true);
    try {
      await resetSimulation();
      await load();
      await ops.refresh({ force: true });
      toast.success(t("sim.reset"));
    } finally {
      setBusy(false);
    }
  };

  const setSpeed = async (speed) => {
    const current = scenarioRef.current;
    if (!current) return;
    const updated = await base44.entities.SimulationScenario.update(current.id, { speed });
    apply({ ...current, ...(updated || {}), speed });
  };

  const status = scenario?.status || "idle";

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-end gap-2">
        <div>
          <h1 className="font-heading text-lg font-bold leading-tight">{t("sim.title")}</h1>
          <p className="text-[11px] text-muted-foreground">{t("sim.subtitle")}</p>
        </div>
        <span className="ms-auto flex items-center gap-1.5 rounded border border-sev-medium/45 bg-sev-medium/10 px-2 py-1 text-[10px] font-medium text-sev-medium">
          <FlaskConical className="h-3 w-3" /> {t("sim.simulated")}
        </span>
      </div>

      <div className="grid gap-2.5 lg:grid-cols-[340px_1fr]">
        <div className="space-y-2.5">
          <section className="rounded-lg border border-border bg-card/70 p-3">
            <div className="flex items-center justify-between">
              <span className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">{t("sim.clock")}</span>
              <span
                className={cn(
                  "rounded border px-1.5 py-px text-[9.5px] font-semibold uppercase",
                  status === "running" ? "border-sev-ok/45 bg-sev-ok/10 text-sev-ok" : status === "paused" ? "border-sev-medium/45 bg-sev-medium/10 text-sev-medium" : "border-border bg-muted text-muted-foreground"
                )}
              >
                {t(`sim.${status === "idle" ? "idle" : status === "running" ? "running" : status === "paused" ? "paused" : "complete"}`)}
              </span>
            </div>
            <div className="tnum mt-1 font-mono text-3xl font-bold text-primary">{clock}</div>
            <div className="mt-0.5 text-[10.5px] text-muted-foreground">
              {t("sim.phase")} {Math.min(tick, STEPS.length)} / {STEPS.length}
            </div>

            <div className="mt-3 flex flex-wrap gap-1.5">
              <Button size="sm" className="h-8 gap-1" onClick={start} disabled={busy || status === "running"}>
                <Play className="h-3.5 w-3.5" /> {t("sim.start")}
              </Button>
              <Button size="sm" variant="outline" className="h-8 gap-1" onClick={pause} disabled={!scenario || status === "idle" || status === "completed"}>
                <Pause className="h-3.5 w-3.5" /> {status === "running" ? t("sim.pause") : t("sim.resume")}
              </Button>
              <Button size="sm" variant="outline" className="h-8 gap-1" onClick={advance} disabled={busy || !scenario || status === "completed"}>
                <SkipForward className="h-3.5 w-3.5" /> {t("sim.advance")}
              </Button>
              <Button size="sm" variant="ghost" className="h-8 gap-1" onClick={reset} disabled={busy}>
                <RotateCcw className="h-3.5 w-3.5" /> {t("sim.reset")}
              </Button>
            </div>

            <div className="mt-2 flex items-center gap-1.5">
              <Gauge className="h-3.5 w-3.5 text-muted-foreground" />
              <span className="text-[10.5px] text-muted-foreground">{t("sim.speed")}</span>
              <Select value={String(scenario?.speed || 1)} onValueChange={(v) => setSpeed(Number(v))} disabled={!scenario}>
                <SelectTrigger className="h-7 w-20 text-[11px]"><SelectValue /></SelectTrigger>
                <SelectContent>
                  {[1, 2, 4].map((s) => <SelectItem key={s} value={String(s)}>{s}×</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
          </section>

          <RecoveryDurations scenario={scenario} onSaved={load} />

          <section className="rounded-lg border border-border bg-card/70 p-3">
            <h2 className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">{t("sim.log")}</h2>
            <ol className="space-y-1.5">
              {STEPS.slice(0, tick).map((s) => (
                <li key={s.tick} className="flex gap-2">
                  <span className="tnum mt-0.5 shrink-0 font-mono text-[9.5px] text-primary">
                    {String(10 + Math.floor((20 + s.tick * 2) / 60)).padStart(2, "0")}:{String((20 + s.tick * 2) % 60).padStart(2, "0")}
                  </span>
                  <span className="text-[11px] leading-snug">{s.title}</span>
                </li>
              ))}
              {tick === 0 ? <li className="text-[11px] text-muted-foreground">{t("sim.idle")}</li> : null}
            </ol>
          </section>
        </div>

        <div className="space-y-2.5">
          <section className="rounded-lg border border-border bg-card/60 p-2.5">
            <h2 className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
              {t("map.incidents")} · {simIncidents.length}
            </h2>
            {simIncidents.length === 0 ? (
              <p className="p-3 text-center text-[11.5px] text-muted-foreground">{t("sim.idle")}</p>
            ) : (
              <ul className="grid gap-1.5 sm:grid-cols-2">
                {simIncidents
                  .sort((a, b) => effectiveScore(b).score - effectiveScore(a).score)
                  .map((i) => (
                    <li key={i.id} className="rounded border border-border/70 bg-background/50 p-2">
                      <div className="flex items-center gap-1.5">
                        <span className="tnum font-mono text-[9.5px] text-muted-foreground">{i.incident_code}</span>
                        <SeverityBadge level={i.severity} />
                        <span className="tnum ms-auto text-[11px] font-bold">{effectiveScore(i).score}</span>
                      </div>
                      <div className="mt-0.5 truncate text-[11.5px] font-medium">{i.title}</div>
                      <div className="truncate text-[10px] text-muted-foreground">
                        {i.assigned_team || t("common.unassigned")} · {t(`stat.${i.status}`)}
                      </div>
                    </li>
                  ))}
              </ul>
            )}
          </section>

          <section className="rounded-lg border border-border bg-card/60 p-2.5">
            <h2 className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">{t("sim.compare")}</h2>
            {simRecs.length ? (
              <DecisionCompare rec={simRecs[0]} fastest={25} onSelect={() => toast.info(t("ai.human_control"))} />
            ) : (
              <p className="p-3 text-center text-[11.5px] text-muted-foreground">{t("sim.compare_hint")}</p>
            )}
          </section>

          <div className="rounded-lg border border-border bg-card/40 p-2.5 text-[10.5px] leading-snug text-muted-foreground">
            {t("sim.simulated")} — {t("ai.human_control")}
          </div>
        </div>
      </div>
    </div>
  );
}