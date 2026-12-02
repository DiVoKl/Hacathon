"""How an event is stored: its row in the incidents table and every row in other tables that points to it.

Everything lives in one SQLite file (instance/nexus.db). Tables do not use foreign keys;
they link to an event by its code (incident_code, assigned_incident_code, a list of codes...).
"""

import json

from sqlalchemy import func, select

from . import db

# table → (column that points to the event, how: "code" = equal, "list" = the code is inside a JSON list, "pair" = either of two columns)
LINKS = [
    (db.Report, "incident_code", "code", "rows.reports"),
    (db.Task, "incident_code", "code", "rows.tasks"),
    (db.Resource, "assigned_incident_code", "code", "rows.resources"),
    (db.Timing, "incident_code", "code", "rows.timings"),
    (db.Completion, "incident_code", "code", "rows.completions"),
    (db.Event, "incident_code", "code", "rows.events"),
    (db.Notice, "incident_code", "code", "rows.notices"),
    (db.Request, "incident_code", "code", "rows.requests"),
    (db.Lesson, "incident_code", "code", "rows.lessons"),
    (db.Relationship, "source_incident_id|target_incident_id", "pair", "rows.relationships"),
    (db.Recommendation, "incident_codes", "list", "rows.recommendations"),
    (db.Asset, "incident_codes", "list", "rows.assets"),
]

TABLES = [db.Incident, db.Report, db.Task, db.Resource, db.Timing, db.Completion, db.Event, db.Notice, db.Request,
          db.Lesson, db.Relationship, db.Recommendation, db.Asset, db.Decision, db.Service, db.Dependency, db.Organization,
          db.Company, db.Hemel, db.Sitrep, db.Scenario, db.Step, db.User]

HIDDEN = {"password", "totp", "lastcode", "stamp"}  # secrets: never shown


def kind(column):
    """The SQLite type the column is stored as, plus what it holds."""
    name = type(column.type).__name__
    return {"String": "TEXT", "Text": "TEXT", "Integer": "INTEGER", "Float": "REAL", "Boolean": "INTEGER (0/1)",
            "JSON": "TEXT (JSON)"}.get(name, name.upper())


def show(value):
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1 (true)" if value else "0 (false)"
    if isinstance(value, (list, dict)):
        flat = json.dumps(value, ensure_ascii=False)
        return flat if len(flat) <= 80 else json.dumps(value, ensure_ascii=False, indent=1)
    return str(value)


def fields(row):
    """[(column, stored type, value as stored)], in table order; secrets are masked."""
    out = []
    for column in row.__table__.columns:
        value = getattr(row, column.name)
        empty = value in (None, "", [], {})
        out.append({"name": column.name, "type": kind(column), "value": "••••••" if column.name in HIDDEN and value else show(value),
                    "empty": empty, "key": column.primary_key or column.name in ("incident_code",)})
    return out


def _linked(model, link, how, code):
    if how == "code":
        return model.all("id", **{link: code})
    rows = model.all("id")
    if how == "pair":
        a, b = link.split("|")
        return [r for r in rows if code in (getattr(r, a), getattr(r, b))]
    return [r for r in rows if code in (getattr(r, link) or [])]


def sql(model, link, how, code):
    t = model.__tablename__
    if how == "code":
        return f"SELECT * FROM {t} WHERE {link} = '{code}';"
    if how == "pair":
        a, b = link.split("|")
        return f"SELECT * FROM {t} WHERE {a} = '{code}' OR {b} = '{code}';"
    return f"SELECT * FROM {t} WHERE EXISTS (SELECT 1 FROM json_each({t}.{link}) WHERE value = '{code}');"


def record(incident):
    code = incident.incident_code
    linked = []
    for model, link, how, label in LINKS:
        rows = _linked(model, link, how, code)
        linked.append({"table": model.__tablename__, "label": label, "link": link.replace("|", " / "), "how": how,
                       "sql": sql(model, link, how, code), "rows": [{"id": r.id, "title": _title(r), "fields": fields(r)} for r in rows]})
    return {
        "file": "instance/nexus.db",
        "table": "incidents",
        "sql": f"SELECT * FROM incidents WHERE incident_code = '{code}';",
        "fields": fields(incident),
        "filled": sum(1 for f in fields(incident) if not f["empty"]),
        "linked": linked,
        "total": sum(len(x["rows"]) for x in linked),
    }


def export(incident):
    """The same record as plain JSON: the incident row and every linked row, exactly as stored."""
    code = incident.incident_code
    out = {"database": "instance/nexus.db", "incidents": [_plain(incident)]}
    for model, link, how, _ in LINKS:
        out[model.__tablename__] = [_plain(r) for r in _linked(model, link, how, code)]
    return out


def _plain(row):
    return {k: ("••••••" if k in HIDDEN and v else v) for k, v in row.data().items()}


def _title(row):
    for name in ("title", "name", "report_code", "task_code", "code", "team"):
        value = getattr(row, name, None)
        if value:
            return str(value)
    return f"#{row.id}"


def overview():
    """Every table: rows stored, columns, and how it links to an event."""
    how = {m.__tablename__: link.replace("|", " / ") for m, link, _, _ in LINKS}
    out = []
    for model in TABLES:
        count = db.session.scalar(select(func.count()).select_from(model)) or 0
        out.append({"table": model.__tablename__, "rows": count, "columns": [(c.name, kind(c)) for c in model.__table__.columns],
                    "link": "incident_code (key)" if model is db.Incident else how.get(model.__tablename__, "")})
    return out
