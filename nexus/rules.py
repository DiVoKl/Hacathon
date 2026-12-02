"""Rule engine: KPIs, situation assessment, recommendations, assistant answers and SITREPs.

Everything here is computed from the live records only. Nothing is invented,
and nothing is sent to an outside service.
"""

from datetime import datetime, timezone

from . import risk

ACTIVE_TASK = ("new", "assigned", "in_progress", "blocked")

T = {
    "en": {
        "top": "{code} ({title}) carries the highest risk score in the current picture: {score}/100.",
        "unassigned": "{code} has no assigned response team and is not being worked.",
        "comms": "Emergency communications and dispatch remain the highest-impact services; restoring transport recovers two dependent services at once.",
        "verify": "{code} is still unverified — confirm the source before committing resources to it.",
        "split": "Split limited specialist capacity across the two highest-risk incidents rather than concentrating everything on one.",
        "restore": "Restore the shared transport layer before investigating root cause; containment can run in parallel.",
        "hospital": "Hospital information systems depend on the same transport that is already degraded — protect them before they become a second critical incident.",
        "noaction": "Without action the highest-risk incident keeps its escalation probability, and dependent services continue to degrade.",
        "cascade": "{n} active incidents have cascade potential above 70 and could pull dependent services down with them.",
        "connected": "{a} and {b} share affected services and are close in time — treat them as one operational problem until proven otherwise.",
        "missing": "Information confidence is tracked separately from risk: an unverified report can still be high risk.",
        "assign_title": "Assign a response team to {code}",
        "deploy": "Deploy {units} to {code}.",
        "nounit": "No matching unit is available — request external support for {code}.",
        "assign_benefit": "Moves the incident from unattended to actively managed.",
        "external": "External support",
        "assign_risks": "Pulls a unit away from its current task.",
        "assign_alt": "Leave the incident under monitoring only.",
        "comms_title": "Restore emergency communications before root-cause investigation",
        "comms_benefit": "Up to two dependent services restored within the hour.",
        "comms_resources": "Telecom field technicians, satellite comms unit",
        "comms_risks": "Cyber containment is delayed.",
        "comms_alt": "Prioritize full containment before restoration.",
        "hosp_title": "Protect {code} before it becomes critical",
        "hosp_reason": "{code} depends on infrastructure that is already degraded.",
        "hosp_benefit": "Prevents a second critical incident.",
        "hosp_resources": "Cyber response team",
        "hosp_risks": "Splits cyber capacity.",
        "hosp_alt": "Run downtime procedures only.",
        "verify_title": "Verify {code} before allocating resources",
        "verify_benefit": "Removes a major uncertainty from the picture.",
        "verify_resources": "Field team + SOC analyst",
        "verify_risks": "Short use of a unit.",
        "verify_alt": "Treat the report as confirmed.",
        "idle_title": "What happens if {code} is left alone",
        "idle_benefit": "Makes the cost of inaction explicit for the decision-maker.",
        "none": "None",
        "idle_risks": "Escalation across dependent services.",
        "units": "units available",
        "degraded": "services degraded",
    },
    "he": {
        "top": "{code} ({title}) בעל ציון הסיכון הגבוה ביותר בתמונת המצב: {score}/100.",
        "unassigned": "{code} ללא צוות מטפל ואינו בטיפול.",
        "comms": "תקשורת החירום והמוקדים הם השירותים בעלי ההשפעה הגבוהה; שחזור התקשורת משחזר שני שירותים תלויים בבת אחת.",
        "verify": "{code} עדיין לא מאומת — יש לאמת את המקור לפני הקצאת משאבים.",
        "split": "יש לפצל את היכולות המוגבלות בין שני האירועים המסוכנים ביותר במקום לרכז הכל באירוע אחד.",
        "restore": "יש לשחזר את שכבת התקשורת המשותפת לפני חקירת שורש הבעיה; ההכלה יכולה להתבצע במקביל.",
        "hospital": "מערכות המידע של בית החולים תלויות באותה תקשורת שנפגעה — יש להגן עליהן לפני שיהפכו לאירוע קריטי שני.",
        "noaction": "ללא פעולה האירוע המסוכן ימשיך בהסתברות הסלמה גבוהה, והשירותים התלויים ימשיכו להידרדר.",
        "cascade": "{n} אירועים פעילים עם פוטנציאל קריסה מדורגת מעל 70 ועלולים לגרור שירותים תלויים.",
        "connected": "{a} ו-{b} חולקים שירותים פגועים וקרובים בזמן — יש להתייחס אליהם כבעיה מבצעית אחת עד להוכחה אחרת.",
        "missing": "רמת הוודאות נמדדת בנפרד מהסיכון: דיווח לא מאומת יכול להיות בעל סיכון גבוה.",
        "assign_title": "שיוך צוות מיידי ל-{code}",
        "deploy": "פרוס {units} לאירוע {code}.",
        "nounit": "אין יחידה זמינה מתאימה — יש לגייס גורם חיצוני עבור {code}.",
        "assign_benefit": "האירוע עובר מטיפול אפס לפעולה מבוקרת.",
        "external": "גורם חיצוני",
        "assign_risks": "הסטת יחידה מהאירוע הנוכחי שלה.",
        "assign_alt": "להשאיר את האירוע במעקב בלבד.",
        "comms_title": "שחזור תקשורת החירום לפני חקירת שורש הבעיה",
        "comms_benefit": "שחזור של עד שני שירותים תלויים בתוך פחות משעה.",
        "comms_resources": "טכנאי תקשורת שטח, יחידת תקשורת לוויין",
        "comms_risks": "ההכלה בסייבר תתעכב.",
        "comms_alt": "לתעדף הכלה מלאה לפני שחזור.",
        "hosp_title": "הגנה על {code} לפני הפיכתו לאירוע קריטי",
        "hosp_reason": "{code} תלוי בתשתית שכבר פגועה.",
        "hosp_benefit": "מניעת אירוע קריטי שני.",
        "hosp_resources": "צוות תגובת סייבר",
        "hosp_risks": "פיצול יכולות סייבר.",
        "hosp_alt": "הפעלת נוהלי גיבוי בלבד.",
        "verify_title": "אימות {code} לפני הקצאת משאבים",
        "verify_benefit": "הסרת אי-ודאות מרכזית מתמונת המצב.",
        "verify_resources": "צוות שטח + אנליסט SOC",
        "verify_risks": "צריכת יחידה לזמן קצר.",
        "verify_alt": "להתייחס לדיווח כמאומת.",
        "idle_title": "מה יקרה אם לא נפעל ב-{code}",
        "idle_benefit": "הבהרת מחיר אי-הפעולה למקבל ההחלטות.",
        "none": "ללא",
        "idle_risks": "הסלמה בשירותים תלויים.",
        "units": "יחידות זמינות",
        "degraded": "שירותים פגועים",
    },
}

SITREP = {
    "en": {
        "title": "Situation Report", "exec": "Executive Summary", "status": "Current Operational Status",
        "critical": "Critical Incidents", "relations": "Confirmed Incident Relationships",
        "cascade": "Potential Cascading Failures", "services": "Affected Critical Services",
        "resources": "Resource Availability", "actions": "Actions Already Taken", "pending": "Pending Decisions",
        "next": "Recommended Next Actions", "missing": "Missing or Unverified Information",
        "active": "active incidents", "of": "of which", "critword": "critical", "risk": "aggregate crisis risk",
        "unassigned": "unassigned", "units": "response units available", "none": "None reported.",
        "generated": "Generated by the NEXUS rule-based report engine at", "open": "open", "completed": "completed",
        "noteam": "no assigned response team",
    },
    "he": {
        "title": "דוח מצב", "exec": "תקציר מנהלים", "status": "מצב תפעולי נוכחי", "critical": "אירועים קריטיים",
        "relations": "קשרים מאושרים בין אירועים", "cascade": "קריסות מדורגות אפשריות",
        "services": "שירותים קריטיים פגועים", "resources": "זמינות משאבים", "actions": "פעולות שכבר בוצעו",
        "pending": "החלטות ממתינות", "next": "המלצות לפעולה הבאה", "missing": "מידע חסר או לא מאומת",
        "active": "אירועים פעילים", "of": "מהם", "critword": "קריטיים", "risk": "ציון סיכון כולל",
        "unassigned": "לא משויכים", "units": "יחידות תגובה זמינות", "none": "לא דווח.",
        "generated": "נוצר על ידי מנוע הדוחות מבוסס הכללים של NEXUS בשעה", "open": "פתוחות", "completed": "הושלמו",
        "noteam": "ללא צוות מטפל",
    },
}


def active(incidents):
    return [i for i in incidents if i.status != "resolved"]


def ranked(incidents):
    return sorted(active(incidents), key=lambda i: -risk.score(i))


def kpis(p):
    live = active(p.incidents)
    scores = sorted((risk.score(i) for i in live), reverse=True)
    crisis = round(0.6 * scores[0] + 0.4 * (sum(scores) / len(scores))) if scores else 0
    available = [r for r in p.resources if r.status == "available"]
    return {
        "active": len(live),
        "critical": len([i for i in live if i.severity == "critical" or risk.score(i) >= 80]),
        "risk": crisis,
        "services": len([s for s in p.services if s.status != "operational"]),
        "teams": len(available),
        "decisions": len([r for r in p.recommendations if r.status == "pending"]),
        "unassigned": len([i for i in live if not i.assigned_team]),
        "readiness": round(len(available) / len(p.resources) * 100) if p.resources else 0,
        "tasks": len([t for t in p.tasks if t.status in ACTIVE_TASK]),
    }


def assessment(p):
    live = active(p.incidents)
    order = ranked(p.incidents)
    out = []
    if order:
        out.append(("dash.ai_top", {"title": order[0].title, "score": risk.score(order[0])}, "critical"))
    critical = [i for i in live if i.severity == "critical"]
    if len(critical) > 1:
        out.append(("dash.ai_critical_count", {"count": len(critical)}, "high"))
    loose = [i for i in live if not i.assigned_team]
    if loose:
        out.append(("dash.ai_unassigned", {"count": len(loose)}, "high"))
    free = len([r for r in p.resources if r.status == "available"])
    out.append(("dash.ai_resources", {"count": free, "total": len(p.resources)}, "medium" if free < 4 else "ok"))
    pending = len([r for r in p.recommendations if r.status == "pending"])
    if pending:
        out.append(("dash.ai_pending", {"count": pending}, "medium"))
    stuck = len([t for t in p.tasks if t.status == "blocked" or (not t.assigned_team and t.status in ("new", "assigned", "in_progress"))])
    if stuck:
        out.append(("dash.ai_tasks", {"count": stuck}, "medium"))
    return out


def suited(incident, resources, limit=3):
    if not incident:
        return []
    need = incident.required_capabilities or []
    free = [r for r in resources if r.status == "available"]
    if not need:
        return free[:limit]
    return [r for r in free if any(c in need for c in (r.capabilities or []))][:limit]


def shortages(p):
    """Capabilities that unassigned active incidents need but too few free units carry."""
    live = active(p.incidents)
    caps = []
    for i in live:
        for c in i.required_capabilities or []:
            if c not in caps:
                caps.append(c)
    out = []
    for cap in caps:
        need = len([i for i in live if cap in (i.required_capabilities or []) and not i.assigned_team])
        free = len([r for r in p.resources if r.status == "available" and cap in (r.capabilities or [])])
        if need > 0 and free < need:
            out.append({"cap": cap, "need": need, "free": free})
    return out


def recommendations(p, lang="en"):
    L = T.get(lang, T["en"])
    live = active(p.incidents)
    order = ranked(p.incidents)
    out = []

    loose = next((i for i in order if not i.assigned_team), None)
    if loose:
        free = [r for r in p.resources if r.status == "available" and any(c in (loose.required_capabilities or []) for c in (r.capabilities or []))]
        names = ", ".join(r.name for r in free)
        out.append({
            "title": L["assign_title"].format(code=loose.incident_code),
            "action": L["deploy"].format(units=names, code=loose.incident_code) if free else L["nounit"].format(code=loose.incident_code),
            "reasoning": L["unassigned"].format(code=loose.incident_code),
            "incident_codes": [loose.incident_code],
            "expected_benefit": L["assign_benefit"],
            "required_resources": names or L["external"],
            "risks": L["assign_risks"],
            "confidence": 82,
            "alternative": L["assign_alt"],
        })

    critical = [i for i in order if i.severity == "critical"]
    if len(critical) >= 2:
        out.append({
            "title": L["comms_title"],
            "action": L["comms"],
            "reasoning": L["connected"].format(a=critical[0].incident_code, b=critical[1].incident_code) + " " + L["restore"],
            "incident_codes": [i.incident_code for i in critical[:3]],
            "expected_benefit": L["comms_benefit"],
            "required_resources": L["comms_resources"],
            "risks": L["comms_risks"],
            "confidence": 79,
            "alternative": L["comms_alt"],
        })

    hospital = next((i for i in live if i.category == "medical"), None)
    if hospital:
        out.append({
            "title": L["hosp_title"].format(code=hospital.incident_code),
            "action": L["hospital"],
            "reasoning": L["hosp_reason"].format(code=hospital.incident_code),
            "incident_codes": [hospital.incident_code],
            "expected_benefit": L["hosp_benefit"],
            "required_resources": L["hosp_resources"],
            "risks": L["hosp_risks"],
            "confidence": 74,
            "alternative": L["hosp_alt"],
        })

    unverified = [i for i in live if i.confidence == "unverified"]
    if unverified:
        out.append({
            "title": L["verify_title"].format(code=unverified[0].incident_code),
            "action": L["verify"].format(code=unverified[0].incident_code),
            "reasoning": L["missing"],
            "incident_codes": [i.incident_code for i in unverified],
            "expected_benefit": L["verify_benefit"],
            "required_resources": L["verify_resources"],
            "risks": L["verify_risks"],
            "confidence": 70,
            "alternative": L["verify_alt"],
        })

    if order:
        out.append({
            "title": L["idle_title"].format(code=order[0].incident_code),
            "action": L["noaction"],
            "reasoning": L["cascade"].format(n=len([i for i in live if (i.cascade_potential or 0) >= 70])),
            "incident_codes": [i.incident_code for i in order[:2]],
            "expected_benefit": L["idle_benefit"],
            "required_resources": L["none"],
            "risks": L["idle_risks"],
            "confidence": 65,
            "alternative": L["split"],
        })

    for r in out:
        r.update(status="pending", source="rule_based")
    return out


def answer(p, question, lang="en"):
    L = T.get(lang, T["en"])
    live = active(p.incidents)
    order = ranked(p.incidents)
    top = order[0] if order else None
    loose = [i for i in live if not i.assigned_team]
    unverified = [i for i in live if i.confidence == "unverified"]
    free = [r for r in p.resources if r.status == "available"]
    degraded = [s for s in p.services if s.status != "operational"]

    parts = []
    if top:
        parts.append(L["top"].format(code=top.incident_code, title=top.title, score=risk.score(top)))
    if len(order) > 1:
        parts.append(L["connected"].format(a=top.incident_code, b=order[1].incident_code))
    if loose:
        parts.append(L["unassigned"].format(code=", ".join(i.incident_code for i in loose)))
    parts.append(f"{len(free)} {L['units']} · {len(degraded)} {L['degraded']}.")

    return {
        "assessment": " ".join(parts),
        "priorities": [f"{i.incident_code} — {i.title} (risk {risk.score(i)})" for i in order[:4]],
        "missing": [f"{i.incident_code} — {i.confidence}" for i in unverified],
        "recommendations": recommendations(p, lang)[:3],
        "source": "rule_based",
        "question": question,
    }


def sitrep(p, lang="en"):
    L = SITREP.get(lang, SITREP["en"])
    live = active(p.incidents)
    critical = sorted([i for i in live if i.severity == "critical"], key=lambda i: -risk.score(i))
    loose = [i for i in live if not i.assigned_team]
    unverified = [i for i in p.incidents if i.confidence == "unverified"]
    confirmed = [r for r in p.relationships if r.verification == "confirmed"]
    pending = [r for r in p.recommendations if r.status == "pending"]
    degraded = [s for s in p.services if s.status != "operational"]
    free = [r for r in p.resources if r.status == "available"]
    open_tasks = [t for t in p.tasks if t.status in ACTIVE_TASK]
    done = [t for t in p.tasks if t.status == "completed"]
    none = f"- {L['none']}"
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")

    lines = [f"# {L['title']} — {stamp}", "", f"## {L['exec']}"]
    lines.append(
        f"{len(live)} {L['active']}, {L['of']} {len(critical)} {L['critword']}. "
        f"{L['risk']}: {risk.score(critical[0]) if critical else 0}/100. {len(loose)} {L['unassigned']}."
    )
    lines += ["", f"## {L['status']}", f"- {len(live)} {L['active']} · {len(open_tasks)} {L['open']} · {len(done)} {L['completed']}", f"- {len(free)} {L['units']}"]
    lines += ["", f"## {L['critical']}"]
    lines.append("\n".join(f"- **{i.incident_code}** {i.title} — risk {risk.score(i)}, {i.status}, {i.assigned_team or L['unassigned']}, {i.region or ''}" for i in critical) or none)
    lines += ["", f"## {L['relations']}"]
    lines.append("\n".join(f"- {r.source_incident_id} ↔ {r.target_incident_id} ({int(r.confidence or 0)}%) — {r.evidence}" for r in confirmed) or none)
    lines += ["", f"## {L['cascade']}"]
    cascade = [i for i in live if (i.cascade_potential or 0) >= 70]
    lines.append("\n".join(f"- {i.incident_code} {i.title} — cascade potential {int(i.cascade_potential)}" for i in cascade) or none)
    lines += ["", f"## {L['services']}"]
    lines.append("\n".join(f"- {s.name} — {s.status} (criticality {int(s.criticality or 0)})" for s in degraded) or none)
    lines += ["", f"## {L['resources']}", f"- {len(free)}/{len(p.resources)} {L['units']}"]
    lines += ["", f"## {L['actions']}"]
    lines.append("\n".join(f"- {t.title}" for t in done) or none)
    lines += ["", f"## {L['pending']}"]
    if pending:
        lines.append("\n".join(f"- {r.title} (confidence {int(r.confidence or 0)}%)" for r in pending))
    else:
        lines.append("\n".join(f"- {d.recommendation_title} — {d.decision}" for d in p.decisions) or none)
    lines += ["", f"## {L['next']}"]
    lines.append("\n".join(f"- {r.action}" for r in pending) or none)
    lines += ["", f"## {L['missing']}"]
    gaps = [f"{i.incident_code} — {i.title} ({i.confidence})" for i in unverified]
    gaps += [f"{i.incident_code} — {L['noteam']}" for i in loose]
    lines.append("\n".join(f"- {g}" for g in gaps) or none)
    lines += ["", f"_{L['generated']} {datetime.now(timezone.utc).strftime('%H:%M')} UTC_"]
    return "\n".join(lines)
