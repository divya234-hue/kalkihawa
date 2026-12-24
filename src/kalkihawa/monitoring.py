"""Monitoring of the live record. READ-ONLY: it reads saved rows, computes numbers and warnings, and never
retrains, deletes, edits or re-runs anything. A warning is only a message for a person to look at.

Everything is computed by one plain function, `monitoring_report`, from lists of rows, so it can be tested
without a database. `read_rows` fetches those rows with the read-only API user.

What it reports:
  * live accuracy (all time, and the last 30 target dates): model MAE vs "tomorrow = today" (persistence)
  * error per city
  * missed days: a city with no live prediction for a day the job was running, and why
  * late runs (finished after 21:00 IST) and late predictions (excluded from live accuracy)
  * how many forecast-window hours were not true 1-day-lead values
Fewer than 30 city-days with a known actual AQI: "too few to judge", and no accuracy warning is given.
"""
from datetime import date, datetime, time, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
LATE_AFTER = time(21, 0)          # predictions saved after 21:00 IST are late (the database marks them is_live = false)
MIN_CITY_DAYS = 30                # fewer than this: too few to judge
RECENT_DAYS = 30                  # "last 30 days" = the last 30 target dates up to today
WINDOW_HOURS = 21                 # hours in tomorrow's weather window
NORMAL_NOT_DAY1_HOURS = 2         # measured in Phase 4A step 1: at prediction time 2 of 21 hours are not 1-day lead
TOO_FEW = "too few to judge"


def _accuracy(rows: list) -> dict:
    """Model and persistence MAE on rows that have an actual AQI. The average is over cities (each city counts
    once, like the 2026 test report and /performance)."""
    by_city = {}
    for r in rows:
        by_city.setdefault(r["city"], []).append(r)
    city_days = len(rows)
    result = {"city_days": city_days, "cities": len(by_city), "model_mae": None, "persistence_mae": None,
              "verdict": TOO_FEW if city_days < MIN_CITY_DAYS else None}
    if not rows:
        return result
    model = [sum(abs(r["predicted_aqi"] - r["actual"]) for r in rs) / len(rs) for rs in by_city.values()]
    persistence = [sum(abs(r["persistence_aqi"] - r["actual"]) for r in rs) / len(rs) for rs in by_city.values()]
    result["model_mae"] = round(sum(model) / len(model), 2)
    result["persistence_mae"] = round(sum(persistence) / len(persistence), 2)
    if result["verdict"] is None:
        if result["model_mae"] < result["persistence_mae"]:
            result["verdict"] = "model better"
        elif result["model_mae"] > result["persistence_mae"]:
            result["verdict"] = "model worse"
        else:
            result["verdict"] = "tie"
    return result


def _is_late_run(run: dict) -> bool:
    finished = run["finished_at"].astimezone(IST)
    return finished.date() > run["bulletin_date"] or finished.time() >= LATE_AFTER


def monitoring_report(predictions: list, actuals: list, skipped: list, job_runs: list, cities: list,
                      today: date) -> dict:
    """predictions: dicts with city, bulletin_date, target_date, predicted_aqi, persistence_aqi,
    weather_hours_not_day1, is_live (one model version only). actuals: city, date, aqi.
    skipped: city, target_date, reason. job_runs: bulletin_date, finished_at (aware datetime), status.
    cities: the supported city names. today: today's date in IST."""
    actual = {(a["city"], a["date"]): a["aqi"] for a in actuals}
    recent_from = today - timedelta(days=RECENT_DAYS - 1)

    # live predictions whose actual AQI is known; late predictions never count
    judged = [dict(p, actual=actual[(p["city"], p["target_date"])]) for p in predictions
              if p["is_live"] and (p["city"], p["target_date"]) in actual]
    recent = [r for r in judged if recent_from <= r["target_date"] <= today]

    per_city = []
    for city in cities:
        acc = _accuracy([r for r in judged if r["city"] == city])
        per_city.append({"city": city, **{k: acc[k] for k in ("city_days", "model_mae", "persistence_mae", "verdict")}})

    # missed days: every bulletin date the job ran on, every city, should have a live prediction.
    # Today is left out: its runs may still be going (the last one is at 20:30 IST).
    run_dates = sorted({r["bulletin_date"] for r in job_runs if r["bulletin_date"] < today})
    live_keys = {(p["city"], p["bulletin_date"]) for p in predictions if p["is_live"]}
    late_keys = {(p["city"], p["bulletin_date"]) for p in predictions if not p["is_live"]}
    reasons = {}
    for s in skipped:  # the last reason logged for that city and day
        reasons[(s["city"], s["target_date"] - timedelta(days=1))] = s["reason"]
    missed = []
    for day in run_dates:
        for city in cities:
            if (city, day) in live_keys:
                continue
            if (city, day) in late_keys:
                why = "only a late prediction (after 21:00 IST)"
            else:
                why = reasons.get((city, day), "no prediction and no logged reason")
            missed.append({"city": city, "bulletin_date": day, "target_date": day + timedelta(days=1), "reason": why})
    missed_recent = [m for m in missed if recent_from <= m["target_date"] <= today]

    late_runs = [r for r in job_runs if _is_late_run(r)]
    late_predictions = [p for p in predictions if not p["is_live"]]

    hours = [p["weather_hours_not_day1"] for p in predictions]
    above_normal = [p for p in predictions if p["weather_hours_not_day1"] > NORMAL_NOT_DAY1_HOURS]
    weather = {
        "predictions": len(hours),
        "share_of_hours_not_day1": round(sum(hours) / (WINDOW_HOURS * len(hours)), 3) if hours else None,
        "average_hours_not_day1": round(sum(hours) / len(hours), 2) if hours else None,
        "normal_hours_not_day1": NORMAL_NOT_DAY1_HOURS,
        "predictions_above_normal": len(above_normal),
    }

    warnings = []
    last30 = _accuracy(recent)
    if last30["verdict"] == "model worse":
        warnings.append(f"Last {RECENT_DAYS} days: model MAE {last30['model_mae']} is worse than "
                        f"'tomorrow = today' {last30['persistence_mae']} ({last30['city_days']} city-days).")
    for c in per_city:
        if c["verdict"] == "model worse":
            warnings.append(f"{c['city']}: model MAE {c['model_mae']} is worse than 'tomorrow = today' "
                            f"{c['persistence_mae']} ({c['city_days']} city-days).")
    if missed_recent:
        warnings.append(f"{len(missed_recent)} city-days without a live prediction in the last {RECENT_DAYS} days.")
    recent_late = [r for r in late_runs if r["bulletin_date"] + timedelta(days=1) >= recent_from]  # by target date
    if recent_late:
        warnings.append(f"{len(recent_late)} job runs finished after 21:00 IST in the last {RECENT_DAYS} days.")
    if above_normal:
        warnings.append(f"{len(above_normal)} predictions had more than {NORMAL_NOT_DAY1_HOURS} of {WINDOW_HOURS} "
                        "weather hours that were not 1-day-lead values.")

    return {
        "today": today,
        "min_city_days_to_judge": MIN_CITY_DAYS,
        "live_all_time": _accuracy(judged),
        "live_last_30_days": last30,
        "per_city": per_city,
        "missed": {"total": len(missed), "last_30_days": len(missed_recent),
                   "recent": [dict(m) for m in missed_recent]},
        "late": {"job_runs_after_21": len(late_runs), "late_predictions": len(late_predictions)},
        "weather_lead": weather,
        "job_runs": len(job_runs),
        "warnings": warnings,
        "note": ("Read-only monitoring. Warnings are for a person to look at: nothing is retrained or changed "
                 "automatically. Late predictions are never counted as live."),
    }


def read_rows(conn, model_version: str) -> dict:
    """Fetch the rows monitoring_report needs. `conn` must use row_factory=dict_row; only SELECTs are run."""
    def rows(query, params=()):
        return conn.execute(query, params).fetchall()
    return {
        "predictions": rows("SELECT city, bulletin_date, target_date, predicted_aqi, persistence_aqi, "
                            "weather_hours_not_day1, is_live FROM predictions WHERE model_version = %s",
                            [model_version]),
        "actuals": rows("SELECT city, date, aqi FROM actuals"),
        "skipped": rows("SELECT city, target_date, reason FROM skipped ORDER BY created_at"),
        "job_runs": rows("SELECT bulletin_date, finished_at, status FROM job_runs ORDER BY finished_at"),
    }


def now_ist() -> datetime:
    return datetime.now(timezone.utc).astimezone(IST)
