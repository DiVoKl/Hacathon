import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { useRouterState } from "@tanstack/react-router";
import { useAuth } from "@/lib/AuthContext";
import { DEMO } from "@/lib/demoData";
import { permissionsFor } from "@/lib/nav";
import { computeRisk } from "@/lib/risk";
import { seedDemoData } from "@/lib/server-fns";
import {
  loadMany,
  markStale,
  registerCollection,
  snapshot,
  startRealtime,
  subscribeAll,
} from "@/lib/entityStore";

const OpsContext = createContext(null);

const COLLECTIONS = [
  ["incidents", "Incident", "-detected_at"],
  ["tasks", "Task", "-created_date"],
  ["resources", "Resource", "name"],
  ["services", "CriticalService", "name"],
  ["assets", "InfrastructureAsset", "name"],
  ["dependencies", "ServiceDependency", "service_code"],
  ["recommendations", "Recommendation", "-created_date"],
  ["relationships", "IncidentRelationship", "-confidence"],
  ["timeline", "TimelineEvent", "-occurred_at"],
  ["notifications", "Notification", "-created_date"],
  ["decisions", "CommanderDecision", "-decided_at"],
  ["organizations", "Organization", "name"],
  ["reports", "IncidentReport", "-received_at"],
];

COLLECTIONS.forEach(([key, entity, sort]) => registerCollection(key, entity, sort, 300));

const ALL_KEYS = COLLECTIONS.map(([key]) => key);

// Rendered by the chrome on every page: sidebar counters and the top-bar strip.
const CORE = ["incidents", "tasks", "recommendations", "notifications"];

// Only the collections the active page actually renders.
const ROUTE_NEEDS = {
  "/": ALL_KEYS,
  "/incidents": ["incidents", "tasks", "resources", "timeline", "organizations", "relationships"],
  "/reports": ["reports", "incidents", "resources"],
  "/map": ["incidents", "resources", "services", "assets", "dependencies"],
  "/correlation": ["incidents", "relationships", "dependencies", "services"],
  "/assistant": ["incidents", "recommendations", "decisions", "resources", "services", "dependencies"],
  "/tasks": ["tasks", "incidents", "resources", "timeline"],
  "/resources": ["resources", "incidents"],
  "/timeline": ["timeline", "incidents"],
  "/sitreps": ["incidents", "tasks", "recommendations", "relationships", "services", "resources", "decisions", "timeline"],
  "/simulation": ["incidents", "recommendations", "tasks", "resources", "timeline", "notifications"],
  "/settings": CORE,
};

// One subscription per entity for the whole app; events patch the cache in place.
const REALTIME = {
  Incident: "incidents",
  IncidentReport: "reports",
  Task: "tasks",
  Resource: "resources",
  Recommendation: "recommendations",
  CommanderDecision: "decisions",
  TimelineEvent: "timeline",
  Notification: "notifications",
  IncidentRelationship: "relationships",
  CriticalService: "services",
};

export function OpsProvider({ children }) {
  const { user } = useAuth();
  const pathname = useRouterState({ select: (state) => state.location.pathname });

  const [raw, setRaw] = useState(() => snapshot());
  const [loaded, setLoaded] = useState(false);
  const seeded = useRef(false);
  const neededRef = useRef(CORE);

  useEffect(() => subscribeAll(() => setRaw(snapshot())), []);

  useEffect(() => startRealtime(REALTIME), []);

  // The chrome's own data, once per session.
  useEffect(() => {
    loadMany(CORE).then(() => setLoaded(true));
  }, []);

  const needed = useMemo(() => {
    const keys = ROUTE_NEEDS[pathname] || CORE;
    return Array.from(new Set([...CORE, ...keys]));
  }, [pathname]);

  // Page-specific collections, fetched only when that page is open.
  useEffect(() => {
    neededRef.current = needed;
    loadMany(needed);
  }, [needed]);

  /**
   * Re-reads the collections the current page uses. Cache-first: collections
   * already patched by a realtime event cost nothing, so a save does not refetch
   * the whole picture. Pass { force: true } for a deliberate full reload.
   */
  const refresh = useCallback((options) => loadMany(neededRef.current, options), []);

  /** Mark collections as out of date without spending a request. */
  const touch = useCallback((keys) => markStale(keys), []);

  // First visit by an admin on an empty database: load the demonstration dataset once.
  useEffect(() => {
    if (!loaded || user?.role !== "admin" || seeded.current) return;
    if ((raw.incidents || []).length) return;
    seeded.current = true;
    seedDemoData()
      .then((result) => {
        if (result?.seeded) refresh({ force: true });
      })
      .catch(() => {
        /* seeding is optional */
      });
  }, [loaded, user, raw.incidents, refresh]);

  const usingDemo = loaded && (raw.incidents || []).length === 0;

  const data = useMemo(() => {
    const next = {};
    ALL_KEYS.forEach((key) => {
      const rows = raw[key] || [];
      next[key] = rows.length ? rows : usingDemo ? DEMO[key] || [] : [];
    });
    return next;
  }, [raw, usingDemo]);

  const opsRole = user?.ops_role || (user?.role === "admin" ? "commander" : "ops_manager");

  const value = useMemo(() => {
    const incidents = (data.incidents || []).map((incident) => ({
      ...incident,
      risk_score: incident.risk_score ?? computeRisk(incident).score,
      risk_level: incident.risk_level ?? computeRisk(incident).level,
    }));
    return {
      ...data,
      incidents,
      loading: !loaded,
      usingDemo,
      refresh,
      touch,
      opsRole,
      permissions: permissionsFor(opsRole),
      user,
    };
  }, [data, loaded, usingDemo, refresh, touch, opsRole, user]);

  return <OpsContext.Provider value={value}>{children}</OpsContext.Provider>;
}

export const useOps = () => useContext(OpsContext);