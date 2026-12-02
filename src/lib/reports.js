import { base44 } from "@/api/base44Client";

/**
 * Source-report intake (R001-R010).
 * A report is NOT an incident: it keeps its own identifier, source, and both
 * times, and it may be linked to (or stay unlinked from) a managed incident.
 */
export const REPORT_CATEGORIES = ["communications", "operations", "soc", "security_field", "other"];
export const REPORTED_SEVERITIES = ["unknown", "low", "medium", "high", "critical"];

export function nextReportCode(reports = []) {
  const year = new Date().getFullYear();
  const max = reports.reduce((m, r) => {
    const n = Number(String(r.report_code || "").split("-").pop());
    return Number.isFinite(n) && n > m ? n : m;
  }, 0);
  return `RPT-${year}-${String(max + 1).padStart(3, "0")}`;
}

const norm = (v) => String(v ?? "").trim().toLowerCase();

/**
 * Guarantees a valid, unique report code.
 * `report_code` is a required field: an empty value is a hard database error,
 * so every write path goes through here instead of trusting the caller.
 */
export function ensureReportCode(reports = [], requested = "") {
  const year = new Date().getFullYear();
  const taken = new Set(reports.map((r) => norm(r.report_code)).filter(Boolean));
  const wanted = String(requested || "").trim();
  if (wanted && !taken.has(norm(wanted))) return wanted;

  let n = Number(String(nextReportCode(reports)).split("-").pop()) || 1;
  let code = `RPT-${year}-${String(n).padStart(3, "0")}`;
  let guard = 0;
  while (taken.has(norm(code)) && guard < 999) {
    n += 1;
    code = `RPT-${year}-${String(n).padStart(3, "0")}`;
    guard += 1;
  }
  return code;
}

/**
 * The single write path for a source report. Always persists a valid code.
 * A code clash retries once with a fresh code instead of losing the input.
 */
export async function createReport({ values = {}, user, reports = [] }) {
  const record = buildReport({ ...values, report_code: ensureReportCode(reports, values.report_code) }, user);
  try {
    return await base44.entities.IncidentReport.create(record);
  } catch (error) {
    if (!/report_code/i.test(String(error?.message || ""))) throw error;
    const fresh = await base44.entities.IncidentReport.list("-received_at", 200).catch(() => reports);
    const rows = Array.isArray(fresh) ? fresh : fresh?.items || [];
    return base44.entities.IncidentReport.create(
      buildReport({ ...values, report_code: ensureReportCode(rows, "") }, user)
    );
  }
}

/** Only a reliable duplicate identifier establishes duplication (R007/R008). */
export function findDuplicate(reports = [], values = {}) {
  const code = norm(values.report_code);
  if (code) return reports.find((r) => norm(r.report_code) === code) || null;
  return null;
}

export function validateReport(values = {}) {
  const errors = {};
  if (!String(values.reporting_org || "").trim()) errors.reporting_org = "report.error.required";
  if (!String(values.claim || "").trim()) errors.claim = "report.error.required";
  if (!values.occurred_at_unknown && values.occurred_at) {
    const t = new Date(values.occurred_at);
    if (Number.isNaN(t.getTime())) errors.occurred_at = "report.error.time";
  }
  return errors;
}

/** Builds the record to persist. Unknown stays unknown — never a fabricated time. */
export function buildReport(values = {}, user) {
  const now = new Date().toISOString();
  const occurredUnknown = Boolean(values.occurred_at_unknown) || !values.occurred_at;
  return {
    report_code: String(values.report_code || "").trim(),
    title: String(values.title || "").trim() || String(values.claim || "").trim().slice(0, 80),
    source_category: values.source_category || "other",
    reporting_org: String(values.reporting_org || "").trim(),
    source_type: values.source_category || "other",
    claim: String(values.claim || "").trim(),
    description: String(values.description || "").trim(),
    occurred_at: occurredUnknown ? "" : new Date(values.occurred_at).toISOString(),
    occurred_at_unknown: occurredUnknown,
    received_at: now,
    reported_at: now,
    area: String(values.area || "").trim(),
    component: String(values.component || "").trim(),
    service_code: String(values.service_code || "").trim(),
    severity_reported: values.severity_reported || "unknown",
    confidence: values.confidence || "unverified",
    incident_code: String(values.incident_code || "").trim(),
    duplicate_of: "",
    clarification_needed: Boolean(values.clarification_needed) || Boolean(String(values.conflicts_with || "").trim()),
    conflicts_with: String(values.conflicts_with || "").trim(),
    is_simulated: Boolean(values.is_simulated),
  };
}

export function reportActor(user) {
  return user?.full_name || user?.email || "Operator";
}