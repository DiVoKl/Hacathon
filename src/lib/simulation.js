import { base44 } from "@/api/base44Client";
import { computeRisk } from "@/lib/risk";
import { suggestRelationships } from "@/lib/correlation";
import { trackedList } from "@/lib/entityStore";
import { ensureReportCode } from "@/lib/reports";

export const SCENARIO_NAME = "Operation NEXUS";
const SIM = (n) => `SIM-2026-${n}`;

const incident = (data) => {
  const risk = computeRisk(data);
  return { ...data, risk_score: risk.score, risk_level: risk.level, is_simulated: true };
};

const now = () => new Date().toISOString();

async function simIncidents() {
  const rows = (await trackedList("Incident", "-detected_at", 100)) || [];
  return rows.filter((i) => i.is_simulated);
}

async function addTimeline(event) {
  try {
    await base44.entities.TimelineEvent.create({ occurred_at: now(), is_simulated: true, ...event });
  } catch {
    /* ignore */
  }
}

async function addNotification(data) {
  try {
    await base44.entities.Notification.create({ read: false, is_simulated: true, ...data });
  } catch {
    /* ignore */
  }
}

export const STEPS = [
  {
    tick: 0,
    title: "SOC reports a cyberattack on a national telecom provider",
    description: "SIM-2026-01 opened. Core routers show unauthorized configuration changes.",
    apply: async () => {
      await base44.entities.Incident.create(
        incident({
          incident_code: SIM("01"),
          title: "Cyberattack against national telecom core",
          title_he: "מתקפת סייבר על ליבת תקשורת לאומית",
          description:
            "SOC reports unauthorized configuration changes on two core routers of a national operator. Traffic engineering rules were modified at 10:12. Lateral movement suspected.",
          category: "cyber",
          reporting_org: "CERT-IL / National SOC",
          source_type: "soc",
          detected_at: now(),
          location_name: "Tel Aviv — cellular core",
          region: "Dan",
          lat: 32.08,
          lng: 34.78,
          affected_services: ["svc_emergency_comm", "svc_internet"],
          affected_infrastructure: ["ast_cellcore_tlv"],
          severity: "critical",
          impact_level: 90,
          urgency: 94,
          population_affected: 450000,
          infrastructure_dependency: 90,
          escalation_probability: 84,
          cascade_potential: 92,
          confidence: "confirmed",
          status: "investigating",
          assigned_team: "",
          required_capabilities: ["cyber_response", "network_engineering"],
          estimated_resolution: "4-6 hours",
        })
      );
      await addNotification({ title: "Critical: cyberattack on telecom core", message: "SIM-2026-01 opened by CERT-IL.", severity: "critical", incident_code: SIM("01") });
    },
  },
  {
    tick: 1,
    title: "Municipality reports communication infrastructure failures",
    description: "SIM-2026-02 opened. 14 municipal facilities lost connectivity.",
    apply: async () => {
      await base44.entities.Incident.create(
        incident({
          incident_code: SIM("02"),
          title: "Communication infrastructure failure — Dan region",
          title_he: "כשל בתשתיות תקשורת — אזור דן",
          description: "Municipality reports wide-scale loss of cellular service and municipal landlines across central Tel Aviv. 14 facilities offline.",
          category: "communications",
          reporting_org: "Tel Aviv Municipality",
          source_type: "municipality",
          detected_at: now(),
          location_name: "Tel Aviv — city center",
          region: "Dan",
          lat: 32.05,
          lng: 34.75,
          affected_services: ["svc_emergency_comm", "svc_municipal"],
          affected_infrastructure: ["ast_cellcore_tlv"],
          severity: "critical",
          impact_level: 86,
          urgency: 88,
          population_affected: 600000,
          infrastructure_dependency: 85,
          escalation_probability: 78,
          cascade_potential: 86,
          confidence: "corroborated",
          status: "confirmed",
          assigned_team: "",
          required_capabilities: ["telecom_field", "network_engineering"],
          estimated_resolution: "2-3 hours",
        })
      );
    },
  },
  {
    tick: 2,
    title: "Emergency dispatch systems experience significant disruption",
    description: "SIM-2026-03 opened. 40% of 101 calls not reaching dispatchers.",
    apply: async () => {
      await base44.entities.Incident.create(
        incident({
          incident_code: SIM("03"),
          title: "Emergency dispatch degradation — 101 call routing",
          title_he: "פגיעה במוקדי חירום — ניתוב 101",
          description: "Magen David Adom reports that roughly 40% of incoming emergency calls are not reaching dispatchers. Partial failover active.",
          category: "infrastructure",
          reporting_org: "Magen David Adom",
          source_type: "manual",
          detected_at: now(),
          location_name: "Jerusalem — national dispatch",
          region: "Jerusalem",
          lat: 31.78,
          lng: 35.22,
          affected_services: ["svc_dispatch", "svc_emergency_comm"],
          affected_infrastructure: ["ast_dispatch_jlm"],
          severity: "critical",
          impact_level: 95,
          urgency: 97,
          population_affected: 1000000,
          infrastructure_dependency: 95,
          escalation_probability: 88,
          cascade_potential: 90,
          confidence: "confirmed",
          status: "investigating",
          assigned_team: "",
          required_capabilities: ["network_engineering", "satcom"],
          estimated_resolution: "1-2 hours",
        })
      );
      await addNotification({ title: "Dispatch below threshold", message: "40% of 101 calls are not reaching dispatchers.", severity: "critical", incident_code: SIM("03") });
    },
  },
  {
    tick: 3,
    title: "Hospital reports abnormal network load",
    description: "SIM-2026-04 opened. Clinical systems degraded at a major medical center.",
    apply: async () => {
      await base44.entities.Incident.create(
        incident({
          incident_code: SIM("04"),
          title: "Hospital network abnormal load — clinical systems degraded",
          title_he: "עומס חריג ברשת בית חולים",
          description: "Hospital IT reports abnormal inbound traffic against the patient records system. Admissions moved to paper.",
          category: "medical",
          reporting_org: "Sheba Medical Center",
          source_type: "hospital",
          detected_at: now(),
          location_name: "Ramat Gan — medical center",
          region: "Center",
          lat: 32.045,
          lng: 34.844,
          affected_services: ["svc_hospital_is", "svc_internet"],
          affected_infrastructure: ["ast_sheba_dc"],
          severity: "high",
          impact_level: 78,
          urgency: 84,
          population_affected: 180000,
          infrastructure_dependency: 80,
          escalation_probability: 68,
          cascade_potential: 72,
          confidence: "corroborated",
          status: "investigating",
          assigned_team: "",
          required_capabilities: ["cyber_response"],
          estimated_resolution: "3 hours",
        })
      );
    },
  },
  {
    tick: 4,
    title: "Physical security incident requiring field response",
    description: "SIM-2026-05 opened. Perimeter breach at a power substation.",
    apply: async () => {
      await base44.entities.Incident.create(
        incident({
          incident_code: SIM("05"),
          title: "Perimeter breach at power substation",
          title_he: "פריצה למתחם תחנת משנה",
          description: "Field security reports two unauthorized individuals at the perimeter fence of a substation in the Dan region. No damage observed yet.",
          category: "security",
          reporting_org: "Home Front Command",
          source_type: "field_team",
          detected_at: now(),
          location_name: "Tel Aviv — substation",
          region: "Dan",
          lat: 32.02,
          lng: 34.9,
          affected_services: ["svc_electric"],
          affected_infrastructure: ["ast_substation_tlv"],
          severity: "high",
          impact_level: 68,
          urgency: 86,
          population_affected: 240000,
          infrastructure_dependency: 88,
          escalation_probability: 62,
          cascade_potential: 76,
          confidence: "unverified",
          status: "reported",
          assigned_team: "",
          required_capabilities: ["security"],
          estimated_resolution: "1 hour",
        })
      );
    },
  },
  {
    tick: 5,
    title: "Conflicting information arrives",
    description: "SIM-2026-06 opened with two contradicting source reports.",
    apply: async () => {
      await base44.entities.Incident.create(
        incident({
          incident_code: SIM("06"),
          title: "Conflicting report — northern fiber exchange",
          title_he: "דיווח סותר — מרכז סיבים בצפון",
          description: "Two sources disagree on the cause of a fiber exchange failure: physical cut by construction vs a targeted attack.",
          category: "communications",
          reporting_org: "Northern regional SOC",
          source_type: "soc",
          detected_at: now(),
          location_name: "Afula — fiber exchange",
          region: "North",
          lat: 32.6,
          lng: 35.29,
          affected_services: ["svc_internet", "svc_emergency_comm"],
          affected_infrastructure: ["ast_fiber_north"],
          severity: "medium",
          impact_level: 58,
          urgency: 64,
          population_affected: 95000,
          infrastructure_dependency: 70,
          escalation_probability: 58,
          cascade_potential: 54,
          confidence: "unverified",
          status: "reported",
          assigned_team: "",
          required_capabilities: ["telecom_field", "cyber_response"],
          estimated_resolution: "unknown",
        })
      );
      // report_code is a required field: allocate valid, unique codes first.
      const existingReports = (await trackedList("IncidentReport", "-received_at", 200)) || [];
      const first = ensureReportCode(existingReports, "");
      const second = ensureReportCode([...existingReports, { report_code: first }], "");
      await base44.entities.IncidentReport.bulkCreate([
        {
          report_code: first,
          title: "Fiber cut reported by field operations",
          incident_code: SIM("06"),
          source_category: "operations",
          reporting_org: "Bezeq field operations",
          source_type: "manual",
          claim: "Physical fiber cut caused by construction work near the exchange.",
          occurred_at: now(),
          occurred_at_unknown: false,
          received_at: now(),
          confidence: "unverified",
          reported_at: now(),
          is_simulated: true,
        },
        {
          report_code: second,
          title: "Possible targeted attack on the exchange",
          incident_code: SIM("06"),
          source_category: "soc",
          reporting_org: "Northern regional SOC",
          source_type: "soc",
          claim: "Traffic patterns indicate a targeted attack on the exchange, not a physical cut.",
          occurred_at: now(),
          occurred_at_unknown: false,
          received_at: now(),
          confidence: "unverified",
          conflicts_with: "Bezeq field operations",
          reported_at: now(),
          is_simulated: true,
        },
      ]);
    },
  },
  {
    tick: 6,
    title: "Correlation engine identifies potential relationships",
    description: "Relationships suggested between the simulated incidents.",
    apply: async () => {
      const incidents = await simIncidents();
      const deps = (await trackedList("ServiceDependency", "service_code", 50)) || [];
      const suggested = suggestRelationships(incidents, deps);
      const existingRows = (await trackedList("IncidentRelationship", "-confidence", 200)) || [];
      const keys = new Set(existingRows.map((r) => [r.source_incident_id, r.target_incident_id].sort().join("|")));
      const fresh = suggested.filter((s) => !keys.has([s.source_incident_id, s.target_incident_id].sort().join("|")));
      if (fresh.length) {
        await base44.entities.IncidentRelationship.bulkCreate(fresh.map((f) => ({ ...f, is_simulated: true })));
      }
      await addTimeline({
        event_type: "correlation",
        title: `${fresh.length} relationships suggested by the correlation engine`,
        description: fresh.map((f) => `${f.source_incident_id} ↔ ${f.target_incident_id}`).join(", "),
        severity: "high",
        actor: "NEXUS correlation engine",
      });
    },
  },
  {
    tick: 7,
    title: "Resource shortage detected",
    description: "Telecom field technicians are committed elsewhere; allocation conflict raised.",
    apply: async () => {
      const rows = (await trackedList("Resource", "name", 50)) || [];
      const telecom = rows.filter((r) => r.status === "available" && (r.capabilities || []).includes("telecom_field")).slice(0, 2);
      for (const r of telecom) {
        await base44.entities.Resource.update(r.id, { status: "assigned", assigned_incident_code: SIM("02") });
      }
      await addNotification({
        title: "Resource allocation conflict",
        message: "Two critical incidents require telecom field technicians; only limited capacity remains.",
        severity: "high",
      });
      await addTimeline({
        event_type: "resource_deployed",
        title: "Telecom field capacity committed to municipal outage",
        description: `${telecom.map((r) => r.name).join(", ")} assigned — capacity now limited elsewhere.`,
        severity: "high",
        actor: "Operations Manager",
      });
    },
  },
  {
    tick: 8,
    title: "Risk escalation",
    description: "SIM-2026-04 escalates to critical as clinical systems degrade further.",
    apply: async () => {
      const incidents = await simIncidents();
      const target = incidents.find((i) => i.incident_code === SIM("04"));
      if (target) {
        const risk = computeRisk({ ...target, impact_level: 92, urgency: 93, escalation_probability: 84 });
        await base44.entities.Incident.update(target.id, {
          severity: "critical",
          impact_level: 92,
          urgency: 93,
          escalation_probability: 84,
          risk_score: risk.score,
          risk_level: risk.level,
        });
      }
      await addTimeline({
        event_type: "severity_change",
        title: "SIM-2026-04 escalated to critical",
        description: "Hospital clinical systems degraded further; admissions fully on downtime procedure.",
        severity: "critical",
        incident_code: SIM("04"),
        actor: "NEXUS risk engine",
      });
      await addNotification({ title: "Escalation: hospital systems critical", message: "SIM-2026-04 is now a critical incident.", severity: "critical", incident_code: SIM("04") });
    },
  },
  {
    tick: 9,
    title: "New information becomes available",
    description: "The conflicting fiber report is corroborated by a second source.",
    apply: async () => {
      const incidents = await simIncidents();
      const target = incidents.find((i) => i.incident_code === SIM("06"));
      if (target) {
        await base44.entities.Incident.update(target.id, { confidence: "corroborated", status: "investigating" });
      }
      await addTimeline({
        event_type: "status_change",
        title: "SIM-2026-06 corroborated",
        description: "Field inspection confirms a physical fiber cut; cyber hypothesis not supported.",
        severity: "medium",
        incident_code: SIM("06"),
        actor: "Field team",
      });
    },
  },
  {
    tick: 10,
    title: "Cascading failure warning",
    description: "Water supply enters an at-risk state due to power quality dependency.",
    apply: async () => {
      const rows = (await trackedList("CriticalService", "name", 50)) || [];
      const water = rows.find((s) => s.code === "svc_water");
      if (water) await base44.entities.CriticalService.update(water.id, { status: "at_risk" });
      await addTimeline({
        event_type: "service_change",
        title: "Water supply moved to at-risk",
        description: "Power quality dependency puts Sharon pumping station at risk of full outage.",
        severity: "high",
        actor: "NEXUS dependency model",
      });
    },
  },
  {
    tick: 11,
    title: "Decision point: time-sensitive courses of action",
    description: "Two competing courses of action are presented to the commander.",
    apply: async () => {
      await base44.entities.Recommendation.bulkCreate([
        {
          title: "Restore emergency communications before root-cause investigation",
          action: "Deploy remaining telecom field capacity and the backup satellite comms unit to restore dispatch connectivity, while the cyber team holds containment.",
          reasoning: "Dispatch degradation is the highest immediate life-safety risk and restoring transport also recovers municipal services.",
          incident_codes: [SIM("03"), SIM("02")],
          expected_benefit: "Emergency call handling restored within ~45 minutes.",
          required_resources: "Telecom field technicians, backup satellite comms unit",
          risks: "Containment slows while the actor remains active.",
          confidence: 84,
          alternative: "Prioritize full containment first — safer forensically, but dispatch stays degraded.",
          status: "pending",
          source: "rule_based",
          is_simulated: true,
        },
        {
          title: "Split cyber capacity between telecom core and hospital",
          action: "Assign a cyber response team to the hospital to prevent a clinical outage while containment continues on the core.",
          reasoning: "Hospital systems depend on the same degraded transport; a second critical incident would double the life-safety risk.",
          incident_codes: [SIM("04"), SIM("01")],
          expected_benefit: "Prevents a second critical incident.",
          required_resources: "Cyber response team",
          risks: "Slower containment on the primary incident.",
          confidence: 76,
          alternative: "Keep all cyber capacity on the core network.",
          status: "pending",
          source: "rule_based",
          is_simulated: true,
        },
      ]);
      await addNotification({ title: "Decision required", message: "Two time-sensitive courses of action await commander approval.", severity: "high" });
    },
  },
];

export async function getScenario() {
  const rows = (await trackedList("SimulationScenario", "-created_date", 10, 15_000)) || [];
  return rows.find((s) => s.name === SCENARIO_NAME) || null;
}

export async function startSimulation() {
  let scenario = await getScenario();
  if (!scenario) {
    scenario = await base44.entities.SimulationScenario.create({
      name: SCENARIO_NAME,
      description: "A fictional multi-domain emergency used to demonstrate the NEXUS decision workflow.",
      status: "running",
      speed: 1,
      tick: 0,
      started_at: now(),
    });
  } else {
    scenario = await base44.entities.SimulationScenario.update(scenario.id, { status: "running", started_at: now() });
  }
  await base44.entities.SimulationEvent.create({ scenario_id: scenario.id, tick: 0, event_type: "start", title: "Simulation started", description: "Operation NEXUS begins at 10:20.", applied: true });
  return scenario;
}

export async function advanceScenario(scenario) {
  const nextIndex = Number(scenario.tick || 0);
  if (nextIndex >= STEPS.length) {
    await base44.entities.SimulationScenario.update(scenario.id, { status: "completed" });
    return { done: true, step: null };
  }
  const step = STEPS[nextIndex];
  await step.apply();
  await base44.entities.SimulationEvent.create({
    scenario_id: scenario.id,
    tick: step.tick,
    event_type: "scenario_step",
    title: step.title,
    description: step.description,
    applied: true,
  });
  await base44.entities.SimulationScenario.update(scenario.id, { tick: nextIndex + 1 });
  return { done: nextIndex + 1 >= STEPS.length, step };
}

export async function resetSimulation() {
  const scenario = await getScenario();
  const entities = ["Incident", "Task", "Recommendation", "IncidentRelationship", "IncidentReport", "TimelineEvent", "Notification", "SimulationEvent", "CommanderDecision"];
  for (const name of entities) {
    try {
      await base44.entities[name].deleteMany({ is_simulated: true });
    } catch {
      /* entity may have no simulated rows */
    }
  }
  if (scenario) {
    await base44.entities.SimulationScenario.update(scenario.id, { status: "idle", tick: 0 });
  }
}