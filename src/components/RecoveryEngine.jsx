import { useEffect, useRef } from "react";
import { loadMany, snapshot } from "@/lib/entityStore";
import { getScenario } from "@/lib/simulation";
import { tickRecovery } from "@/lib/recovery";
import { useOps } from "@/lib/OpsContext";

/**
 * Drives automatic recovery in the background of every authenticated page.
 *
 * The 5s pass reads the shared cache (no request when the cache is fresh) and
 * only writes when a recovery actually starts, pauses, resumes or completes.
 * The scenario is re-read once a minute purely to honour the pause control.
 */
export default function RecoveryEngine() {
  const { user } = useOps();
  const scenarioRef = useRef(null);
  const scenarioAt = useRef(0);
  const busy = useRef(false);

  useEffect(() => {
    let cancelled = false;

    const pass = async () => {
      if (busy.current || cancelled) return;
      busy.current = true;
      try {
        const now = Date.now();
        if (!scenarioRef.current || now - scenarioAt.current > 60_000) {
          scenarioRef.current = await getScenario();
          scenarioAt.current = now;
        }
        await loadMany(["incidents", "tasks", "recommendations", "resources", "services", "assets"]);
        if (cancelled) return;
        const data = snapshot();
        const results = await tickRecovery({
          incidents: data.incidents || [],
          tasks: data.tasks || [],
          recommendations: data.recommendations || [],
          resources: data.resources || [],
          services: data.services || [],
          assets: data.assets || [],
          scenario: scenarioRef.current,
          actor: user?.full_name || "Recovery engine",
        });
        if (results.length && import.meta.env?.DEV) {
          console.debug("[nexus/recovery]", results);
        }
      } catch {
        /* the engine retries on the next pass */
      } finally {
        busy.current = false;
      }
    };

    pass();
    const id = setInterval(pass, 5_000);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, [user]);

  return null;
}