"""Download CPCB daily bulletin PDFs and read city AQI values from them.

The bulletin PDF is the original document the UrbanEmissions CSV was built from, so values read
here are the same kind of number as the training target.
"""
import re
from io import BytesIO
from datetime import date, datetime
from pathlib import Path

from pypdf import PdfReader

from kalkihawa import http_client
from kalkihawa.config import CPCB_BULLETIN_URL, PDF_DIR

CATEGORY_WORDS = "Good|Satisfactory|Moderate|Poor|Very Poor|Severe"
HEADER = re.compile(r"Air Quality Index on (\w{3} \d{2}, \d{4}) @ 4 PM")


class NotAPdfError(RuntimeError):
    """The server answered, but with something that is not a PDF (usually an HTML page)."""


def bulletin_url(day: date, template: str = CPCB_BULLETIN_URL) -> str:
    return template.format(yyyymmdd=day.strftime("%Y%m%d"))


def pdf_path(day: date, folder: Path = PDF_DIR) -> Path:
    return Path(folder) / f"AQI_Bulletin_{day:%Y%m%d}.pdf"


PDF_TOTAL_SECONDS = 90  # whole download, all retries included (one PDF took ~7.5 min once)


def fetch_pdf_bytes(day: date, template: str = CPCB_BULLETIN_URL, total_seconds: float = PDF_TOTAL_SECONDS) -> bytes:
    """Download the bulletin for `day` into memory (nothing is written to disk), within total_seconds."""
    url = bulletin_url(day, template)
    response = http_client.get(url, timeout=30, total_seconds=total_seconds)
    if response.content[:4] != b"%PDF":
        content_type = response.headers.get("content-type", "unknown")
        kind = "an HTML page" if b"<html" in response.content[:2000].lower() else "a non-PDF file"
        raise NotAPdfError(
            f"Expected a PDF for {day} from {url}, but got {kind} (content-type: {content_type}). "
            "The bulletin may not be published yet, or CPCB moved the files: "
            "check the URL and set CPCB_BULLETIN_URL in .env."
        )
    return response.content


def download_pdf(day: date, folder: Path = PDF_DIR, template: str = CPCB_BULLETIN_URL) -> Path:
    """Save the bulletin for `day` in `folder` (skips if already saved). Returns the file path."""
    path = pdf_path(day, folder)
    if path.exists() and path.read_bytes()[:4] == b"%PDF":
        return path
    content = fetch_pdf_bytes(day, template)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def pdf_text(source) -> str:
    """Text of a bulletin PDF, from a file path or from the PDF's bytes."""
    reader = PdfReader(BytesIO(source) if isinstance(source, bytes) else str(source))
    return "\n".join(page.extract_text() for page in reader.pages)


def bulletin_date(text: str) -> date:
    header = HEADER.search(text)
    if not header:
        raise ValueError("Bulletin header 'Air Quality Index on ... @ 4 PM' not found")
    return datetime.strptime(header.group(1), "%b %d, %Y").date()


def parse_city(text: str, pdf_name: str) -> dict:
    """Find one city's row in bulletin text. The city name must start the row
    (after an optional serial number), so 'Navi Mumbai' is never read as 'Mumbai'."""
    row = re.compile(
        rf"^(?:\d+\s+)?{re.escape(pdf_name)}\s+({CATEGORY_WORDS})\s+(\d+)\s+(.+?)\s+(\d+)/(\d+)\s*$",
        re.MULTILINE,
    )
    matches = row.findall(text)
    day = bulletin_date(text)
    if not matches:
        raise ValueError(f"{pdf_name} not found in bulletin for {day}")
    if len(matches) > 1:
        raise ValueError(f"{pdf_name} appears {len(matches)} times in bulletin for {day}")
    category, aqi, pollutant, participated, total = matches[0]
    return {
        "date": day,
        "aqi": int(aqi),
        "aqi_category": category,
        "prominent_pollutant": pollutant,
        "stations_participated": int(participated),
        "stations_total": int(total),
    }


def read_bulletin(path: Path, cities: list, expected_day: date) -> tuple:
    """Read every configured city from one PDF file. Returns (rows, problems); never guesses a value."""
    return read_bulletin_text(pdf_text(path), cities, expected_day, Path(path).name)


def read_bulletin_text(text: str, cities: list, expected_day: date, label: str = "bulletin") -> tuple:
    """Read every configured city from bulletin text. Returns (rows, problems); never guesses a value.
    A bulletin for the wrong date is an error for the whole file."""
    if bulletin_date(text) != expected_day:
        raise ValueError(f"{label}: expected the bulletin for {expected_day} but the PDF says {bulletin_date(text)}")
    rows, problems = [], []
    for city in cities:
        try:
            row = parse_city(text, city["pdf_name"])
        except ValueError as error:
            problems.append(str(error))
            continue
        row["city"] = city["name"]
        rows.append(row)
    return rows, problems
