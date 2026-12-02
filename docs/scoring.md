# NEXUS severity score — model v3 (10 metrics)

Model version string persisted on every scored incident: `v3-10metric`.

## The ten metrics

Each metric is a number from 1 to 100 (values outside are clamped).

| Key | Metric | What it measures |
| --- | --- | --- |
| `life` | Harm to human life | casualties, danger to people |
| `scope` | Geographic scope | a street … the whole country |
| `population` | Impact on population | how many people are affected, how badly |
| `infrastructure` | Infrastructure & essential services | power, water, communications, hospitals |
| `resources` | Response & resources | teams and equipment needed |
| `urgency` | Urgency | how fast the situation gets worse |
| `response` | Response time | how soon a response must arrive |
| `duration` | Duration & consequences | how long it lasts, after-effects |
| `order` | Public order | panic, unrest, security |
| `environment` | Environmental impact | pollution, hazardous materials |

## Overall score

    score = round( (life + scope + population + infrastructure + resources
                    + urgency + response + duration + order + environment) / 10 )

A plain average, with no weights. Rounding is half up.

## Six levels

| Level | Score |
| --- | --- |
| Low | 1–24 |
| Moderate | 25–39 |
| Medium | 40–54 |
| High | 55–69 |
| Severe | 70–84 |
| Critical | 85–100 |

The incident's **severity is the level of its score**. It is set automatically on every save and is not typed by hand.

## Metrics that were not entered

The operator enters the metrics on the incident form. An empty metric is **estimated** from fields the incident already has, so every incident always has a full score. Estimated metrics are marked with `*` on the incident page.

| Metric | Estimate |
| --- | --- |
| life | 90 if immediate danger is flagged, otherwise by category (missile 85, collapse 80, fire 75, medical 70 …; default 25) |
| scope | from population affected (<1k → 15, <10k → 30, <100k → 50, <1M → 70, more → 90), else 20 + 15 per affected service |
| population | operational impact (impact level), default 40 |
| infrastructure | service criticality (the most critical affected service), default 40 |
| resources | 20 + 15 per header (theme) the event needs, up to 95 |
| urgency | urgency, default 40 |
| response | escalation probability, else urgency, default 40 |
| duration | cascade potential, else infrastructure dependency, else impact, default 40 |
| order | by category (missile 80, assault 75, Pa'ha 70, security 65 …; default 20) |
| environment | by category (sewage 75, flood 70, fire 65, water 55 …; default 10) |

## Older records

An incident scored by an older model (`v2-3factor` or legacy) is recalculated automatically the next time the engine runs. The change is written to its risk history.

## Manager override

A manager can still override the displayed priority with a reason. The calculated score stays visible, and the override is written to the history.

This is a prototype decision-support indicator, not a validated probability.
