"""Phase 3C: compare the 2026 test results with the 2025 fold results (same frozen model, 10-seed mean).

  .\\.venv\\Scripts\\python.exe scripts\\compare_2026_folds.py

Reads the saved predictions only (no training, nothing about the model changes):
  2025 folds: data/processed/phase3b_seed_oof.csv  ("ensemble" = 10-seed out-of-fold prediction)
  2026 test:  data/processed/phase3b_test_predictions.csv  (written by scripts/save_final_models.py)
Facts only: where 2026 is worse it shows the city and month; it does not guess causes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402

from kalkihawa import config  # noqa: E402
from kalkihawa.evaluation import cross_fold_cutoffs  # noqa: E402
from kalkihawa.frozen import load_frozen  # noqa: E402
from kalkihawa.metrics import mae, new_warning_counts, warning_counts  # noqa: E402

frozen = load_frozen()
CUTOFF, PERSIST_CUTOFF = frozen["warnings"]["alert_cutoff_model"], frozen["warnings"]["alert_cutoff_persistence"]
ALERT = frozen["warnings"]["levels"]["Alert"]
CITIES = [c["name"] for c in frozen["cities"]]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

folds = pd.read_csv(config.PROCESSED_DIR / "phase3b_seed_oof.csv", parse_dates=["date"])
folds = folds.rename(columns={"ensemble": "model"})
folds["cutoff"] = folds["fold"].map(cross_fold_cutoffs(folds, "model")[0])  # each fold: chosen on the other folds
test = pd.read_csv(config.PROCESSED_DIR / "phase3b_test_predictions.csv", parse_dates=["date"])
test["cutoff"] = CUTOFF
for df in (folds, test):
    df["month"] = df["date"].dt.month

lines = []


def say(text=""):
    print(text)
    lines.append(text)


def pct(x):
    return "n/a" if x is None else f"{x:.0%}"


def counts(c):
    return f"P {pct(c['precision'])} R {pct(c['recall'])} · TP {c['tp']} FP {c['fp']} FN {c['fn']}"


def alert(df, col="model", cut=None):
    """Alert counts; for the model, each row uses its own cutoff column unless `cut` is given."""
    if col == "model" and cut is None:
        warned = df["model"] > df["cutoff"]
        return warning_counts(df["actual"], warned.astype(float) * 1000, ALERT)  # 1000 > 200 when warned
    return warning_counts(df["actual"], df[col], ALERT, cut)


def gain(df):
    """MAE improvement over persistence (positive = model better)."""
    return mae(df["actual"], df["persistence"]) - mae(df["actual"], df["model"])


say("# Phase 3C: 2026 test vs 2025 folds (frozen 10-seed model)")
say(f"- 2025 folds: {len(folds)} rows ({folds.date.min().date()} → {folds.date.max().date()}), out-of-fold "
    "predictions (each fold trained only on earlier target dates).")
say(f"- 2026 test: {len(test)} rows ({test.date.min().date()} → {test.date.max().date()}), trained on all target dates to 2025-12-31.")
say("- Facts only. Where 2026 is worse, the table shows where (city, month). No causes are claimed.")
say()

# ---------------- MAE per city ----------------
say("## 1. MAE per city: model / persistence, and improvement (persistence − model)")
say("| City | Folds 2025 | Gain 2025 | Test 2026 | Gain 2026 | 2026 worse? |")
say("|---|---|---:|---|---:|---|")
for city in CITIES:
    f, t = folds[folds.city == city], test[test.city == city]
    gf, gt = gain(f), gain(t)
    flag = "**loses to persistence**" if gt < 0 else ("smaller gain" if gt < gf else "")
    say(f"| {city} | {mae(f.actual, f.model):.1f} / {mae(f.actual, f.persistence):.1f} | {gf:+.2f} | "
        f"{mae(t.actual, t.model):.1f} / {mae(t.actual, t.persistence):.1f} | {gt:+.2f} | {flag} |")
avg = {n: (sum(mae(d[d.city == c].actual, d[d.city == c].model) for c in CITIES) / 10,
           sum(mae(d[d.city == c].actual, d[d.city == c].persistence) for c in CITIES) / 10) for n, d in
       [("f", folds), ("t", test)]}
say(f"| **Average** | {avg['f'][0]:.2f} / {avg['f'][1]:.2f} | {avg['f'][1] - avg['f'][0]:+.2f} | "
    f"{avg['t'][0]:.2f} / {avg['t'][1]:.2f} | {avg['t'][1] - avg['t'][0]:+.2f} | |")
say()

say("## 2. Improvement over persistence by city and month (MAE points; negative = model loses)")
say("Each cell: 2025 folds → 2026 test. **Bold** = model loses to persistence in 2026.")
say("| City | " + " | ".join(MONTHS) + " |")
say("|---|" + "---|" * 12)
losing = []
for city in CITIES:
    cells = []
    for m in range(1, 13):
        f = folds[(folds.city == city) & (folds.month == m)]
        t = test[(test.city == city) & (test.month == m)]
        gf = gain(f) if len(f) else None
        gt = gain(t) if len(t) else None
        text = f"{'n/a' if gf is None else f'{gf:+.1f}'} → {'n/a' if gt is None else f'{gt:+.1f}'}"
        if gt is not None and gt < 0:
            text = f"**{text}**"
            losing.append((city, MONTHS[m - 1], gf, gt, len(t)))
        cells.append(text)
    say(f"| {city} | " + " | ".join(cells) + " |")
say()
say(f"City-months where the model loses to persistence in 2026: **{len(losing)} of 120**")
by_city = pd.Series([c for c, *_ in losing]).value_counts()
say("- Per city: " + ", ".join(f"{c} {n}" for c, n in by_city.items()))
fold_losing = sum(1 for c in CITIES for m in range(1, 13)
                  if len(folds[(folds.city == c) & (folds.month == m)])
                  and gain(folds[(folds.city == c) & (folds.month == m)]) < 0)
say(f"- For reference, 2025 folds: {fold_losing} of 120 city-months lost to persistence.")
say()

# ---------------- Alert ----------------
ex_f, ex_t = folds[folds.city != "Delhi"], test[test.city != "Delhi"]
say("## 3. Alert (actual > 200), excluding Delhi")
say("| | Model | Persistence (> 200) |")
say("|---|---|---|")
say(f"| Folds 2025, cutoff chosen on the other folds | {counts(alert(ex_f))} | {counts(alert(ex_f, 'persistence', PERSIST_CUTOFF))} |")
say(f"| Folds 2025, frozen cutoff > {CUTOFF} (in-sample: these rows chose it) | {counts(alert(ex_f, cut=CUTOFF))} | {counts(alert(ex_f, 'persistence', PERSIST_CUTOFF))} |")
say(f"| **Test 2026, frozen cutoff > {CUTOFF}** | **{counts(alert(ex_t))}** | {counts(alert(ex_t, 'persistence', PERSIST_CUTOFF))} |")
say()
say("Mean error (predicted − actual) on actual Alert days, excluding Delhi: "
    f"folds {(ex_f[ex_f.actual > ALERT].model - ex_f[ex_f.actual > ALERT].actual).mean():+.1f}, "
    f"2026 {(ex_t[ex_t.actual > ALERT].model - ex_t[ex_t.actual > ALERT].actual).mean():+.1f} AQI points.")
say()
say("### Alert counts per city: folds 2025 (cutoff from other folds) → test 2026 (> 190)")
say("| City | Actual Alert days | TP | FP | FN |")
say("|---|---|---|---|---|")
for city in CITIES:
    a, b = alert(folds[folds.city == city]), alert(test[test.city == city])
    say(f"| {city} | {a['actual_days']} → {b['actual_days']} | {a['tp']} → {b['tp']} | {a['fp']} → {b['fp']} | {a['fn']} → {b['fn']} |")
say()
say("### 2026, excluding Delhi: Alert counts by month (where the misses and false alarms are)")
say("| Month | Actual Alert days | TP | FP (false alarms) | FN (missed) | Persistence TP / FP / FN |")
say("|---|---:|---:|---:|---:|---|")
for m in range(1, 13):
    q = ex_t[ex_t.month == m]
    if len(q) == 0:
        continue
    a, p = alert(q), alert(q, "persistence", PERSIST_CUTOFF)
    if a["actual_days"] or a["fp"] or p["fp"]:
        say(f"| {MONTHS[m - 1]} | {a['actual_days']} | {a['tp']} | {a['fp']} | {a['fn']} | {p['tp']} / {p['fp']} / {p['fn']} |")
say("(Months with no actual Alert day and no false alarm are left out.)")
say()

# ---------------- New Alert days ----------------
say("## 4. New Alert days (today ≤ 200, tomorrow > 200), caught / total")
say("| | Delhi | Other 9 cities |")
say("|---|---:|---:|")


def new(df, cut=None):
    if cut is None:  # each row's own cutoff
        warned = (df["model"] > df["cutoff"]).astype(float) * 1000
        n = new_warning_counts(df["aqi_today"], df["actual"], warned, ALERT)
    else:
        n = new_warning_counts(df["aqi_today"], df["actual"], df["model"], ALERT, cut)
    return f"{n['caught']} / {n['new_days']}"


say(f"| Folds 2025, cutoff from other folds | {new(folds[folds.city == 'Delhi'])} | {new(ex_f)} |")
say(f"| Folds 2025, > {CUTOFF} | {new(folds[folds.city == 'Delhi'], CUTOFF)} | {new(ex_f, CUTOFF)} |")
say(f"| **Test 2026, > {CUTOFF}** | **{new(test[test.city == 'Delhi'])}** | **{new(ex_t)}** |")
say()
say("### New Alert days outside Delhi, per city: folds 2025 (cutoff from other folds) → 2026")
say("| City | Folds caught / total | 2026 caught / total |")
say("|---|---:|---:|")
for city in CITIES:
    if city == "Delhi":
        continue
    say(f"| {city} | {new(folds[folds.city == city])} | {new(test[test.city == city])} |")
say()
say("### All 2026 new Alert days outside Delhi (target date = the day being predicted)")
say("| City | Target date | Today | Predicted | Actual | Caught (> 190)? |")
say("|---|---|---:|---:|---:|---|")
new_days = ex_t[(ex_t.aqi_today <= ALERT) & (ex_t.actual > ALERT)].sort_values(["date", "city"])
for r in new_days.to_dict("records"):
    say(f"| {r['city']} | {r['date'].date()} | {r['aqi_today']:.0f} | {r['model']:.0f} | {r['actual']:.0f} | "
        f"{'yes' if r['model'] > CUTOFF else 'no'} |")
jump = new_days["actual"] - new_days["aqi_today"]
pred_jump = new_days["model"] - new_days["aqi_today"]
say(f"\nOn these {len(new_days)} days the actual rise from today averaged {jump.mean():+.0f} AQI; "
    f"the model's predicted rise averaged {pred_jump.mean():+.0f}.")
fold_new = ex_f[(ex_f.aqi_today <= ALERT) & (ex_f.actual > ALERT)]
say(f"Folds 2025, same days outside Delhi ({len(fold_new)}): actual rise {(fold_new.actual - fold_new.aqi_today).mean():+.0f}, "
    f"predicted rise {(fold_new.model - fold_new.aqi_today).mean():+.0f}.")
say()

# ---------------- Hyderabad ----------------
say("## 5. Hyderabad (the one city that loses on MAE in 2026)")
say("| Month | Rows | Model MAE | Persistence MAE | Gain |")
say("|---|---:|---:|---:|---:|")
for m in range(1, 13):
    q = test[(test.city == "Hyderabad") & (test.month == m)]
    say(f"| {MONTHS[m - 1]} | {len(q)} | {mae(q.actual, q.model):.1f} | {mae(q.actual, q.persistence):.1f} | {gain(q):+.1f} |")
h = test[test.city == "Hyderabad"]
say(f"\n2026 Hyderabad: actual AQI range {h.actual.min():.0f}–{h.actual.max():.0f}, "
    f"mean |day-to-day change| {(h.actual - h.aqi_today).abs().mean():.1f}; "
    f"mean error (predicted − actual) {(h.model - h.actual).mean():+.1f}.")
hf = folds[folds.city == "Hyderabad"]
say(f"2025 folds Hyderabad: actual AQI range {hf.actual.min():.0f}–{hf.actual.max():.0f}, "
    f"mean |day-to-day change| {(hf.actual - hf.aqi_today).abs().mean():.1f}; "
    f"mean error {(hf.model - hf.actual).mean():+.1f}.")

out = config.REPORTS_DIR / "phase3c_2026_vs_folds.md"
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"\nSaved reports/{out.name}")
