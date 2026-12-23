import pytest

from kalkihawa.categories import aqi_category, is_alert


@pytest.mark.parametrize(
    "aqi, expected",
    [
        (0, "Good"), (50, "Good"),
        (51, "Satisfactory"), (100, "Satisfactory"),
        (101, "Moderate"), (200, "Moderate"),
        (201, "Poor"), (300, "Poor"),
        (301, "Very Poor"), (400, "Very Poor"),
        (401, "Severe"), (500, "Severe"),
    ],
)
def test_category_boundaries(aqi, expected):
    assert aqi_category(aqi) == expected


def test_decimal_aqi_is_rounded():
    assert aqi_category(50.4) == "Good"
    assert aqi_category(50.6) == "Satisfactory"


@pytest.mark.parametrize("bad", [-1, 501])
def test_out_of_range_raises(bad):
    with pytest.raises(ValueError):
        aqi_category(bad)


def test_alert_only_above_200():
    assert is_alert(200) is False
    assert is_alert(201) is True
