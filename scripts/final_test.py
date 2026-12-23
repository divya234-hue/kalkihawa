"""Phase 3B: the ONE-TIME test on 2026, using only config/frozen_phase3b.json.

  Dry run (safe, never touches 2026):  .\\.venv\\Scripts\\python.exe scripts\\final_test.py --dry-run
      Re-trains the frozen setup on target dates up to 2025-09-30 and scores Fold 4 (Oct-Dec 2025)
      with the same evaluation code, then checks the predictions equal the 10-seed Fold 4 predictions.
  Real test (run once, after committing): .\\.venv\\Scripts\\python.exe scripts\\final_test.py
      Refuses if: package versions or input data differ from the frozen file, the code's features/
      cities/timing differ from the frozen file, the frozen file is not committed unchanged in git,
      or the test has already run (reports/phase3b_test_run.json exists). A re-run needs
      --override-rerun "<reason>", which is recorded.
"""
import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from kalkihawa import config  # noqa: E402
from kalkihawa.baselines import all_city_baselines  # noqa: E402
from kalkihawa.evaluation import avg_city_mae, bootstrap_mae_gain, city_mae  # noqa: E402
from kalkihawa.features import AQI_FEATURES, SEASON_FEATURES, WEATHER_FEATURES, build_feature_table  # noqa: E402
from kalkihawa.frozen import (  # noqa: E402
    FROZEN_FILE, FrozenMismatchError, check_matches, check_not_run, load_frozen, relative, sha256, write_lock,
)
from kalkihawa.metrics import mae, new_warning_counts, rmse, warning_counts  # noqa: E402
from kalkihawa.models import ENSEMBLE_SEEDS, XGB_FIXED, fit_predict  # noqa: E402
from kalkihawa.weather_data import weather_file  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("--dry-run", action="store_true", help="score Fold 4 of 2025 instead of the test set")
parser.add_argument("--override-rerun", metavar="REASON", help="re-run although the test already ran")
args = parser.parse_args()

# ---------------- 1. Everything must match the frozen file ----------------
frozen = load_frozen()
check_matches(frozen)  # packages and input-file hashes
code_now = {
    "features": {"aqi": AQI_FEATURES, "weather": WEATHER_FEATURES, "season": SEASON_FEATURES},
    "cities": config.load_cities(),
    "timing": [config.PREDICTION_HOUR_IST, config.WEATHER_WINDOW_START_HOUR, config.WEATHER_WINDOW_END_HOUR,
               config.WEATHER_VARIABLES, config.WEATHER_LEAD],
    "model": [XGB_FIXED, ENSEMBLE_SEEDS], "levels": config.WARNING_LEVELS,
}
frozen_view = {
    "features": {k: frozen["features"][k] for k in ["aqi", "weather", "season"]},
    "cities": frozen["cities"],
    "timing": [frozen["timing"]["prediction_hour_ist"], frozen["timing"]["weather_window"]["start_hour_on_D"],
               frozen["timing"]["weather_window"]["end_hour_on_T"], frozen["timing"]["weather_variables"],
               frozen["timing"]["weather_lead"]],
    "model": [frozen["model"]["fixed_params"], frozen["model"]["seeds"]], "levels": frozen["warnings"]["levels"],
}
drift = [k for k in code_now if code_now[k] != frozen_view[k]]
if drift:
    raise FrozenMismatchError(f"Code differs from the frozen config in: {drift}")

model_config = {k: frozen["model"][k] for k in ["model", "target", "scope", "weather"]}
params = frozen["model"]["params"]
SEEDS = frozen["model"]["seeds"]  # final model = mean of one model per seed
CUTOFF = frozen["warnings"]["alert_cutoff_model"]
PERSIST_CUTOFF = frozen["warnings"]["alert_cutoff_persistence"]
ALERT, CAUTION = frozen["warnings"]["levels"]["Alert"], frozen["warnings"]["levels"]["Caution"]
MIN_DAYS = frozen["warnings"]["min_warning_days_per_city"]
train_start, train_end = frozen["training_target_dates"]
test_start, test_end = frozen["test_target_dates"]

if args.dry_run:
    train_end, eval_start, eval_end = "2025-09-30", "2025-10-01", "2025-12-31"
    out_file = config.REPORTS_DIR / "phase3b_dry_run_fold4.md"
    print("DRY RUN: training to 2025-09-30, scoring Fold 4 (2025-10-01 .. 2025-12-31). 2026 is not read.")
else:
    eval_start, eval_end = test_start, test_end
    out_file = config.REPORTS_DIR / "phase3b_test_results.md"
    # the frozen file must be committed and unchanged, so the test is provably run on the frozen version
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", relative(FROZEN_FILE)], capture_output=True)
    changed = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", relative(FROZEN_FILE), "src", "scripts", "config"],
                             capture_output=True)
    if tracked.returncode != 0 or changed.returncode != 0:
        sys.exit("Refusing: commit config/frozen_phase3b.json (and src/, scripts/, config/) first, with no changes since.")
    check_not_run(override_reason=args.override_rerun)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    run = write_lock(sha256(FROZEN_FILE), commit, args.override_rerun)  # recorded BEFORE touching 2026
    print(f"Test run recorded in reports/phase3b_test_run.json at {run['started']} (commit {commit[:10]})")

# ---------------- 2. Rows (Phase 2 rule) and features ----------------
cities = [c["name"] for c in frozen["cities"]]
overlap = pd.read_csv(config.PROCESSED_DIR / "all_cities.csv", parse_dates=["date"])
history = pd.read_csv(config.PROCESSED_DIR / "aqi_all_cities_full_history.csv", parse_dates=["date"])
last_date = pd.Timestamp(eval_end)
history_known = history[history["date"] <= last_date][["city", "date", "aqi"]]  # dry run: nothing from 2026
base = all_city_baselines(history_known)
rows = overlap[["city", "date", "usable"]].merge(base, on=["city", "date"], how="left")
rows = rows[rows["usable"] & rows["persistence"].notna() & rows["mean7"].notna()
            & (rows["date"] >= pd.Timestamp(train_start)) & (rows["date"] <= last_date)]
hourly = {c["name"]: pd.read_csv(weather_file(c), parse_dates=["time"]) for c in frozen["cities"]}
features = build_feature_table(history_known, hourly, pd.date_range(train_start, last_date, freq="D"))
data = rows[["city", "date", "persistence", "mean7"]].merge(features, on=["city", "date"], how="left")
assert (data["persistence"] == data["aqi_today"]).all()

train = data[data["date"] <= pd.Timestamp(train_end)]
test = data[(data["date"] >= pd.Timestamp(eval_start)) & (data["date"] <= pd.Timestamp(eval_end))].copy()
print(f"Training rows: {len(train)} ({train['date'].min().date()} -> {train['date'].max().date()}); "
      f"scored rows: {len(test)} ({test['date'].min().date()} -> {test['date'].max().date()})")
test["model"] = fit_predict(train, test, model_config, params, allow_test_predictions=not args.dry_run, seeds=SEEDS)

# ---------------- 3. Results ----------------
lines = []


def say(text=""):
    print(text)
    lines.append(text)


def pct(x):
    return "n/a" if x is None else f"{x:.0%}"


def cell(c, judge=False):
    raw = f"TP {c['tp']} FP {c['fp']} FN {c['fn']}"
    if judge and c["actual_days"] < MIN_DAYS:
        return f"too few ({c['actual_days']} d) · {raw}"
    return f"P {pct(c['precision'])} R {pct(c['recall'])} · {raw}"


title = "DRY RUN on Fold 4 (2025-10-01..2025-12-31), not the test" if args.dry_run else "Final 2026 test"
say(f"# Phase 3B: {title}")
say(f"- Frozen config: {relative(FROZEN_FILE)} (sha256 {sha256(FROZEN_FILE)[:16]}...)")
say(f"- Setup: {frozen['model']['setup']} {params}, mean of {len(SEEDS)} models (seeds {SEEDS[0]}..{SEEDS[-1]}); "
    f"Alert cutoff model {CUTOFF}, persistence {PERSIST_CUTOFF}")
if args.override_rerun:
    say(f"- **RE-RUN** with override reason: {args.override_rerun}")
say(f"- Rows: {len(test)} ({len(cities)} cities); training rows: {len(train)}")
say()
say("## MAE / RMSE per city: model / persistence / 7-day mean")
say("| City | Rows | MAE | RMSE |")
say("|---|---:|---|---|")
for city in cities:
    g = test[test["city"] == city]
    say(f"| {city} | {len(g)} | " + " / ".join(f"{mae(g['actual'], g[c]):.1f}" for c in ["model", "persistence", "mean7"])
        + " | " + " / ".join(f"{rmse(g['actual'], g[c]):.1f}" for c in ["model", "persistence", "mean7"]) + " |")
avg = {c: avg_city_mae(test, c) for c in ["model", "persistence", "mean7"]}
say(f"| **Average across cities** | {len(test)} | **" + " / ".join(f"{avg[c]:.2f}" for c in avg) + "** | |")
gain, low, high = bootstrap_mae_gain(test, "model", "persistence", frozen["evaluation"]["bootstrap_reps"],
                                     frozen["evaluation"]["bootstrap_block_days"], frozen["evaluation"]["bootstrap_seed"])
say(f"- MAE improvement over persistence: {gain:+.2f}, 95% block-bootstrap interval [{low:+.2f}, {high:+.2f}]")
model_city, pers_city = city_mae(test, "model"), city_mae(test, "persistence")
wins = sum(model_city[c] < pers_city[c] for c in cities)
say(f"- Cities where the model has lower MAE than persistence: {wins}/10; loses in: "
    + (", ".join(f"{c} ({model_city[c]:.1f} vs {pers_city[c]:.1f})" for c in cities if model_city[c] >= pers_city[c]) or "none"))
say()

WHO = [("Model, frozen cutoff", "model", CUTOFF), ("Model, > 200", "model", ALERT),
       ("Persistence, frozen cutoff", "persistence", PERSIST_CUTOFF), ("7-day mean, > 200", "mean7", ALERT)]
say("## Alert (actual AQI > 200), pooled")
say("| Pool | " + " | ".join(w for w, _, _ in WHO) + " |")
say("|---|" + "---|" * len(WHO))
pools = [("All cities", test), ("All except Delhi", test[test["city"] != "Delhi"])]
for pool, q in pools:
    say(f"| {pool} | " + " | ".join(cell(warning_counts(q["actual"], q[col], ALERT, cut)) for _, col, cut in WHO) + " |")
say()
say("## Caution (AQI > 100), pooled, warning when predicted > 100")
say("| Pool | Model | Persistence | 7-day mean |")
say("|---|---|---|---|")
for pool, q in pools:
    say(f"| {pool} | " + " | ".join(cell(warning_counts(q["actual"], q[c], CAUTION)) for c in ["model", "persistence", "mean7"]) + " |")
say()
say(f"## Alert per city (P/R only with >= {MIN_DAYS} actual Alert days)")
say("| City | " + " | ".join(w for w, _, _ in WHO) + " |")
say("|---|" + "---|" * len(WHO))
for city in cities:
    q = test[test["city"] == city]
    say(f"| {city} | " + " | ".join(cell(warning_counts(q["actual"], q[col], ALERT, cut), judge=True) for _, col, cut in WHO) + " |")
say()
say("## New Alert days (today <= 200, tomorrow > 200): caught / total")
say("| Who | Delhi | Other 9 cities | All cities |")
say("|---|---:|---:|---:|")
groups = [test[test["city"] == "Delhi"], test[test["city"] != "Delhi"], test]
for who, col, cut in WHO:
    say(f"| {who} | " + " | ".join(
        "{caught} / {new_days}".format(**new_warning_counts(g["aqi_today"], g["actual"], g[col], ALERT, cut)) for g in groups) + " |")
say()

# ---------------- 4. Frozen criteria ----------------
ex = test[test["city"] != "Delhi"]
model_alert = warning_counts(ex["actual"], ex["model"], ALERT, CUTOFF)
pers_alert = warning_counts(ex["actual"], ex["persistence"], ALERT, PERSIST_CUTOFF)
new_model = new_warning_counts(test["aqi_today"], test["actual"], test["model"], ALERT, CUTOFF)
new_mean7 = new_warning_counts(test["aqi_today"], test["actual"], test["mean7"], ALERT)


def at_least(a, b):
    return a is not None and b is not None and a >= b


verdicts = {
    "a": avg["model"] < avg["persistence"] and low > 0,
    "b": wins >= 7,
    "c": at_least(model_alert["precision"], pers_alert["precision"]) and at_least(model_alert["recall"], pers_alert["recall"]),
    "d": new_model["caught"] > new_mean7["caught"],
}
results = {
    "a": f"model {avg['model']:.2f} vs persistence {avg['persistence']:.2f}; improvement {gain:+.2f} [{low:+.2f}, {high:+.2f}]",
    "b": f"{wins}/10 cities",
    "c": f"model {cell(model_alert)} vs persistence {cell(pers_alert)}",
    "d": f"model {new_model['caught']} vs 7-day mean {new_mean7['caught']} (of {new_model['new_days']})",
}
say("## Frozen test criteria")
say("| # | Criterion | Result | Verdict |")
say("|---|---|---|---|")
for key in "abcd":
    say(f"| {key} | {frozen['criteria'][key]} | {results[key]} | {'**PASS**' if verdicts[key] else '**FAIL**'} |")

if args.dry_run:  # the frozen pipeline must reproduce Phase 3A's Fold 4 predictions exactly
    oof = pd.read_csv(config.PROCESSED_DIR / "phase3b_seed_oof.csv", parse_dates=["date"])
    merged = test.merge(oof[["city", "date", "ensemble"]], on=["city", "date"])
    diff = np.abs(merged["model"] - merged["ensemble"]).max()
    say(f"\nDry-run check: {len(merged)} rows compared with the 10-seed out-of-fold Fold 4 predictions "
        f"(scripts/seed_study.py), max difference {diff:.6f}")
out_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"\nSaved {relative(out_file)}")
