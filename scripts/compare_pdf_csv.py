"""Phase 1B: do CPCB PDF values equal the UrbanEmissions CSV values, for every city?

Picks 12 dates spread over 2024-2026 on which every configured city is in the CSV, downloads those
PDFs (into data/raw/cpcb_pdfs/), and compares AQI, category text and station count.

Run:  .\\.venv\\Scripts\\python.exe scripts\\compare_pdf_csv.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from kalkihawa.aqi_data import city_rows, read_all_india_csv  # noqa: E402
from kalkihawa.config import REPORTS_DIR, load_cities  # noqa: E402
from kalkihawa.cpcb_pdf import download_pdf, read_bulletin  # noqa: E402

N_DATES = 12
cities = load_cities()
all_india = read_all_india_csv()
csv = pd.concat([city_rows(all_india, c) for c in cities]).set_index(["city", "date"])

# Dates (2024-01-20 .. CSV end) where all cities have a CSV row; take 12 evenly spaced ones.
per_date = csv.reset_index().query("date >= '2024-01-20'").groupby("date")["city"].nunique()
candidates = per_date[per_date == len(cities)].index
dates = [candidates[i] for i in np.linspace(0, len(candidates) - 1, N_DATES).astype(int)]

results = []
for day in dates:
    path = download_pdf(day.date())
    rows, problems = read_bulletin(path, cities, day.date())
    for problem in problems:
        results.append({"city": problem.split(" not found")[0], "date": day.date(), "status": "NOT IN PDF"})
    for row in rows:
        ref = csv.loc[(row["city"], day)]
        results.append({
            "city": row["city"], "date": day.date(), "csv_aqi": int(ref["aqi"]), "pdf_aqi": row["aqi"],
            "aqi_match": int(ref["aqi"]) == row["aqi"],
            "category_match": ref["aqi_category"] == row["aqi_category"],
            "stations_match": int(ref["no_stations"]) == row["stations_participated"],
            "status": "ok",
        })
    time.sleep(0.5)

df = pd.DataFrame(results)
lines = [f"# PDF vs CSV comparison ({N_DATES} shared dates)", "",
         "Dates: " + ", ".join(str(d.date()) for d in dates), "",
         "| City | Dates compared | AQI equal | Category text equal | Station count equal |",
         "|---|---:|---:|---:|---:|"]
for city in cities:
    sub = df[(df["city"] == city["name"]) & (df["status"] == "ok")]
    lines.append(f"| {city['name']} | {len(sub)} | {int(sub['aqi_match'].sum())} | "
                 f"{int(sub['category_match'].sum())} | {int(sub['stations_match'].sum())} |")
mismatches = df[(df["status"] != "ok") | (df.get("aqi_match") == False)]  # noqa: E712
lines += ["", f"AQI mismatches or missing rows: {len(mismatches)}"]
lines += [f"- {r.city} {r.date}: {r.status} csv={getattr(r, 'csv_aqi', '-')} pdf={getattr(r, 'pdf_aqi', '-')}"
          for r in mismatches.itertuples()]
text = "\n".join(lines)
print(text)
REPORTS_DIR.mkdir(exist_ok=True)
(REPORTS_DIR / "phase1b_pdf_vs_csv.md").write_text(text + "\n", encoding="utf-8")
