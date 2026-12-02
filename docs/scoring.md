# NEXUS operational-priority indicator — model v2 (3 factors)

Documented **before** any scoring test was executed (R031). Model version string
persisted on every scored incident: `v2-3factor`.

## Why the previous model was replaced

The earlier build used six weighted factors (`impact_level`, `urgency`,
`infrastructure_dependency`, `escalation_probability`, `population_affected`,
`cascade_potential`) and coerced every missing input to `0`. That model:

- had **no service-criticality factor** and no way to express it;
- silently turned unknown inputs into zero, deflating scores with no warning;
- had no explanation, no provisional state and no override history.

It is retained only in history: existing `risk_score` values on records are not
rewritten unless the record is recalculated.

## Factors

| Factor | Weight | Source field | Meaning |
|---|---|---|---|
| `service_criticality` | 0.45 | `incidents.service_criticality` | Criticality (0–100) of the critical service the incident affects. **Never** derived from `infrastructure_dependency`. |
| `operational_impact` | 0.35 | `incidents.operational_impact` → falls back to `impact_level` | Current operational impact (0–100). |
| `urgency` | 0.20 | `incidents.urgency` | Time pressure to act (0–100). |

## Formula

```
score = round( Σ(value_i × weight_i) / Σ(weight_i over KNOWN factors) )
```

When all three factors are known the weights sum to 1. When a factor is missing
it is removed from both the numerator and the denominator, so the score is
normalised over the evidence that actually exists.

## Missing inputs

- A factor is *known* only if it is a finite number.
- Unknown factors are listed in `missing` and the result is flagged `provisional`.
- A provisional assessment is **never** shown as a category (critical/high/medium/low).
- If no factor is known, `score` is `null` and the level is `provisional` — not `0`.
- `immediate_danger = true` is surfaced as an urgent-assessment flag even when the
  numeric score is incomplete.

## Thresholds (complete assessments)

| Level | Range |
|---|---|
| critical | 80–100 |
| high | 60–79 |
| medium | 30–59 |
| low | 0–29 |

## Overrides

A manager override stores `priority_override`, `override_reason`,
`calculated_risk_score` and appends an entry to `risk_history`. The calculated
value is never destroyed; both values stay comparable, and the reason is required.

## Duplicate reports

Report count is not a factor. Adding a second report to the same incident cannot
change its score — only a change in the incident's own factor values can.

## Worked fixture (used for R034)

| Input | Value |
|---|---|
| service_criticality | 90 |
| operational_impact | 80 |
| urgency | 70 |

```
score = round(90×0.45 + 80×0.35 + 70×0.20)
      = round(40.5 + 28 + 14)
      = round(82.5) = 83  →  critical
```

A second fixture with `service_criticality` unknown:

```
known weight = 0.35 + 0.20 = 0.55
score = round((80×0.35 + 70×0.20) / 0.55) = round(42/0.55) = round(76.36) = 76
→ provisional (missing service_criticality), not "low", not 0
```

## Filling service criticality

When an incident has no `service_criticality` of its own, it takes the highest
criticality among the services it affects (`ops.criticality()`), so a known
critical service is never left out of the score. It is still never derived from
`infrastructure_dependency`.

## Where it lives in the code

`nexus/risk.py` — `compute()` (the formula), `effective()` (override-aware display value),
`apply()` (recalculation on save, with history) and `override()` (manager override).
