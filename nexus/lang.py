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


def clock(value):
    stamp = _parse(value)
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
