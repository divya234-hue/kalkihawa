import pandas as pd
import pytest

from kalkihawa.aqi_data import (
    SOURCE_CSV, SOURCE_PDF, city_rows, clean_aqi, combine_sources, find_duplicates, missing_dates,
    pdf_rows_to_frame,
)

JAIPUR = {"name": "Jaipur", "csv_name": "Jaipur"}
MUMBAI = {"name": "Mumbai", "csv_name": "Mumbai"}


def make_rows(rows):
    df = pd.DataFrame(rows, columns=["city", "date", "no_stations", "aqi_category", "aqi", "prominent_pollutant"])
    df["date"] = pd.to_datetime(df["date"])
    df["source"] = SOURCE_CSV
    return df


def test_city_rows_matches_exact_name_only():
    all_india = make_rows([
        ["Jaipur", "2024-01-01", 6, "Moderate", 150, "PM2.5"],
        [" jaipur ", "2024-01-02", 6, "Moderate", 155, "PM2.5"],
        ["Mumbai", "2024-01-01", 20, "Moderate", 120, "PM10"],
        ["Navi Mumbai", "2024-01-01", 5, "Poor", 230, "PM10"],
    ]).drop(columns="source")
    jaipur = city_rows(all_india, JAIPUR)
    mumbai = city_rows(all_india, MUMBAI)
    assert jaipur["aqi"].tolist() == [150, 155]
    assert set(jaipur["city"]) == {"Jaipur"}
    assert mumbai["aqi"].tolist() == [120]  # Navi Mumbai's 230 is NOT Mumbai


def test_exact_duplicates_are_collapsed():
    df = make_rows([
        ["Jaipur", "2024-01-01", 6, "Moderate", 150, "PM2.5"],
        ["Jaipur", "2024-01-01", 6, "Moderate", 150, "PM2.5"],
        ["Jaipur", "2024-01-02", 6, "Poor", 210, "PM2.5"],
    ])
    assert find_duplicates(df)["exact_duplicate_rows"] == 1
    out = clean_aqi(df)
    assert out["aqi"].tolist() == [150, 210]


def test_conflicting_duplicates_stop_the_pipeline():
    df = make_rows([
        ["Jaipur", "2024-01-01", 6, "Moderate", 150, "PM2.5"],
        ["Jaipur", "2024-01-01", 6, "Moderate", 160, "PM2.5"],
    ])
    with pytest.raises(ValueError, match="conflicting"):
        clean_aqi(df)


def test_same_date_in_two_cities_is_not_a_duplicate():
    df = make_rows([
        ["Jaipur", "2024-01-01", 6, "Moderate", 150, "PM2.5"],
        ["Mumbai", "2024-01-01", 20, "Moderate", 120, "PM10"],
    ])
    assert find_duplicates(df)["conflicting"] == []
    assert len(clean_aqi(df)) == 2


def test_out_of_range_aqi_stops_the_pipeline():
    df = make_rows([["Jaipur", "2024-01-01", 6, "Severe", 600, "PM2.5"]])
    with pytest.raises(ValueError, match="0-500"):
        clean_aqi(df)


def test_gaps_are_reported_not_filled():
    df = make_rows([
        ["Jaipur", "2024-01-01", 6, "Moderate", 150, "PM2.5"],
        ["Jaipur", "2024-01-04", 6, "Moderate", 170, "PM2.5"],
    ])
    out = clean_aqi(df)
    assert len(out) == 2  # no rows invented for 2 and 3 January
    gaps = missing_dates(out["date"], "2024-01-01", "2024-01-04")
    assert gaps == [pd.Timestamp("2024-01-02"), pd.Timestamp("2024-01-03")]


def test_category_is_recomputed_from_number():
    df = make_rows([["Jaipur", "2018-07-19", 3, "Satisfactory", 50, "O3"]])  # real boundary case
    out = clean_aqi(df)
    assert out["aqi_category"].iloc[0] == "Satisfactory"   # text as printed in bulletin
    assert out["category_from_aqi"].iloc[0] == "Good"      # our rule: 0-50 is Good


def test_pdf_rows_only_added_after_csv_end_and_labelled():
    csv_part = make_rows([["Jaipur", "2026-10-25", 5, "Moderate", 126, "PM10"]])
    pdf_part = pdf_rows_to_frame([
        {"city": "Jaipur", "date": "2026-10-25", "aqi": 999, "aqi_category": "x", "prominent_pollutant": "x",
         "stations_participated": 5, "stations_total": 6},   # same day as CSV: must be ignored
        {"city": "Jaipur", "date": "2026-10-26", "aqi": 140, "aqi_category": "Moderate",
         "prominent_pollutant": "PM2.5", "stations_participated": 6, "stations_total": 6},
    ])
    out = combine_sources(csv_part, pdf_part)
    assert out["aqi"].tolist() == [126, 140]
    assert out["source"].tolist() == [SOURCE_CSV, SOURCE_PDF]
    assert out["no_stations"].tolist() == [5, 6]
