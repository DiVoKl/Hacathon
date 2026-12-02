/**
 * NEXUS operational-priority indicator — model v2 (three documented factors).
 *
 * This is a prototype priority indicator for decision support. It is NOT a
 * validated probability of attack and not a certified risk model.
 *
 * FACTORS (each 0-100, higher = more urgent to act on):
 *   service_criticality   weight 0.45 — criticality of the critical service the incident affects.
 *                                       Read from Incident.service_criticality only. It is never
 *                                       inferred from infrastructure_dependency (a different concept).
 *   operational_impact    weight 0.35 — current operational impact (Incident.operational_impact,
 *                                       falling back to the legacy Incident.impact_level).
 *   urgency               weight 0.20 — time pressure to act (Incident.urgency).
 *
 * FORMULA
 *   score = round( Σ(value_i × weight_i) / Σ(weight_i of KNOWN factors) )
 *   The normalisation over known factors is what stops a missing input from
 *   silently dragging the score towards zero.
 *
 * MISSING INPUTS
 *   A factor is "known" only when it is a finite number. Unknown factors are
 *   excluded from the numerator and the denominator, and the result is flagged
 *   `provisional` with the list of missing factors. If no factor is known the
 *   score is null and the level is "provisional" — never 0.
 *
 * THRESHOLDS (complete assessments only)
 *   >= 80 critical · >= 60 high · >= 30 medium · otherwise low
 *
 * ESCALATION RULES (evaluated by the UI, not baked into the number)
 *   - provisional  → shown as "provisional", never as a category
 *   - immediate_danger → always flagged for urgent assessment, even provisional
 *   - a manager override replaces the displayed priority but never the calculated one
 *
 * DUPLICATE REPORTS
 *   The score is a function of the incident's own factors. Report count is not a
 *   factor, so extra reports on the same incident cannot inflate the score.
 */

export const SCORING_MODEL_VERSION = "v2-3factor";

export const RISK_WEIGHTS = {
  service_criticality: 0.45,
  operational_impact: 0.35,
  urgency: 0.2,
};

export const RISK_FACTOR_KEYS = Object.keys(RISK_WEIGHTS);

export const RISK_FACTOR_SOURCES = {
  service_criticality: "Criticality of the affected critical service (0-100).",
  operational_impact: "Current operational impact reported for the incident (0-100).",
  urgency: "Time pressure to act (0-100).",
};

export const RISK_THRESHOLDS = [
  { level: "critical", min: 80 },
  { level: "high", min: 60 },
  { level: "medium", min: 30 },
  { level: "low", min: 0 },
];

/** Legacy helper kept for the seeded demo fixtures. */
export function populationScore(population) {
  const n = Number(population) || 0;
  if (n <= 0) return 0;
  const scaled = ((Math.log10(n) - 3) / 3) * 100;
  return Math.max(0, Math.min(100, Math.round(scaled)));
}

export function riskLevel(score) {
  if (score == null) return "provisional";
  const hit = RISK_THRESHOLDS.find((t) => score >= t.min);
  return hit ? hit.level : "low";
}

/** A factor is known only when it is a real number in 0-100. */
function factor(value) {
  if (value === null || value === undefined || value === "") return null;
  const n = Number(value);
  if (!Number.isFinite(n)) return null;
  return Math.max(0, Math.min(100, n));
}

export function computeRisk(incident = {}) {
  const raw = {
    service_criticality: factor(incident.service_criticality),
    operational_impact: factor(incident.operational_impact ?? incident.impact_level),
    urgency: factor(incident.urgency),
  };

  const missing = RISK_FACTOR_KEYS.filter((key) => raw[key] === null);
  const knownWeight = RISK_FACTOR_KEYS.reduce((sum, key) => sum + (raw[key] === null ? 0 : RISK_WEIGHTS[key]), 0);

  const breakdown = RISK_FACTOR_KEYS.map((key) => ({
    key,
    raw: raw[key],
    known: raw[key] !== null,
    weight: RISK_WEIGHTS[key],
    contribution: raw[key] === null ? null : Math.round(raw[key] * RISK_WEIGHTS[key] * 10) / 10,
  }));

  let score = null;
  if (knownWeight > 0) {
    const weighted = RISK_FACTOR_KEYS.reduce((sum, key) => sum + (raw[key] === null ? 0 : raw[key] * RISK_WEIGHTS[key]), 0);
    score = Math.round(weighted / knownWeight);
  }

  const provisional = missing.length > 0;
  const level = provisional ? "provisional" : riskLevel(score);
  const danger = Boolean(incident.immediate_danger);

  return {
    score,
    level,
    provisional,
    missing,
    danger,
    breakdown,
    known_weight: knownWeight,
    model_version: SCORING_MODEL_VERSION,
    explanation: explain({ raw, breakdown, score, level, provisional, missing, danger, knownWeight }),
  };
}

/** Human-readable justification shown next to every score (R035). */
function explain({ raw, breakdown, score, level, provisional, missing, danger, knownWeight }) {
  const parts = breakdown.map((b) => {
    if (!b.known) return `${b.key}=unknown (excluded)`;
    const weightPct = Math.round((b.weight / (knownWeight || 1)) * 100);
    return `${b.key}=${b.raw} ×${weightPct}% → ${b.contribution}`;
  });
  const head = score == null ? "no factor known — no numeric score" : `score ${score}/100`;
  const tail = provisional
    ? `provisional: missing ${missing.join(", ")}`
    : `category ${level}`;
  const dangerNote = danger ? " · immediate danger to people flagged for urgent assessment" : "";
  return `${head} (${parts.join(" · ")}) — ${tail}${dangerNote}`;
}

/**
 * Effective priority honours a documented manager override while keeping the
 * calculated value available for comparison and history (R040).
 */
export function effectiveScore(incident = {}) {
  const calculated = computeRisk(incident);
  const stored = Number(incident.risk_score);
  const hasStored =
    incident.risk_score !== null &&
    incident.risk_score !== undefined &&
    incident.risk_score !== "" &&
    Number.isFinite(stored);
  const hasOverride =
    incident.priority_override !== null &&
    incident.priority_override !== undefined &&
    incident.priority_override !== "";

  if (hasOverride) {
    return {
      score: Number(incident.priority_override),
      calculated: calculated.score,
      stored: hasStored ? stored : null,
      overridden: true,
      provisional: calculated.provisional,
      level: riskLevel(Number(incident.priority_override)),
      model_version: incident.risk_model_version || "legacy",
    };
  }

  // A score already persisted keeps its historical value until the record is
  // recalculated on save — history is never silently rewritten.
  return {
    score: hasStored ? stored : calculated.score == null ? 0 : calculated.score,
    calculated: calculated.score,
    stored: hasStored ? stored : null,
    overridden: false,
    provisional: calculated.provisional,
    level: incident.risk_level || calculated.level,
    model_version: incident.risk_model_version || "legacy",
  };
}

/** Fields to persist when a manager overrides the calculated priority. */
export function overridePatch(incident, overrideValue, reason) {
  const calculated = computeRisk(incident);
  const entry = `${new Date().toISOString()} · override ${calculated.score ?? "—"} → ${overrideValue} · reason: ${reason}`;
  return {
    priority_override: Number(overrideValue),
    override_reason: reason,
    calculated_risk_score: calculated.score,
    risk_history: [...(incident.risk_history || []), entry],
  };
}

export function riskTone(level) {
  return level;
}