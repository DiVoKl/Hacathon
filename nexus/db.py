"""Database layer: one SQLite file, one table per operational record type."""

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, Float, Integer, String, Text, create_engine, event, inspect, select, text as sql
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, scoped_session, sessionmaker

session = scoped_session(sessionmaker(expire_on_commit=False))


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def connect(url):
    engine = create_engine(url, future=True)
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _pragmas(conn, _):
            cur = conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()
    session.configure(bind=engine)
    Base.metadata.create_all(engine)
    upgrade(engine)
    return engine


def upgrade(engine):
    """Adds columns introduced after a database was created (existing data is kept)."""
    names = inspect(engine).get_table_names()
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if table.name not in names:
                continue
            have = {c["name"] for c in inspect(conn).get_columns(table.name)}
            for column in table.columns:
                if column.name not in have:
                    kind = column.type.compile(engine.dialect)
                    conn.execute(sql(f'ALTER TABLE "{table.name}" ADD COLUMN "{column.name}" {kind}'))


def text(size=200, default=""):
    return mapped_column(String(size), default=default)


def num(default=None):
    return mapped_column(Float, nullable=True, default=default)


def flag(default=False):
    return mapped_column(Boolean, default=default)


def items():
    return mapped_column(JSON, default=list)


class Base(DeclarativeBase):
    pass


class Model(Base):
    __abstract__ = True
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[str] = mapped_column(String(32), default=now)
    created_by: Mapped[int] = mapped_column(Integer, nullable=True)

    def update(self, **values):
        cols = self.__table__.columns.keys()
        for key, value in values.items():
            if key in cols and key not in ("id", "created_at", "created_by"):
                setattr(self, key, value)
        return self

    def data(self):
        return {key: getattr(self, key) for key in self.__table__.columns.keys()}

    @classmethod
    def all(cls, order=None, **where):
        query = select(cls).filter_by(**where)
        if order:
            column = getattr(cls, order.lstrip("-"))
            query = query.order_by(column.desc() if order.startswith("-") else column.asc())
        return list(session.scalars(query))

    @classmethod
    def one(cls, **where):
        return session.scalars(select(cls).filter_by(**where)).first()

    @classmethod
    def add(cls, **values):
        row = cls().update(**values)
        if "created_by" in values:
            row.created_by = values["created_by"]
        session.add(row)
        session.flush()
        return row


class User(Model):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    name: Mapped[str] = text(120)
    password: Mapped[str] = text(255)
    role: Mapped[str] = text(20, "user")  # admin | user
    opsrole: Mapped[str] = text(30, "observer")
    totp: Mapped[str] = text(64)  # base32 secret when two-factor is on
    lastcode: Mapped[str] = text(12)  # last accepted one-time code (replay guard)
    failures: Mapped[int] = mapped_column(Integer, default=0)
    lockeduntil: Mapped[str] = text(32)
    stamp: Mapped[str] = text(32)  # changes on password reset: invalidates old sessions and links
    active: Mapped[bool] = flag(True)

    @property
    def label(self):
        return self.name or self.email


class Organization(Model):
    __tablename__ = "organizations"
    name: Mapped[str] = text()
    type: Mapped[str] = text(60)
    region: Mapped[str] = text(60)
    contact: Mapped[str] = text()


class Service(Model):
    __tablename__ = "services"
    code: Mapped[str] = text(60)
    name: Mapped[str] = text()
    name_he: Mapped[str] = text()
    status: Mapped[str] = text(20, "operational")
    criticality: Mapped[float] = num()
    region: Mapped[str] = text(60)
    notes: Mapped[str] = mapped_column(Text, default="")


class Asset(Model):
    __tablename__ = "assets"
    code: Mapped[str] = text(60)
    name: Mapped[str] = text()
    name_he: Mapped[str] = text()
    city: Mapped[str] = text(60)
    city_he: Mapped[str] = text(60)
    category: Mapped[str] = text(30)
    type: Mapped[str] = text(30)
    region: Mapped[str] = text(60)
    lat: Mapped[float] = num()
    lng: Mapped[float] = num()
    service_code: Mapped[str] = text(60)
    status: Mapped[str] = text(20, "operational")
    owner_org: Mapped[str] = text()
    description: Mapped[str] = mapped_column(Text, default="")
    incident_codes: Mapped[list] = items()
    last_updated_at: Mapped[str] = text(32)
    is_simulated: Mapped[bool] = flag()


class Dependency(Model):
    __tablename__ = "dependencies"
    service_code: Mapped[str] = text(60)
    depends_on_service_code: Mapped[str] = text(60)
    dependency_type: Mapped[str] = text(10, "hard")
    strength: Mapped[float] = num()
    notes: Mapped[str] = text()


class Incident(Model):
    __tablename__ = "incidents"
    incident_code: Mapped[str] = mapped_column(String(40), index=True)
    title: Mapped[str] = text(300)
    title_he: Mapped[str] = text(300)
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = text(30, "other")
    reporting_org: Mapped[str] = text()
    source_type: Mapped[str] = text(30, "manual")
    detected_at: Mapped[str] = text(32)
    latest_update_at: Mapped[str] = text(32)
    location_name: Mapped[str] = text()
    region: Mapped[str] = text(60)
    lat: Mapped[float] = num()
    lng: Mapped[float] = num()
    affected_services: Mapped[list] = items()
    affected_infrastructure: Mapped[list] = items()
    severity: Mapped[str] = text(20, "medium")
    impact_level: Mapped[float] = num()
    operational_impact: Mapped[float] = num()
    service_criticality: Mapped[float] = num()
    urgency: Mapped[float] = num()
    population_affected: Mapped[float] = num()
    infrastructure_dependency: Mapped[float] = num()
    escalation_probability: Mapped[float] = num()
    cascade_potential: Mapped[float] = num()
    immediate_danger: Mapped[bool] = flag()
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)  # the 10 severity metrics entered (1-100); missing = estimated
    risk_score: Mapped[float] = num()
    risk_level: Mapped[str] = text(20)
    calculated_risk_score: Mapped[float] = num()
    risk_model_version: Mapped[str] = text(20)
    risk_history: Mapped[list] = items()
    confidence: Mapped[str] = text(20, "unverified")
    status: Mapped[str] = text(30, "reported")
    assigned_team: Mapped[str] = text(300)
    required_capabilities: Mapped[list] = items()
    estimated_resolution: Mapped[str] = text(60)
    priority_override: Mapped[float] = num()
    override_reason: Mapped[str] = text(500)
    closure_exception: Mapped[str] = text(500)
    headers: Mapped[list] = mapped_column(JSON, nullable=True)  # open themes (electricity, cyber…); None = derive
    cleared: Mapped[list] = items()  # [{"header", "team", "at", "by"}] themes closed by the team that finished them
    resolved_at: Mapped[str] = text(32)  # set automatically when the incident is closed
    verdict: Mapped[str] = text(20)  # "" | real | false (false = closed as a false alarm)
    verdict_reason: Mapped[str] = text(500)
    work_started_at: Mapped[str] = text(32)  # start of the current handling period ("" while nobody works on it)
    work_ms: Mapped[float] = num(0)  # handling time accumulated in earlier periods
    work_first_at: Mapped[str] = text(32)  # first moment anyone started handling it
    recovery_status: Mapped[str] = text(30, "idle")
    recovery_started_at: Mapped[str] = text(32)
    recovery_paused_at: Mapped[str] = text(32)
    recovery_accumulated_ms: Mapped[float] = num(0)
    recovery_duration_seconds: Mapped[float] = num()
    recovery_completed_at: Mapped[str] = text(32)
    recovery_task_code: Mapped[str] = text(40)
    recovery_report_code: Mapped[str] = text(40)
    is_simulated: Mapped[bool] = flag()


class Relationship(Model):
    __tablename__ = "relationships"
    source_incident_id: Mapped[str] = text(40)
    target_incident_id: Mapped[str] = text(40)
    confidence: Mapped[float] = num(0)
    relation_type: Mapped[str] = text(40)
    relation_types: Mapped[list] = items()
    evidence: Mapped[str] = mapped_column(Text, default="")
    consequences: Mapped[str] = mapped_column(Text, default="")
    verification: Mapped[str] = text(20, "suggested")
    verified_by: Mapped[str] = text()
    is_simulated: Mapped[bool] = flag()


class Report(Model):
    __tablename__ = "reports"
    report_code: Mapped[str] = mapped_column(String(40), unique=True)
    title: Mapped[str] = text(300)
    source_category: Mapped[str] = text(30, "other")
    reporting_org: Mapped[str] = text()
    source_type: Mapped[str] = text(30)
    claim: Mapped[str] = mapped_column(Text, default="")
    description: Mapped[str] = mapped_column(Text, default="")
    occurred_at: Mapped[str] = text(32)
    received_at: Mapped[str] = text(32)
    occurred_at_unknown: Mapped[bool] = flag()
    area: Mapped[str] = text()
    component: Mapped[str] = text()
    service_code: Mapped[str] = text(60)
    severity_reported: Mapped[str] = text(20, "unknown")
    confidence: Mapped[str] = text(20, "unverified")
    incident_code: Mapped[str] = text(40)
    duplicate_of: Mapped[str] = text(40)
    clarification_needed: Mapped[bool] = flag()
    conflicts_with: Mapped[str] = text()
    lat: Mapped[float] = num()
    lng: Mapped[float] = num()
    location_name: Mapped[str] = text()
    kind: Mapped[str] = text(30, "other")  # event type: sewage, flood, missile impact…
    verdict: Mapped[str] = text(20, "pending")  # pending | real | false
    verdict_reason: Mapped[str] = text(500)
    verdict_by: Mapped[str] = text()
    match_note: Mapped[str] = text(300)  # why it was matched as a duplicate
    merged: Mapped[list] = items()  # duplicate reports folded into this one (full copy + what they added)
    reported_at: Mapped[str] = text(32)
    is_simulated: Mapped[bool] = flag()


class Resource(Model):
    __tablename__ = "resources"
    name: Mapped[str] = text()
    type: Mapped[str] = text(30, "equipment")
    organization: Mapped[str] = text()
    capabilities: Mapped[list] = items()
    location_name: Mapped[str] = text()
    lat: Mapped[float] = num()
    lng: Mapped[float] = num()
    status: Mapped[str] = text(20, "available")
    capacity: Mapped[float] = num()
    assigned_incident_code: Mapped[str] = text(40)
    deployed_at: Mapped[str] = text(32)  # when it was sent to its current incident
    arrived_at: Mapped[str] = text(32)  # when it reported "on site" at its current incident
    lent_to: Mapped[str] = text(40)  # region it is lent to (a neighbouring city borrowed it); "" = home
    deployment_minutes: Mapped[float] = num()
    is_simulated: Mapped[bool] = flag()


class Task(Model):
    __tablename__ = "tasks"
    task_code: Mapped[str] = text(40)
    title: Mapped[str] = text(300)
    description: Mapped[str] = mapped_column(Text, default="")
    incident_code: Mapped[str] = text(40)
    priority: Mapped[str] = text(20, "high")
    assigned_org: Mapped[str] = text()
    assigned_team: Mapped[str] = text()
    due_at: Mapped[str] = text(32)
    dependencies: Mapped[list] = items()
    status: Mapped[str] = text(20, "new")
    completion: Mapped[float] = num(0)
    blocker: Mapped[str] = text(500)
    outcome: Mapped[str] = text(1000)
    cancel_reason: Mapped[str] = text(500)
    completed_at: Mapped[str] = text(32)
    status_history: Mapped[list] = items()
    assignment_note: Mapped[str] = text(500)
    source_recommendation_id: Mapped[str] = text(40)
    is_simulated: Mapped[bool] = flag()


class Recommendation(Model):
    __tablename__ = "recommendations"
    title: Mapped[str] = text(300)
    action: Mapped[str] = mapped_column(Text, default="")
    reasoning: Mapped[str] = mapped_column(Text, default="")
    incident_codes: Mapped[list] = items()
    expected_benefit: Mapped[str] = mapped_column(Text, default="")
    required_resources: Mapped[str] = mapped_column(Text, default="")
    risks: Mapped[str] = mapped_column(Text, default="")
    confidence: Mapped[float] = num(60)
    alternative: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = text(20, "pending")
    source: Mapped[str] = text(20, "rule_based")
    question: Mapped[str] = text(500)
    is_simulated: Mapped[bool] = flag()


class Decision(Model):
    __tablename__ = "decisions"
    recommendation_id: Mapped[str] = text(40)
    recommendation_title: Mapped[str] = text(300)
    decision: Mapped[str] = text(20)
    rationale: Mapped[str] = mapped_column(Text, default="")
    modified_action: Mapped[str] = mapped_column(Text, default="")
    decided_by: Mapped[str] = text()
    decided_at: Mapped[str] = text(32)
    linked_task_ids: Mapped[list] = items()
    is_simulated: Mapped[bool] = flag()


class Event(Model):
    """Timeline entry. Append-only: there is no edit or delete path for users."""

    __tablename__ = "events"
    occurred_at: Mapped[str] = text(32)
    event_type: Mapped[str] = text(30)
    title: Mapped[str] = text(400)
    description: Mapped[str] = mapped_column(Text, default="")
    incident_code: Mapped[str] = text(40)
    severity: Mapped[str] = text(20)
    actor: Mapped[str] = text()
    is_simulated: Mapped[bool] = flag()


class Notice(Model):
    __tablename__ = "notices"
    title: Mapped[str] = text(300)
    message: Mapped[str] = mapped_column(Text, default="")
    severity: Mapped[str] = text(20)
    read: Mapped[bool] = flag()
    incident_code: Mapped[str] = text(40)
    is_simulated: Mapped[bool] = flag()


class Sitrep(Model):
    __tablename__ = "sitreps"
    title: Mapped[str] = text(300)
    content: Mapped[str] = mapped_column(Text, default="")
    generated_at: Mapped[str] = text(32)
    generated_by: Mapped[str] = text()
    region: Mapped[str] = text(40)  # city Hemel report; "" = national
    source: Mapped[str] = text(20, "rule_based")
    incident_count: Mapped[float] = num(0)
    critical_count: Mapped[float] = num(0)
    is_simulated: Mapped[bool] = flag()


class Request(Model):
    """A message from the command center to a team or organization: a contact or a field check."""

    __tablename__ = "requests"
    kind: Mapped[str] = text(20, "contact")  # contact | verify
    target: Mapped[str] = text()  # team or organization name
    target_kind: Mapped[str] = text(20, "team")  # team | organization
    report_code: Mapped[str] = text(40)
    incident_code: Mapped[str] = text(40)
    hemel: Mapped[str] = text(40)  # city Hemel that sent it (partner coordination)
    message: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = text(20, "sent")  # sent | answered | cancelled
    answer: Mapped[str] = mapped_column(Text, default="")
    verdict: Mapped[str] = text(20)  # for checks: real | false
    distance_km: Mapped[float] = num()
    eta_minutes: Mapped[float] = num()
    sent_at: Mapped[str] = text(32)
    sent_by: Mapped[str] = text()
    answered_at: Mapped[str] = text(32)
    answered_by: Mapped[str] = text()
    is_simulated: Mapped[bool] = flag()


class Company(Model):
    """The company that manages teams; it holds their timing data (routine times, readiness, learned averages)."""

    __tablename__ = "companies"
    name: Mapped[str] = text()
    readiness_minutes: Mapped[float] = num(10)  # default readiness: equipment, people, fuel
    routine: Mapped[dict] = mapped_column(JSON, default=dict)  # baseline execution minutes per task type (header)
    learned: Mapped[dict] = mapped_column(JSON, default=dict)  # {header: {"avg": minutes, "n": samples}} recalculated after every event
    arrival: Mapped[dict] = mapped_column(JSON, default=dict)  # {"factor": actual / estimated travel, "avg": minutes, "n": samples}
    contact: Mapped[str] = text()


class Timing(Model):
    """One deployment of one team: the estimate when sent (future), live progress (present), actual times (past)."""

    __tablename__ = "timings"
    team: Mapped[str] = text()
    company: Mapped[str] = text()
    incident_code: Mapped[str] = mapped_column(String(40), index=True)
    category: Mapped[str] = text(30)
    headers: Mapped[list] = items()
    state: Mapped[str] = text(12, "en_route")  # en_route | on_site | done | cancelled
    km: Mapped[float] = num()
    traffic: Mapped[float] = num(1)
    base_lat: Mapped[float] = num()  # where it left from (waiting base)
    base_lng: Mapped[float] = num()
    lat: Mapped[float] = num()  # where it is going (the event)
    lng: Mapped[float] = num()
    lent_from: Mapped[str] = text(40)  # home region when a neighbouring city lent the team
    deployed_at: Mapped[str] = text(32)
    arrived_at: Mapped[str] = text(32)
    finished_at: Mapped[str] = text(32)
    est_readiness: Mapped[float] = num()
    est_travel: Mapped[float] = num()
    est_work: Mapped[float] = num()
    est_return: Mapped[float] = num()
    est_outer: Mapped[float] = num()
    est_inner: Mapped[float] = num()
    act_arrival: Mapped[float] = num()  # deployed → on site (readiness + travel), minutes
    act_work: Mapped[float] = num()  # on site → finished, minutes
    demo: Mapped[bool] = flag()  # run at demo pace (seconds, not minutes): not used for learning
    is_simulated: Mapped[bool] = flag()


class Completion(Model):
    """A completion report: one per team that finished its part, and one summary when the whole event is closed."""

    __tablename__ = "completions"
    code: Mapped[str] = text(40)
    kind: Mapped[str] = text(10, "team")  # team | event
    incident_code: Mapped[str] = mapped_column(String(40), index=True)
    incident_title: Mapped[str] = text(300)
    team: Mapped[str] = text()  # team reports only
    organization: Mapped[str] = text()
    headers: Mapped[list] = items()  # themes this team cleared (team) / all themes handled (event)
    tasks: Mapped[list] = items()  # [{"code", "title", "status", "outcome"}]
    teams: Mapped[list] = items()  # event summary: [{"team", "headers", "at", "code"}]
    started_at: Mapped[str] = text(32)
    finished_at: Mapped[str] = text(32)
    work_ms: Mapped[float] = num(0)  # team: start → finish · event: total handling time
    life_ms: Mapped[float] = num(0)  # event: detected → closed
    wait_ms: Mapped[float] = num()  # event: detected → first team at work
    outcome: Mapped[str] = text(20, "handled")  # handled | false
    note: Mapped[str] = mapped_column(Text, default="")
    reports: Mapped[float] = num(0)  # source reports behind the event
    timing: Mapped[dict] = mapped_column(JSON, default=dict)  # team: estimated vs actual arrival / execution / return
    by: Mapped[str] = text()
    is_simulated: Mapped[bool] = flag()


class Hemel(Model):
    """A city's command team (חמ״ל): handles the city's events, coordinates partners, reports up."""

    __tablename__ = "hemels"
    region: Mapped[str] = mapped_column(String(40), index=True)  # city / region code (tel_aviv, beer_sheva…)
    name: Mapped[str] = text()
    commander: Mapped[str] = text()
    deputy: Mapped[str] = text()
    phone: Mapped[str] = text(40)
    shift: Mapped[str] = text(40, "24/7")
    members: Mapped[list] = items()
    on_duty: Mapped[bool] = flag(True)
    last_report_at: Mapped[str] = text(32)
    notes: Mapped[str] = text(1000)


class Lesson(Model):
    """Something the expert learned: written by staff, or taken automatically from a handled event."""

    __tablename__ = "lessons"
    scenario: Mapped[str] = text(30)  # knowledge-base scenario key (flood, missile…) or ""
    category: Mapped[str] = text(30)
    source: Mapped[str] = text(10, "staff")  # staff | event
    title: Mapped[str] = text(300)
    body: Mapped[str] = mapped_column(Text, default="")
    incident_code: Mapped[str] = text(40)
    minutes: Mapped[float] = num()  # how long the event took (event lessons)
    teams: Mapped[list] = items()
    by: Mapped[str] = text()
    used: Mapped[float] = num(0)  # how many answers quoted it
    is_simulated: Mapped[bool] = flag()


class PastEvent(Model):
    """A closed event from the historical archive (Israel, 2019-2026): used for analysis and to match new events."""
    __tablename__ = "past_events"
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    kind: Mapped[str] = mapped_column(String(40), index=True)  # rocket_impact, power_outage, flash_flood...
    title: Mapped[str] = text(300)
    title_he: Mapped[str] = text(300)
    category: Mapped[str] = mapped_column(String(30), index=True)
    headers: Mapped[list] = items()
    city: Mapped[str] = mapped_column(String(40), index=True)
    city_name: Mapped[str] = text(80)
    city_he: Mapped[str] = text(80)
    region: Mapped[str] = text(40)
    lat: Mapped[float] = num()
    lng: Mapped[float] = num()
    occurred_at: Mapped[str] = text(32)
    detected_at: Mapped[str] = text(32)
    first_team_at: Mapped[str] = text(32)
    resolved_at: Mapped[str] = text(32)
    minutes_to_detect: Mapped[float] = num()
    minutes_to_arrive: Mapped[float] = num()
    minutes_to_resolve: Mapped[float] = num()  # from detection to closing
    severity: Mapped[str] = mapped_column(String(20), index=True)
    priority: Mapped[str] = text(4)  # P1 (most urgent) … P4
    risk_score: Mapped[float] = num()
    injured: Mapped[int] = mapped_column(Integer, default=0)
    killed: Mapped[int] = mapped_column(Integer, default=0)
    people_affected: Mapped[int] = mapped_column(Integer, default=0)
    teams: Mapped[list] = items()
    teams_count: Mapped[int] = mapped_column(Integer, default=0)
    organizations: Mapped[list] = items()
    cause: Mapped[str] = text(300)
    escalated: Mapped[bool] = flag()
    night: Mapped[bool] = flag()
    weekday: Mapped[str] = text(12)
    hour: Mapped[int] = mapped_column(Integer, default=0)
    month: Mapped[int] = mapped_column(Integer, default=0)
    year: Mapped[int] = mapped_column(Integer, default=0, index=True)
    season: Mapped[str] = text(10)
    during_escalation: Mapped[bool] = flag()
    lesson: Mapped[str] = text(500)
    source: Mapped[str] = text(200)


class Setting(Model):
    """Small system switches kept in the database (e.g. auto_dispatch = on | off)."""
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(60), unique=True)
    value: Mapped[str] = text(200)


class Scenario(Model):
    __tablename__ = "scenarios"
    name: Mapped[str] = text()
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = text(20, "idle")
    speed: Mapped[float] = num(1)
    tick: Mapped[float] = num(0)
    started_at: Mapped[str] = text(32)
    stepped_at: Mapped[str] = text(32)
    recovery_low: Mapped[float] = num()
    recovery_medium: Mapped[float] = num()
    recovery_high: Mapped[float] = num()
    recovery_critical: Mapped[float] = num()


class Step(Model):
    __tablename__ = "steps"
    scenario_id: Mapped[int] = mapped_column(Integer, nullable=True)
    tick: Mapped[float] = num(0)
    event_type: Mapped[str] = text(30)
    title: Mapped[str] = text(300)
    description: Mapped[str] = mapped_column(Text, default="")
    applied: Mapped[bool] = flag(True)


SIMULATED = (Incident, Task, Recommendation, Relationship, Report, Event, Notice, Step, Decision, Request, Completion, Timing, Lesson)
