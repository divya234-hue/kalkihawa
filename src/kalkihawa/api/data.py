"""Where the API reads from. Two separate places, never mixed:
  * LIVE predictions: the PostgreSQL database, as the read-only user (SELECT only).
  * The locked 2026 TEST: the committed files reports/phase3b_test_*.

The API never runs the model and never calls CPCB or Open-Meteo: this file only reads.
"""
import csv
import json
from datetime import date

import psycopg
from psycopg.rows import dict_row

from kalkihawa.config import REPORTS_DIR
from kalkihawa.monitoring import read_rows

TEST_ROWS_FILE = REPORTS_DIR / "phase3b_test_predictions.csv"
TEST_SUMMARY_FILE = REPORTS_DIR / "phase3b_test_summary.json"

PREDICTION_COLUMNS = ("city, bulletin_date, target_date, predicted_aqi, predicted_change, aqi_today, persistence_aqi, "
                      "warning_level, shap_base, shap_values, weather_hours_not_day1, created_at, is_live")


class DatabaseUnavailable(Exception):
    """The database could not be reached. The API answers 503; the real error is logged, never shown."""


class LiveDatabase:
    """Read-only queries. A new short connection for every request keeps the code simple; traffic is small."""

    def __init__(self, url: str, connect_timeout: int = 3):
        self._url = url
        self._timeout = connect_timeout

    def _rows(self, query: str, params=()) -> list:
        try:
            with psycopg.connect(self._url, connect_timeout=self._timeout, autocommit=True,
                                 row_factory=dict_row, application_name="kalkihawa-api") as conn:
                return conn.execute(query, params).fetchall()
        except psycopg.OperationalError as error:
            raise DatabaseUnavailable(type(error).__name__) from error

    def ping(self) -> None:
        self._rows("SELECT 1")

    def last_job_runs(self) -> dict:
        """The last finished run, and the last run whose status was 'ok'."""
        last = self._rows("SELECT bulletin_date, finished_at, status FROM job_runs ORDER BY finished_at DESC LIMIT 1")
        ok = self._rows("SELECT bulletin_date, finished_at, status FROM job_runs WHERE status = 'ok' "
                        "ORDER BY finished_at DESC LIMIT 1")
        return {"last": last[0] if last else None, "last_ok": ok[0] if ok else None}

    def predictions_for(self, target: date, version: str) -> dict:
        rows = self._rows(f"SELECT {PREDICTION_COLUMNS} FROM predictions WHERE target_date = %s AND model_version = %s",
                          [target, version])
        return {r["city"]: r for r in rows}

    def actuals_on(self, day: date) -> dict:
        """{city: {"date", "aqi"}}: the measured AQI of one day's CPCB bulletin, as the daily job saved it."""
        rows = self._rows("SELECT city, date, aqi FROM actuals WHERE date = %s", [day])
        return {r["city"]: r for r in rows}

    def last_target_dates(self, version: str) -> dict:
        rows = self._rows("SELECT city, max(target_date) AS last FROM predictions WHERE model_version = %s "
                          "GROUP BY city", [version])
        return {r["city"]: r["last"] for r in rows}

    def live_history(self, city: str, first: date, last: date, version: str) -> list:
        """Live predictions only (made before 21:00 IST), with the actual if it is known yet."""
        return self._rows(
            "SELECT p.target_date, p.predicted_aqi, p.persistence_aqi, a.aqi AS actual "
            "FROM predictions p LEFT JOIN actuals a ON a.city = p.city AND a.date = p.target_date "
            "WHERE p.city = %s AND p.model_version = %s AND p.is_live AND p.target_date BETWEEN %s AND %s "
            "ORDER BY p.target_date", [city, version, first, last])

    def live_accuracy(self, version: str) -> dict:
        overall = self._rows("SELECT days, cities, avg_city_model_mae, avg_city_persistence_mae FROM live_accuracy "
                             "WHERE model_version = %s", [version])
        per_city = self._rows("SELECT city, days, model_mae, persistence_mae FROM live_accuracy_by_city "
                              "WHERE model_version = %s ORDER BY city", [version])
        return {"overall": overall[0] if overall else None, "per_city": per_city}

    def monitoring_rows(self, version: str) -> dict:
        """The rows the monitoring report needs (predictions, actuals, skipped, job runs). SELECT only."""
        try:
            with psycopg.connect(self._url, connect_timeout=self._timeout, autocommit=True,
                                 row_factory=dict_row, application_name="kalkihawa-api") as conn:
                return read_rows(conn, version)
        except psycopg.OperationalError as error:
            raise DatabaseUnavailable(type(error).__name__) from error


class LockedTestResults:
    """The locked 2026 test, read once from committed files. Rows here are always source 'test_2026'."""

    def __init__(self, rows_file=TEST_ROWS_FILE, summary_file=TEST_SUMMARY_FILE):
        self.summary = json.loads(summary_file.read_text(encoding="utf-8"))
        self.rows_by_city = {}
        with open(rows_file, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                self.rows_by_city.setdefault(row["city"], []).append({
                    "source": "test_2026",
                    "target_date": date.fromisoformat(row["target_date"]),
                    "predicted_aqi": round(float(row["predicted"]), 1),
                    "actual_aqi": int(row["actual"]),
                    "persistence_aqi": int(row["persistence"]),
                })
        for rows in self.rows_by_city.values():
            rows.sort(key=lambda r: r["target_date"])

    def last_days(self, city: str, days: int) -> list:
        return self.rows_by_city.get(city, [])[-days:]
