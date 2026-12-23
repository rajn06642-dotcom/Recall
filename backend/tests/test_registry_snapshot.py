"""Direct training should preserve earlier snapshots for rollback."""
import json

import joblib
import pytest

from ml.registry import record_trained_model, rollback_model, sha256_file


def test_direct_training_snapshots(tmp_path):
    model = tmp_path / "model.joblib"
    for version in ("first", "second"):
        joblib.dump({"version": version}, model)
        (tmp_path / "metrics.json").write_text(json.dumps({"version": version}))
        registry = record_trained_model(tmp_path)
        assert registry["active_version"] == version
        assert registry["models"][-1]["sha256"] == sha256_file(model)
        assert record_trained_model(tmp_path) == registry

    assert registry["models"][0]["status"] == "archived"
    joblib.dump({"version": "second", "changed": True}, model)
    with pytest.raises(ValueError, match="Duplicate model version"):
        record_trained_model(tmp_path)
    rollback_model(tmp_path)
    assert joblib.load(model)["version"] == "first"
    assert json.loads((tmp_path / "metrics.json").read_text())["version"] == "first"
