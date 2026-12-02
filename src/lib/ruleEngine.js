import { effectiveScore } from "@/lib/risk";

const T = {
  en: {
    top: (code, title, score) => `${code} (${title}) carries the highest risk score in the current picture: ${score}/100.`,
    unassigned: (code) => `${code} has no assigned response team and is not being worked.`,
    comms: "Emergency communications and dispatch remain the highest-impact services; restoring transport recovers two dependent services at once.",
    verify: (code) => `${code} is still unverified — confirm the source before committing resources to it.`,
    conflict: (cap, need, free) => `Only ${free} available unit(s) carry ${cap}, while ${need} open incidents require it.`,
    split: "Split limited specialist capacity across the two highest-risk incidents rather than concentrating everything on one.",
    restoreFirst: "Restore the shared transport layer before investigating root cause; containment can run in parallel.",
    hospital: "Hospital information systems depend on the same transport that is already degraded — protect them before they become a second critical incident.",
    noaction: "Without action the highest-risk incident keeps its escalation probability, and dependent services continue to degrade.",
    cascade: (n) => `${n} active incidents have cascade potential above 70 and could pull dependent services down with them.`,
    connected: (a, b) => `${a} and ${b} share affected services and are close in time — treat them as one operational problem until proven otherwise.`,
    missing: "Information confidence is tracked separately from risk: an unverified report can still be high risk.",
  },
  he: {
    top: (code, title, score) => `${code} (${title}) בעל ציון הסיכון הגבוה ביותר בתמונת המצב: ${score}/100.`,
    unassigned: (code) => `${code} ללא צוות מטפל ואינו בטיפול.`,
    comms: "תקשורת החירום והמוקדים הם השירותים בעלי ההשפעה הגבוהה; שחזור התקשורת משחזר שני שירותים תלויים בבת אחת.",
    verify: (code) => `${code} עדיין לא מאומת — יש לאמת את המקור לפני הקצאת משאבים.`,
    conflict: (cap, need, free) => `רק ${free} יחידות זמינות בעלות ${cap}, בעוד ${need} אירועים פתוחים דורשים אותה.`,
    split: "יש לפצל את היכולות המוגבלות בין שני האירועים המסוכנים ביותר במקום לרכז הכל באירוע אחד.",
    restoreFirst: "יש לשחזר את שכבת התקשורת המשותפת לפני חקירת שורש הבעיה; ההכלה יכולה להתבצע במקביל.",
    hospital: "מערכות המידע של בית החולים תלויות באותה תקשורת שנפגעה — יש להגן עליהן לפני שיהפכו לאירוע קריטי שני.",
    noaction: "ללא פעולה האירוע המסוכן ימשיך בהסתברות הסלמה גבוהה, והשירותים התלויים ימשיכו להידרדר.",
    cascade: (n) => `${n} אירועים פעילים עם פוטנציאל קריסה מדורגת מעל 70 ועלולים לגרור שירותים תלויים.`,
    connected: (a, b) => `${a} ו-${b} חולקים שירותים פגועים וקרובים בזמן — יש להתייחס אליהם כבעיה מבצעית אחת עד להוכחה אחרת.`,
    missing: "רמת הוודאות נמדדת בנפרד מהסיכון: דיווח לא מאומת יכול להיות בעל סיכון גבוה.",
  },
};

export function generateRuleBasedRecommendations(ops, lang = "en") {
  const L = T[lang] || T.en;
  const active = ops.incidents.filter((i) => i.status !== "resolved");
  const ranked = [...active].sort((a, b) => effectiveScore(b).score - effectiveScore(a).score);
  const out = [];

  const unassigned = ranked.find((i) => !i.assigned_team);
  if (unassigned) {
    const free = ops.resources.filter(
      (r) => r.status === "available" && (r.capabilities || []).some((c) => (unassigned.required_capabilities || []).includes(c))
    );
    out.push({
      title: lang === "he" ? `שיוך צוות מיידי ל-${unassigned.incident_code}` : `Assign a response team to ${unassigned.incident_code}`,
      action: free.length
        ? `${lang === "he" ? "פרוס" : "Deploy"} ${free.map((r) => r.name).join(", ")} ${lang === "he" ? "לאירוע" : "to"} ${unassigned.incident_code}.`
        : `${lang === "he" ? "אין יחידה זמינה מתאימה — יש לגייס גורם חיצוני עבור" : "No matching unit is available — request external support for"} ${unassigned.incident_code}.`,
      reasoning: L.unassigned(unassigned.incident_code),
      incident_codes: [unassigned.incident_code],
      expected_benefit: lang === "he" ? "האירוע עובר מטיפול אפס לפעולה מבוקרת." : "Moves the incident from unattended to actively managed.",
      required_resources: free.map((r) => r.name).join(", ") || (lang === "he" ? "גורם חיצוני" : "External support"),
      risks: lang === "he" ? "הסטת יחידה מהאירוע הנוכחי שלה." : "Pulls a unit away from its current task.",
      confidence: 82,
      alternative: lang === "he" ? "להשאיר את האירוע במעקב בלבד." : "Leave the incident under monitoring only.",
    });
  }

  const critical = ranked.filter((i) => i.severity === "critical");
  if (critical.length >= 2) {
    out.push({
      title: lang === "he" ? "שחזור תקשורת החירום לפני חקירת שורש הבעיה" : "Restore emergency communications before root-cause investigation",
      action: L.comms,
      reasoning: `${L.connected(critical[0].incident_code, critical[1].incident_code)} ${L.restoreFirst}`,
      incident_codes: critical.slice(0, 3).map((i) => i.incident_code),
      expected_benefit: lang === "he" ? "שחזור של עד שני שירותים תלויים בתוך פחות משעה." : "Up to two dependent services restored within the hour.",
      required_resources: lang === "he" ? "טכנאי תקשורת שטח, יחידת תקשורת לוויין" : "Telecom field technicians, satellite comms unit",
      risks: lang === "he" ? "ההכלה בסייבר תתעכב." : "Cyber containment is delayed.",
      confidence: 79,
      alternative: lang === "he" ? "לתעדף הכלה מלאה לפני שחזור." : "Prioritize full containment before restoration.",
    });
  }

  const hospital = active.find((i) => i.category === "medical");
  if (hospital) {
    out.push({
      title: lang === "he" ? `הגנה על ${hospital.incident_code} לפני הפיכתו לאירוע קריטי` : `Protect ${hospital.incident_code} before it becomes critical`,
      action: L.hospital,
      reasoning: `${hospital.incident_code} ${lang === "he" ? "תלוי בתשתית שכבר פגועה" : "depends on infrastructure that is already degraded"}.`,
      incident_codes: [hospital.incident_code],
      expected_benefit: lang === "he" ? "מניעת אירוע קריטי שני." : "Prevents a second critical incident.",
      required_resources: lang === "he" ? "צוות תגובת סייבר" : "Cyber response team",
      risks: lang === "he" ? "פיצול יכולות סייבר." : "Splits cyber capacity.",
      confidence: 74,
      alternative: lang === "he" ? "הפעלת נוהלי גיבוי בלבד." : "Run downtime procedures only.",
    });
  }

  const unverified = active.filter((i) => i.confidence === "unverified");
  if (unverified.length) {
    out.push({
      title: lang === "he" ? `אימות ${unverified[0].incident_code} לפני הקצאת משאבים` : `Verify ${unverified[0].incident_code} before allocating resources`,
      action: L.verify(unverified[0].incident_code),
      reasoning: L.missing,
      incident_codes: unverified.map((i) => i.incident_code),
      expected_benefit: lang === "he" ? "הסרת אי-ודאות מרכזית מתמונת המצב." : "Removes a major uncertainty from the picture.",
      required_resources: lang === "he" ? "צוות שטח + אנליסט SOC" : "Field team + SOC analyst",
      risks: lang === "he" ? "צריכת יחידה לזמן קצר." : "Short use of a unit.",
      confidence: 70,
      alternative: lang === "he" ? "להתייחס לדיווח כמאומת." : "Treat the report as confirmed.",
    });
  }

  if (ranked[0]) {
    out.push({
      title: lang === "he" ? `מה יקרה אם לא נפעל ב-${ranked[0].incident_code}` : `What happens if ${ranked[0].incident_code} is left alone`,
      action: L.noaction,
      reasoning: L.cascade(active.filter((i) => (i.cascade_potential || 0) >= 70).length),
      incident_codes: ranked.slice(0, 2).map((i) => i.incident_code),
      expected_benefit: lang === "he" ? "הבהרת מחיר אי-הפעולה למקבל ההחלטות." : "Makes the cost of inaction explicit for the decision-maker.",
      required_resources: lang === "he" ? "ללא" : "None",
      risks: lang === "he" ? "הסלמה בשירותים תלויים." : "Escalation across dependent services.",
      confidence: 65,
      alternative: L.split,
    });
  }

  return out.map((r) => ({ ...r, status: "pending", source: "rule_based" }));
}

export function ruleBasedAnswer(ops, question, lang = "en") {
  const L = T[lang] || T.en;
  const active = ops.incidents.filter((i) => i.status !== "resolved");
  const ranked = [...active].sort((a, b) => effectiveScore(b).score - effectiveScore(a).score);
  const top = ranked[0];
  const unassigned = active.filter((i) => !i.assigned_team);
  const unverified = active.filter((i) => i.confidence === "unverified");
  const available = ops.resources.filter((r) => r.status === "available");
  const degraded = ops.services.filter((s) => s.status !== "operational");
  const pending = ops.recommendations.filter((r) => r.status === "pending");

  const assessment = [
    top ? L.top(top.incident_code, top.title, effectiveScore(top).score) : "",
    ranked[1] ? L.connected(top.incident_code, ranked[1].incident_code) : "",
    unassigned.length ? L.unassigned(unassigned.map((i) => i.incident_code).join(", ")) : "",
    `${available.length} ${lang === "he" ? "יחידות זמינות" : "units available"} · ${degraded.length} ${lang === "he" ? "שירותים פגועים" : "services degraded"}.`,
  ]
    .filter(Boolean)
    .join(" ");

  return {
    assessment,
    priorities: ranked.slice(0, 4).map((i) => `${i.incident_code} — ${i.title} (risk ${effectiveScore(i).score})`),
    missing_information: unverified.map((i) => `${i.incident_code} — ${i.confidence}`),
    recommendations: generateRuleBasedRecommendations(ops, lang).slice(0, 3),
    source: "rule_based",
    question,
  };
}