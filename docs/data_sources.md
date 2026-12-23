# Data sources, licences and credits

## 1. AQI (training target): CPCB daily bulletins via UrbanEmissions.info
- **Original data:** Central Pollution Control Board (CPCB), Government of India – daily AQI bulletins.
- **Processed CSV:** UrbanEmissions.info, repository `urbanemissionsinfo/AQI_bulletins`,
  file `data/Processed/AllIndiaBulletinsMaster2026_openrefined.csv`.
  <https://github.com/urbanemissionsinfo/AQI_bulletins>
- **Licence:**
  - Data: the repository's `data/Processed/metadata.json` declares the data licence as
    **GODL – Government Open Data License – India** (<https://www.data.gov.in/Godl>), source CPCB.
  - Code in that repository: **GPL-3.0** (per GitHub). We do **not** copy their code; we only download the CSV.
- **We do not commit the raw CSV.** `scripts/download_data.py` downloads it into `data/raw/` (git-ignored).
- **Credit line to show in the app/README:** "AQI data: CPCB daily AQI bulletins, compiled by UrbanEmissions.info (GODL-India)."

### What a bulletin value means
Every bulletin PDF is headed `Air Quality Index on <date> @ 4 PM (Average of past 24 hours)`.
So the bulletin for day D is the city average for **4 PM on D-1 to 4 PM on D**.
Checked on the PDFs for 25 Oct 2026 and 22 Dec 2026.

## City coordinates
`config/cities.json`: latitude/longitude from the Open-Meteo geocoding API (GeoNames data, CC BY 4.0),
top match per city name in India, checked 2026-12-23. These are city-centre points; weather is taken there.

## 2. Weather features: Open-Meteo Previous Runs API
- Endpoint: `https://previous-runs-api.open-meteo.com/v1/forecast`, variables with suffix `_previous_day1`.
- Open-Meteo docs: `_previous_day1` "is the value that was predicted 24 hours before valid time".
  These are **forecasts**, not observations. <https://open-meteo.com/en/docs/previous-runs-api>
- Real start for Jaipur (checked): all used variables from **2024-01-19 17:00 IST**.
  `boundary_layer_height` returned no data in any model tried; `rain` only from 2024-12-06, so `precipitation` is used.
- **Licence:** API data under **CC BY 4.0** (<https://open-meteo.com/en/licence>). Free tier is **non-commercial**
  and rate-limited (10,000 calls/day). Attribution required: "Weather data by Open-Meteo.com" with a link.

## 3. Daily AQI after the CSV ends, and live AQI (Phase 5): the CPCB bulletin PDF itself
- URL (set `CPCB_BULLETIN_URL` in `.env`): `https://oldwebsite.cpcb.gov.in/upload/Downloads/AQI_Bulletin_{yyyymmdd}.pdf`
- The same document UrbanEmissions parsed, so it matches the training target.
  `scripts/compare_pdf_csv.py` compared 12 dates × 10 cities: 120 of 120 identical (AQI, category text, stations).
- PDFs are saved in `data/raw/cpcb_pdfs/` (git-ignored). Rows from PDFs have `source = cpcb_pdf`;
  rows from the CSV have `source = urbanemissions_csv`. PDFs are used only for dates after the CSV ends.
- The new site `cpcb.gov.in/upload/Downloads/...` returned an HTML page (not the PDF) when tested on 2026-12-23,
  and `cpcb.nic.in` redirects there. If the old-website mirror goes away, Phase 5 needs a new URL.
