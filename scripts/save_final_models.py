"""Phase 3C step 1: save the 10 frozen models and prove the saved copies predict the same.

  .\\.venv\\Scripts\\python.exe scripts\\save_final_models.py

Uses only config/frozen_phase3b.json. Trains the 10 frozen models on target dates up to 2025-12-31,
saves them to models/phase3b/ in XGBoost's native format, loads them back, and checks:
  1. reloaded models = the in-memory models, on every training and 2026 row
  2. reloaded models = models.fit_predict (the code path final_test.py used), on every 2026 row
  3. the 2026 predictions reproduce the numbers in the committed reports/phase3b_test_results.md
It does NOT re-run or change the final test. It saves the 2026 predictions for the analysis scripts.
"""
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from kalkihawa import config  # noqa: E402
from kalkihawa.evaluation import avg_city_mae  # noqa: E402
from kalkihawa.final_model import SavedModels, frozen_rows, save_models, train_models  # noqa: E402
from kalkihawa.frozen import FROZEN_FILE, check_matches, load_frozen, package_versions, sha256  # noqa: E402
from kalkihawa.metrics import mae, new_warning_counts, warning_counts  # noqa: E402
from kalkihawa.models import fit_predict  # noqa: E402

MODEL_DIR = config.ROOT / "models" / "phase3b"
PREDICTIONS_FILE = config.PROCESSED_DIR / "phase3b_test_predictions.csv"

frozen = load_frozen()
check_matches(frozen)  # same packages and same input data as the test
model_config = {k: frozen["model"][k] for k in ["model", "target", "scope", "weather"]}
params, seeds = frozen["model"]["params"], frozen["model"]["seeds"]
cutoff, alert = frozen["warnings"]["alert_cutoff_model"], frozen["warnings"]["levels"]["Alert"]
train_end = pd.Timestamp(frozen["training_target_dates"][1])
test_start = pd.Timestamp(frozen["test_target_dates"][0])

data = frozen_rows(frozen)
train = data[data["date"] <= train_end]
test = data[data["date"] >= test_start].copy()
print(f"Training rows: {len(train)}; 2026 rows: {len(test)}")

# ---- train and save ----
pipes = train_models(train, model_config, params, seeds)
commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
save_models(pipes, seeds, MODEL_DIR, {
    "setup": frozen["model"]["setup"], "params": params, "fixed_params": frozen["model"]["fixed_params"],
    "seeds": seeds, "alert_cutoff": cutoff, "training_target_dates": frozen["training_target_dates"],
    "training_rows": len(train), "frozen_config_sha256": sha256(FROZEN_FILE), "git_commit_when_saved": commit,
    "saved_at": datetime.now().isoformat(timespec="seconds"),
    "package_versions": {**package_versions(), "shap": __import__("shap").__version__},
})
print(f"Saved {len(seeds)} boosters + metadata.json to models/phase3b/:")
for f in sorted(MODEL_DIR.iterdir()):
    print(f"  {f.name:15s} {f.stat().st_size / 1024:8.1f} KB")

# ---- 1. reloaded = in-memory ----
saved = SavedModels(MODEL_DIR)
numeric = saved.numeric
for name, rows in [("training", train), ("2026", test)]:
    in_memory = np.mean([np.clip(p.predict(rows[numeric + ["city"]]) + rows["aqi_today"].to_numpy(), 0, 500)
                         for p in pipes], axis=0)
    reloaded = saved.predict(rows)
    print(f"Check 1 ({name} rows, {len(rows)}): reloaded vs in-memory, max |difference| = "
          f"{np.abs(reloaded - in_memory).max():.10f}")

# ---- 2. reloaded = fit_predict, the code path the final test used ----
test["model"] = saved.predict(test)
via_fit_predict = fit_predict(train, test, model_config, params, allow_test_predictions=True, seeds=seeds)
print(f"Check 2 (2026 rows): reloaded vs fit_predict, max |difference| = "
      f"{np.abs(test['model'].to_numpy() - via_fit_predict).max():.10f}")

# ---- 3. the committed test report is reproduced ----
report = (config.REPORTS_DIR / "phase3b_test_results.md").read_text(encoding="utf-8")
checks = []
for city in [c["name"] for c in frozen["cities"]]:
    saved_mae = re.search(rf"^\| {city} \| \d+ \| ([\d.]+) /", report, re.M).group(1)
    checks.append((f"{city} MAE", saved_mae, f"{mae(test.loc[test.city == city, 'actual'], test.loc[test.city == city, 'model']):.1f}"))
checks.append(("Average city MAE", re.search(r"Average across cities\*\* \| \d+ \| \*\*([\d.]+)", report).group(1),
               f"{avg_city_mae(test, 'model'):.2f}"))
alert_rows = re.findall(r"^\| (All cities|All except Delhi) \| P \d+% R \d+% · (TP \d+ FP \d+ FN \d+)", report, re.M)
for pool, saved_counts in alert_rows[:2]:  # the first two rows are the Alert table, frozen cutoff
    q = test if pool == "All cities" else test[test.city != "Delhi"]
    c = warning_counts(q["actual"], q["model"], alert, cutoff)
    checks.append((f"Alert {pool}", saved_counts, f"TP {c['tp']} FP {c['fp']} FN {c['fn']}"))
saved_new = re.search(r"^\| Model, frozen cutoff \| (\d+ / \d+) \| (\d+ / \d+) \| (\d+ / \d+) \|", report, re.M).groups()
for label, g, saved_value in zip(["Delhi", "other 9", "all"],
                                 [test[test.city == "Delhi"], test[test.city != "Delhi"], test], saved_new):
    n = new_warning_counts(g["aqi_today"], g["actual"], g["model"], alert, cutoff)
    checks.append((f"New Alert days {label}", saved_value, f"{n['caught']} / {n['new_days']}"))
print("\nCheck 3: committed report vs reloaded models")
print(f"  {'Number':26s} {'report':>20s} {'reloaded':>20s}")
for label, a, b in checks:
    print(f"  {label:26s} {a:>20s} {b:>20s}  {'same' if a == b else 'DIFFERENT'}")
assert all(a == b for _, a, b in checks), "reloaded models do not reproduce the committed test report"

clipped = int((np.clip(saved.predicted_change_per_model(test) + test["aqi_today"].to_numpy(), 0, 500)
               != saved.predicted_change_per_model(test) + test["aqi_today"].to_numpy()).sum())
print(f"\nModel outputs clipped to 0..500 on 2026 rows: {clipped} of {len(test) * len(seeds)}")
keep = ["city", "date", "aqi_today", "actual", "persistence", "mean7", "model"]
test[keep].to_csv(PREDICTIONS_FILE, index=False)
print(f"Saved 2026 predictions to data/processed/{PREDICTIONS_FILE.name}")
