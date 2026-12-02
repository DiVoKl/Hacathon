"""Accounts: sign-in, registration, password reset, two-factor (TOTP) and roles."""

import base64
import hashlib
import hmac
import logging
import re
import secrets
import struct
import time
from datetime import datetime, timedelta, timezone
from functools import wraps
from urllib.parse import quote

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, session, url_for
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from . import db
from .guard import client, limiter, safe_next
from .lang import t

bp = Blueprint("auth", __name__)
log = logging.getLogger("nexus.auth")

DOMAIN = "nexus.local"  # "dana" signs in as dana@nexus.local, so no real email is needed
ROLES = ["commander", "ops_manager", "soc_analyst", "erc", "field_operator", "observer"]
RIGHTS = {
    "commander": {"approve", "edit", "create", "assign"},
    "ops_manager": {"approve", "edit", "create", "assign"},
    "soc_analyst": {"edit", "create"},
    "erc": {"edit", "create", "assign"},
    "field_operator": {"edit", "create"},
    "observer": set(),
}
MAX_FAILURES = 5
LOCK_MINUTES = 15
PUBLIC = {"auth.login", "auth.register", "auth.forgot", "auth.reset", "auth.verify", "views.language", "views.theme", "views.intake", "static"}
_DUMMY = generate_password_hash("not-a-real-password")


# ---------------------------------------------------------------- helpers

def address(value):
    value = (value or "").strip().lower()
    if not value or "@" in value:
        return value
    name = re.sub(r"[^a-z0-9._-]", "", re.sub(r"\s+", ".", value))
    return f"{name}@{DOMAIN}" if name else ""


def can(right):
    user = g.get("user")
    if not user:
        return False
    if user.role == "admin" and right == "admin":
        return True
    return right in RIGHTS.get(user.opsrole, set())


def need(right):
    def wrap(view):
        @wraps(view)
        def inner(*args, **kwargs):
            if not can(right):
                abort(403)
            return view(*args, **kwargs)
        return inner
    return wrap


def policy(password, email):
    if len(password) < 10:
        return "auth.weak"
    if password.lower() in (email or "").lower() or len(set(password)) < 5:
        return "auth.weak"
    return None


def _stamp():
    return secrets.token_hex(8)


def load_user():
    g.user = None
    uid = session.get("uid")
    if not uid:
        return
    user = db.session.get(db.User, uid)
    if user is None or not user.active or session.get("stamp") != user.stamp:
        session.clear()
        return
    g.user = user


def require_login():
    if request.endpoint in PUBLIC or request.endpoint is None:
        return None
    if g.get("user") is None:
        if request.path.startswith("/api/"):
            abort(401)
        return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
    return None


def _begin(user):
    """Fresh session on every sign-in (prevents session fixation)."""
    lang, theme = session.get("lang"), session.get("theme")
    session.clear()
    session.permanent = True
    session.update(uid=user.id, stamp=user.stamp, lang=lang or "en", theme=theme or "dark")


# ---------------------------------------------------------------- TOTP (RFC 6238)

def new_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _hotp(secret, counter):
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return f"{value % 1_000_000:06d}"


def totp_ok(secret, code, last=""):
    code = re.sub(r"\D", "", code or "")
    if len(code) != 6 or not secret or code == last:
        return False
    step = int(time.time() // 30)
    return any(hmac.compare_digest(_hotp(secret, step + d), code) for d in (-1, 0, 1))


def totp_uri(secret, email):
    return f"otpauth://totp/NEXUS:{quote(email)}?secret={secret}&issuer=NEXUS&digits=6&period=30"


# ---------------------------------------------------------------- password reset tokens

def _signer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="nexus-reset")


def reset_token(user):
    return _signer().dumps({"u": user.id, "s": user.stamp})


def reset_user(token):
    try:
        data = _signer().loads(token, max_age=1800)
    except (BadSignature, SignatureExpired):
        return None
    user = db.session.get(db.User, data.get("u"))
    if not user or not user.active or user.stamp != data.get("s"):
        return None  # already used: the stamp changes on every reset
    return user


# ---------------------------------------------------------------- routes

@bp.route("/login", methods=["GET", "POST"])
def login():
    target = safe_next(request.values.get("next"))
    if g.get("user"):
        return redirect(target)
    error = None
    if request.method == "POST":
        email = address(request.form.get("identity"))
        password = request.form.get("password") or ""
        if not limiter.hit(f"login:{client()}", 20, 900):
            error = "auth.slow"
        else:
            user = db.User.one(email=email) if email else None
            locked = user and user.lockeduntil and user.lockeduntil > db.now()
            valid = check_password_hash(user.password if user else _DUMMY, password)
            if locked:
                error = "auth.locked"
            elif not user or not valid or not user.active:
                if user:
                    user.failures = (user.failures or 0) + 1
                    if user.failures >= MAX_FAILURES:
                        until = datetime.now(timezone.utc) + timedelta(minutes=LOCK_MINUTES)
                        user.lockeduntil = until.isoformat(timespec="seconds").replace("+00:00", "Z")
                        user.failures = 0
                        log.warning("account locked after repeated failures: %s from %s", user.email, client())
                    db.session.commit()
                error = "auth.invalid"
            else:
                user.failures, user.lockeduntil = 0, ""
                db.session.commit()
                if user.totp:
                    session.clear()
                    session.update(pending=user.id, pending_at=int(time.time()), next=target)
                    return redirect(url_for("auth.verify"))
                _begin(user)
                return redirect(target)
    return render_template("login.html", error=error, next=target)


@bp.route("/verify", methods=["GET", "POST"])
def verify():
    uid = session.get("pending")
    if not uid or time.time() - session.get("pending_at", 0) > 300:
        session.clear()
        return redirect(url_for("auth.login"))
    error = None
    if request.method == "POST":
        user = db.session.get(db.User, uid)
        code = re.sub(r"\D", "", request.form.get("code") or "")
        if not limiter.hit(f"totp:{uid}", 6, 300):
            error = "auth.slow"
        elif user and user.active and totp_ok(user.totp, code, user.lastcode):
            user.lastcode = code
            db.session.commit()
            target = session.get("next") or "/"
            _begin(user)
            return redirect(safe_next(target))
        else:
            error = "auth.badcode"
    return render_template("verify.html", error=error)


@bp.route("/register", methods=["GET", "POST"])
def register():
    first = db.User.one() is None
    if not first and not current_app.config["OPEN_SIGNUP"]:
        return render_template("register.html", closed=True)
    error = None
    if request.method == "POST":
        email = address(request.form.get("identity"))
        name = (request.form.get("name") or "").strip()[:120]
        password = request.form.get("password") or ""
        if not limiter.hit(f"register:{client()}", 5, 3600):
            error = "auth.slow"
        elif not email or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            error = "auth.badname"
        elif password != request.form.get("confirm"):
            error = "auth.mismatch"
        elif policy(password, email):
            error = policy(password, email)
        elif db.User.one(email=email):
            error = "auth.taken"
        else:
            # the very first account administers the system; everyone else starts read-only
            user = db.User.add(email=email, name=name, password=generate_password_hash(password),
                               role="admin" if first else "user", opsrole="commander" if first else "observer", stamp=_stamp())
            db.session.commit()
            log.info("account created: %s (%s)", email, user.role)
            _begin(user)
            return redirect(url_for("views.home"))
    return render_template("register.html", error=error, first=first)


@bp.route("/logout", methods=["POST"])
def logout():
    lang, theme = session.get("lang"), session.get("theme")
    session.clear()
    session.update(lang=lang or "en", theme=theme or "dark")
    return redirect(url_for("auth.login"))


@bp.route("/forgot", methods=["GET", "POST"])
def forgot():
    sent = False
    if request.method == "POST":
        sent = True
        email = address(request.form.get("identity"))
        if limiter.hit(f"forgot:{client()}", 5, 3600):
            user = db.User.one(email=email) if email else None
            if user and user.active:
                link = url_for("auth.reset", token=reset_token(user), _external=True)
                # No mail server is configured: the operator reads the link from the server console.
                log.warning("password reset link for %s (valid 30 min): %s", user.email, link)
    return render_template("forgot.html", sent=sent)


@bp.route("/reset/<token>", methods=["GET", "POST"])
def reset(token):
    user = reset_user(token)
    if not user:
        return render_template("reset.html", invalid=True)
    error = None
    if request.method == "POST":
        password = request.form.get("password") or ""
        if password != request.form.get("confirm"):
            error = "auth.mismatch"
        elif policy(password, user.email):
            error = policy(password, user.email)
        else:
            user.password = generate_password_hash(password)
            user.stamp = _stamp()  # signs out every session and burns the link
            user.failures, user.lockeduntil = 0, ""
            db.session.commit()
            flash(t("auth.resetdone"))
            return redirect(url_for("auth.login"))
    return render_template("reset.html", error=error)


@bp.route("/account/mfa", methods=["POST"])
def mfa():
    user = g.user
    action = request.form.get("action")
    if action == "start":
        session["newtotp"] = new_secret()
    elif action == "confirm":
        secret = session.get("newtotp")
        code = re.sub(r"\D", "", request.form.get("code") or "")
        if secret and totp_ok(secret, code):
            user.totp, user.lastcode = secret, code
            session.pop("newtotp", None)
            db.session.commit()
            flash(t("auth.mfaon"))
        else:
            flash(t("auth.badcode"), "error")
    elif action == "cancel":
        session.pop("newtotp", None)
    elif action == "disable":
        if check_password_hash(user.password, request.form.get("password") or "") and totp_ok(user.totp, request.form.get("code"), user.lastcode):
            user.totp, user.lastcode = "", ""
            db.session.commit()
            flash(t("auth.mfaoff"))
        else:
            flash(t("auth.badcode"), "error")
    return redirect(url_for("views.settings") + "#security")


@bp.route("/account/password", methods=["POST"])
def password():
    user = g.user
    new = request.form.get("password") or ""
    if not check_password_hash(user.password, request.form.get("current") or ""):
        flash(t("auth.invalid"), "error")
    elif new != request.form.get("confirm"):
        flash(t("auth.mismatch"), "error")
    elif policy(new, user.email):
        flash(t(policy(new, user.email)), "error")
    else:
        user.password = generate_password_hash(new)
        user.stamp = _stamp()
        db.session.commit()
        _begin(user)  # this session stays, every other one is signed out
        flash(t("common.saved"))
    return redirect(url_for("views.settings") + "#security")


@bp.route("/admin/users/<int:uid>", methods=["POST"])
@need("admin")
def manage(uid):
    user = db.session.get(db.User, uid) or abort(404)
    if user.id == g.user.id:
        flash(t("auth.selfedit"), "error")
        return redirect(url_for("views.settings") + "#users")
    opsrole = request.form.get("opsrole")
    if opsrole in ROLES:
        user.opsrole = opsrole
    role = request.form.get("role")
    if role in ("admin", "user"):
        user.role = role
    if "active" in request.form:
        user.active = request.form.get("active") == "1"
        user.stamp = _stamp()
    db.session.commit()
    log.info("account %s changed by %s: role=%s opsrole=%s active=%s", user.email, g.user.email, user.role, user.opsrole, user.active)
    flash(t("common.saved"))
    return redirect(url_for("views.settings") + "#users")
