"""Phase 4A step 1: do live forecast features match the training features?

  .\\.venv\\Scripts\\python.exe scripts\\check_weather_lead.py

Finding from scripts/live_check.py (run 2026-12-23 at 18:52 and 18:56 IST): at prediction time the
Previous Runs API has true `_previous_day1` values for the window up to T 10:00; for T 11:00 and 12:00 it
returns the LATEST forecast instead (all 5 variables equal the latest forecast, in all 10 cities).

This script measures what that does, on the 2026 rows (the model never trained on them):
  A. The API still returns the same `_previous_day1` values as the stored training files (last 30 days).
  B. Replace the last k hours of each T window (k = 2, 4, 6) with the latest forecast for those hours, rebuild
     the features, and compare the frozen model's predictions with the training-style features.
     For past hours the "latest forecast" is the newest run before that hour, which is a SHORTER lead than
     what the live job sees (about 18-24 h), so this is an upper bound on the difference.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from kalkihawa import config, http_client  # noqa: E402
from kalkihawa.final_model import frozen_rows, load_model_version  # noqa: E402
from kalkihawa.frozen import load_frozen  # noqa: E402
from kalkihawa.metrics import mae  # noqa: E402
from kalkihawa.weather_data import build_daily_weather, weather_file  # noqa: E402

V = config.WEATHER_VARIABLES
frozen = load_frozen()
cities = frozen["cities"]
CUTOFF = frozen["warnings"]["alert_cutoff_model"]
lines = []


def say(text=""):
    print(text)
    lines.append(text)


def fetch(city, start, end, suffix):
    params = {"latitude": city["latitude"], "longitude": city["longitude"], "timezone": config.TIMEZONE,
              "hourly": ",".join(v + suffix for v in V), "start_date": start, "end_date": end}
    raw = pd.DataFrame(http_client.get(config.OPEN_METEO_URL, params=params, timeout=120).json()["hourly"])
    raw["time"] = pd.to_datetime(raw["time"])
    return raw.rename(columns={v + suffix: v for v in V})


def weather_columns(now, before):
    """Same formulas as features.weather_features, with separate tables for the T window and the D window."""
    out = pd.DataFrame(index=now.index)
    out["temp_mean"], out["humidity_mean"] = now["temp_mean"], now["humidity_mean"]
    out["wind_speed_mean"] = now["wind_speed_mean"]
    out["wind_dir_sin"] = np.sin(np.deg2rad(now["wind_dir_mean"]))
    out["wind_dir_cos"] = np.cos(np.deg2rad(now["wind_dir_mean"]))
    out["precip_total"] = now["precip_total"]
    for name in ["temp", "humidity", "wind_speed"]:
        out[f"{name}_change"] = now[f"{name}_mean"] - before[f"{name}_mean"]
    out["precip_change"] = now["precip_total"] - before["precip_total"]
    return out


say("# Phase 4A: live forecast features vs training features")
say("- Live check on 2026-12-23 at 18:52 and 18:56 IST: in all 10 cities, `_previous_day1` = latest forecast from "
    "T 11:00 onwards, so 19 of the 21 window hours were true 1-day-lead values and 2 (T 11:00, 12:00) were not.")
say()

# ---------------- A. archive is stable ----------------
say("## A. Does the API still return the stored training values? (`_previous_day1`, 2026-11-23 → 2026-12-22)")
say("| City | Hours compared | Identical |")
say("|---|---:|---:|")
for city in cities:
    stored = pd.read_csv(weather_file(city), parse_dates=["time"])
    fresh = fetch(city, "2026-11-23", "2026-12-22", config.WEATHER_LEAD)
    both = stored.merge(fresh, on="time", suffixes=("_s", "_f"))
    same = np.isclose(both[[v + "_s" for v in V]].to_numpy(), both[[v + "_f" for v in V]].to_numpy(),
                      equal_nan=True).all(axis=1)
    say(f"| {city['name']} | {len(both)} | {int(same.sum())} |")
say()

# ---------------- B. effect of late hours ----------------
data = frozen_rows(frozen)
test = data[data["date"] >= pd.Timestamp(frozen["test_target_dates"][0])].reset_index(drop=True)
models = load_model_version("phase3b")
test["pred_training_style"] = models.predict(test)
dates = pd.DatetimeIndex(sorted(test["date"].unique()))

latest = {c["name"]: fetch(c, "2025-12-29", "2026-12-23", "") for c in cities}
stored = {c["name"]: pd.read_csv(weather_file(c), parse_dates=["time"]) for c in cities}

# check: our formulas rebuild the training features exactly
check = []
for c in cities:
    h = stored[c["name"]]
    now = build_daily_weather(h, dates).set_index("date")
    before = build_daily_weather(h, dates - pd.Timedelta(days=1)).set_index("date")
    before.index = now.index
    check.append(weather_columns(now, before).assign(city=c["name"]).reset_index())
check = test[["city", "date"]].merge(pd.concat(check), on=["city", "date"])
wcols = [c for c in check.columns if c not in ("city", "date")]
assert np.allclose(check[wcols].to_numpy(), test[wcols].to_numpy(), equal_nan=True), "rebuild differs from training"

say("## B. Model predictions if the last k hours of tomorrow's window come from the latest forecast (2026 rows)")
say(f"- {len(test)} rows. Training-style features = all 21 hours from `_previous_day1` (what the model was tested on).")
say("- Live-style = the last k hours (up to T 12:00) replaced with the latest forecast. Upper bound (see top of script).")
say()
say("| k hours replaced | Rows changed | Prediction diff median | 95th pct | max | MAE training-style | MAE live-style "
    f"| Alert flips (> {CUTOFF}) | Caution flips (> 100) |")
say("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
feature_diffs = {}
for k in [2, 4, 6]:
    late_hours = list(range(12 - k + 1, 13))
    parts = []
    for c in cities:
        h = stored[c["name"]].set_index("time")
        lt = latest[c["name"]].set_index("time")
        mod = h.copy()
        rows = mod.index[(mod.index.hour.isin(late_hours)) & mod.index.isin(lt.index)]
        mod.loc[rows, V] = lt.loc[rows, V].to_numpy()
        now = build_daily_weather(mod.reset_index(), dates).set_index("date")
        before = build_daily_weather(h.reset_index(), dates - pd.Timedelta(days=1)).set_index("date")
        before.index = now.index
        parts.append(weather_columns(now, before).assign(city=c["name"]).reset_index())
    live = test.drop(columns=wcols).merge(pd.concat(parts), on=["city", "date"])
    assert np.array_equal(live[["city", "date"]].to_numpy(), test[["city", "date"]].to_numpy())
    pred = models.predict(live)
    diff = np.abs(pred - test["pred_training_style"].to_numpy())
    alert_flips = int(((pred > CUTOFF) != (test["pred_training_style"] > CUTOFF)).sum())
    caution_flips = int(((pred > 100) != (test["pred_training_style"] > 100)).sum())
    say(f"| {k} (T {late_hours[0]:02d}:00–12:00) | {int((diff > 1e-9).sum())} | {np.median(diff):.2f} | "
        f"{np.percentile(diff, 95):.2f} | {diff.max():.2f} | {mae(test['actual'], test['pred_training_style']):.2f} | "
        f"{mae(test['actual'], pred):.2f} | {alert_flips} | {caution_flips} |")
    feature_diffs[k] = (live[wcols] - test[wcols]).abs()
say()
say("### Size of the feature differences for k = 2 (median / 95th pct / max)")
say("| Feature | median | 95th pct | max |")
say("|---|---:|---:|---:|")
for col in wcols:
    d = feature_diffs[2][col].dropna()
    say(f"| {col} | {d.median():.3f} | {d.quantile(0.95):.3f} | {d.max():.3f} |")

out = config.REPORTS_DIR / "phase4a_weather_lead.md"
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"\nSaved reports/{out.name}")
