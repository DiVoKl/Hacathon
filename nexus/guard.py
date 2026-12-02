"""Request-level security: CSRF tokens, security headers, rate limits and safe redirects."""

import hmac
import secrets
import threading
import time
from collections import defaultdict, deque
from urllib.parse import urlparse

from flask import abort, request, session

SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


def token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def check_csrf():
    if request.method in SAFE_METHODS:
        return
    if request.path == "/api/reports":
        return  # machine intake: authenticated by its own token, never by the browser session
    sent = request.form.get("csrf") or request.headers.get("X-CSRF-Token") or ""
    expected = session.get("csrf") or ""
    if not expected or not hmac.compare_digest(sent, expected):
        abort(400, description="Invalid or missing form token. Reload the page and try again.")


def headers(response):
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; img-src 'self' data: https://tile.openstreetmap.org https://*.basemaps.cartocdn.com; style-src 'self'; script-src 'self'; "
        "form-action 'self'; frame-ancestors 'none'; base-uri 'self'; object-src 'none'",
    )
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    if request.is_secure:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    if request.endpoint and request.endpoint != "static":
        response.headers.setdefault("Cache-Control", "no-store")
    return response


class Limiter:
    """Sliding-window counter kept in memory (one process). Keys are e.g. 'login:<ip>'."""

    def __init__(self):
        self.hits = defaultdict(deque)
        self.lock = threading.Lock()

    def hit(self, key, limit, window):
        """Records one attempt; returns False once the key is over its limit."""
        stamp = time.monotonic()
        with self.lock:
            q = self.hits[key]
            while q and stamp - q[0] > window:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(stamp)
            return True

    def clear(self, key):
        with self.lock:
            self.hits.pop(key, None)


limiter = Limiter()


def client():
    return request.remote_addr or "unknown"


def safe_next(target, fallback="/"):
    """Only same-site relative paths are followed after sign-in (no open redirects)."""
    if not target:
        return fallback
    target = target.strip().replace("\\", "/")
    parts = urlparse(target)
    if parts.scheme or parts.netloc or not target.startswith("/") or target.startswith("//"):
        return fallback
    if parts.path in ("/login", "/register", "/forgot", "/reset", "/verify", "/logout"):
        return fallback
    return target
