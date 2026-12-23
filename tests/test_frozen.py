import json

import pytest

from kalkihawa.frozen import (
    AlreadyRunError, FrozenMismatchError, check_matches, check_not_run, package_versions, sha256, write_lock,
)


def test_first_run_is_allowed_and_second_is_refused(tmp_path):
    lock = tmp_path / "lock.json"
    check_not_run(lock)                          # no lock yet: fine
    write_lock("abc", "commit1", lock_file=lock)
    with pytest.raises(AlreadyRunError, match="override-rerun"):
        check_not_run(lock)


def test_override_reason_allows_rerun_and_is_recorded(tmp_path):
    lock = tmp_path / "lock.json"
    write_lock("abc", "commit1", lock_file=lock)
    check_not_run(lock, override_reason="crashed half way")  # does not raise
    write_lock("abc", "commit1", "crashed half way", lock_file=lock)
    runs = json.loads(lock.read_text())["runs"]
    assert len(runs) == 2
    assert runs[0]["override_reason"] is None
    assert runs[1]["override_reason"] == "crashed half way"


def test_changed_input_file_is_refused(tmp_path):
    data = tmp_path / "data.csv"
    data.write_text("a,b\n1,2\n")
    frozen = {"package_versions": package_versions(), "input_files_sha256": {str(data): sha256(data)}}
    check_matches(frozen)                        # unchanged: fine
    data.write_text("a,b\n1,3\n")
    with pytest.raises(FrozenMismatchError, match="changed since freezing"):
        check_matches(frozen)


def test_different_package_version_is_refused():
    frozen = {"package_versions": {**package_versions(), "xgboost": "0.0.1"}, "input_files_sha256": {}}
    with pytest.raises(FrozenMismatchError, match="xgboost"):
        check_matches(frozen)


def test_real_frozen_file_is_complete():
    from kalkihawa.frozen import load_frozen
    frozen = load_frozen()
    assert frozen["training_target_dates"] == ["2024-01-20", "2025-12-31"]
    assert frozen["test_target_dates"] == ["2026-01-01", "2026-12-23"]
    assert frozen["warnings"]["alert_cutoff_model"] == 190
    assert frozen["model"]["seeds"] == list(range(42, 52))
    assert all(entry["before_test_opened"] for entry in frozen["change_log"])
    assert set(frozen["criteria"]) == {"a", "b", "c", "d"}
    assert len(frozen["input_files_sha256"]) == 12
