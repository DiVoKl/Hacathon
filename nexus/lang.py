"""Interface text in English and Hebrew. Missing Hebrew text falls back to English."""

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from flask import session

TEXT = json.loads((Path(__file__).parent / "data" / "lang.json").read_text(encoding="utf-8"))

EXTRA = {
    "en": {
        "auth.signin": "Sign in", "auth.register": "Create account", "auth.identity": "Username or email",
        "auth.password": "Password", "auth.confirm": "Confirm password", "auth.name": "Full name",
        "auth.forgot": "Forgot password?", "auth.noaccount": "No account yet?", "auth.haveaccount": "Already have an account?",
        "auth.invalid": "Wrong username or password.", "auth.locked": "Too many failed attempts. The account is locked for 15 minutes.",
        "auth.slow": "Too many attempts. Wait a few minutes and try again.", "auth.badcode": "That code is not valid.",
        "auth.weak": "Use at least 10 characters, not your username, with some variety.", "auth.mismatch": "The passwords do not match.",
        "auth.taken": "That username is already registered.", "auth.badname": "Enter a username or a valid email address.",
        "auth.closed": "Registration is closed. Ask an administrator to create your account.",
        "auth.first": "This is the first account: it becomes the system administrator.",
        "auth.observer": "New accounts start as Observer until an administrator assigns a role.",
        "auth.verify": "Two-step verification", "auth.verifyhint": "Enter the 6-digit code from your authenticator app.",
        "auth.code": "Code", "auth.continue": "Continue", "auth.forgottitle": "Reset your password",
        "auth.forgothint": "Enter your username or email. If the account exists, a reset link is issued to the system operator.",
        "auth.sent": "If that account exists, a reset link has been issued. Ask the system operator for it; it is valid for 30 minutes.",
        "auth.send": "Request reset link", "auth.newpass": "New password", "auth.setpass": "Set new password",
        "auth.badlink": "This reset link is invalid, expired or already used.", "auth.resetdone": "Password changed. Sign in with the new password.",
        "auth.back": "Back to sign in", "auth.security": "Security", "auth.mfa": "Two-step verification (authenticator app)",
        "auth.mfaon": "Two-step verification is on.", "auth.mfaoff": "Two-step verification is off.",
        "auth.enable": "Turn on", "auth.disable": "Turn off", "auth.secret": "Add this key to your authenticator app, then enter the code it shows",
        "auth.current": "Current password", "auth.change": "Change password", "auth.users": "Users and roles",
        "auth.admin": "Administrator", "auth.user": "User", "auth.active": "Active", "auth.disabled": "Disabled",
        "auth.selfedit": "You cannot change your own role or status.", "auth.roleadmin": "Only an administrator can change operational roles.",
        "err.title": "Something went wrong", "err.403": "You do not have permission for this action.", "err.404": "Page not found.",
        "err.400": "The request was not valid.", "err.home": "Back to the command center",
        "set.reload": "Reload demonstration data", "set.empty": "The database is empty.",
        "sim.auto": "Steps advance automatically while this page is open.",
        "brief.questions": "The 7 commander questions", "brief.forecast": "Next 30 minutes", "brief.continuity": "Continuity — services that must keep running",
        "brief.expected": "Impact expected", "brief.crit": "criticality", "brief.dependents": "dependent services",
        "report.resolve": "Confirm this report, supersede the other", "report.confirm": "Mark as confirmed",
        "set.ingest": "External source intake", "set.showtoken": "Show intake token",
        "set.ingesthint": "SOC, municipal, infrastructure and telecom systems post pre-detected events here. Keep the token secret.",
        "set.reloadconfirm": "Delete all operational records and reload the demonstration scenario? Accounts are kept.",
        "cat.electricity": "Electricity", "cat.water": "Water", "cat.sewage": "Sewage", "cat.flood": "Flood", "cat.municipal": "Municipality",
        "cat.falling_tree": "Falling tree", "cat.collapse": "Infrastructure collapse", "cat.paha": "Pa'ha incidents", "cat.assault": "Assault on a person",
        "cat.missile": "Missile impact", "cat.fire": "Fire",
        "rep.merged": "Merged duplicates", "rep.mergedin": "Same event as an earlier report — merged into it (new details added).",
        "rep.mergehint": "Duplicates are merged into the earliest report; only details it did not have are added.",
        "rep.added": "added", "rep.nothingnew": "nothing new", "rep.split": "Not the same event — split out",
        "rep.splitdone": "Split out as a separate report", "rep.f.area": "area", "rep.f.component": "component",
        "rep.f.service_code": "service", "rep.f.location_name": "place", "rep.f.incident_code": "linked incident",
        "rep.f.occurred_at": "occurrence time", "rep.f.occurred_at_unknown": "time known", "rep.f.severity_reported": "higher severity",
        "rep.f.description": "details", "rep.f.clarification_needed": "needs clarification", "rep.f.confidence": "second source (corroborated)",
        "nav.done": "Completion", "hs.title": "Handled", "hs.unhandled": "Not handled", "hs.handling": "In handling",
        "hs.handled": "Handled", "hs.false": "False alarm",
        "done.page": "Event status and completion", "done.subtitle": "Which events are handled and which are not, a completion report from every team that finished, and one summary per closed event.",
        "done.title": "Completion reports", "done.event": "Event summary", "done.team": "Team report", "done.cleared": "Cleared",
        "done.started": "Worked", "done.teams": "Teams", "done.noteams": "none", "done.reports": "Source reports", "done.note": "Note",
        "done.by": "Filed by", "done.none": "No completion reports yet.", "done.open": "Not handled yet", "done.of": "of {n} events",
        "done.openhint": "Open events: not handled first (nobody working on it), then in handling.", "done.waiting": "waiting",
        "done.allhandled": "Every open event is being handled.", "done.noteph": "What was done (optional)",
        "tm.response": "Response time", "tm.responsehint": "Outer circle = readiness + travel + traffic + execution + return to base. Inner circle = execution on site only.",
        "tm.upper": "event handled no later than", "tm.ready": "Readiness", "tm.readyfull": "Readiness: equipment, people, fuel", "tm.travel": "Travel",
        "tm.traffic": "Traffic", "tm.exec": "Execution", "tm.back": "Return", "tm.outer": "Outer circle", "tm.inner": "Inner circle",
        "tm.learnedtag": "learned", "tm.took": "took", "tm.eta": "expected", "tm.arrive": "On site", "tm.viatask": "via task",
        "tm.option": "option", "tm.arrived": "Arrival recorded", "tm.notdeployed": "The team is not deployed to an event.",
        "tm.base": "Waiting base", "tm.arrivalrow": "Arrival", "tm.noarrival": "not reported", "tm.est": "est.",
        "resstat.on_site": "On site",
        "co.title": "Companies & timing", "co.subtitle": "Each team is managed by a company that holds its timing data: readiness, routine time per task type, and averages learned from every finished job.",
        "co.speed": "Travel at 50 km/h", "co.trafficnow": "traffic now", "co.learnhint": "After every finished job the averages are recalculated (the routine time counts as one sample) and used in the next estimates. Arrival estimates are corrected by each company's real arrival times.",
        "co.teams": "teams", "co.arrival": "arrival", "co.avg": "avg", "co.vsest": "of estimate", "co.type": "Task type", "co.base": "Routine",
        "co.learned": "Learned avg", "co.used": "Used", "co.defaults": "Default routine times.", "co.contact": "Contact",
        "co.routinehint": "Routine (baseline) execution minutes per task type; empty = system default.", "co.history": "Time history (past, present, future)",
        "co.event": "Event", "co.sent": "Sent", "co.arrest": "Arrival est.", "co.arract": "Arrival", "co.workest": "Execution est.",
        "co.workact": "Execution", "co.past": "past job", "co.company": "Managing company",
        "co.st.en_route": "En route (estimate)", "co.st.on_site": "On site", "co.st.done": "Done", "co.st.cancelled": "Cancelled",
        "nav.field": "Teams in the field", "fld.title": "Teams in the field", "fld.subtitle": "Where every team is right now, how many are out per type and per city, and which teams are at each event.",
        "fld.base": "At base", "fld.ready": "Getting ready", "fld.en_route": "On the way", "fld.on_site": "On site", "fld.returning": "Driving back",
        "fld.off": "Unavailable", "fld.infield": "In the field", "fld.livemap": "Live team positions", "fld.home": "home",
        "fld.maphint": "Teams on the road move along their route (dashed line) by elapsed time against the expected travel time. Thick ring = lent by another city.",
        "fld.pertype": "Teams per type", "fld.percity": "Teams per city", "fld.city": "City", "fld.lentout": "Lent out", "fld.lentin": "Borrowed",
        "fld.near": "Neighbouring cities", "fld.spots": "Teams at each event", "fld.nospots": "No team is out right now.", "fld.teams": "All teams",
        "fld.send": "Send a team", "fld.nolocal": "No free team in {city} fits this event. Teams from the neighbouring cities:",
        "fld.localhint": "Free teams in this city that fit the event's headers, fastest arrival first.", "fld.neighbour": "neighbour",
        "fld.borrow": "Borrow from {city}", "fld.sendbtn": "Send", "fld.nofree": "No free team fits, here or in the neighbouring cities.",
        "fld.busy": "That team is no longer free.", "fld.lent": "Team lent by the neighbouring city and sent", "fld.sent": "Team sent",
        "fld.onloan": "on loan",
        "sev.severe": "Severe", "sev.moderate": "Moderate",
        "mx.title": "Severity metrics", "mx.formhint": "each 1–100; the score is their plain average and sets the severity level",
        "mx.auto": "set by the score", "mx.est": "est.", "mx.scale": "Levels: Low < 25 ≤ Moderate < 40 ≤ Medium < 55 ≤ High < 70 ≤ Severe < 85 ≤ Critical. An empty metric is estimated from the inputs below.",
        "mx.inputs": "Inputs used to estimate empty metrics", "mx.average": "average of the 10 metrics",
        "mx.estimated": "{n} estimated (not entered)",
        "mx.life": "Harm to human life", "mx.life.hint": "casualties, danger to people",
        "mx.scope": "Geographic scope", "mx.scope.hint": "a street … the whole country",
        "mx.population": "Impact on population", "mx.population.hint": "how many people are affected, how badly",
        "mx.infrastructure": "Infrastructure & essential services", "mx.infrastructure.hint": "power, water, comms, hospitals",
        "mx.resources": "Response & resources", "mx.resources.hint": "teams and equipment needed",
        "mx.urgency": "Urgency", "mx.urgency.hint": "how fast it gets worse",
        "mx.response": "Response time", "mx.response.hint": "how soon a response must arrive",
        "mx.duration": "Duration & consequences", "mx.duration.hint": "how long it lasts, after-effects",
        "mx.order": "Public order", "mx.order.hint": "panic, unrest, security",
        "mx.environment": "Environmental impact", "mx.environment.hint": "pollution, hazardous materials",
        "ai.tryfree": "Ask anything, e.g.", "ai.noinfo": "Not enough information", "ai.details": "Details", "ai.lessons": "From experience", "ai.sources": "Sources", "ai.expert": "Expert · knowledge base + live data",
        "ai.src.staff": "staff", "ai.src.event": "past event", "ai.knowledge": "Knowledge", "ai.scen": "scenarios", "ai.lessonsn": "lessons learned",
        "ai.knowhint": "The expert knows how to handle every scenario below and learns from every closed event and from what staff teach it. Free and local, no paid model.",
        "ai.howto": "How do we handle {what}?", "ai.recent": "Recently learned", "ai.scenario": "Scenario", "ai.teach": "Teach the expert",
        "ai.teachph": "e.g. In Beer Sheva floods, the Rager underpass fills first: close it at the first alert.", "ai.teachbtn": "Teach", "ai.taught": "Lesson saved — it will be used in answers",
        "nav.resources": "Team Management", "res.title": "Team Management", "res.subtitle": "Teams, their skills, live state and the tasks they are on",
        "res.new": "New team", "tm.toofar": "That team cannot be on site within 45 minutes.", "tm.far": "more than 45 min away",
        "task.error.busy": "That team is working another event — release it first.", "res.tasks": "Tasks", "res.notasks": "no open task",
        "res.reachhint": "Only events it can reach within 45 min", "res.busyelse": "on another event", "task.teamstate": "Team now",
        "nav.hemel": "City Hemels", "hm.title": "City command teams (Hemel)", "hm.subtitle": "Every city has its own Hemel: it handles the city's events, coordinates the partners and reports up.",
        "hm.onduty": "On duty", "hm.offduty": "Off duty", "hm.commander": "Commander", "hm.deputy": "Deputy", "hm.shift": "Shift", "hm.members": "Crew",
        "hm.open": "open events", "hm.freeteams": "free teams", "hm.lastreport": "Last report", "hm.never": "never", "hm.due": "report due",
        "hm.handling": "Handling", "hm.handlinghint": "Every open event in the city — the ones nobody is working on first.",
        "hm.reporting": "Reporting", "hm.duehint": "events are open and the last report is older than {n} min", "hm.makereport": "File a city report",
        "hm.noreports": "No city report yet.", "hm.reported": "City report filed", "hm.coordination": "Partner coordination",
        "hm.local": "City partners", "hm.national": "National partners", "hm.partner": "Partner", "hm.about": "About event", "hm.message": "Message",
        "hm.send": "Send", "hm.sent": "Sent by this Hemel", "hm.waiting": "waiting for an answer", "hm.nosent": "Nothing sent yet.", "hm.oneperline": "one per line",
        "cm.title": "City map", "cm.subtitle": "Named infrastructure, every report, the events and the teams — click anything to open it.",
        "cm.infra": "Infrastructure", "cm.reports": "Reports", "cm.incidents": "Events", "cm.events": "Events", "cm.open": "open",
        "cm.merged": "reports merged", "cm.owner": "Operator", "cm.openevents": "open events", "cm.sitesdown": "sites not fully working",
        "cm.maphint": "Pins = infrastructure (ring colour = status, blinking = not working). Dots = source reports (yellow not verified, red confirmed, grey false; bigger = merged duplicates). Circles = events. Teams move along their route. Positions are approximate.",
        "rep.kind": "Event type", "rep.verdict": "Verification", "rep.pending": "Not verified", "rep.real": "Real", "rep.false": "False report",
        "rep.duplicate": "Duplicate", "rep.main": "main report", "rep.notdup": "Not the same event", "rep.sameevent": "Same event",
        "rep.duphint": "Reports of the same type within {m} m and {min} minutes are the same event; farther away (e.g. the next street) is a separate event.",
        "rep.reportedtimes": "reported {n} times", "rep.where": "Where", "rep.city": "City", "rep.street": "street / place",
        "rep.markreal": "Mark as real", "rep.markfalse": "Mark as false report", "rep.reason": "Reason (required)",
        "rep.reasonneeded": "A reason is required.", "rep.dupfound": "Same event as an earlier report — linked as a duplicate.",
        "rep.allfalse": "All reports of this incident are now false — consider dismissing it as a false alarm.",
        "ver.title": "Verification and contacts", "ver.nearest": "Nearest teams", "ver.nearesthint": "Ask the team closest to the scene to check it; its answer decides whether the event is real.",
        "ver.ask": "Ask to check", "ver.noteams": "No available team with a known position.", "ver.contact": "Contact a party",
        "ver.to": "To", "ver.message": "Message", "ver.send": "Send", "ver.requests": "Requests", "ver.check": "Field check", "ver.contactone": "Contact",
        "ver.st.sent": "waiting for answer", "ver.st.answered": "answered", "ver.st.cancelled": "cancelled", "ver.answer": "Their answer",
        "ver.isreal": "Event is real", "ver.isfalse": "No event — false report", "ver.record": "Record answer", "ver.none": "No requests yet.",
        "ver.open": "Open requests", "ver.sent": "Check requested from the nearest team", "ver.contacted": "Message sent", "ver.answered": "Answer recorded",
        "ver.badtarget": "Unknown team or organization.", "ver.default": "Please check on site: {claim} ({place}). Is the event real?",
        "ver.falsealarm": "False alarm", "ver.confirmed": "Confirmed real", "ver.unchecked": "Not verified yet", "ver.markreal": "Confirm as real",
        "ver.dismiss": "Dismiss as false alarm", "ver.dismissconfirm": "Close this incident as a false alarm?", "ver.dismissed": "Closed as a false alarm",
        "nav.national": "National map", "rg.title": "National situation map", "rg.subtitle": "Israel divided into regions — main cities and the towns around them. Click a region to open its command center.",
        "rg.incidents": "incidents", "rg.tasks": "open tasks", "rg.teams": "teams", "rg.open": "Open command center",
        "rg.regions": "Regions", "rg.region": "Region", "rg.national": "National view", "rg.back": "← National map", "rg.quiet": "quiet",
        "rg.reports": "reports", "rg.whole": "Whole country",
        "hdr.pick": "Choose a problem to see its headers and the teams that fit.", "hdr.fits": "teams fit",
        "hdr.title": "Headers", "hdr.cyber": "Cyber", "hdr.network": "Network", "hdr.communications": "Communications",
        "hdr.electricity": "Electricity", "hdr.water": "Water", "hdr.infrastructure": "Infrastructure", "hdr.medical": "Medical",
        "hdr.security": "Security", "hdr.emergency": "Emergency", "hdr.municipal": "Municipal", "hdr.logistics": "Logistics",
        "hdr.noteam": "no team on it yet", "hdr.finished": "finished — remove its headers", "hdr.covers0": "covers no open header",
        "hdr.allclear": "All headers cleared.", "hdr.hint": "Each header is removed by the team that finishes it; the problem closes when none is left.",
        "hdr.autoclose": "Closes automatically when every header is cleared.", "hdr.eligible": "only teams with matching headers",
        "hdr.noeligible": "No team covers the open headers.", "hdr.eligiblehint": "teams must share a header",
        "hdr.formhint": "leave empty to derive from the required skills",
        "hdr.nomatch": "That team has none of this problem's open headers, so it cannot be assigned.",
        "hdr.open": "Headers are still open — the problem closes when the teams finish them.",
        "hdr.nothing": "This team covers none of the open headers.", "hdr.removed": "Headers removed", "hdr.closed": "All headers cleared — problem resolved",
        "tm.life": "Lifecycle", "tm.work": "Handling time", "tm.lifehint": "since detection", "tm.closed": "closed",
        "tm.running": "someone is working on it", "tm.paused": "paused — nobody is handling it", "tm.never": "not picked up yet",
        "tm.first": "first response after", "inc.closed": "Closed at", "inc.closedafter": "time to close", "inc.openfor": "Open for", "task.completedat": "Completed at",
        "res.confirmdelete": "Delete {name}? This cannot be undone.", "res.deleted": "Resource deleted",
        "res.inuse": "This unit is deployed or still has open tasks — release it and reassign its tasks first.",
    },
    "he": {
        "auth.signin": "כניסה", "auth.register": "יצירת חשבון", "auth.identity": "שם משתמש או אימייל", "auth.password": "סיסמה",
        "auth.confirm": "אימות סיסמה", "auth.name": "שם מלא", "auth.forgot": "שכחת סיסמה?", "auth.noaccount": "אין לך חשבון?",
        "auth.haveaccount": "כבר יש לך חשבון?", "auth.invalid": "שם משתמש או סיסמה שגויים.",
        "auth.locked": "יותר מדי ניסיונות כושלים. החשבון נעול ל-15 דקות.", "auth.slow": "יותר מדי ניסיונות. יש להמתין מספר דקות.",
        "auth.badcode": "הקוד אינו תקין.", "auth.weak": "יש להשתמש לפחות ב-10 תווים מגוונים, שאינם שם המשתמש.",
        "auth.mismatch": "הסיסמאות אינן תואמות.", "auth.taken": "שם המשתמש כבר רשום.", "auth.badname": "יש להזין שם משתמש או אימייל תקין.",
        "auth.closed": "ההרשמה סגורה. יש לפנות למנהל המערכת.", "auth.first": "זהו החשבון הראשון: הוא יהיה מנהל המערכת.",
        "auth.observer": "חשבונות חדשים מתחילים כצופה עד שמנהל משייך תפקיד.", "auth.verify": "אימות דו-שלבי",
        "auth.verifyhint": "יש להזין את הקוד בן 6 הספרות מאפליקציית האימות.", "auth.code": "קוד", "auth.continue": "המשך",
        "auth.forgottitle": "איפוס סיסמה", "auth.forgothint": "יש להזין שם משתמש או אימייל. אם החשבון קיים, קישור איפוס יונפק למפעיל המערכת.",
        "auth.sent": "אם החשבון קיים, הונפק קישור איפוס. יש לבקש אותו ממפעיל המערכת; הוא בתוקף ל-30 דקות.",
        "auth.send": "בקשת קישור איפוס", "auth.newpass": "סיסמה חדשה", "auth.setpass": "שמירת סיסמה חדשה",
        "auth.badlink": "קישור האיפוס אינו תקין, פג תוקפו או שכבר נוצל.", "auth.resetdone": "הסיסמה שונתה. יש להיכנס עם הסיסמה החדשה.",
        "auth.back": "חזרה לכניסה", "auth.security": "אבטחה", "auth.mfa": "אימות דו-שלבי (אפליקציית אימות)",
        "auth.mfaon": "האימות הדו-שלבי פעיל.", "auth.mfaoff": "האימות הדו-שלבי כבוי.", "auth.enable": "הפעלה", "auth.disable": "כיבוי",
        "auth.secret": "יש להוסיף מפתח זה לאפליקציית האימות ולהזין את הקוד שמוצג בה", "auth.current": "סיסמה נוכחית",
        "auth.change": "שינוי סיסמה", "auth.users": "משתמשים ותפקידים", "auth.admin": "מנהל מערכת", "auth.user": "משתמש",
        "auth.active": "פעיל", "auth.disabled": "מושבת", "auth.selfedit": "לא ניתן לשנות את התפקיד או הסטטוס של עצמך.",
        "auth.roleadmin": "רק מנהל מערכת יכול לשנות תפקידים מבצעיים.", "err.title": "משהו השתבש",
        "err.403": "אין לך הרשאה לפעולה זו.", "err.404": "הדף לא נמצא.", "err.400": "הבקשה אינה תקינה.", "err.home": "חזרה למרכז השליטה",
        "set.reload": "טעינה מחדש של נתוני ההדגמה", "set.empty": "מסד הנתונים ריק.", "sim.auto": "השלבים מתקדמים אוטומטית כל עוד הדף פתוח.",
        "brief.questions": "7 השאלות של מנהל האירוע", "brief.forecast": "30 הדקות הקרובות", "brief.continuity": "רציפות — שירותים שחייבים להמשיך לפעול",
        "brief.expected": "צפויה פגיעה", "brief.crit": "קריטיות", "brief.dependents": "שירותים תלויים",
        "report.resolve": "אישור דיווח זה וביטול הסותר", "report.confirm": "סימון כמאומת",
        "set.ingest": "קליטת דיווחים ממערכות חיצוניות", "set.showtoken": "הצגת מפתח הקליטה",
        "set.ingesthint": "מערכות SOC, רשויות, תשתיות ותקשורת שולחות לכאן אירועים שזוהו. יש לשמור את המפתח בסוד.",
        "set.reloadconfirm": "למחוק את כל הרשומות המבצעיות ולטעון מחדש את תרחיש ההדגמה? החשבונות יישמרו.",
        "cat.electricity": "חשמל", "cat.water": "מים", "cat.sewage": "ביוב", "cat.flood": "הצפה", "cat.municipal": "עירייה",
        "cat.falling_tree": "נפילת עץ", "cat.collapse": "קריסת תשתית", "cat.paha": "אירועי פאחה", "cat.assault": "תקיפת אדם",
        "cat.missile": "נפילת טיל", "cat.fire": "שריפה",
        "rep.merged": "כפולים שמוזגו", "rep.mergedin": "אותו אירוע כמו דיווח קודם — מוזג אליו (נוספו פרטים חדשים).",
        "rep.mergehint": "דיווחים כפולים ממוזגים לדיווח המוקדם ביותר; נוספים רק פרטים שלא היו בו.",
        "rep.added": "נוסף", "rep.nothingnew": "אין מידע חדש", "rep.split": "לא אותו אירוע — הפרדה",
        "rep.splitdone": "הופרד לדיווח נפרד", "rep.f.area": "אזור", "rep.f.component": "רכיב",
        "rep.f.service_code": "שירות", "rep.f.location_name": "מקום", "rep.f.incident_code": "אירוע מקושר",
        "rep.f.occurred_at": "זמן התרחשות", "rep.f.occurred_at_unknown": "זמן ידוע", "rep.f.severity_reported": "חומרה גבוהה יותר",
        "rep.f.description": "פרטים", "rep.f.clarification_needed": "דורש הבהרה", "rep.f.confidence": "מקור שני (מאושש)",
        "nav.done": "סיום טיפול", "hs.title": "טופל", "hs.unhandled": "לא טופל", "hs.handling": "בטיפול",
        "hs.handled": "טופל", "hs.false": "התרעת שווא",
        "done.page": "סטטוס אירועים וסיום טיפול", "done.subtitle": "אילו אירועים טופלו ואילו לא, דוח סיום מכל צוות שסיים, ודוח מסכם לכל אירוע שנסגר.",
        "done.title": "דוחות סיום", "done.event": "דוח מסכם לאירוע", "done.team": "דוח צוות", "done.cleared": "נסגרו",
        "done.started": "זמן עבודה", "done.teams": "צוותים", "done.noteams": "אין", "done.reports": "דיווחי מקור", "done.note": "הערה",
        "done.by": "הוגש על ידי", "done.none": "אין עדיין דוחות סיום.", "done.open": "טרם טופלו", "done.of": "מתוך {n} אירועים",
        "done.openhint": "אירועים פתוחים: קודם אלה שאף אחד לא מטפל בהם, אחר כך אלה שבטיפול.", "done.waiting": "ממתין",
        "done.allhandled": "כל האירועים הפתוחים בטיפול.", "done.noteph": "מה בוצע (לא חובה)",
        "tm.response": "זמני תגובה", "tm.responsehint": "מעגל חיצוני = כוננות + נסיעה + עומסי תנועה + ביצוע + חזרה לבסיס. מעגל פנימי = ביצוע בשטח בלבד.",
        "tm.upper": "האירוע יטופל לכל המאוחר בתוך", "tm.ready": "כוננות", "tm.readyfull": "כוננות: ציוד, אנשים, דלק", "tm.travel": "נסיעה",
        "tm.traffic": "תנועה", "tm.exec": "ביצוע", "tm.back": "חזרה", "tm.outer": "מעגל חיצוני", "tm.inner": "מעגל פנימי",
        "tm.learnedtag": "נלמד", "tm.took": "לקח", "tm.eta": "צפוי", "tm.arrive": "הגיע לשטח", "tm.viatask": "דרך משימה",
        "tm.option": "אפשרות", "tm.arrived": "זמן ההגעה נרשם", "tm.notdeployed": "הצוות לא נשלח לאירוע.",
        "tm.base": "בסיס המתנה", "tm.arrivalrow": "הגעה", "tm.noarrival": "לא דווח", "tm.est": "הערכה",
        "resstat.on_site": "בשטח",
        "co.title": "חברות וזמנים", "co.subtitle": "כל צוות מנוהל על ידי חברה שמחזיקה את נתוני הזמנים שלו: כוננות, זמן שגרה לכל סוג משימה, וממוצעים שנלמדים מכל עבודה שהסתיימה.",
        "co.speed": "נסיעה ב-50 קמ״ש", "co.trafficnow": "תנועה כעת", "co.learnhint": "אחרי כל עבודה שהסתיימה הממוצעים מחושבים מחדש (זמן השגרה נספר כדגימה אחת) ומשמשים להערכות הבאות. הערכות ההגעה מתוקנות לפי זמני ההגעה בפועל של כל חברה.",
        "co.teams": "צוותים", "co.arrival": "הגעה", "co.avg": "ממוצע", "co.vsest": "מההערכה", "co.type": "סוג משימה", "co.base": "שגרה",
        "co.learned": "ממוצע נלמד", "co.used": "בשימוש", "co.defaults": "זמני שגרה ברירת מחדל.", "co.contact": "איש קשר",
        "co.routinehint": "דקות ביצוע בשגרה לכל סוג משימה; ריק = ברירת המחדל.", "co.history": "היסטוריית זמנים (עבר, הווה, עתיד)",
        "co.event": "אירוע", "co.sent": "נשלח", "co.arrest": "הגעה משוערת", "co.arract": "הגעה", "co.workest": "ביצוע משוער",
        "co.workact": "ביצוע", "co.past": "עבודה קודמת", "co.company": "חברה מנהלת",
        "co.st.en_route": "בדרך (הערכה)", "co.st.on_site": "בשטח", "co.st.done": "הסתיים", "co.st.cancelled": "בוטל",
        "nav.field": "צוותים בשטח", "fld.title": "צוותים בשטח", "fld.subtitle": "איפה כל צוות נמצא כרגע, כמה צוותים בחוץ לפי סוג ולפי עיר, ואילו צוותים נמצאים בכל אירוע.",
        "fld.base": "בבסיס", "fld.ready": "בהתארגנות", "fld.en_route": "בדרך", "fld.on_site": "בשטח", "fld.returning": "בדרך חזרה",
        "fld.off": "לא זמין", "fld.infield": "בשטח", "fld.livemap": "מיקום צוותים בזמן אמת", "fld.home": "בית",
        "fld.maphint": "צוותים בדרך נעים לאורך המסלול (קו מקווקו) לפי הזמן שעבר מול זמן הנסיעה הצפוי. טבעת עבה = הושאל מעיר אחרת.",
        "fld.pertype": "צוותים לפי סוג", "fld.percity": "צוותים לפי עיר", "fld.city": "עיר", "fld.lentout": "הושאלו", "fld.lentin": "שאולים",
        "fld.near": "ערים שכנות", "fld.spots": "צוותים בכל אירוע", "fld.nospots": "אין כרגע צוות בחוץ.", "fld.teams": "כל הצוותים",
        "fld.send": "שליחת צוות", "fld.nolocal": "אין ב{city} צוות פנוי שמתאים לאירוע. צוותים מהערים השכנות:",
        "fld.localhint": "צוותים פנויים בעיר שמתאימים לכותרות האירוע, לפי זמן הגעה.", "fld.neighbour": "שכנה",
        "fld.borrow": "השאלה מ{city}", "fld.sendbtn": "שליחה", "fld.nofree": "אין צוות פנוי מתאים, לא כאן ולא בערים השכנות.",
        "fld.busy": "הצוות כבר לא פנוי.", "fld.lent": "הצוות הושאל מהעיר השכנה ונשלח", "fld.sent": "הצוות נשלח",
        "fld.onloan": "בהשאלה",
        "sev.severe": "חמור", "sev.moderate": "מתון",
        "mx.title": "מדדי חומרה", "mx.formhint": "כל מדד 1–100; הציון הוא הממוצע הפשוט שלהם וקובע את רמת החומרה",
        "mx.auto": "נקבע לפי הציון", "mx.est": "הערכה", "mx.scale": "רמות: נמוך < 25 ≤ מתון < 40 ≤ בינוני < 55 ≤ גבוה < 70 ≤ חמור < 85 ≤ קריטי. מדד ריק מוערך מהנתונים שלמטה.",
        "mx.inputs": "נתונים להערכת מדדים ריקים", "mx.average": "ממוצע 10 המדדים",
        "mx.estimated": "{n} מוערכים (לא הוזנו)",
        "mx.life": "פגיעה בחיי אדם", "mx.life.hint": "נפגעים, סכנה לאנשים",
        "mx.scope": "היקף גאוגרפי", "mx.scope.hint": "רחוב … כל הארץ",
        "mx.population": "השפעה על האוכלוסייה", "mx.population.hint": "כמה אנשים מושפעים ועד כמה",
        "mx.infrastructure": "תשתיות ושירותים חיוניים", "mx.infrastructure.hint": "חשמל, מים, תקשורת, בתי חולים",
        "mx.resources": "תגובה ומשאבים", "mx.resources.hint": "צוותים וציוד נדרשים",
        "mx.urgency": "דחיפות", "mx.urgency.hint": "כמה מהר המצב מחמיר",
        "mx.response": "זמן תגובה", "mx.response.hint": "תוך כמה זמן חייבת להגיע תגובה",
        "mx.duration": "משך והשלכות", "mx.duration.hint": "כמה זמן זה נמשך, השפעות המשך",
        "mx.order": "סדר ציבורי", "mx.order.hint": "פאניקה, מהומות, ביטחון",
        "mx.environment": "השפעה סביבתית", "mx.environment.hint": "זיהום, חומרים מסוכנים",
        "ai.tryfree": "אפשר לשאול כל שאלה, למשל", "ai.noinfo": "אין מספיק מידע", "ai.details": "פרטים", "ai.lessons": "מהניסיון", "ai.sources": "מקורות", "ai.expert": "מומחה · מאגר ידע + נתונים חיים",
        "ai.src.staff": "צוות", "ai.src.event": "אירוע קודם", "ai.knowledge": "ידע", "ai.scen": "תרחישים", "ai.lessonsn": "לקחים שנלמדו",
        "ai.knowhint": "המומחה יודע לטפל בכל התרחישים שלמטה ולומד מכל אירוע שנסגר ומכל מה שהצוות מלמד אותו. חינמי ומקומי, בלי מודל בתשלום.",
        "ai.howto": "איך מטפלים ב{what}?", "ai.recent": "נלמד לאחרונה", "ai.scenario": "תרחיש", "ai.teach": "ללמד את המומחה",
        "ai.teachph": "למשל: בשיטפונות בבאר שבע המעבר התחתי ברגר מוצף ראשון — לסגור אותו באזעקה הראשונה.", "ai.teachbtn": "ללמד", "ai.taught": "הלקח נשמר וישמש בתשובות",
        "nav.resources": "ניהול צוותים", "res.title": "ניהול צוותים", "res.subtitle": "צוותים, הכישורים שלהם, המצב הנוכחי והמשימות שלהם",
        "res.new": "צוות חדש", "tm.toofar": "הצוות לא יכול להגיע לשטח בתוך 45 דקות.", "tm.far": "יותר מ-45 דק׳ מכאן",
        "task.error.busy": "הצוות עובד באירוע אחר — יש לשחרר אותו קודם.", "res.tasks": "משימות", "res.notasks": "אין משימה פתוחה",
        "res.reachhint": "רק אירועים שאפשר להגיע אליהם בתוך 45 דק׳", "res.busyelse": "באירוע אחר", "task.teamstate": "הצוות כעת",
        "nav.hemel": "חמ״לים עירוניים", "hm.title": "חמ״לים עירוניים", "hm.subtitle": "לכל עיר חמ״ל משלה: מטפל באירועי העיר, מתאם את השותפים ומדווח למעלה.",
        "hm.onduty": "בתורנות", "hm.offduty": "לא פעיל", "hm.commander": "מפקד", "hm.deputy": "סגן", "hm.shift": "משמרת", "hm.members": "צוות",
        "hm.open": "אירועים פתוחים", "hm.freeteams": "צוותים פנויים", "hm.lastreport": "דיווח אחרון", "hm.never": "אף פעם", "hm.due": "נדרש דיווח",
        "hm.handling": "טיפול", "hm.handlinghint": "כל האירועים הפתוחים בעיר — קודם אלה שאף אחד לא מטפל בהם.",
        "hm.reporting": "דיווח", "hm.duehint": "יש אירועים פתוחים והדיווח האחרון ישן מ-{n} דק׳", "hm.makereport": "הגשת דוח עירוני",
        "hm.noreports": "אין עדיין דוח עירוני.", "hm.reported": "הדוח העירוני הוגש", "hm.coordination": "תיאום שותפים",
        "hm.local": "שותפים בעיר", "hm.national": "שותפים ארציים", "hm.partner": "שותף", "hm.about": "בנוגע לאירוע", "hm.message": "הודעה",
        "hm.send": "שליחה", "hm.sent": "נשלח מהחמ״ל", "hm.waiting": "ממתין לתשובה", "hm.nosent": "עדיין לא נשלח דבר.", "hm.oneperline": "אחד בכל שורה",
        "cm.title": "מפת העיר", "cm.subtitle": "תשתיות בשמן, כל הדיווחים, האירועים והצוותים — לחיצה פותחת כל פריט.",
        "cm.infra": "תשתיות", "cm.reports": "דיווחים", "cm.incidents": "אירועים", "cm.events": "אירועים", "cm.open": "פתיחה",
        "cm.merged": "דיווחים מוזגו", "cm.owner": "מפעיל", "cm.openevents": "אירועים פתוחים", "cm.sitesdown": "אתרים שלא פועלים במלואם",
        "cm.maphint": "סיכות = תשתיות (צבע הטבעת = מצב, מהבהב = לא פועל). נקודות = דיווחי מקור (צהוב לא אומת, אדום אומת, אפור שווא; גדול = כפולים שמוזגו). עיגולים = אירועים. הצוותים נעים במסלולם. המיקומים משוערים.",
        "rep.kind": "סוג האירוע", "rep.verdict": "אימות", "rep.pending": "לא אומת", "rep.real": "אמיתי", "rep.false": "דיווח שקרי",
        "rep.duplicate": "כפול", "rep.main": "דיווח ראשי", "rep.notdup": "לא אותו אירוע", "rep.sameevent": "אותו אירוע",
        "rep.duphint": "דיווחים מאותו סוג בטווח {m} מ׳ ו-{min} דקות הם אותו אירוע; רחוק יותר (למשל הרחוב הסמוך) הוא אירוע נפרד.",
        "rep.reportedtimes": "דווח {n} פעמים", "rep.where": "מיקום", "rep.city": "עיר", "rep.street": "רחוב / מקום",
        "rep.markreal": "סימון כאמיתי", "rep.markfalse": "סימון כדיווח שקרי", "rep.reason": "סיבה (חובה)",
        "rep.reasonneeded": "יש לציין סיבה.", "rep.dupfound": "אותו אירוע כמו דיווח קודם — קושר ככפול.",
        "rep.allfalse": "כל הדיווחים על האירוע סומנו כשקריים — שקלו לסגור אותו כאזעקת שווא.",
        "ver.title": "אימות ויצירת קשר", "ver.nearest": "הצוותים הקרובים", "ver.nearesthint": "בקשו מהצוות הקרוב ביותר לבדוק בשטח; תשובתו קובעת אם האירוע אמיתי.",
        "ver.ask": "בקשת בדיקה", "ver.noteams": "אין צוות זמין עם מיקום ידוע.", "ver.contact": "יצירת קשר עם גורם",
        "ver.to": "אל", "ver.message": "הודעה", "ver.send": "שליחה", "ver.requests": "פניות", "ver.check": "בדיקת שטח", "ver.contactone": "פנייה",
        "ver.st.sent": "ממתין לתשובה", "ver.st.answered": "נענה", "ver.st.cancelled": "בוטל", "ver.answer": "התשובה שלהם",
        "ver.isreal": "האירוע אמיתי", "ver.isfalse": "אין אירוע — דיווח שקרי", "ver.record": "רישום תשובה", "ver.none": "אין פניות עדיין.",
        "ver.open": "פניות פתוחות", "ver.sent": "נשלחה בקשת בדיקה לצוות הקרוב", "ver.contacted": "ההודעה נשלחה", "ver.answered": "התשובה נרשמה",
        "ver.badtarget": "צוות או ארגון לא מוכר.", "ver.default": "נא לבדוק בשטח: {claim} ({place}). האם האירוע אמיתי?",
        "ver.falsealarm": "אזעקת שווא", "ver.confirmed": "אומת כאמיתי", "ver.unchecked": "טרם אומת", "ver.markreal": "אישור כאמיתי",
        "ver.dismiss": "סגירה כאזעקת שווא", "ver.dismissconfirm": "לסגור את האירוע כאזעקת שווא?", "ver.dismissed": "נסגר כאזעקת שווא",
        "nav.national": "מפה ארצית", "rg.title": "תמונת מצב ארצית", "rg.subtitle": "ישראל מחולקת לאזורים — ערים מרכזיות והיישובים סביבן. לחצו על אזור כדי לפתוח את מרכז השליטה שלו.",
        "rg.incidents": "אירועים", "rg.tasks": "משימות פתוחות", "rg.teams": "צוותים", "rg.open": "פתיחת מרכז השליטה",
        "rg.regions": "אזורים", "rg.region": "אזור", "rg.national": "תצוגה ארצית", "rg.back": "← מפה ארצית", "rg.quiet": "שקט",
        "rg.reports": "דיווחים", "rg.whole": "כל הארץ",
        "hdr.pick": "בחרו אירוע כדי לראות את הכותרות שלו ואת הצוותים המתאימים.", "hdr.fits": "צוותים מתאימים",
        "hdr.title": "כותרות", "hdr.cyber": "סייבר", "hdr.network": "רשת", "hdr.communications": "תקשורת", "hdr.electricity": "חשמל",
        "hdr.water": "מים", "hdr.infrastructure": "תשתיות", "hdr.medical": "רפואה", "hdr.security": "ביטחון", "hdr.emergency": "חירום",
        "hdr.municipal": "עירוני", "hdr.logistics": "לוגיסטיקה", "hdr.noteam": "אין עדיין צוות", "hdr.finished": "סיים — הסר את הכותרות שלו",
        "hdr.covers0": "לא מכסה כותרת פתוחה", "hdr.allclear": "כל הכותרות הוסרו.",
        "hdr.hint": "כל כותרת מוסרת על ידי הצוות שמסיים אותה; האירוע נסגר כשלא נשארו כותרות.",
        "hdr.autoclose": "נסגר אוטומטית כשכל הכותרות הוסרו.", "hdr.eligible": "רק צוותים עם כותרות תואמות",
        "hdr.noeligible": "אין צוות שמכסה את הכותרות הפתוחות.", "hdr.eligiblehint": "הצוות חייב לחלוק כותרת",
        "hdr.formhint": "השאירו ריק כדי לגזור מהכישורים הנדרשים",
        "hdr.nomatch": "לצוות אין אף כותרת פתוחה של האירוע, ולכן לא ניתן לשייך אותו.",
        "hdr.open": "יש עדיין כותרות פתוחות — האירוע ייסגר כשהצוותים יסיימו אותן.",
        "hdr.nothing": "הצוות אינו מכסה אף כותרת פתוחה.", "hdr.removed": "הכותרות הוסרו", "hdr.closed": "כל הכותרות הוסרו — האירוע נסגר",
        "tm.life": "משך חיים", "tm.work": "זמן טיפול", "tm.lifehint": "מאז הזיהוי", "tm.closed": "נסגר",
        "tm.running": "מישהו מטפל באירוע", "tm.paused": "מושהה — אין גורם מטפל", "tm.never": "טרם נלקח לטיפול",
        "tm.first": "תגובה ראשונה אחרי", "inc.closed": "נסגר ב", "inc.closedafter": "זמן עד סגירה", "inc.openfor": "פתוח כבר", "task.completedat": "הושלם ב",
        "res.confirmdelete": "למחוק את {name}? לא ניתן לבטל פעולה זו.", "res.deleted": "המשאב נמחק",
        "res.inuse": "היחידה פרוסה או שיש לה משימות פתוחות — יש לשחרר אותה ולהעביר את משימותיה קודם.",
    },
}
for code in EXTRA:
    TEXT[code].update(EXTRA[code])


def current():
    return session.get("lang") if session.get("lang") in TEXT else "en"


def t(key, **values):
    lang = current()
    text = TEXT[lang].get(key) or TEXT["en"].get(key) or key
    for name, value in values.items():
        text = text.replace("{" + name + "}", str(value))
    return text


def _parse(value):
    if not value:
        return None
    try:
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)


def clock(value, plus=0):
    """Local time of day of a moment, optionally `plus` minutes later (e.g. an expected arrival)."""
    stamp = _parse(value)
    if stamp and plus:
        from datetime import timedelta
        stamp = stamp + timedelta(minutes=float(plus))
    return stamp.astimezone().strftime("%H:%M") if stamp else "—"


def stamp(value):
    s = _parse(value)
    return s.astimezone().strftime("%d/%m %H:%M") if s else "—"


def span(start, end=None):
    """Length of time between two moments (end defaults to now), e.g. '2h 15m'."""
    a, b = _parse(start), _parse(end) if end else datetime.now(timezone.utc)
    if not a or not b:
        return "—"
    minutes = max(0, int((b - a).total_seconds() // 60))
    days, rest = divmod(minutes, 1440)
    hours, mins = divmod(rest, 60)
    he = current() == "he"
    if days:
        return f"{days} ימים {hours} שע׳" if he else f"{days}d {hours}h"
    if hours:
        return f"{hours} שע׳ {mins} דק׳" if he else f"{hours}h {mins}m"
    return f"{mins} דק׳" if he else f"{mins}m"


def mins(value):
    """A number of minutes as '2h 15m'."""
    if value is None:
        return "—"
    minutes = max(0, int(round(float(value))))
    hours, rest = divmod(minutes, 60)
    he = current() == "he"
    if hours:
        return f"{hours} שע׳ {rest} דק׳" if he else f"{hours}h {rest}m"
    return f"{rest} דק׳" if he else f"{rest}m"


def hms(ms):
    total = max(0, int((ms or 0) // 1000))
    return f"{total // 3600:02d}:{total % 3600 // 60:02d}:{total % 60:02d}"


def ago(value):
    s = _parse(value)
    if not s:
        return "—"
    seconds = (datetime.now(timezone.utc) - s).total_seconds()
    future = seconds < 0
    seconds = abs(seconds)
    he = current() == "he"
    for size, en, heb in ((86400, "day", "ימים"), (3600, "hour", "שעות"), (60, "minute", "דקות")):
        if seconds >= size:
            n = int(seconds // size)
            if he:
                return f"בעוד {n} {heb}" if future else f"לפני {n} {heb}"
            unit = en + ("s" if n != 1 else "")
            return f"in {n} {unit}" if future else f"{n} {unit} ago"
    return "כעת" if he else "just now"


def markdown(text):
    """Tiny, safe renderer for SITREPs: escapes everything, then allows headings, lists, bold and italics."""
    from markupsafe import Markup, escape

    html, listing = [], False
    for line in str(text or "").splitlines():
        safe = str(escape(line))
        safe = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", safe)
        safe = re.sub(r"(?<!\w)_(.+?)_(?!\w)", r"<em>\1</em>", safe)
        if safe.startswith("- "):
            if not listing:
                html.append("<ul>")
                listing = True
            html.append(f"<li>{safe[2:]}</li>")
            continue
        if listing:
            html.append("</ul>")
            listing = False
        if safe.startswith("## "):
            html.append(f"<h3>{safe[3:]}</h3>")
        elif safe.startswith("# "):
            html.append(f"<h2>{safe[2:]}</h2>")
        elif safe.strip():
            html.append(f"<p>{safe}</p>")
    if listing:
        html.append("</ul>")
    return Markup("\n".join(html))
