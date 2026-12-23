"""Freezing the final setup before the test, and checking it is unchanged when the test runs."""
import hashlib
import json
import platform
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

from kalkihawa.config import PROCESSED_DIR, REPORTS_DIR, ROOT

FROZEN_FILE = ROOT / "config" / "frozen_phase3b.json"
LOCK_FILE = REPORTS_DIR / "phase3b_test_run.json"
PACKAGES = ["pandas", "numpy", "scikit-learn", "xgboost", "scipy", "requests", "pypdf", "python-dotenv", "pytest"]


class AlreadyRunError(RuntimeError):
    """The final test has already been run once."""


class FrozenMismatchError(RuntimeError):
    """Something differs from the frozen config (code, data or package versions)."""


def package_versions() -> dict:
    return {"python": platform.python_version(), **{name: version(name) for name in PACKAGES}}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def input_files(city_slugs: list) -> list:
    """Every data file the final test reads."""
    files = [PROCESSED_DIR / "all_cities.csv", PROCESSED_DIR / "aqi_all_cities_full_history.csv"]
    files += [ROOT / "data" / "raw" / "open_meteo" / f"{slug}_previous_day1_hourly.csv" for slug in city_slugs]
    return files


def relative(path: Path) -> str:
    return Path(path).resolve().relative_to(ROOT).as_posix()


def load_frozen(path: Path = FROZEN_FILE) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def check_matches(frozen: dict) -> None:
    """Raise if installed packages or input data differ from what was frozen."""
    problems = []
    installed = package_versions()
    for name, frozen_version in frozen["package_versions"].items():
        if installed.get(name) != frozen_version:
            problems.append(f"package {name}: frozen {frozen_version}, installed {installed.get(name)}")
    for rel_path, frozen_hash in frozen["input_files_sha256"].items():
        path = ROOT / rel_path
        if not path.exists():
            problems.append(f"missing input file {rel_path}")
        elif sha256(path) != frozen_hash:
            problems.append(f"input file changed since freezing: {rel_path}")
    if problems:
        raise FrozenMismatchError("Refusing to run, the setup is not the frozen one:\n- " + "\n- ".join(problems))


def check_not_run(lock_file: Path = LOCK_FILE, override_reason: str = None) -> None:
    """Refuse if the test was already run, unless an explicit reason to re-run is given."""
    if lock_file.exists() and not override_reason:
        previous = json.loads(lock_file.read_text(encoding="utf-8"))
        raise AlreadyRunError(
            f"The final test already ran at {previous['runs'][-1]['started']}. Results must not be re-run "
            "to get a better number. To re-run anyway (e.g. after a crash), pass "
            "--override-rerun \"<reason>\"; the reason is recorded in the lock file and the report."
        )


def write_lock(frozen_hash: str, git_commit: str, override_reason: str = None, lock_file: Path = LOCK_FILE) -> dict:
    """Record the run BEFORE test rows are touched, so a crashed run still counts as a run."""
    runs = json.loads(lock_file.read_text(encoding="utf-8"))["runs"] if lock_file.exists() else []
    entry = {"started": datetime.now().isoformat(timespec="seconds"), "frozen_config_sha256": frozen_hash,
             "git_commit": git_commit, "override_reason": override_reason}
    runs.append(entry)
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    lock_file.write_text(json.dumps({"runs": runs}, indent=2) + "\n", encoding="utf-8")
    return entry
