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
