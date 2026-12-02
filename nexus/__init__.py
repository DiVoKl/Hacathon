"""NEXUS crisis command center: a Flask web application."""

import logging
import os
import secrets
from datetime import timedelta
from pathlib import Path

from flask import Flask, g, render_template, request, session

from . import archive, auth, db, field, guard, headers, lang, ops, risk, sim, timing, views

ROOT = Path(__file__).resolve().parent.parent


def _secret(folder):
    """Signing key: NEXUS_SECRET if set, otherwise a random key kept in instance/secret.key."""
    if os.environ.get("NEXUS_SECRET"):
        return os.environ["NEXUS_SECRET"]
    path = folder / "secret.key"
    if not path.exists():
        path.write_text(secrets.token_hex(32))
        try:
            path.chmod(0o600)
        except OSError:
            pass
    return path.read_text().strip()


def _ingest(folder):
    """Token external systems (SOC, municipal, telecom) use to post reports to /api/reports."""
    if os.environ.get("NEXUS_INGEST_TOKEN"):
        return os.environ["NEXUS_INGEST_TOKEN"]
    path = folder / "ingest.key"
    if not path.exists():
        path.write_text(secrets.token_urlsafe(32))
        try:
            path.chmod(0o600)
        except OSError:
            pass
    return path.read_text().strip()


def create(config=None):
    folder = Path(os.environ.get("NEXUS_DATA", ROOT / "instance"))
    folder.mkdir(parents=True, exist_ok=True)

    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=_secret(folder),
        DATABASE=os.environ.get("NEXUS_DB", f"sqlite:///{folder / 'nexus.db'}"),
        OPEN_SIGNUP=os.environ.get("NEXUS_SIGNUP", "1") == "1",
        INGEST_TOKEN=_ingest(folder),
        SESSION_COOKIE_NAME="nexus",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("NEXUS_HTTPS") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
        MAX_CONTENT_LENGTH=256 * 1024,
        AUTODISPATCH=os.environ.get("NEXUS_AUTODISPATCH", "1") == "1",  # default for the auto-dispatch switch
        FIELDDEMO=os.environ.get("NEXUS_FIELDDEMO", "1") == "1",  # default for demo pace (teams in seconds)
    )
    if config:
        app.config.update(config)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    db.connect(app.config["DATABASE"])
    try:  # the historical archive is loaded once into an empty table (new and existing databases)
        if archive.ensure():
            db.session.commit()
    finally:
        db.session.remove()

    app.register_blueprint(auth.bp)
    app.register_blueprint(views.bp)

    @app.before_request
    def _before():
        guard.check_csrf()
        auth.load_user()
        return auth.require_login()

    @app.after_request
    def _after(response):
        return guard.headers(response)

    @app.teardown_appcontext
    def _close(error):
        if error is not None:
            db.session.rollback()
        db.session.remove()

    @app.context_processor
    def _globals():
        user = g.get("user")
        unread = db.Notice.all("-created_at", read=False) if user else []
        live = [i for i in db.Incident.all() if i.status != "resolved"] if user else []
        return {
            "t": lang.t, "lang": lang.current(), "dir": "rtl" if lang.current() == "he" else "ltr",
            "theme": session.get("theme", "dark"), "csrf": guard.token, "can": auth.can, "me": user,
            "clock": lang.clock, "ago": lang.ago, "span": lang.span, "mins": lang.mins, "hms": lang.hms, "hopen": headers.open_, "hstate": ops.state, "simrun": user is not None and (sim.running() or (timing.demo() and field.moving())), "hicon": headers.ICON, "HEADERS": headers.ORDER, "stamp": lang.stamp, "md": lang.markdown,
            "score": risk.score, "effective": risk.effective, "tone": tone,
            "notices": unread[:8], "unread": len(unread), "livecount": len(live),
            "critcount": len([i for i in live if i.severity == "critical"]),
            "nav": NAV, "path": request.path,
        }

    for code in (400, 401, 403, 404, 405, 413, 500):
        app.register_error_handler(code, lambda error, code=code: (render_template("error.html", code=code, error=error), code))

    return app


def tone(score):
    if score is None:
        return "provisional"
    return risk.level(score)


NAV = [
    ("/", "nav.national", "🗺"), ("/command", "nav.command", "◉"), ("/hemel", "nav.hemel", "🏛"), ("/reports", "nav.reports", "✉"), ("/incidents", "nav.incidents", "⚠"),
    ("/map", "nav.map", "⌖"), ("/correlation", "nav.correlation", "⋈"), ("/assistant", "nav.assistant", "✦"),
    ("/tasks", "nav.tasks", "☑"), ("/dispatch", "nav.dispatch", "⚡"), ("/done", "nav.done", "✔"), ("/resources", "nav.resources", "▦"), ("/field", "nav.field", "🚑"), ("/timeline", "nav.timeline", "◷"), ("/history", "nav.history", "📚"),
    ("/sitreps", "nav.sitreps", "▤"), ("/simulation", "nav.simulation", "⚗"), ("/data", "nav.data", "🗄"), ("/settings", "nav.settings", "⚙"),
]
