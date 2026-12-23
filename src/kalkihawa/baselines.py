"""Two simple baselines. For target date T, "today" is D = T - 1, and only AQI up to D is used.

- Persistence: prediction = AQI on D.
- 7-day mean:  prediction = mean AQI over D-6 .. D (7 days including today).
  Missing days are skipped. The prediction is made only if today's AQI is present AND at least
  MIN_DAYS_FOR_MEAN of the 7 days are present; otherwise both baselines are left empty for that row,
  so the two baselines are always scored on exactly the same rows.
"""
import pandas as pd

MIN_DAYS_FOR_MEAN = 5


def city_baselines(aqi: pd.DataFrame) -> pd.DataFrame:
    """aqi: one city's rows with columns date, aqi. Returns one row per calendar day (= target date T)
    with today_aqi, persistence, mean7 and the actual target value."""
    daily = aqi.set_index("date")["aqi"].astype(float).sort_index().asfreq("D")  # gaps become NaN
    today = daily.shift(1)  # value on D = T - 1; shift(1) means the target day itself is never used
    window_mean = daily.rolling(7, min_periods=MIN_DAYS_FOR_MEAN).mean().shift(1)

    out = pd.DataFrame({"date": daily.index, "actual": daily.to_numpy(), "today_aqi": today.to_numpy()})
    out["persistence"] = today.to_numpy()
    out["mean7"] = window_mean.to_numpy()
    both = out["persistence"].notna() & out["mean7"].notna()
    out.loc[~both, ["persistence", "mean7"]] = float("nan")
    return out


def all_city_baselines(aqi: pd.DataFrame) -> pd.DataFrame:
    """Run city_baselines for each city separately, so no city's values reach another city."""
    parts = []
    for city, rows in aqi.groupby("city"):
        part = city_baselines(rows[["date", "aqi"]])
        part.insert(0, "city", city)
        parts.append(part)
    return pd.concat(parts, ignore_index=True)
