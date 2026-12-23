"""Saving the live record in PostgreSQL, and a dry-run store that only prints.

Both stores have the same methods, so the daily job does not care which one it is given.
Every write is its own transaction (autocommit): one failed city can never undo another city's row.
"""
import json

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from kalkihawa.config import ROOT

SCHEMA_FILE = ROOT / "db" / "schema.sql"
JOB_ROLE = "kalkihawa_job"
API_ROLE = "kalkihawa_api"  # the website API: SELECT only
RUN_LOCK_KEY = 4202612  # any fixed number: the PostgreSQL advisory lock that lets only one job run at a time
TABLES = ["job_runs", "predictions", "actuals", "actual_conflicts", "skipped"]
VIEWS = ["live_accuracy", "live_accuracy_by_city"]

PREDICTION_COLUMNS = [
    "run_id", "city", "bulletin_date", "target_date", "model_version", "predicted_aqi", "predicted_change",
    "aqi_today", "persistence_aqi", "warning_level", "shap_base", "shap_values", "features",
    "weather_hours_not_day1", "sources",
]
JSON_COLUMNS = {"shap_values", "features", "sources"}


def connect(url: str) -> psycopg.Connection:
    return psycopg.connect(url, autocommit=True, connect_timeout=15, application_name="kalkihawa")


def apply_schema(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))


def setup_job_role(conn: psycopg.Connection, password: str, role: str = JOB_ROLE) -> None:
    """Create (or re-password) the limited job user: it may only SELECT and INSERT."""
    exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [role]).fetchone()
    verb = "ALTER" if exists else "CREATE"
    conn.execute(sql.SQL(verb + " ROLE {} LOGIN PASSWORD {}").format(sql.Identifier(role), sql.Literal(password)))
    database = conn.execute("SELECT current_database()").fetchone()[0]
    statements = [
        sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(database), sql.Identifier(role)),
        sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(role)),
        sql.SQL("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {}").format(sql.Identifier(role)),
        sql.SQL("GRANT SELECT, INSERT ON {} TO {}").format(
            sql.SQL(", ").join(sql.Identifier(t) for t in TABLES), sql.Identifier(role)),
        sql.SQL("GRANT SELECT ON {} TO {}").format(
            sql.SQL(", ").join(sql.Identifier(v) for v in VIEWS), sql.Identifier(role)),
    ]
    for statement in statements:
        conn.execute(statement)


def setup_api_role(conn: psycopg.Connection, password: str, role: str = API_ROLE) -> None:
    """Create (or re-password) the API user: it may only SELECT. Its sessions are also read-only by default,
    and a query that runs longer than 5 seconds is stopped."""
    exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [role]).fetchone()
    verb = "ALTER" if exists else "CREATE"
    name = sql.Identifier(role)
    conn.execute(sql.SQL(verb + " ROLE {} LOGIN PASSWORD {}").format(name, sql.Literal(password)))
    database = conn.execute("SELECT current_database()").fetchone()[0]
    statements = [
        sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(database), name),
        sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(name),
        sql.SQL("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {}").format(name),
        sql.SQL("GRANT SELECT ON {} TO {}").format(sql.SQL(", ").join(sql.Identifier(t) for t in TABLES + VIEWS), name),
        sql.SQL("ALTER ROLE {} SET default_transaction_read_only = on").format(name),
        sql.SQL("ALTER ROLE {} SET statement_timeout = '5s'").format(name),
    ]
    for statement in statements:
        conn.execute(statement)


def _clean(value):
    """JSON cannot hold NaN: a missing number is stored as null."""
    if isinstance(value, float) and value != value:
        return None
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    return value


class PostgresStore:
    def __init__(self, conn: psycopg.Connection):
        self.conn = conn

    def try_lock(self) -> bool:
        """Take the run lock if nobody holds it. It is released by unlock() or when the connection closes."""
        return self.conn.execute("SELECT pg_try_advisory_lock(%s)", [RUN_LOCK_KEY]).fetchone()[0]

    def unlock(self) -> None:
        self.conn.execute("SELECT pg_advisory_unlock(%s)", [RUN_LOCK_KEY])

    def existing_cities(self, target_date, model_version: str) -> set:
        rows = self.conn.execute("SELECT city FROM predictions WHERE target_date = %s AND model_version = %s",
                                 [target_date, model_version]).fetchall()
        return {r[0] for r in rows}

    def recent_actuals(self, start, end) -> dict:
        """{(city, date): aqi} for stored actuals between two dates."""
        rows = self.conn.execute("SELECT city, date, aqi FROM actuals WHERE date BETWEEN %s AND %s",
                                 [start, end]).fetchall()
        return {(city, day): aqi for city, day, aqi in rows}

    def insert_prediction(self, row: dict) -> dict:
        """Returns {'inserted': bool, 'is_live': ...}. A duplicate (same city, date, version) inserts nothing."""
        values = [Jsonb(_clean(row[c])) if c in JSON_COLUMNS else row[c] for c in PREDICTION_COLUMNS]
        query = sql.SQL("INSERT INTO predictions ({}) VALUES ({}) "
                        "ON CONFLICT (city, target_date, model_version) DO NOTHING RETURNING is_live, created_at").format(
            sql.SQL(", ").join(map(sql.Identifier, PREDICTION_COLUMNS)),
            sql.SQL(", ").join(sql.Placeholder() * len(PREDICTION_COLUMNS)))
        result = self.conn.execute(query, values).fetchone()
        if result is None:
            return {"inserted": False}
        return {"inserted": True, "is_live": result[0], "created_at": result[1].isoformat()}

    def insert_actual(self, row: dict) -> str:
        """'inserted', 'same' (already stored, same value) or 'conflict' (stored value kept, conflict recorded)."""
        inserted = self.conn.execute(
            "INSERT INTO actuals (city, date, aqi, category, prominent_pollutant, stations_participated, "
            "stations_total, source, pdf_sha256, run_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (city, date) DO NOTHING RETURNING 1",
            [row["city"], row["date"], row["aqi"], row["aqi_category"], row["prominent_pollutant"],
             row["stations_participated"], row["stations_total"], "cpcb_pdf", row["pdf_sha256"], row["run_id"]],
        ).fetchone()
        if inserted:
            return "inserted"
        stored = self.conn.execute("SELECT aqi FROM actuals WHERE city = %s AND date = %s",
                                   [row["city"], row["date"]]).fetchone()[0]
        if stored == row["aqi"]:
            return "same"
        self.conn.execute(
            "INSERT INTO actual_conflicts (city, date, stored_aqi, new_aqi, pdf_sha256, run_id) "
            "VALUES (%s,%s,%s,%s,%s,%s)",
            [row["city"], row["date"], stored, row["aqi"], row["pdf_sha256"], row["run_id"]])
        return "conflict"

    def insert_skipped(self, run_id, city: str, target_date, reason: str) -> None:
        self.conn.execute("INSERT INTO skipped (run_id, city, target_date, reason) VALUES (%s,%s,%s,%s)",
                          [run_id, city, target_date, reason])

    def insert_job_run(self, run: dict) -> None:
        self.conn.execute(
            "INSERT INTO job_runs (run_id, github_run_id, bulletin_date, started_at, finished_at, final_run, "
            "status, cities_predicted, cities_already, cities_skipped) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            [run["run_id"], run["github_run_id"], run["bulletin_date"], run["started_at"], run["finished_at"],
             run["final_run"], run["status"], run["cities_predicted"], run["cities_already"], run["cities_skipped"]])


class DryRunStore:
    """Prints what would be saved. Never connects to a database and writes nothing."""

    def __init__(self, printer=print):
        self.printer = printer
        self.saved = {"predictions": [], "actuals": [], "skipped": [], "job_runs": []}

    def try_lock(self) -> bool:
        return True  # writes nothing, so it cannot clash with a real run

    def unlock(self) -> None:
        pass

    def existing_cities(self, target_date, model_version: str) -> set:
        return set()  # without a database we cannot know; dry run assumes none yet

    def recent_actuals(self, start, end) -> dict:
        return {}  # dry run: every bulletin is downloaded

    def _show(self, table, row):
        self.saved[table].append(row)
        self.printer(f"[dry run] would insert into {table}: " + json.dumps(_clean(row), default=str, ensure_ascii=False))

    def insert_prediction(self, row: dict) -> dict:
        self._show("predictions", row)
        return {"inserted": False, "dry_run": True}

    def insert_actual(self, row: dict) -> str:
        self._show("actuals", row)
        return "dry_run"

    def insert_skipped(self, run_id, city, target_date, reason) -> None:
        self._show("skipped", {"run_id": run_id, "city": city, "target_date": target_date, "reason": reason})

    def insert_job_run(self, run: dict) -> None:
        self._show("job_runs", run)
