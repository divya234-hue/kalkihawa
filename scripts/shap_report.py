"""Phase 3C: SHAP explanations of the frozen model, averaged over its 10 models.

  .\\.venv\\Scripts\\python.exe scripts\\shap_report.py

Needs models/phase3b/ (scripts/save_final_models.py). Explains the 2026 test rows.
The model predicts the CHANGE from today, so every SHAP value says how much a feature
pushes tomorrow's AQI up or down compared with today. These are the model's reasons, not proven causes.

Example days are chosen by a fixed rule, not by hand: outside Delhi, the FIRST target date
(ties: city name A-Z) that is
  - a correct Alert:  actual > 200 and predicted > frozen cutoff
  - a missed Alert:   actual > 200 and predicted <= frozen cutoff
  - a false alarm:    actual <= 200 and predicted > frozen cutoff
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import xgboost as xgb  # noqa: E402

from kalkihawa import config  # noqa: E402
from kalkihawa.final_model import SavedModels, frozen_rows  # noqa: E402
from kalkihawa.frozen import load_frozen  # noqa: E402

MODEL_DIR = config.ROOT / "models" / "phase3b"
frozen = load_frozen()
CUTOFF, ALERT = frozen["warnings"]["alert_cutoff_model"], frozen["warnings"]["levels"]["Alert"]

# Readable names. Pairs that only make sense together are added up (SHAP values add up).
GROUPS = {
    "aqi_today": "Today's AQI", "aqi_lag1": "AQI 1 day before today", "aqi_lag2": "AQI 2 days before today",
    "aqi_lag6": "AQI 6 days before today", "aqi_mean7": "Mean AQI of the last 7 days",
    "aqi_max7": "Highest AQI of the last 7 days", "aqi_change1": "Change in AQI since yesterday",
    "temp_mean": "Forecast temperature", "humidity_mean": "Forecast humidity",
    "wind_speed_mean": "Forecast wind speed", "precip_total": "Forecast rain",
    "temp_change": "Change in forecast temperature", "humidity_change": "Change in forecast humidity",
    "wind_speed_change": "Change in forecast wind speed", "precip_change": "Change in forecast rain",
    "wind_dir_sin": "Forecast wind direction", "wind_dir_cos": "Forecast wind direction",
    "doy_sin": "Time of year", "doy_cos": "Time of year",
}
UNITS = {"temp_mean": "°C", "humidity_mean": "%", "wind_speed_mean": "km/h", "precip_total": "mm",
         "temp_change": "°C", "humidity_change": "points", "wind_speed_change": "km/h", "precip_change": "mm"}

saved = SavedModels(MODEL_DIR)
data = frozen_rows(frozen)
test = data[data["date"] >= pd.Timestamp(frozen["test_target_dates"][0])].reset_index(drop=True)
test["model"] = saved.predict(test)
stored = pd.read_csv(config.PROCESSED_DIR / "phase3b_test_predictions.csv", parse_dates=["date"])
assert np.array_equal(stored[["city", "date"]].to_numpy(), test[["city", "date"]].to_numpy())
assert np.abs(stored["model"].to_numpy() - test["model"].to_numpy()).max() < 1e-9

base, values = saved.shap_values(test)
order = saved.meta["feature_order"]
change = saved.predicted_change_per_model(test).mean(axis=0)

lines = []


def say(text=""):
    print(text)
    lines.append(text)


say("# Phase 3C: the model's reasons (SHAP, mean over the 10 frozen models)")
say(f"- Rows explained: the {len(test)} test rows of 2026 ({test.date.min().date()} → {test.date.max().date()}).")
say("- The model predicts the change from today. A SHAP value of +8 means this feature pushes tomorrow's AQI "
    "8 points up compared with today, in the model's view.")
say("- These are **the model's reasons**: how it uses the inputs. They are not proven causes of pollution.")
say()
say("## Checks")
gap = np.abs(base + values.sum(axis=1) - change).max()
say(f"- Base value + sum of SHAP values = mean predicted change of the 10 models: max |difference| {gap:.6f} AQI")
contribs = np.mean([b.predict(xgb.DMatrix(saved.matrix(test)), pred_contribs=True) for b in saved.boosters], axis=0)
say(f"- Same values from XGBoost's own TreeSHAP (pred_contribs): max |difference| {np.abs(contribs[:, :-1] - values).max():.6f}")
pred_from_shap = test["aqi_today"].to_numpy() + base + values.sum(axis=1)
say(f"- Today's AQI + base value + SHAP values = predicted AQI: max |difference| "
    f"{np.abs(pred_from_shap - test['model'].to_numpy()).max():.6f} (no prediction was clipped)")
say(f"- Base value (the model's average predicted change): {base:+.2f} AQI")
say()

# group columns by readable name
frame = pd.DataFrame(values, columns=order)
grouped = pd.DataFrame({"City": frame[[c for c in order if c.startswith("city=")]].sum(axis=1)})
for col, name in GROUPS.items():
    grouped[name] = grouped.get(name, 0) + frame[col]
assert np.abs(grouped.sum(axis=1) - frame.sum(axis=1)).max() < 1e-6

say("## 1. Overall: which inputs move the predicted change most (2026 rows)")
say("Mean |SHAP| = average size of the push, up or down. Share = part of all pushes.")
say("| Rank | Input | Mean \\|SHAP\\| (AQI) | Share | Mean SHAP on Alert days (actual > 200) |")
say("|---:|---|---:|---:|---:|")
size = grouped.abs().mean().sort_values(ascending=False)
on_alert = grouped[test["actual"].to_numpy() > ALERT].mean()
for rank, (name, value) in enumerate(size.items(), 1):
    say(f"| {rank} | {name} | {value:.2f} | {value / size.sum():.0%} | {on_alert[name]:+.2f} |")
say()
say("### Top 5 per single model (to show the ranking is not one seed's quirk)")
per_model = []
x = saved.matrix(test)
for seed, booster in zip(saved.seeds, saved.boosters):
    c = pd.DataFrame(booster.predict(xgb.DMatrix(x), pred_contribs=True)[:, :-1], columns=order)
    g = pd.DataFrame({"City": c[[k for k in order if k.startswith("city=")]].sum(axis=1)})
    for col, name in GROUPS.items():
        g[name] = g.get(name, 0) + c[col]
    per_model.append((seed, list(g.abs().mean().sort_values(ascending=False).index[:5])))
for seed, top in per_model:
    say(f"- seed {seed}: " + ", ".join(top))
say()


def raw_value(row, name):
    """The input's value as people read it."""
    cols = [c for c, n in GROUPS.items() if n == name]
    if name == "City":
        return row["city"]
    if name == "Time of year":
        return row["date"].strftime("%d %b")
    if name == "Forecast wind direction":
        deg = np.rad2deg(np.arctan2(row["wind_dir_sin"], row["wind_dir_cos"])) % 360
        return "missing" if np.isnan(deg) else f"from {deg:.0f}°"
    v = row[cols[0]]
    if pd.isna(v):
        return "missing (filled with training median)"
    return f"{v:.1f} {UNITS.get(cols[0], '')}".strip()


def example(title, rule, mask):
    rows = test[mask & (test["city"] != "Delhi")].sort_values(["date", "city"])
    say(f"### {title}")
    say(f"Rule: {rule}. Outside Delhi, first target date (ties: city A–Z). Matching days in 2026: {len(rows)}.")
    if rows.empty:
        say("No such day.")
        return
    i = rows.index[0]
    row = test.loc[i]
    shap_row = grouped.loc[i].sort_values(key=np.abs, ascending=False)
    made = (row["date"] - pd.Timedelta(days=1)).date()
    say(f"**{row['city']}, target date {row['date'].date()}** (predicted at 18:00 IST on {made}). "
        f"Today's AQI {row['aqi_today']:.0f} → predicted {row['model']:.0f} → actual {row['actual']:.0f}.")
    say()
    say("| Input | Value | SHAP | The model's reason |")
    say("|---|---|---:|---|")
    for name, v in shap_row.items():
        if abs(v) < 0.5:
            continue
        direction = "pushes AQI **up**" if v > 0 else "pushes AQI **down**"
        say(f"| {name} | {raw_value(row, name)} | {v:+.1f} | {direction} by {abs(v):.1f} compared with today |")
    small = shap_row[shap_row.abs() < 0.5]
    say(f"| {len(small)} other inputs | | {small.sum():+.1f} | each under 0.5 |")
    say()
    say(f"Today {row['aqi_today']:.0f} + base {base:+.1f} + SHAP total {shap_row.sum():+.1f} = **{row['model']:.1f}** predicted.")
    top3 = [n for n in shap_row.index][:3]
    say("Top 3 reasons as the page would show them: " + "; ".join(
        f"{n} ({raw_value(row, n)}) {'pushes AQI up' if shap_row[n] > 0 else 'pushes AQI down'} by {abs(shap_row[n]):.0f}"
        for n in top3) + ".")
    say()


say("## 2. Three example days (2026, fixed rule)")
actual_alert, warned = test["actual"] > ALERT, test["model"] > CUTOFF
example("Correct Alert", f"actual > {ALERT} and predicted > {CUTOFF}", actual_alert & warned)
example("Missed Alert", f"actual > {ALERT} and predicted ≤ {CUTOFF}", actual_alert & ~warned)
example("False alarm", f"actual ≤ {ALERT} and predicted > {CUTOFF}", ~actual_alert & warned)

out = config.REPORTS_DIR / "phase3c_shap.md"
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"\nSaved reports/{out.name}")
