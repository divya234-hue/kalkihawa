"""The manual live-check workflow installs only a few packages, chosen by a grep over the requirements files.
These tests read the workflow file itself, do the same grep in Python, and check that every outside package
the live check imports (directly or through our own modules) is installed by it. No network, no GitHub."""
import ast
import re
import sys
from importlib.metadata import packages_distributions, requires
from pathlib import Path

from kalkihawa.config import ROOT

WORKFLOW = ROOT / ".github" / "workflows" / "live-check.yml"
ENTRY = ROOT / "scripts" / "live_check.py"


def install_line() -> str:
    lines = [line.strip() for line in WORKFLOW.read_text(encoding="utf-8").splitlines() if "pip install" in line]
    assert len(lines) == 1, "expected exactly one pip install line in the live-check workflow"
    return lines[0]


def grep_packages(line: str) -> dict:
    """Do what `grep -hE '<pattern>' <files>` in the install line does. Returns {package name: 'name==version'}."""
    match = re.search(r"grep -h?E '([^']+)' ([^)]+)\)", line)
    assert match, f"cannot read the grep in: {line}"
    pattern, files = re.compile(match.group(1)), match.group(2).split()
    found = {}
    for name in files:
        for row in (ROOT / name).read_text(encoding="utf-8").splitlines():
            if pattern.search(row):
                found[row.split("==")[0].lower()] = row.strip()
    return found


def needed_distributions() -> set:
    """Outside packages imported by live_check.py and, recursively, by every kalkihawa module it imports."""
    to_read, seen, modules = [ENTRY], set(), set()
    while to_read:
        path = to_read.pop()
        if path in seen:
            continue
        seen.add(path)
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                # `from kalkihawa import http_client` imports the MODULE kalkihawa.http_client
                names = [node.module] + ([f"{node.module}.{a.name}" for a in node.names]
                                         if node.module.startswith("kalkihawa") else [])
            else:
                names = []
            for name in names:
                if name.startswith("kalkihawa"):
                    parts = name.split(".")
                    for file in (ROOT / "src" / Path(*parts).with_suffix(".py"), ROOT / "src" / Path(*parts) / "__init__.py"):
                        if file.exists():  # a name like kalkihawa.config.ROOT is not a file: skipped
                            to_read.append(file)
                else:
                    modules.add(name.split(".")[0])
    outside = {m for m in modules if m not in sys.stdlib_module_names}
    mapping = packages_distributions()
    return {mapping[m][0].lower() for m in outside}



def with_dependencies(packages: set) -> set:
    """The packages plus everything they require (from their installed metadata), e.g. requests -> urllib3."""
    result, todo = set(), list(packages)
    while todo:
        name = todo.pop()
        if name in result:
            continue
        result.add(name)
        for req in requires(name) or []:
            if "extra ==" not in req:  # optional extras are not installed
                todo.append(re.split(r"[ ;<>=!~\[]", req, maxsplit=1)[0].lower())
    return result


def test_the_live_check_installs_every_package_it_imports():
    needed = needed_distributions()
    installed = grep_packages(install_line())
    assert {"pandas", "requests", "pypdf", "python-dotenv"} <= needed  # the walk really found the imports
    missing = needed - with_dependencies(set(installed))
    assert not missing, f"live-check workflow would not install: {sorted(missing)}"
    assert all("==" in pin for pin in installed.values())  # pinned versions only


def test_the_old_one_file_grep_would_miss_python_dotenv():
    # the exact line that failed on GitHub: same pattern, but only requirements.txt
    old = "pip install $(grep -E '^(pandas|numpy|requests|pypdf|python-dotenv)==' requirements.txt)"
    assert needed_distributions() - with_dependencies(set(grep_packages(old))) == {"python-dotenv"}


def test_grep_reads_both_requirements_files_without_file_names():
    line = install_line()
    assert "grep -hE" in line and "requirements.txt" in line and "requirements-api.txt" in line
    assert grep_packages(line)["python-dotenv"] == "python-dotenv==1.2.4"


# ---------------- the CI workflow (tests and build on every push) ----------------
CI = ROOT / ".github" / "workflows" / "ci.yml"


def test_ci_runs_on_push_and_pull_request_without_secrets():
    text = CI.read_text(encoding="utf-8")
    assert "\n  push:" in text and "\n  pull_request:" in text
    assert "secrets." not in text            # no GitHub Secrets at all
    assert "contents: read" in text          # read-only token
    assert "DATABASE_URL: postgresql://ci:" in text and "neon" not in text.lower()


def test_ci_runs_the_database_tests_against_a_throwaway_test_database():
    text = CI.read_text(encoding="utf-8")
    assert "image: postgres:" in text
    url = re.search(r"TEST_DATABASE_URL: (\S+)", text).group(1)
    assert url.startswith("postgresql://") and url.endswith("/kalkihawa_test")  # tests only wipe *_test databases
    assert 'grep -q "SKIPPED"' in text      # a skipped database test fails the job


def test_ci_never_runs_the_live_downloads_or_the_final_test():
    text = CI.read_text(encoding="utf-8")
    for script in ("live_check.py", "daily_job.py", "final_test.py", "db_setup.py"):
        assert script not in text


def test_ci_checks_the_website_and_the_docker_image():
    text = CI.read_text(encoding="utf-8")
    for step in ("npm ci", "npm run lint", "npm run typecheck", "npm test", "npm run build", "npx playwright test",
                 "docker build"):
        assert step in text, step


def test_ci_runs_the_scheduler_worker_tests():
    text = CI.read_text(encoding="utf-8")
    assert "working-directory: scheduler" in text and "node --test" in text


# ---------------- the daily job workflow ----------------
DAILY = ROOT / ".github" / "workflows" / "daily-job.yml"


def ist_times(text: str) -> list:
    times = []
    for minute, hour in re.findall(r'- cron: "(\d+) (\d+) \* \* \*"', text):
        total = int(hour) * 60 + int(minute) + 330   # UTC + 5:30
        times.append((total // 60 % 24, total % 60))
    return times


def test_github_schedule_is_only_a_backup_inside_the_window_and_away_from_the_hour():
    text = DAILY.read_text(encoding="utf-8")
    times = ist_times(text)
    assert len(times) == 3
    for hour, minute in times:
        assert (17, 30) <= (hour, minute) < (21, 0), (hour, minute)   # inside the 17:30-21:00 IST window
    for minute, _ in re.findall(r'- cron: "(\d+) (\d+) \* \* \*"', text):
        assert minute not in ("0", "00"), "GitHub is busiest at the start of the hour"


def test_final_run_is_decided_by_the_job_not_by_which_cron_fired():
    text = DAILY.read_text(encoding="utf-8")
    assert "github.event.schedule" not in text and "--final-run" not in text and "FINAL_RUN" not in text
    assert "run: python scripts/daily_job.py   #" in text


def test_dry_run_and_real_run_read_dry_run_the_same_way_from_the_tab_and_from_the_api():
    # From the Actions tab inputs.dry_run is a boolean; from the API (the Worker) it may be the text "false".
    # format() turns both into the same text, so exactly one of the two steps runs.
    text = DAILY.read_text(encoding="utf-8")
    assert "format('{0}', inputs.dry_run) != 'false'" in text      # dry run step
    assert "format('{0}', inputs.dry_run) == 'false'" in text      # real run step
    assert "!inputs.dry_run" not in text


def test_the_healthcheck_ping_needs_all_10_saved_and_keeps_its_url_secret():
    text = DAILY.read_text(encoding="utf-8")
    assert "if: steps.real.outputs.status == 'ok'" in text
    assert "HEALTHCHECK_PING_URL: ${{ secrets.HEALTHCHECK_PING_URL }}" in text
    assert "echo \"$HEALTHCHECK_PING_URL\"" not in text and "set -x" not in text   # never printed
