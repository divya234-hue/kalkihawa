"""Every result number in README.md must come from the committed 2026 test report. These tests read both files."""
import json
import re

from kalkihawa.config import ROOT

README = (ROOT / "README.md").read_text(encoding="utf-8")
REPORT = (ROOT / "reports" / "phase3b_test_results.md").read_text(encoding="utf-8")
SUMMARY = json.loads((ROOT / "reports" / "phase3b_test_summary.json").read_text(encoding="utf-8"))


def test_headline_mae_numbers_match_the_report():
    mae = SUMMARY["mae"]
    model, persistence = f"{mae['avg_city_model']:.2f}", f"{mae['avg_city_persistence']:.2f}"
    low, high = mae["improvement_95_interval"]
    assert f"**{model} / {persistence} / 19.11**" in REPORT            # the report itself has these numbers
    assert f"| **{model}** | {persistence} | 19.11 |" in README
    assert f"**{mae['improvement']:+.2f}**" in README
    assert f"**[{low:+.2f}, {high:+.2f}]**" in README
    assert f"**{mae['cities_where_model_wins']} of 10** cities" in README


def test_every_city_row_in_the_readme_matches_the_report():
    rows = re.findall(r"^\| (\w+) \| ([\d.]+) \| ([\d.]+) \|$", README, flags=re.MULTILINE)
    assert len(rows) == 10
    for city, model, persistence in rows:
        assert f"| {city} | 355 | {model} / {persistence} /" in REPORT, city


def test_alert_and_new_alert_counts_match_the_report():
    for counts in ("TP 152, FP 59, FN 45", "TP 135, FP 61, FN 62", "TP 31, FP 32, FN 34", "TP 27, FP 37, FN 38"):
        assert counts in README
        assert counts.replace(",", "") in REPORT, counts
    assert "| Model, frozen cutoff | 15 / 24 | 5 / 38 | 20 / 62 |" in REPORT and "caught 20 of 62" in README
    assert "| 7-day mean, > 200 | 12 / 24 | 2 / 38 | 14 / 62 |" in REPORT and "mean caught 14" in README


def test_readme_has_the_live_link_and_never_says_safe_air():
    assert "**Live site:** https://kalkihawa.pages.dev" in README
    assert "TODO" not in README
    assert "schedule is **switched off**" not in README
    assert "does **not** mean the air is safe" in README
    assert "air is safe." not in README.replace("does **not** mean the air is safe", "")


def test_licence_is_mit_and_covers_only_the_code():
    licence = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert licence.startswith("MIT License")
    assert "Copyright (c) 2026 Divya Bharti" in licence
    assert "[MIT](LICENSE)" in README
    assert "covers only the code" in README
    assert "keep their own licences" in README


def test_the_readme_screenshot_is_the_one_screenshot_not_ignored():
    import subprocess
    shot = re.search(r"\]\((frontend/screenshots/[^)]+\.png)\)", README).group(1)
    assert (ROOT / shot).is_file()

    def ignored(path):
        return subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT).returncode == 0

    assert not ignored(shot)
    assert ignored("frontend/screenshots/delhi-wide-en.png")


def test_social_preview_uses_full_addresses():
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert '<meta property="og:url" content="https://kalkihawa.pages.dev/" />' in html
    assert '<meta property="og:image" content="https://kalkihawa.pages.dev/og-image.png" />' in html
    assert (ROOT / "frontend" / "public" / "og-image.png").exists()
    assert "TODO" not in html
