"""Phase 3A step 2: report on the out-of-fold predictions made by model_selection.py.

Run:  .\\.venv\\Scripts\\python.exe scripts\\model_report.py
Writes reports/phase3a_model_selection.md. Console shows the main tables; the file has everything.
"""
import ast
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from kalkihawa.evaluation import CUTOFF_GRID, bootstrap_mae_gain, choose_cutoff, cross_fold_cutoffs  # noqa: E402
from kalkihawa.config import FOLDS, MIN_WARNING_DAYS, PROCESSED_DIR, REPORTS_DIR, WARNING_LEVELS, load_cities  # noqa: E402
from kalkihawa.folds import assert_not_test, fold_masks  # noqa: E402
from kalkihawa.metrics import f1, mae, new_warning_counts, rmse, warning_counts  # noqa: E402

# ---- Rules fixed BEFORE looking at results ----
CLOSE = 0.3                          # MAE points: "results are close"
BOOT_REPS, BOOT_BLOCK_DAYS, SEED = 2000, 7, 42
PERSISTENCE_MAE = 16.3               # Phase 2 value, criterion 1
NEW_ALERTS_TO_BEAT = 12              # criterion 4: more than 12 of 89
ALERT = WARNING_LEVELS["Alert"]

cities = [c["name"] for c in load_cities()]
oof = pd.read_csv(PROCESSED_DIR / "phase3a_oof.csv", parse_dates=["date"])
settings = pd.read_csv(REPORTS_DIR / "phase3a_all_settings.csv")
assert_not_test(oof["date"])
fold_of = pd.Series("", index=oof.index)
for fold in FOLDS:
    fold_of[fold_masks(oof["date"], fold)[1]] = fold["name"]
oof["fold"] = fold_of.to_numpy()
PERIODS = [f["name"] for f in FOLDS] + ["All folds"]
setups = [c for c in oof.columns if " | " in c]

lines = []


def say(text=""):  # console and file
    print(text)
    lines.append(text)


def write(text=""):  # file only (long tables)
    lines.append(text)


def part(period, city=None, exclude=None):
    p = oof if period == "All folds" else oof[oof["fold"] == period]
    if city:
        p = p[p["city"] == city]
    if exclude:
        p = p[p["city"] != exclude]
    return p


def avg_city(metric, col, period="All folds"):
    p = part(period)
    return float(np.mean([metric(g["actual"], g[col]) for _, g in p.groupby("city")]))


def pct(x):
    return "n/a" if x is None else f"{x:.0%}"


def wcell(c, judge=False):
    raw = f"TP {c['tp']} FP {c['fp']} FN {c['fn']}"
    if judge and c["actual_days"] < MIN_WARNING_DAYS:
        return f"too few ({c['actual_days']} d) · {raw}"
    return f"P {pct(c['precision'])} R {pct(c['recall'])} · {raw}"


def simplicity(name):
    model, target, scope, weather = [x.strip() for x in name.split("|")]
    return (model == "xgboost") + (scope == "per_city") + (weather == "weather")


# ================= 1. Rules =================
say("# Phase 3A: model selection on the 4 validation folds (2026 test set locked, not used)")
say()
say("Rules fixed before results were looked at:")
say(f"- Recommended setup: lowest average-city MAE (all folds); if another setup is within {CLOSE} MAE points, "
    "take the simplest (Ridge < XGBoost, shared < per-city, no weather < weather), ties broken by MAE.")
say(f"- Adjusted Alert cutoff: one number for all cities from {CUTOFF_GRID[0]}..{CUTOFF_GRID[-1]} (step 5). "
    "For each fold it is chosen on the OTHER three folds' out-of-fold predictions (all cities pooled), "
    "maximising F1 = 2TP / (2TP + FP + FN); ties -> higher cutoff.")
say(f"- 95% interval for MAE improvement: {BOOT_REPS} bootstrap samples of {BOOT_BLOCK_DAYS}-day date blocks, "
    f"all cities kept together, seed {SEED}.")
say("- Caveat: hyperparameters were chosen by the same folds that are reported, so fold scores are slightly "
    "optimistic. The locked 2026 test set will give the honest number in Phase 3B.")
say()

# ================= 2. All setups =================
persist_mae = {c: mae(g["actual"], g["persistence"]) for c, g in part("All folds").groupby("city")}
summary = []
for name in setups:
    best = settings[(settings["setup"] == name) & (settings["error"].isna())].sort_values("All folds").iloc[0]
    city_mae = {c: mae(g["actual"], g[name]) for c, g in part("All folds").groupby("city")}
    summary.append({
        "setup": name, "params": best["params"],
        **{p: avg_city(mae, name, p) for p in PERIODS},
        "rmse": avg_city(rmse, name), "wins": sum(city_mae[c] < persist_mae[c] for c in cities),
        "simplicity": simplicity(name),
    })
summary = pd.DataFrame(summary).sort_values("All folds").reset_index(drop=True)

say("## All 16 setups (best setting of each), average-city MAE")
say("| Setup (model / target / scope / weather) | Best setting | " + " | ".join(PERIODS) + " | RMSE | Cities beating persistence |")
say("|---|---|" + "---:|" * (len(PERIODS) + 2))
for base, col in [("Persistence (tomorrow = today)", "persistence"), ("7-day mean", "mean7")]:
    say(f"| {base} | - | " + " | ".join(f"{avg_city(mae, col, p):.2f}" for p in PERIODS)
        + f" | {avg_city(rmse, col):.2f} | - |")
for r in summary.to_dict("records"):
    say(f"| {r['setup']} | {r['params']} | " + " | ".join(f"{r[p]:.2f}" for p in PERIODS)
        + f" | {r['rmse']:.2f} | {r['wins']}/10 |")
say()

say("## Does weather help? Same setup with vs without forecast-weather features (average-city MAE, all folds)")
say("| Model / target / scope | With weather | Without weather | Difference (with - without) |")
say("|---|---:|---:|---:|")
by_name = summary.set_index("setup")["All folds"]
for name in [n for n in setups if n.endswith("| weather")]:
    twin = name.replace("| weather", "| no weather")
    say(f"| {name.rsplit('|', 1)[0].strip()} | {by_name[name]:.2f} | {by_name[twin]:.2f} | {by_name[name] - by_name[twin]:+.2f} |")
say()

failed = settings[settings["error"].notna()]
say(f"Settings tried: {len(settings)} ({int((settings['model'] == 'ridge').sum())} Ridge, "
    f"{int((settings['model'] == 'xgboost').sum())} XGBoost); failed: {len(failed)}. Full list at the end of the file.")
say()

# ================= 3. Recommendation =================
best_name = summary.iloc[0]["setup"]
close = summary[summary["All folds"] <= summary.iloc[0]["All folds"] + CLOSE]
recommended = close.sort_values(["simplicity", "All folds"]).iloc[0]["setup"]
say(f"- Lowest MAE: **{best_name}** ({summary.iloc[0]['All folds']:.2f})")
say(f"- Setups within {CLOSE}: " + "; ".join(f"{r['setup']} ({r['All folds']:.2f})" for r in close.to_dict("records")))
say(f"- **Recommended by the rule: {recommended}**")
say()


# ================= 4. Detail tables =================
def bootstrap_gain(col_model, col_ref):
    return bootstrap_mae_gain(part("All folds"), col_model, col_ref, BOOT_REPS, BOOT_BLOCK_DAYS, SEED)


def adjusted_alerts(col):
    """Per fold: cutoff chosen on the other folds only (shared code in kalkihawa.evaluation)."""
    return cross_fold_cutoffs(oof, col, "fold")


def detail(name, console):
    out = say if console else write
    out(f"## Detail: {name}")
    out("Cells are model / persistence.")
    for metric_name, metric in [("MAE", mae), ("RMSE", rmse)]:
        out(f"### {metric_name} per city")
        out("| City | " + " | ".join(PERIODS) + " |")
        out("|---|" + "---:|" * len(PERIODS))
        for city in cities:
            out(f"| {city} | " + " | ".join(
                f"{metric(part(p, city)['actual'], part(p, city)[name]):.1f} / "
                f"{metric(part(p, city)['actual'], part(p, city)['persistence']):.1f}" for p in PERIODS) + " |")
        out("| **Average across cities** | " + " | ".join(
            f"**{avg_city(metric, name, p):.1f} / {avg_city(metric, 'persistence', p):.1f}**" for p in PERIODS) + " |")
        out()
    losses = [(city, p, mae(part(p, city)["actual"], part(p, city)[name]),
               mae(part(p, city)["actual"], part(p, city)["persistence"]))
              for city in cities for p in PERIODS]
    losses = [x for x in losses if x[2] > x[3]]
    out(f"### Where the model loses to persistence (MAE): {len(losses)} of {len(cities) * len(PERIODS)} city-periods")
    for city, p, m, b in losses:
        out(f"- {city}, {p}: {m:.1f} vs {b:.1f}")
    out()
    for level, threshold in WARNING_LEVELS.items():
        out(f"### {level} (AQI > {threshold}) pooled, warning when predicted > {threshold}")
        out("| Pool | Who | " + " | ".join(PERIODS) + " |")
        out("|---|---|" + "---|" * len(PERIODS))
        for pool, excl in [("All cities", None), ("All except Delhi", "Delhi")]:
            for who, col in [("Model", name), ("Persistence", "persistence")]:
                out(f"| {pool} | {who} | " + " | ".join(
                    wcell(warning_counts(part(p, exclude=excl)["actual"], part(p, exclude=excl)[col], threshold))
                    for p in PERIODS) + " |")
        out()
    for level, threshold in WARNING_LEVELS.items():
        write(f"### {level} (AQI > {threshold}) per city, warning when predicted > {threshold} (plain cutoff; P/R only with >= {MIN_WARNING_DAYS} actual days)")
        write("| City | Who | " + " | ".join(PERIODS) + " |")
        write("|---|---|" + "---|" * len(PERIODS))
        for city in cities:
            for who, col in [("Model", name), ("Persistence", "persistence")]:
                write(f"| {city} | {who} | " + " | ".join(
                    wcell(warning_counts(part(p, city)["actual"], part(p, city)[col], threshold), judge=True)
                    for p in PERIODS) + " |")
        write()
    for level, threshold in WARNING_LEVELS.items():
        out(f"### New {level} days (today <= {threshold}, tomorrow > {threshold}): new / model caught / persistence caught")
        out("| Group | " + " | ".join(PERIODS) + " |")
        out("|---|" + "---|" * len(PERIODS))
        for label, city, excl in [("All cities", None, None), ("All except Delhi", None, "Delhi")] + [(c, c, None) for c in cities]:
            cells = []
            for p in PERIODS:
                q = part(p, city, excl)
                m = new_warning_counts(q["aqi_today"], q["actual"], q[name], threshold)
                b = new_warning_counts(q["aqi_today"], q["actual"], q["persistence"], threshold)
                cells.append(f"{m['new_days']} / {m['caught']} / {b['caught']}")
            (out if city is None else write)(f"| {label} | " + " | ".join(cells) + " |")
        out()

    chosen, flags = adjusted_alerts(name)
    oof["_adj"] = np.where(flags, 501.0, 0.0)  # encode "warned" as a value above any cutoff
    out(f"### Adjusted Alert cutoff (chosen per fold on the other folds): {chosen}")
    out("| Pool | Who | " + " | ".join(PERIODS) + " |")
    out("|---|---|" + "---|" * len(PERIODS))
    for pool, excl in [("All cities", None), ("All except Delhi", "Delhi")]:
        for who, col in [("Model, adjusted cutoff", "_adj"), ("Model, > 200", name), ("Persistence", "persistence")]:
            out(f"| {pool} | {who} | " + " | ".join(
                wcell(warning_counts(part(p, exclude=excl)["actual"], part(p, exclude=excl)[col], ALERT))
                for p in PERIODS) + " |")
    q = part("All folds")
    adj_new = new_warning_counts(q["aqi_today"], q["actual"], q["_adj"], ALERT)
    out(f"- New Alert days caught with adjusted cutoff (all folds): {adj_new['caught']} of {adj_new['new_days']}")
    out()
    return chosen


for name in dict.fromkeys([recommended, best_name]):
    detail(name, console=True)

# ================= 4b. Phase 3B step 1 checks (recommended setup) =================
say(f"## Alert cutoff checks for the recommended setup: {recommended}")
model_cut, model_flags = adjusted_alerts(recommended)
pers_cut, pers_flags = adjusted_alerts("persistence")
oof["model_adj"] = np.where(model_flags, 501.0, 0.0)   # 501 = "warned", 0 = "not warned"
oof["pers_adj"] = np.where(pers_flags, 501.0, 0.0)
say(f"- Cutoffs chosen per fold on the other folds (same rule for both): model {model_cut}; persistence {pers_cut}")
WHO = [("Model, adjusted", "model_adj"), ("Model, > 200", recommended),
       ("Persistence, adjusted", "pers_adj"), ("Persistence, > 200", "persistence")]
say("### Fairness check: persistence also gets an adjusted cutoff (Alert, pooled)")
say("| Pool | Who | " + " | ".join(PERIODS) + " |")
say("|---|---|" + "---|" * len(PERIODS))
for pool, excl in [("All cities", None), ("All except Delhi", "Delhi")]:
    for who, col in WHO:
        say(f"| {pool} | {who} | " + " | ".join(
            wcell(warning_counts(part(p, exclude=excl)["actual"], part(p, exclude=excl)[col], ALERT)) for p in PERIODS) + " |")
say()
say("### New Alert days caught / total (all folds), Delhi vs the other 9 cities")
say("| Who | Delhi | Other 9 cities | All cities |")
say("|---|---:|---:|---:|")
for who, col in WHO + [("7-day mean, > 200", "mean7")]:
    cells = []
    for q in [part("All folds", "Delhi"), part("All folds", exclude="Delhi"), part("All folds")]:
        n = new_warning_counts(q["aqi_today"], q["actual"], q[col], ALERT)
        cells.append(f"{n['caught']} / {n['new_days']}")
    say(f"| {who} | " + " | ".join(cells) + " |")
say()
say(f"### Alert per city, all folds, both cutoffs (P/R only with >= {MIN_WARNING_DAYS} actual Alert days)")
say("| City | " + " | ".join(w for w, _ in WHO) + " |")
say("|---|" + "---|" * len(WHO))
for city in cities:
    q = part("All folds", city)
    say(f"| {city} | " + " | ".join(wcell(warning_counts(q["actual"], q[col], ALERT), judge=True) for _, col in WHO) + " |")
say()
q = part("All folds")
final_cutoff = choose_cutoff(q["actual"], q[recommended])
say(f"### Final Alert cutoff from all four folds' out-of-fold predictions (same rule): **{final_cutoff}**")
say("These rows were used to choose it, so the numbers below are in-sample for the cutoff, not a test:")
for pool, excl in [("All cities", None), ("All except Delhi", "Delhi")]:
    r = part("All folds", exclude=excl)
    say(f"- {pool}: {wcell(warning_counts(r['actual'], r[recommended], ALERT, final_cutoff))}")
pers_final_cutoff = choose_cutoff(q["actual"], q["persistence"])
say(f"- Persistence, same rule on the same rows: cutoff **{pers_final_cutoff}** -> "
    + "; ".join(f"{pool}: {wcell(warning_counts(r['actual'], r['persistence'], ALERT, pers_final_cutoff))}"
                for pool, r in [("All cities", q), ("All except Delhi", part("All folds", exclude="Delhi"))]))
rec = summary.set_index("setup").loc[recommended]
model_name, target, scope, weather = [x.strip() for x in recommended.split("|")]
selection = {
    "setup": recommended, "model": model_name, "target": target, "scope": scope, "weather": weather == "weather",
    "params": ast.literal_eval(rec["params"]), "alert_cutoff": final_cutoff,
    "persistence_alert_cutoff": pers_final_cutoff, "fold_avg_city_mae": round(float(rec["All folds"]), 4),
}
(REPORTS_DIR / "phase3a_selection.json").write_text(json.dumps(selection, indent=2) + "\n", encoding="utf-8")
say()

# ================= 5. Bootstrap =================
say("## 95% interval for MAE improvement over persistence (persistence MAE - model MAE; > 0 means the model is better)")
for name in dict.fromkeys([recommended, best_name]):
    obs, lo, hi = bootstrap_gain(name, "persistence")
    say(f"- {name}: {obs:+.2f} [{lo:+.2f}, {hi:+.2f}]")
rec_weather = recommended if recommended.endswith("| weather") else recommended.replace("| no weather", "| weather")
rec_plain = rec_weather.replace("| weather", "| no weather")
obs, lo, hi = bootstrap_gain(rec_weather, rec_plain)
say(f"- Weather effect for {rec_weather.rsplit('|', 1)[0].strip()}: MAE without weather - MAE with weather = "
    f"{obs:+.2f} [{lo:+.2f}, {hi:+.2f}]")
say()

# ================= 6. Success criteria =================
say(f"## Success criteria for the recommended setup: {recommended}")
q = part("All folds")
c1 = avg_city(mae, recommended)
c2 = int(summary.set_index("setup").loc[recommended, "wins"])
_, flags = adjusted_alerts(recommended)
oof["_adj"] = np.where(flags, 501.0, 0.0)
ex = part("All folds", exclude="Delhi")
plain = warning_counts(ex["actual"], ex[recommended], ALERT)
adjusted = warning_counts(ex["actual"], ex["_adj"], ALERT)
new_plain = new_warning_counts(q["aqi_today"], q["actual"], q[recommended], ALERT)
new_adj = new_warning_counts(q["aqi_today"], q["actual"], q["_adj"], ALERT)


def verdict(ok):
    return "**PASS**" if ok else "**FAIL**"


def alert_ok(c):
    return c["precision"] is not None and c["recall"] is not None and c["precision"] >= 0.55 and c["recall"] > 0.55


say("| # | Criterion | Result | Verdict |")
say("|---|---|---|---|")
say(f"| 1 | Average city MAE < {PERSISTENCE_MAE} | {c1:.2f} | {verdict(c1 < PERSISTENCE_MAE)} |")
say(f"| 2 | Beats persistence MAE in >= 7 of 10 cities | {c2}/10 | {verdict(c2 >= 7)} |")
say(f"| 3a | Excl. Delhi, Alert P >= 55% and R > 55% (predicted > 200) | {wcell(plain)} | {verdict(alert_ok(plain))} |")
say(f"| 3b | Same, adjusted cutoff | {wcell(adjusted)} | {verdict(alert_ok(adjusted))} |")
say(f"| 4a | New Alert days caught > {NEW_ALERTS_TO_BEAT} of {new_plain['new_days']} (predicted > 200) | "
    f"{new_plain['caught']} | {verdict(new_plain['caught'] > NEW_ALERTS_TO_BEAT)} |")
say(f"| 4b | Same, adjusted cutoff | {new_adj['caught']} | {verdict(new_adj['caught'] > NEW_ALERTS_TO_BEAT)} |")
say()

# ================= 7. Everything tried =================
write("## Every setting tried (average-city MAE)")
write("| Setup | Setting | " + " | ".join(PERIODS) + " | Error |")
write("|---|---|" + "---:|" * len(PERIODS) + "---|")
for r in settings.to_dict("records"):
    scores = " | ".join("-" if pd.isna(r.get(p)) else f"{r[p]:.2f}" for p in PERIODS)
    write(f"| {r['setup']} | {ast.literal_eval(r['params'])} | {scores} | {'' if pd.isna(r['error']) else r['error']} |")

(REPORTS_DIR / "phase3a_model_selection.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"\nSaved {REPORTS_DIR / 'phase3a_model_selection.md'} (full per-city warning tables and every setting are in the file)")
