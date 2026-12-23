"""Saving/loading the final models, and SHAP adding up to the predicted change."""
import numpy as np
import pandas as pd
import pytest

from kalkihawa.final_model import SavedModels, group_city_columns, save_models, train_models
from kalkihawa.folds import LockedTestSetError
from kalkihawa.models import fit_predict, numeric_columns

CONFIG = {"model": "xgboost", "target": "change", "scope": "shared", "weather": True}
PARAMS = {"max_depth": 3, "learning_rate": 0.1, "n_estimators": 50}
SEEDS = [42, 43, 44]


def frame(start, n, seed):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({c: rng.normal(100, 20, n) for c in numeric_columns(True)})
    df.loc[::7, "temp_mean"] = np.nan  # gaps, so the median fill is exercised
    df["date"] = pd.date_range(start, periods=n)
    df["city"] = ["A", "B", "C"] * (n // 3)
    df["actual"] = df["aqi_today"] + 0.5 * df["wind_speed_mean"] - 50 + rng.normal(0, 10, n)
    return df


@pytest.fixture(scope="module")
def saved(tmp_path_factory):
    train = frame("2024-03-01", 300, 1)
    pipes = train_models(train, CONFIG, PARAMS, SEEDS)
    folder = tmp_path_factory.mktemp("models")
    save_models(pipes, SEEDS, folder, {"note": "test"})
    return train, pipes, SavedModels(folder)


def test_saved_files_are_native_xgboost_plus_metadata(saved):
    _, _, models = saved
    assert models.seeds == SEEDS
    assert models.meta["note"] == "test"
    assert models.meta["cities"] == ["A", "B", "C"]
    assert len(models.meta["feature_order"]) == len(numeric_columns(True)) + 3


def test_reloaded_models_predict_exactly_like_in_memory_and_fit_predict(saved):
    train, pipes, models = saved
    new = frame("2025-02-01", 60, 2)
    columns = numeric_columns(True) + ["city"]
    in_memory = np.mean([np.clip(p.predict(new[columns]) + new["aqi_today"].to_numpy(), 0, 500) for p in pipes], axis=0)
    assert np.array_equal(models.predict(new), in_memory)
    # and the same as the code path the final test used
    assert np.array_equal(models.predict(new), fit_predict(train, new, CONFIG, PARAMS, seeds=SEEDS))


def test_base_value_plus_shap_equals_predicted_change(saved):
    _, _, models = saved
    new = frame("2025-02-01", 60, 2)
    base, values = models.shap_values(new)
    change = models.predicted_change_per_model(new).mean(axis=0)
    assert base + values.sum(axis=1) == pytest.approx(change, abs=1e-3)
    # predicted AQI = today + change (nothing is clipped in this example)
    assert models.predict(new) == pytest.approx(new["aqi_today"] + base + values.sum(axis=1), abs=1e-3)
    # the SHAP values are not trivially zero
    assert np.abs(values).sum(axis=1).min() > 0


def test_grouping_city_columns_keeps_the_total(saved):
    _, _, models = saved
    new = frame("2025-02-01", 30, 3)
    _, values = models.shap_values(new)
    grouped = group_city_columns(values, models.meta["feature_order"])
    assert "city" in grouped.columns and not any(c.startswith("city=") for c in grouped.columns)
    assert grouped.sum(axis=1).to_numpy() == pytest.approx(values.sum(axis=1), abs=1e-9)


def test_final_models_refuse_test_rows_for_training():
    train = frame("2025-12-01", 60, 4)  # runs into 2026
    with pytest.raises(LockedTestSetError):
        train_models(train, CONFIG, PARAMS, [42])


# ---------------- hash check on load ----------------
from kalkihawa.final_model import ModelFilesChangedError, file_hashes  # noqa: E402


@pytest.fixture()
def model_copy(saved, tmp_path):
    """A fresh copy of the small saved models, so tests can damage it."""
    import shutil
    _, _, models = saved
    folder = tmp_path / "copy"
    shutil.copytree(models.folder, folder)
    return folder


def test_models_load_when_hashes_match(model_copy):
    models = SavedModels(model_copy, expected_sha256=file_hashes(model_copy))
    assert len(models.boosters) == len(SEEDS)


def test_changed_model_file_is_refused(model_copy):
    expected = file_hashes(model_copy)
    path = model_copy / "seed_43.ubj"
    data = bytearray(path.read_bytes())
    data[-1] ^= 1  # flip one bit
    path.write_bytes(bytes(data))
    with pytest.raises(ModelFilesChangedError, match="seed_43.ubj has changed"):
        SavedModels(model_copy, expected_sha256=expected)


def test_missing_or_extra_model_file_is_refused(model_copy):
    expected = file_hashes(model_copy)
    (model_copy / "seed_44.ubj").unlink()
    (model_copy / "seed_99.ubj").write_bytes(b"x")
    with pytest.raises(ModelFilesChangedError, match="missing seed_44.ubj.*unexpected file seed_99.ubj"):
        SavedModels(model_copy, expected_sha256=expected)


def test_committed_phase3b_hash_file_lists_ten_models_and_metadata():
    import json
    from kalkihawa.final_model import version_file
    info = json.loads(version_file("phase3b").read_text(encoding="utf-8"))
    assert info["model_version"] == "phase3b" and info["folder"] == "models/phase3b"
    assert sorted(info["sha256"]) == ["metadata.json"] + [f"seed_{s}.ubj" for s in range(42, 52)]
    assert all(len(h) == 64 for h in info["sha256"].values())
