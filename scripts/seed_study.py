"""Phase 3B (before freezing): how much does the chosen setup change with the random seed?
And the 10-seed average model that replaces the single-seed model. 2026 is never read.

Run after model_selection.py and model_report.py:
    .\\.venv\\Scripts\\python.exe scripts\\seed_study.py
Writes data/processed/phase3b_seed_oof.csv, reports/phase3b_selection.json, reports/phase3b_seed_study.md
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from kalkihawa.config import FOLDS, MIN_WARNING_DAYS, PROCESSED_DIR, REPORTS_DIR, WARNING_LEVELS, load_cities  # noqa: E402
from kalkihawa.evaluation import (  # noqa: E402
    avg_city_mae, bootstrap_mae_gain, choose_cutoff, city_mae, cross_fold_cutoffs,
)
from kalkihawa.folds import assert_not_test, fold_masks  # noqa: E402
from kalkihawa.metrics import mae, new_warning_counts, rmse, warning_counts  # noqa: E402
from kalkihawa.models import ENSEMBLE_SEEDS, fit_predict  # noqa: E402

ALERT, CAUTION = WARNING_LEVELS["Alert"], WARNING_LEVELS["Caution"]
OLD_CUTOFF = 195  # the single-seed cutoff frozen before this change
cities = [c["name"] for c in load_cities()]
selection = json.loads((REPORTS_DIR / "phase3a_selection.json").read_text(encoding="utf-8"))
setup = {k: selection[k] for k in ["model", "target", "scope", "weather"]}
params = selection["params"]

data = pd.read_csv(PROCESSED_DIR / "phase3a_rows.csv", parse_dates=["date"])
assert_not_test(data["date"])
fold = pd.Series("", index=data.index)
for f in FOLDS:
    fold[fold_masks(data["date"], f)[1]] = f["name"]
data["fold"] = fold.to_numpy()

# ---------------- one out-of-fold run per seed ----------------
seed_cols = [f"seed_{s}" for s in ENSEMBLE_SEEDS]
for seed, col in zip(ENSEMBLE_SEEDS, seed_cols):
    data[col] = np.nan
    for f in FOLDS:
        train, val = fold_masks(data["date"], f)
        data.loc[val, col] = fit_predict(data[train], data[val], setup, params, seeds=[seed])
    print(f"seed {seed} done")
oof = data[data["fold"] != ""].copy()
oof["ensemble"] = oof[seed_cols].mean(axis=1)  # = fit_predict(..., seeds=ENSEMBLE_SEEDS), fold by fold

old = pd.read_csv(PROCESSED_DIR / "phase3a_oof.csv", parse_dates=["date"])
check = oof.merge(old[["city", "date", selection["setup"]]], on=["city", "date"])
same_as_3a = float(np.abs(check["seed_42"] - check[selection["setup"]]).max())

lines = []


def say(text=""):
    print(text)
    lines.append(text)


def pct(x):
    return "n/a" if x is None else f"{x:.0%}"


def cell(c, judge=False):
    raw = f"TP {c['tp']} FP {c['fp']} FN {c['fn']}"
    if judge and c["actual_days"] < MIN_WARNING_DAYS:
        return f"too few ({c['actual_days']} d) · {raw}"
    return f"P {pct(c['precision'])} R {pct(c['recall'])} · {raw}"


PERIODS = [f["name"] for f in FOLDS] + ["All folds"]


def part(period, city=None, exclude=None):
    p = oof if period == "All folds" else oof[oof["fold"] == period]
    if city:
        p = p[p["city"] == city]
    if exclude:
        p = p[p["city"] != exclude]
    return p


say(f"# Phase 3B: seed stability and the 10-seed average model ({selection['setup']}, {params})")
say()
say("- Decided before looking at these results: the final model is the mean of 10 models (seeds "
    f"{ENSEMBLE_SEEDS[0]}..{ENSEMBLE_SEEDS[-1]}) because of stability, whatever the fold scores. "
    "No best seed is picked; features, settings and test criteria are unchanged.")
say(f"- Check: seed 42 here reproduces the Phase 3A predictions, max difference {same_as_3a:.6f}")
say()

# ---------------- 1. spread ----------------
spread = oof[seed_cols].max(axis=1) - oof[seed_cols].min(axis=1)
say("## 1. Spread of each prediction across the 10 seeds (max - min, AQI points)")
say(f"- Rows: {len(oof)}. Median {spread.median():.2f}, 95th percentile {spread.quantile(0.95):.2f}, max {spread.max():.2f}")
row = oof.loc[spread.idxmax()]
say(f"- Largest spread: {row['city']} {row['date'].date()} (actual {row['actual']:.0f}, today {row['aqi_today']:.0f}), "
    f"seed predictions {row[seed_cols].min():.0f} .. {row[seed_cols].max():.0f}")
diff42 = (oof["ensemble"] - oof["seed_42"]).abs()
say(f"- |average model - seed 42|: median {diff42.median():.2f}, 95th percentile {diff42.quantile(0.95):.2f}, max {diff42.max():.2f}")
say()

say("## 2. Results per seed (all folds)")
say("| Seed | Avg-city MAE | Alert excl. Delhi, > 200 | Alert excl. Delhi, > 195 | Alert all cities, > 195 | New Alert caught (> 195) |")
say("|---|---:|---|---|---|---:|")
per_seed = []
q, ex = part("All folds"), part("All folds", exclude="Delhi")
for col in seed_cols + ["ensemble"]:
    m = avg_city_mae(q, col)
    a200 = warning_counts(ex["actual"], ex[col], ALERT)
    a195 = warning_counts(ex["actual"], ex[col], ALERT, OLD_CUTOFF)
    all195 = warning_counts(q["actual"], q[col], ALERT, OLD_CUTOFF)
    new = new_warning_counts(q["aqi_today"], q["actual"], q[col], ALERT, OLD_CUTOFF)
    per_seed.append({"col": col, "mae": m, "p200": a200["precision"], "r200": a200["recall"],
                     "p195": a195["precision"], "r195": a195["recall"], "new": new["caught"]})
    label = "**average of 10**" if col == "ensemble" else col.replace("seed_", "")
    say(f"| {label} | {m:.2f} | {cell(a200)} | {cell(a195)} | {cell(all195)} | {new['caught']} / {new['new_days']} |")
ps = pd.DataFrame(per_seed[:-1])
say()
say("Range across the 10 single seeds (min .. max):")
say(f"- Avg-city MAE {ps['mae'].min():.2f} .. {ps['mae'].max():.2f}")
say(f"- Excl. Delhi Alert at > 200: precision {ps['p200'].min():.0%} .. {ps['p200'].max():.0%}, "
    f"recall {ps['r200'].min():.0%} .. {ps['r200'].max():.0%}")
say(f"- Excl. Delhi Alert at > 195: precision {ps['p195'].min():.0%} .. {ps['p195'].max():.0%}, "
    f"recall {ps['r195'].min():.0%} .. {ps['r195'].max():.0%}")
say(f"- New Alert days caught at > 195: {ps['new'].min()} .. {ps['new'].max()}")
say()

# ---------------- 3. cutoffs ----------------
final_cutoff = choose_cutoff(q["actual"], q["ensemble"])
pers_cutoff = choose_cutoff(q["actual"], q["persistence"])
ens_cv, ens_flags = cross_fold_cutoffs(oof, "ensemble")
one_cv, one_flags = cross_fold_cutoffs(oof, "seed_42")
pers_cv, pers_flags = cross_fold_cutoffs(oof, "persistence")
oof["ens_adj"], oof["one_adj"], oof["pers_adj"] = (np.where(f, 501.0, 0.0) for f in (ens_flags, one_flags, pers_flags))
say("## 3. Alert cutoff (same rule: max F1 over 120..200, all cities pooled, ties -> higher)")
say(f"- **Average model, from all four folds: {final_cutoff}** (single seed 42 was {OLD_CUTOFF}); persistence: **{pers_cutoff}**")
say(f"- Per fold, chosen on the other folds: average model {ens_cv}; seed 42 {one_cv}; persistence {pers_cv}")
say()

# ---------------- 4. tables ----------------
MODELS = [("Average of 10", "ensemble"), ("Seed 42 (old)", "seed_42"), ("Persistence", "persistence")]
say("## 4. Fold results: average model / old single seed / persistence")
for metric_name, metric in [("MAE", mae), ("RMSE", rmse)]:
    say(f"### {metric_name} per city")
    say("| City | " + " | ".join(PERIODS) + " |")
    say("|---|" + "---:|" * len(PERIODS))
    for city in cities:
        say(f"| {city} | " + " | ".join(" / ".join(f"{metric(part(p, city)['actual'], part(p, city)[c]):.1f}" for _, c in MODELS)
                                        for p in PERIODS) + " |")
    say("| **Average across cities** | " + " | ".join(
        "**" + " / ".join(f"{np.mean([metric(g['actual'], g[c]) for _, g in part(p).groupby('city')]):.2f}" for _, c in MODELS) + "**"
        for p in PERIODS) + " |")
    say()
for label, col in MODELS[:2]:
    cm, pm = city_mae(q, col), city_mae(q, "persistence")
    losses = [(c, p) for c in cities for p in PERIODS
              if mae(part(p, c)["actual"], part(p, c)[col]) > mae(part(p, c)["actual"], part(p, c)["persistence"])]
    say(f"- {label}: beats persistence in {sum(cm[c] < pm[c] for c in cities)}/10 cities (all folds); "
        f"loses in {len(losses)} of 50 city-periods: " + (", ".join(f"{c} {p}" for c, p in losses) or "none"))
for label, col in MODELS[:2]:
    obs, lo, hi = bootstrap_mae_gain(q, col, "persistence")
    say(f"- {label}: MAE improvement over persistence {obs:+.2f}, 95% interval [{lo:+.2f}, {hi:+.2f}]")
say()

WARN = [("Average, per-fold cutoff", "ens_adj", ALERT), ("Average, > 200", "ensemble", ALERT),
        ("Seed 42, per-fold cutoff", "one_adj", ALERT), ("Seed 42, > 200", "seed_42", ALERT),
        ("Persistence, per-fold cutoff", "pers_adj", ALERT), ("Persistence, > 200", "persistence", ALERT)]
say("### Alert (AQI > 200), pooled. Per-fold cutoffs are chosen on the other folds.")
say("| Pool | Who | " + " | ".join(PERIODS) + " |")
say("|---|---|" + "---|" * len(PERIODS))
for pool, excl in [("All cities", None), ("All except Delhi", "Delhi")]:
    for who, col, _ in WARN:
        say(f"| {pool} | {who} | " + " | ".join(
            cell(warning_counts(part(p, exclude=excl)["actual"], part(p, exclude=excl)[col], ALERT)) for p in PERIODS) + " |")
say()
say("### Caution (AQI > 100), pooled, predicted > 100")
say("| Pool | Who | " + " | ".join(PERIODS) + " |")
say("|---|---|" + "---|" * len(PERIODS))
for pool, excl in [("All cities", None), ("All except Delhi", "Delhi")]:
    for who, col in MODELS:
        say(f"| {pool} | {who} | " + " | ".join(
            cell(warning_counts(part(p, exclude=excl)["actual"], part(p, exclude=excl)[col], CAUTION)) for p in PERIODS) + " |")
say()
say(f"### Alert per city, all folds (P/R only with >= {MIN_WARNING_DAYS} actual Alert days)")
say("| City | " + " | ".join(w for w, _, _ in WARN) + " |")
say("|---|" + "---|" * len(WARN))
for city in cities:
    r = part("All folds", city)
    say(f"| {city} | " + " | ".join(cell(warning_counts(r["actual"], r[col], ALERT), judge=True) for _, col, _ in WARN) + " |")
say()
say("### New Alert days caught / total (all folds)")
say("| Who | Delhi | Other 9 cities | All cities |")
say("|---|---:|---:|---:|")
for who, col, _ in WARN + [("7-day mean, > 200", "mean7", ALERT)]:
    say(f"| {who} | " + " | ".join(
        "{caught} / {new_days}".format(**new_warning_counts(g["aqi_today"], g["actual"], g[col], ALERT))
        for g in [part("All folds", "Delhi"), part("All folds", exclude="Delhi"), q]) + " |")
say()
say(f"### Final cutoffs applied to all folds (in-sample for the cutoff: these rows chose it)")
for pool, r in [("All cities", q), ("All except Delhi", ex)]:
    say(f"- {pool}: average model > {final_cutoff}: {cell(warning_counts(r['actual'], r['ensemble'], ALERT, final_cutoff))}; "
        f"seed 42 > {OLD_CUTOFF}: {cell(warning_counts(r['actual'], r['seed_42'], ALERT, OLD_CUTOFF))}; "
        f"persistence > {pers_cutoff}: {cell(warning_counts(r['actual'], r['persistence'], ALERT, pers_cutoff))}")

oof.drop(columns=["ens_adj", "one_adj", "pers_adj"]).to_csv(PROCESSED_DIR / "phase3b_seed_oof.csv", index=False)
(REPORTS_DIR / "phase3b_selection.json").write_text(json.dumps({
    **selection, "seeds": ENSEMBLE_SEEDS, "ensemble": "mean of predicted AQI of the 10 models",
    "alert_cutoff": final_cutoff, "persistence_alert_cutoff": pers_cutoff,
    "single_seed_alert_cutoff_before_change": OLD_CUTOFF,
    "fold_avg_city_mae": round(avg_city_mae(q, "ensemble"), 4),
}, indent=2) + "\n", encoding="utf-8")
(REPORTS_DIR / "phase3b_seed_study.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\nSaved reports/phase3b_seed_study.md, reports/phase3b_selection.json, data/processed/phase3b_seed_oof.csv")
