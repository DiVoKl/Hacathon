"""Operation NEXUS: a fictional multi-domain crisis played out step by step.

Every record a step writes is flagged is_simulated, so a reset removes the
whole scenario without touching real operational records.
"""

from datetime import datetime, timezone

from sqlalchemy import delete

from . import db, ops, risk
from .db import now

NAME = "Operation NEXUS"


def code(n):
    return f"SIM-{datetime.now(timezone.utc).year}-{n}"


def incident(**values):
    ops.criticality(values)
    score = risk.compute(values)
    values.update(risk_score=score["score"], risk_level=score["level"], risk_model_version=score["model_version"], severity=score["level"],
                  calculated_risk_score=score["score"], detected_at=now(), latest_update_at=now(), is_simulated=True)
    return db.Incident.add(**values)


def simulated(number):
    return db.Incident.one(incident_code=code(number), is_simulated=True)


def step0():
    incident(incident_code=code("01"), title="Cyberattack against the Negev cellular core", title_he="מתקפת סייבר על ליבת תקשורת לאומית",
             description="SOC reports unauthorized configuration changes on two core routers of a national operator. Traffic engineering rules were modified at 10:12. Lateral movement suspected.",
             category="cyber", reporting_org="CERT-IL / National SOC", source_type="soc", location_name="Beer Sheva — cellular core site", region="South",
             lat=31.2652, lng=34.8098, affected_services=["svc_emergency_comm", "svc_internet"], affected_infrastructure=["ast_cellcore_tlv"],
             severity="critical", impact_level=90, urgency=94, population_affected=450000, infrastructure_dependency=90,
             escalation_probability=84, cascade_potential=92, confidence="confirmed", status="investigating",
             required_capabilities=["cyber_response", "network_engineering"], estimated_resolution="4-6 hours")
    ops.notify(title="Critical: cyberattack on telecom core", message=f"{code('01')} opened by CERT-IL.", severity="critical",
               incident_code=code("01"), is_simulated=True)


def step1():
    incident(incident_code=code("02"), title="Communication infrastructure failure — Beer Sheva", title_he="כשל בתשתיות תקשורת — באר שבע",
             description="Municipality reports wide-scale loss of cellular service and municipal landlines across central Beer Sheva and the Old City. 14 facilities offline.",
             category="communications", reporting_org="Beer Sheva Municipality", source_type="municipality", location_name="Beer Sheva — Old City",
             region="South", lat=31.2415, lng=34.7885, affected_services=["svc_emergency_comm", "svc_municipal"], affected_infrastructure=["ast_cellcore_tlv"],
             severity="critical", impact_level=86, urgency=88, population_affected=600000, infrastructure_dependency=85,
             escalation_probability=78, cascade_potential=86, confidence="corroborated", status="confirmed",
             required_capabilities=["telecom_field", "network_engineering"], estimated_resolution="2-3 hours")


def step2():
    incident(incident_code=code("03"), title="Emergency dispatch degradation — 101 call routing", title_he="פגיעה במוקדי חירום — ניתוב 101",
             description="Magen David Adom reports that roughly 40% of incoming emergency calls are not reaching dispatchers. Partial failover active.",
             category="infrastructure", reporting_org="Magen David Adom", source_type="manual", location_name="Beer Sheva — MDA Negev dispatch",
             region="South", lat=31.2508, lng=34.7900, affected_services=["svc_dispatch", "svc_emergency_comm"], affected_infrastructure=["ast_dispatch_jlm"],
             severity="critical", impact_level=95, urgency=97, population_affected=1000000, infrastructure_dependency=95,
             escalation_probability=88, cascade_potential=90, confidence="confirmed", status="investigating",
             required_capabilities=["network_engineering", "satcom"], estimated_resolution="1-2 hours")
    ops.notify(title="Dispatch below threshold", message="40% of 101 calls are not reaching dispatchers.", severity="critical",
               incident_code=code("03"), is_simulated=True)


def step3():
    incident(incident_code=code("04"), title="Hospital network abnormal load — clinical systems degraded", title_he="עומס חריג ברשת בית חולים",
             description="Hospital IT reports abnormal inbound traffic against the patient records system. Admissions moved to paper.",
             category="medical", reporting_org="Soroka University Medical Center", source_type="hospital", location_name="Beer Sheva — Soroka Medical Center",
             region="South", lat=31.2584, lng=34.8015, affected_services=["svc_hospital_is", "svc_internet"], affected_infrastructure=["ast_sheba_dc"],
             severity="high", impact_level=78, urgency=84, population_affected=180000, infrastructure_dependency=80,
             escalation_probability=68, cascade_potential=72, confidence="corroborated", status="investigating",
             required_capabilities=["cyber_response"], estimated_resolution="3 hours")


def step4():
    incident(incident_code=code("05"), title="Perimeter breach at power substation", title_he="פריצה למתחם תחנת משנה",
             description="Field security reports two unauthorized individuals at the perimeter fence of the Beer Sheva South substation. No damage observed yet.",
             category="security", reporting_org="Home Front Command", source_type="field_team", location_name="Beer Sheva — IEC South substation",
             region="South", lat=31.2282, lng=34.7995, affected_services=["svc_electric"], affected_infrastructure=["ast_substation_tlv"],
             severity="high", impact_level=68, urgency=86, population_affected=240000, infrastructure_dependency=88,
             escalation_probability=62, cascade_potential=76, confidence="unverified", status="reported",
             required_capabilities=["security"], estimated_resolution="1 hour")


def step5():
    incident(incident_code=code("06"), title="Conflicting report — northern fiber exchange", title_he="דיווח סותר — מרכז סיבים בצפון",
             description="Two sources disagree on the cause of a fiber exchange failure: physical cut by construction vs a targeted attack.",
             category="communications", reporting_org="CERT-IL / National SOC", source_type="soc", location_name="Beer Sheva — Ramot fiber exchange",
             region="South", lat=31.2762, lng=34.8005, affected_services=["svc_internet", "svc_emergency_comm"], affected_infrastructure=["ast_fiber_north"],
             severity="medium", impact_level=58, urgency=64, population_affected=95000, infrastructure_dependency=70,
             escalation_probability=58, cascade_potential=54, confidence="unverified", status="reported",
             required_capabilities=["telecom_field", "cyber_response"], estimated_resolution="unknown")
    ops.add_report({"title": "Fiber cut reported by field operations", "incident_code": code("06"), "source_category": "operations",
                    "reporting_org": "Bezeq field operations", "claim": "Physical fiber cut caused by construction work near the exchange.",
                    "occurred_at": now(), "is_simulated": True})
    ops.add_report({"title": "Possible targeted attack on the exchange", "incident_code": code("06"), "source_category": "soc",
                    "reporting_org": "Northern regional SOC", "claim": "Traffic patterns indicate a targeted attack on the exchange, not a physical cut.",
                    "occurred_at": now(), "conflicts_with": "Bezeq field operations", "is_simulated": True})


def step6():
    ops.correlate("NEXUS correlation engine", simulated=True)


def step7():
    units = [r for r in db.Resource.all("name") if r.status == "available" and "telecom_field" in (r.capabilities or [])][:2]
    for unit in units:
        unit.update(status="assigned", assigned_incident_code=code("02"))
    ops.notify(title="Resource allocation conflict", message="Two critical incidents require telecom field technicians; only limited capacity remains.",
               severity="high", is_simulated=True)
    ops.event(event_type="resource_deployed", title="Telecom field capacity committed to municipal outage",
              description=f"{', '.join(u.name for u in units)} assigned — capacity now limited elsewhere.", severity="high",
              actor="Operations Manager", is_simulated=True)


def step8():
    target = simulated("04")
    if target:
        values = dict(target.data(), impact_level=92, operational_impact=None, urgency=93, escalation_probability=84)
        score = risk.compute(values)
        target.update(severity=score["level"], impact_level=92, urgency=93, escalation_probability=84,
                      risk_score=score["score"], risk_level=score["level"], risk_model_version=score["model_version"])
    ops.event(event_type="severity_change", title=f"{code('04')} escalated to critical",
              description="Hospital clinical systems degraded further; admissions fully on downtime procedure.",
              severity="critical", incident_code=code("04"), actor="NEXUS risk engine", is_simulated=True)
    ops.notify(title="Escalation: hospital systems critical", message=f"{code('04')} is now a critical incident.", severity="critical",
               incident_code=code("04"), is_simulated=True)


def step9():
    target = simulated("06")
    if target:
        target.update(confidence="corroborated", status="investigating")
    ops.event(event_type="status_change", title=f"{code('06')} corroborated",
              description="Field inspection confirms a physical fiber cut; cyber hypothesis not supported.",
              severity="medium", incident_code=code("06"), actor="Field team", is_simulated=True)


def step10():
    water = db.Service.one(code="svc_water")
    if water:
        water.status = "at_risk"
    ops.event(event_type="service_change", title="Water supply moved to at-risk",
              description="Power quality dependency puts the Mekorot Omer pumping station at risk of full outage.",
              severity="high", actor="NEXUS dependency model", is_simulated=True)


def step11():
    db.Recommendation.add(
        title="Restore emergency communications before root-cause investigation",
        action="Deploy remaining telecom field capacity and the backup satellite comms unit to restore dispatch connectivity, while the cyber team holds containment.",
        reasoning="Dispatch degradation is the highest immediate life-safety risk and restoring transport also recovers municipal services.",
        incident_codes=[code("03"), code("02")], expected_benefit="Emergency call handling restored within ~45 minutes.",
        required_resources="Telecom field technicians, backup satellite comms unit", risks="Containment slows while the actor remains active.",
        confidence=84, alternative="Prioritize full containment first — safer forensically, but dispatch stays degraded.",
        status="pending", source="rule_based", is_simulated=True)
    db.Recommendation.add(
        title="Split cyber capacity between telecom core and hospital",
        action="Assign a cyber response team to the hospital to prevent a clinical outage while containment continues on the core.",
        reasoning="Hospital systems depend on the same degraded transport; a second critical incident would double the life-safety risk.",
        incident_codes=[code("04"), code("01")], expected_benefit="Prevents a second critical incident.", required_resources="Cyber response team",
        risks="Slower containment on the primary incident.", confidence=76, alternative="Keep all cyber capacity on the core network.",
        status="pending", source="rule_based", is_simulated=True)
    ops.notify(title="Decision required", message="Two time-sensitive courses of action await commander approval.", severity="high", is_simulated=True)


STEPS = [
    ("SOC reports a cyberattack on a national telecom provider", "SIM-01 opened. Core routers show unauthorized configuration changes.", step0),
    ("Municipality reports communication infrastructure failures", "SIM-02 opened. 14 municipal facilities lost connectivity.", step1),
    ("Emergency dispatch systems experience significant disruption", "SIM-03 opened. 40% of 101 calls not reaching dispatchers.", step2),
    ("Hospital reports abnormal network load", "SIM-04 opened. Clinical systems degraded at a major medical center.", step3),
    ("Physical security incident requiring field response", "SIM-05 opened. Perimeter breach at a power substation.", step4),
    ("Conflicting information arrives", "SIM-06 opened with two contradicting source reports.", step5),
    ("Correlation engine identifies potential relationships", "Relationships suggested between the simulated incidents.", step6),
    ("Resource shortage detected", "Telecom field technicians are committed elsewhere; allocation conflict raised.", step7),
    ("Risk escalation", "SIM-04 escalates to critical as clinical systems degrade further.", step8),
    ("New information becomes available", "The conflicting fiber report is corroborated by a second source.", step9),
    ("Cascading failure warning", "Water supply enters an at-risk state due to power quality dependency.", step10),
    ("Decision point: time-sensitive courses of action", "Two competing courses of action are presented to the commander.", step11),
]


def scenario():
    return db.Scenario.one(name=NAME)


def reinforce():
    """Each run brings 2 extra response units of every type, flagged as simulated (removed on reset)."""
    from .seed import data

    have = {r.name for r in db.Resource.all()}
    made = 0
    for u in data().get("simunits", []):
        if u["name"] in have:
            continue
        db.Resource.add(**u, status="available", assigned_incident_code="", is_simulated=True)
        made += 1
    if made:
        from . import timing
        timing.ensure_all()
        ops.event(event_type="resource_deployed", title=f"{made} simulated response units joined the exercise",
                  description="Two additional units of every type are available for the scenario.",
                  severity="low", actor="Simulation", is_simulated=True)
    return made


def start():
    reinforce()
    current = scenario() or db.Scenario.add(
        name=NAME, description="A fictional multi-domain emergency used to demonstrate the NEXUS decision workflow.", speed=1, tick=0)
    current.update(status="running", started_at=now())
    db.Step.add(scenario_id=current.id, tick=0, event_type="start", title="Simulation started", description="Operation NEXUS begins in Beer Sheva at 10:20.")
    advance(current)
    return current


def advance(current):
    index = int(current.tick or 0)
    if index >= len(STEPS):
        current.status = "completed"
        return True
    title, description, run = STEPS[index]
    run()
    db.Step.add(scenario_id=current.id, tick=index, event_type="scenario_step", title=title, description=description)
    current.update(tick=index + 1, stepped_at=now())
    if index + 1 >= len(STEPS):
        current.status = "completed"
        return True
    return False


SPEEDS = (1, 2, 4, 8, 16)
BASE = 5  # seconds between steps at 1x (was 9)


def delay(current):
    """Seconds between automatic steps: 5 s at 1x, down to 0.5 s at 16x."""
    return max(0.5, BASE / (current.speed or 1))


def running(current=None):
    current = current if current is not None else scenario()
    return bool(current and current.status == "running")


def due(current):
    if not current or current.status != "running" or int(current.tick or 0) >= len(STEPS):
        return False
    last = current.stepped_at or current.started_at
    if not last:
        return True
    then = datetime.fromisoformat(last.replace("Z", "+00:00"))
    return (datetime.now(timezone.utc) - then).total_seconds() >= delay(current)


def reset():
    for model in db.SIMULATED:
        db.session.execute(delete(model).where(model.is_simulated.is_(True)) if hasattr(model, "is_simulated") else delete(model))
    # Tasks & Operations starts empty: every task left on the board goes, simulated or not
    db.session.execute(delete(db.Task))
    for unit in db.Resource.all():
        if unit.is_simulated:
            db.session.delete(unit)
        elif (unit.assigned_incident_code or "").startswith("SIM-"):
            ops.release(unit)
    current = scenario()
    if current:
        current.update(status="idle", tick=0, stepped_at="")


def clock(current):
    minutes = 10 * 60 + 20 + int(current.tick or 0) * 2 if current else 620
    return f"{minutes // 60:02d}:{minutes % 60:02d}"
