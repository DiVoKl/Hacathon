# NEXUS — Unified Crisis Command

A decision-support web app for a national emergency operations center: incidents,
source reports, an operational map, incident correlation, a crisis assistant,
tasks, resources, an immutable timeline, situation reports and a scripted crisis
simulation with automatic recovery. English and Hebrew (RTL), dark and light theme.

Plain Python: **Flask** for the web, **SQLAlchemy + SQLite** for the database.
No outside services and no paid APIs — the assistant and the SITREPs run on the
built-in rule engine (`nexus/rules.py`).

## Run it

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python run.py
```

Open http://127.0.0.1:5000 and create an account. **The first account becomes the
administrator** (Crisis Commander). Go to *Settings → Load demonstration scenario*
to fill the database, or open *Simulation Center* and start Operation NEXUS.

In PyCharm: open the folder, set the interpreter to `.venv`, and run `run.py`.

## What the commander sees

The command center opens with a **brief**: the 3 most critical incidents right now,
the services expected to be impacted within the hour, and the critical/high tasks
with no handler. Below it, **the 7 commander questions** are answered from live data
(related events, most severe incident, which service must keep running, available
resources, who handles what, the next 30 minutes, what needs a decision now), next
to a **30-minute forecast** and a **continuity ranking** of services. A background
**deterioration watch** raises an alert when an incident moves up a risk level, a
service gets worse, a service becomes expected-to-be-impacted, or a task goes overdue.
The assistant answers each suggested question specifically (`nexus/brief.py`).

For a live demo: *Settings → Reload demonstration data* resets the scenario in one
click (accounts are kept), then *Simulation Center → Start* plays Operation NEXUS.

## External intake API

SOC, municipal, infrastructure and telecom systems send pre-detected events:

```
POST /api/reports
Authorization: Bearer <token>        # shown to administrators in Settings
Content-Type: application/json

{"reporting_org": "Cellular operator NOC", "source_category": "communications",
 "claim": "Packet loss above 60% on the Dan core", "severity_reported": "high",
 "incident_code": "INC-2026-0141", "occurred_at": "2026-12-02T10:20:00Z"}
```

Send one object or a list of up to 50. `reporting_org` and `claim` are required;
`conflicts_with` names the source a report contradicts, and conflicts are settled
on the *Source reports* page. Set the token with `NEXUS_INGEST_TOKEN`, or let the
app generate one in `instance/ingest.key`.

## Settings (environment variables, all optional)

| Variable | Default | Meaning |
|---|---|---|
| `NEXUS_PORT` / `NEXUS_HOST` | `5000` / `127.0.0.1` | Where the server listens |
| `NEXUS_DATA` | `./instance` | Folder for the database and signing key |
| `NEXUS_DB` | SQLite in `NEXUS_DATA` | Any SQLAlchemy URL |
| `NEXUS_SECRET` | random, kept in `instance/secret.key` | Session signing key |
| `NEXUS_SIGNUP` | `1` | `0` closes self-registration after the first account |
| `NEXUS_INGEST_TOKEN` | random, kept in `instance/ingest.key` | Token for `POST /api/reports` |
| `NEXUS_HTTPS` | `0` | `1` marks cookies Secure (use behind HTTPS) |
| `NEXUS_DEBUG` | `0` | Flask debug mode — never in production |

## Security

- Passwords hashed with scrypt (Werkzeug); 10-character minimum.
- Fresh session on every sign-in; cookies HttpOnly + SameSite; 12-hour lifetime.
- CSRF token on every form; strict Content-Security-Policy (no inline code), `X-Frame-Options: DENY`, `nosniff`.
- Sign-in rate limit per IP plus account lockout (5 failures → 15 minutes).
- Optional two-step verification (TOTP, any authenticator app) with replay protection.
- Password reset links are signed, expire after 30 minutes and work once. With no
  mail server configured, the link is written to the server console for the operator.
- Roles are enforced on the server for every action:
  Commander / Operations Manager (approve, edit, create, assign), SOC Analyst and
  Field Operator (edit, create), Emergency Response Coordinator (edit, create, assign),
  Observer (read only). New accounts start as Observer; only an administrator changes roles.
- Only same-site paths are accepted as a post-login redirect.

## Layout

```
run.py              start the server
nexus/
  __init__.py       app factory, settings, error pages
  db.py             database models (all 17 record types + users)
  auth.py           sign-in, registration, 2FA, password reset, roles
  guard.py          CSRF, security headers, rate limiting, safe redirects
  views.py          pages and form actions
  ops.py            operational actions, task lifecycle, recovery engine
  risk.py           priority score (see docs/scoring.md)
  rules.py          KPIs, assessment, recommendations, assistant, SITREP
  brief.py          commander brief, 7 questions, forecast, continuity, question-aware assistant
  links.py          correlation engine and map projection
  sim.py            Operation NEXUS simulation
  seed.py           demonstration data loader
  lang.py           English / Hebrew text, time formatting
  data/             seed.json, lang.json
  templates/        HTML pages
  static/           style.css, app.js
docs/scoring.md     the risk model
```

## Run as NEXUS.exe (Windows, no Python needed)

1. Build once: double-click `build_exe.bat`. It creates `dist\NEXUS.exe` (about 15 MB).
2. Copy `NEXUS.exe` to any Windows computer and double-click it. The browser opens on NEXUS.
3. The data is kept in a `nexus-data` folder next to the exe. Close the black window to stop NEXUS.
