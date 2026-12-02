import { createServerFn } from "@tanstack/react-start";
import { z } from "zod";
import { requireUser } from "@/lib/auth-middleware";
import {
  DEMO_INCIDENTS,
  DEMO_SERVICES,
  DEMO_ASSETS,
  DEMO_DEPENDENCIES,
  DEMO_RESOURCES,
  DEMO_TASKS,
  DEMO_RELATIONSHIPS,
  DEMO_RECOMMENDATIONS,
  DEMO_TIMELINE,
  DEMO_NOTIFICATIONS,
  DEMO_DECISIONS,
  DEMO_ORGANIZATIONS,
} from "@/lib/demoData";

const asRows = (res) => (Array.isArray(res) ? res : res?.items || []);

async function loadContext(svc) {
  const [incidents, tasks, resources, services, relationships, recommendations, decisions] = await Promise.all([
    svc.entities.Incident.list("-detected_at", 25),
    svc.entities.Task.list("-created_date", 25),
    svc.entities.Resource.list("name", 25),
    svc.entities.CriticalService.list("name", 20),
    svc.entities.IncidentRelationship.list("-confidence", 20),
    svc.entities.Recommendation.list("-created_date", 12),
    svc.entities.CommanderDecision.list("-decided_at", 10),
  ]);
  return {
    incidents: asRows(incidents),
    tasks: asRows(tasks),
    resources: asRows(resources),
    services: asRows(services),
    relationships: asRows(relationships),
    recommendations: asRows(recommendations),
    decisions: asRows(decisions),
  };
}

function contextText(ctx) {
  const incidentLines = ctx.incidents
    .map(
      (i) =>
        `- ${i.incident_code} | ${i.title} | category=${i.category} | severity=${i.severity} | status=${i.status} | risk=${i.risk_score} | confidence=${i.confidence} | services=${(i.affected_services || []).join(",")} | team=${i.assigned_team || "UNASSIGNED"} | region=${i.region || ""} | population=${i.population_affected || 0}`
    )
    .join("\n");
  const serviceLines = ctx.services.map((s) => `- ${s.code || s.name} | ${s.name} | status=${s.status} | criticality=${s.criticality}`).join("\n");
  const taskLines = ctx.tasks
    .map((t) => `- ${t.title} | incident=${t.incident_code || "-"} | status=${t.status} | priority=${t.priority} | team=${t.assigned_team || "UNASSIGNED"}`)
    .join("\n");
  const resourceLines = ctx.resources
    .map((r) => `- ${r.name} | status=${r.status} | capabilities=${(r.capabilities || []).join(",")} | assigned=${r.assigned_incident_code || "-"}`)
    .join("\n");
  const relLines = ctx.relationships
    .map((r) => `- ${r.source_incident_id} <-> ${r.target_incident_id} | confidence=${r.confidence} | ${r.verification}`)
    .join("\n");
  const recLines = ctx.recommendations.map((r) => `- ${r.title} | status=${r.status}`).join("\n");

  return `INCIDENTS:\n${incidentLines}\n\nCRITICAL SERVICES:\n${serviceLines}\n\nTASKS:\n${taskLines}\n\nRESOURCES:\n${resourceLines}\n\nINCIDENT RELATIONSHIPS:\n${relLines}\n\nEXISTING RECOMMENDATIONS:\n${recLines}`;
}

export const seedDemoData = createServerFn({ method: "POST" })
  .middleware([requireUser])
  .handler(async ({ context }) => {
    const svc = context.getBase44().asServiceRole;
    const existing = asRows(await svc.entities.Incident.list("-created_date", 1));
    if (existing.length) return { seeded: false, incidents: existing.length };

    await svc.entities.Organization.bulkCreate(DEMO_ORGANIZATIONS);
    await svc.entities.CriticalService.bulkCreate(
      DEMO_SERVICES.map((s) => ({
        code: s.id,
        name: s.name,
        name_he: s.name_he,
        status: s.status,
        criticality: s.criticality,
        region: s.region,
      }))
    );
    await svc.entities.InfrastructureAsset.bulkCreate(
      DEMO_ASSETS.map((a) => ({
        code: a.id,
        name: a.name,
        type: a.type,
        region: a.region,
        lat: a.lat,
        lng: a.lng,
        service_code: a.service_id,
        status: a.status,
      }))
    );
    await svc.entities.ServiceDependency.bulkCreate(
      DEMO_DEPENDENCIES.map((d) => ({
        service_code: d.service_id,
        depends_on_service_code: d.depends_on_service_id,
        dependency_type: d.dependency_type,
        strength: d.strength,
      }))
    );
    await svc.entities.Resource.bulkCreate(
      DEMO_RESOURCES.map((r) => ({
        name: r.name,
        type: r.type,
        organization: r.organization,
        capabilities: r.capabilities,
        location_name: r.location_name,
        lat: r.lat,
        lng: r.lng,
        status: r.status,
        assigned_incident_code: r.assigned_incident_id || "",
        deployment_minutes: r.deployment_minutes,
        is_simulated: false,
      }))
    );
    await svc.entities.Incident.bulkCreate(DEMO_INCIDENTS.map((i) => ({ ...i, is_simulated: false })));
    await svc.entities.IncidentRelationship.bulkCreate(DEMO_RELATIONSHIPS.map((r) => ({ ...r, is_simulated: false })));
    await svc.entities.Task.bulkCreate(DEMO_TASKS.map((t) => ({ ...t, is_simulated: false })));
    await svc.entities.Recommendation.bulkCreate(DEMO_RECOMMENDATIONS.map((r) => ({ ...r, is_simulated: false })));
    await svc.entities.TimelineEvent.bulkCreate(DEMO_TIMELINE.map((e) => ({ ...e, is_simulated: false })));
    await svc.entities.Notification.bulkCreate(DEMO_NOTIFICATIONS.map((n) => ({ ...n, is_simulated: false })));
    await svc.entities.CommanderDecision.bulkCreate(DEMO_DECISIONS.map((d) => ({ ...d, is_simulated: false })));

    return { seeded: true, incidents: DEMO_INCIDENTS.length };
  });

export const askCrisisAssistant = createServerFn({ method: "POST" })
  .middleware([requireUser])
  .validator(z.object({ question: z.string().min(2).max(400), lang: z.enum(["en", "he"]) }))
  .handler(async ({ data, context }) => {
    const svc = context.getBase44().asServiceRole;
    const ctx = await loadContext(svc);
    const language = data.lang === "he" ? "Hebrew" : "English";

    const prompt = `You are the AI Crisis Commander Assistant inside NEXUS, a decision-support platform for a national emergency operations center.
You support — never replace — the human crisis commander. You analyze ONLY the operational records below. Never invent incidents, numbers, locations or services that are not in the data. If information is missing, say so explicitly and label it as missing.
Correlation is not causation: describe relationships as possible, with confidence.

Answer in ${language}. Be concise, operational and specific. Reference incidents by their incident codes.

OPERATIONAL DATA:
${contextText(ctx)}

COMMANDER QUESTION:
${data.question}`;

    const result = await svc.integrations.Core.InvokeLLM({
      prompt,
      response_json_schema: {
        type: "object",
        properties: {
          assessment: { type: "string", description: "Direct answer to the commander's question, 2-5 sentences." },
          priorities: { type: "array", items: { type: "string" }, description: "Ordered operational priorities." },
          missing_information: { type: "array", items: { type: "string" } },
          recommendations: {
            type: "array",
            items: {
              type: "object",
              properties: {
                title: { type: "string" },
                action: { type: "string" },
                reasoning: { type: "string" },
                incident_codes: { type: "array", items: { type: "string" } },
                expected_benefit: { type: "string" },
                required_resources: { type: "string" },
                risks: { type: "string" },
                confidence: { type: "number" },
                alternative: { type: "string" },
              },
              required: ["title", "action", "reasoning", "confidence"],
            },
          },
        },
        required: ["assessment", "recommendations"],
      },
    });

    return { ...result, source: "ai" };
  });

export const generateSitrep = createServerFn({ method: "POST" })
  .middleware([requireUser])
  .validator(z.object({ lang: z.enum(["en", "he"]) }))
  .handler(async ({ data, context }) => {
    const svc = context.getBase44().asServiceRole;
    const ctx = await loadContext(svc);
    const language = data.lang === "he" ? "Hebrew" : "English";

    const prompt = `Write a formal Situation Report (SITREP) for a national crisis command center, in ${language}, as GitHub-flavoured Markdown.
Use exactly these sections as level-2 headings:
Executive Summary, Current Operational Status, Critical Incidents, Confirmed Incident Relationships, Potential Cascading Failures, Affected Critical Services, Resource Availability, Actions Already Taken, Pending Decisions, Recommended Next Actions, Missing or Unverified Information.
Rules: use only the records below; never invent incidents or numbers; refer to incidents by incident code; mark unverified information as unverified; keep it factual and terse, suitable for a commander.

OPERATIONAL DATA:
${contextText(ctx)}`;

    const content = await svc.integrations.Core.InvokeLLM({ prompt });
    return { content: typeof content === "string" ? content : content?.text || "", source: "ai" };
  });