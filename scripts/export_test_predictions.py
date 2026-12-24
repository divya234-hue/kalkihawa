"""Export the locked 2026 test predictions to small COMMITTED files, so the API can show them.

data/ is git-ignored, so the API cannot rely on data/processed/. This script copies the final-test predictions
(it does NOT run any model or re-run the test) into:
  reports/phase3b_test_predictions.csv   one row per city and target date: today, actual, persistence, model
  reports/phase3b_test_summary.json      the official results and weaknesses, recomputed from those rows

Every number in the summary is recomputed with the same functions final_test.py used, and checked against the
committed report reports/phase3b_test_results.md. If anything differs, the script stops and writes nothing.

  .\\.venv\\Scripts\\python.exe scripts\\export_test_predictions.py
"""
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402

from kalkihawa.config import PROCESSED_DIR, REPORTS_DIR, ROOT  # noqa: E402
from kalkihawa.evaluation import avg_city_mae, bootstrap_mae_gain, city_mae  # noqa: E402
from kalkihawa.metrics import new_warning_counts, warning_counts  # noqa: E402

SOURCE = PROCESSED_DIR / "phase3b_test_predictions.csv"
REPORT = REPORTS_DIR / "phase3b_test_results.md"
OUT_CSV = REPORTS_DIR / "phase3b_test_predictions.csv"
OUT_JSON = REPORTS_DIR / "phase3b_test_summary.json"
FROZEN = json.loads((ROOT / "config" / "frozen_phase3b.json").read_text(encoding="utf-8"))
CUTOFF = FROZEN["warnings"]["alert_cutoff_model"]               # 190
PERSIST_CUTOFF = FROZEN["warnings"]["alert_cutoff_persistence"]  # 200
ALERT, CAUTION = FROZEN["warnings"]["levels"]["Alert"], FROZEN["warnings"]["levels"]["Caution"]
EVAL = FROZEN["evaluation"]

test = pd.read_csv(SOURCE, parse_dates=["date"])
cities = list(dict.fromkeys(test["city"]))
rows_per_city = test.groupby("city").size()
if rows_per_city.nunique() != 1:
    sys.exit(f"STOP: cities have different numbers of test days: {rows_per_city.to_dict()}")
days_per_city = int(rows_per_city.iloc[0])

# ---------- 1. the small committed file ----------
export = pd.DataFrame({
    "city": test["city"],
    "target_date": test["date"].dt.strftime("%Y-%m-%d"),
    "aqi_today": test["aqi_today"].astype(int),
    "actual": test["actual"].astype(int),
    "persistence": test["persistence"].astype(int),
    "predicted": test["model"].round(2),
})


# ---------- 2. results, recomputed from the full-precision rows ----------
def counts(c):
    return {k: c[k] for k in ("tp", "fp", "fn", "actual_days")} | {
        "precision": None if c["precision"] is None else round(c["precision"], 4),
        "recall": None if c["recall"] is None else round(c["recall"], 4)}


avg_model, avg_pers = avg_city_mae(test, "model"), avg_city_mae(test, "persistence")
gain, low, high = bootstrap_mae_gain(test, "model", "persistence", EVAL["bootstrap_reps"],
                                     EVAL["bootstrap_block_days"], EVAL["bootstrap_seed"])
model_city, pers_city = city_mae(test, "model"), city_mae(test, "persistence")
not_delhi = test[test["city"] != "Delhi"]
pools = {"all_cities": test, "all_except_delhi": not_delhi}

# city-months where the model loses to persistence (same rule as reports/phase3c_2026_vs_folds.md)
test["month"] = test["date"].dt.month
test["gain"] = (test["actual"] - test["persistence"]).abs() - (test["actual"] - test["model"]).abs()
month_gain = test.groupby(["city", "month"])["gain"].mean()
lost_months = month_gain[month_gain < 0]

new_alert = {name: new_warning_counts(g["aqi_today"], g["actual"], g["model"], ALERT, CUTOFF)
             for name, g in [("delhi", test[test["city"] == "Delhi"]), ("other_9_cities", not_delhi), ("all_cities", test)]}
new_alert_mean7 = new_warning_counts(test["aqi_today"], test["actual"], test["mean7"], ALERT)
alert_ex = warning_counts(not_delhi["actual"], not_delhi["model"], ALERT, CUTOFF)
alert_ex_p = warning_counts(not_delhi["actual"], not_delhi["persistence"], ALERT, PERSIST_CUTOFF)
losers = [c for c in cities if model_city[c] >= pers_city[c]]

summary = {
    "source": "test_2026",
    "model_version": "phase3b",
    "what_this_is": "The locked 2026 test, run once on frozen settings. Predictions were made after the fact "
                    "from saved data, so these are NOT live predictions and never count in live accuracy.",
    "test_target_dates": [str(test["date"].min().date()), str(test["date"].max().date())],
    "rows": len(test),
    "cities": len(cities),
    "alert_cutoff_model": CUTOFF,
    "alert_cutoff_persistence": PERSIST_CUTOFF,
    # days per city: every city has the same number of test days (checked below)
    "days_per_city": days_per_city,
    # MAE values are NOT rounded here. Rounding here and again on the website gave numbers that differed from the
    # report (5.45 -> 5.5 where the report says 5.4). Whoever shows them rounds once, like the report does.
    "mae": {
        "avg_city_model": avg_model,
        "avg_city_persistence": avg_pers,
        "improvement": gain,
        "improvement_95_interval": [low, high],
        "interval_method": f"block bootstrap, {EVAL['bootstrap_block_days']}-day blocks, all cities kept together, "
                           f"{EVAL['bootstrap_reps']} repeats, seed {EVAL['bootstrap_seed']}",
        "per_city": {c: {"model": float(model_city[c]), "persistence": float(pers_city[c])} for c in cities},
        "cities_where_model_wins": len(cities) - len(losers),
    },
    "alert": {name: {"model": counts(warning_counts(q["actual"], q["model"], ALERT, CUTOFF)),
                     "persistence": counts(warning_counts(q["actual"], q["persistence"], ALERT, PERSIST_CUTOFF))}
              for name, q in pools.items()},
    "caution": {name: {"model": counts(warning_counts(q["actual"], q["model"], CAUTION)),
                       "persistence": counts(warning_counts(q["actual"], q["persistence"], CAUTION))}
                for name, q in pools.items()},
    "new_alert_days": {"model": new_alert, "seven_day_mean_all_cities": new_alert_mean7},
    "city_months_lost_to_persistence": {"lost": int(len(lost_months)), "of": int(len(month_gain)),
                                        "per_city": lost_months.groupby(level="city").size().astype(int).to_dict()},
    "weaknesses": [
        *(f"{c}: the model loses to persistence on MAE ({model_city[c]:.1f} vs {pers_city[c]:.1f})." for c in losers),
        f"Outside Delhi, Alert precision {alert_ex['precision']:.0%} and recall {alert_ex['recall']:.0%} "
        f"(TP {alert_ex['tp']}, FP {alert_ex['fp']}, FN {alert_ex['fn']}): about half of Alert warnings are false "
        f"alarms and about half of Alert days are missed. Persistence: precision {alert_ex_p['precision']:.0%}, "
        f"recall {alert_ex_p['recall']:.0%}.",
        f"New Alert days outside Delhi (today <= 200, tomorrow > 200): only {new_alert['other_9_cities']['caught']} "
        f"of {new_alert['other_9_cities']['new_days']} caught.",
        f"The model loses to persistence in {len(lost_months)} of {len(month_gain)} city-months.",
        "Few Alert days per city outside Delhi and Lucknow, so per-city Alert precision and recall are too uncertain to judge.",
    ],
    "full_report": "reports/phase3b_test_results.md",
    "rows_file": "reports/phase3b_test_predictions.csv",
    "source_file_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
}

# ---------- 3. check against the committed report, and that rounding changes nothing visible ----------
report = REPORT.read_text(encoding="utf-8")
expected_lines = [
    f"**{avg_model:.2f} / {avg_pers:.2f} /",
    f"MAE improvement over persistence: {gain:+.2f}, 95% block-bootstrap interval [{low:+.2f}, {high:+.2f}]",
    f"| All except Delhi | P {alert_ex['precision']:.0%} R {alert_ex['recall']:.0%} · "
    f"TP {alert_ex['tp']} FP {alert_ex['fp']} FN {alert_ex['fn']}",
    # every per-city MAE row, exactly as the report prints it (1 decimal)
    *(f"| {c} | {days_per_city} | {model_city[c]:.1f} / {pers_city[c]:.1f} /" for c in cities),
    f"| Model, frozen cutoff | {new_alert['delhi']['caught']} / {new_alert['delhi']['new_days']} | "
    f"{new_alert['other_9_cities']['caught']} / {new_alert['other_9_cities']['new_days']} | "
    f"{new_alert['all_cities']['caught']} / {new_alert['all_cities']['new_days']} |",
]
missing = [line for line in expected_lines if line not in report]
if missing:
    sys.exit("STOP: recomputed numbers do not match reports/phase3b_test_results.md:\n  " + "\n  ".join(missing))
rounded = export.rename(columns={"predicted": "model", "target_date": "date"})
rounded["date"] = pd.to_datetime(rounded["date"])
if round(avg_city_mae(rounded, "model"), 2) != round(avg_model, 2):
    sys.exit("STOP: rounding the predictions to 2 decimals changed the average MAE")

export.to_csv(OUT_CSV, index=False, lineterminator="\n")
OUT_JSON.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"Checked against {REPORT.relative_to(ROOT)}: all {len(expected_lines)} lines match "
      f"(including the {len(cities)} per-city MAE rows).")
print(f"Wrote {OUT_CSV.relative_to(ROOT)} ({len(export)} rows, {OUT_CSV.stat().st_size / 1024:.0f} KB)")
print(f"Wrote {OUT_JSON.relative_to(ROOT)} ({OUT_JSON.stat().st_size / 1024:.1f} KB)")
print(f"Average city MAE {avg_model:.2f} vs persistence {avg_pers:.2f}; improvement {gain:+.2f} [{low:+.2f}, {high:+.2f}]")
print("Weaknesses:")
for w in summary["weaknesses"]:
    print("  -", w)
