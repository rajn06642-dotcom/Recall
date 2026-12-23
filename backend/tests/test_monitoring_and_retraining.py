"""Isolated tests for privacy-conscious model monitoring, retraining, promotion, and rollback."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sklearn.dummy import DummyClassifier

from app.config import PROJECT_ROOT, Settings
from app.main import create_app
from app.repository import insert_prediction_log, list_prediction_logs
from app.services.features import CANDIDATE_FEATURES
from app.services.monitoring import compute_monitoring_report
from app.services.rate_limit import reset_rate_limiters
from app.services.training_export import anonymize_student_id

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.generate_synthetic import generate_dataset  # noqa: E402
from ml.registry import (  # noqa: E402
    compare_candidate_against_active,
    load_registry,
    promote_candidate,
    register_candidate,
    rollback_model,
    sha256_file,
)
from ml.retrain import retrain_candidate  # noqa: E402


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        gemini_model="gemini-2.5-flash",
        google_cloud_project=None,
        google_cloud_location="us-central1",
        gemini_api_key=None,
        gemini_timeout_seconds=10,
        gemini_max_retries=0,
        db_path=tmp_path / "mon_test.db",
        ml_model_path=tmp_path / "missing_model.joblib",
        ml_metrics_path=tmp_path / "missing_metrics.json",
        allowed_origins=("http://localhost:5173",),
        seed_demo_data=False,
        target_recall_threshold=0.70,
        default_initial_stability=8.0,
        min_stability_days=1.0,
        max_stability_days=180.0,
    )


def _register_and_headers(client: TestClient, email: str) -> tuple[str, dict[str, str]]:
    res = client.post(
        "/auth/register",
        json={"name": "Monitor Tester", "email": email, "password": "StrongPassword123!"},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    return data["student"]["id"], {"Authorization": f"Bearer {data['token']}"}


def test_consent_gated_pre_assessment_logging_and_deletion(tmp_path: Path) -> None:
    reset_rate_limiters()
    settings = _make_settings(tmp_path)
    app = create_app(settings)
    client = TestClient(app)

    student_id, headers = _register_and_headers(client, "consent@example.com")

    # 1. Default consent is False -> no prediction logs recorded
    c0 = client.get("/privacy/consent", headers=headers)
    assert c0.status_code == 200
    assert c0.json()["consent_granted"] is False

    q_no = client.get("/quiz/python-fundamentals?level=beginner&source=bank", headers=headers)
    assert q_no.status_code == 200
    assert list_prediction_logs(settings.db_path) == []

    # 2. Grant consent -> GET /quiz logs pending prediction BEFORE outcome exists
    c1 = client.post("/privacy/consent", json={"consent_granted": True}, headers=headers)
    assert c1.status_code == 200
    assert c1.json()["consent_granted"] is True

    q_yes = client.get("/quiz/python-fundamentals?level=beginner&source=bank&count=2", headers=headers)
    assert q_yes.status_code == 200
    pending_logs = list_prediction_logs(settings.db_path)
    assert len(pending_logs) == 1
    row = pending_logs[0]
    assert row["learner_pseudonym"] == anonymize_student_id(student_id)
    assert row["learner_pseudonym"] != student_id
    assert row["actual_outcome"] is None
    assert row["assessment_timestamp"] is None
    assert row["data_source"] == "real_consented"

    # 3. Submit first unassisted attempt -> resolves existing pending log
    sub1 = client.post(
        "/quiz/submit",
        json={"topic_id": "python-fundamentals", "level": "beginner", "answers": {}, "hints_used": []},
        headers=headers,
    )
    assert sub1.status_code == 200
    resolved_logs = list_prediction_logs(settings.db_path, only_resolved=True)
    assert len(resolved_logs) == 1
    r1 = resolved_logs[0]
    assert r1["attempt_kind"] == "first_unassisted"
    assert r1["prediction_timestamp"] <= r1["assessment_timestamp"]
    assert r1["actual_outcome"] in (0, 1)

    # 4. Same-day repeated attempt with hint -> classified as assisted_or_repeated
    sub2 = client.post(
        "/quiz/submit",
        json={"topic_id": "python-fundamentals", "level": "beginner", "answers": {}, "hints_used": ["q1"]},
        headers=headers,
    )
    assert sub2.status_code == 200
    all_resolved = list_prediction_logs(settings.db_path, only_resolved=True)
    assert len(all_resolved) == 2
    assert all_resolved[0]["attempt_kind"] == "assisted_or_repeated"

    # 5. Revoke consent and purge pseudonymous logs
    rev = client.post(
        "/privacy/consent",
        json={"consent_granted": False, "delete_existing_logs": True},
        headers=headers,
    )
    assert rev.status_code == 200
    assert rev.json()["purged_prediction_logs"] == 2
    assert list_prediction_logs(settings.db_path) == []


def test_monitoring_report_drift_missingness_history_and_sufficiency(tmp_path: Path) -> None:
    reset_rate_limiters()
    settings = _make_settings(tmp_path)
    app = create_app(settings)
    client = TestClient(app)
    _sid, headers = _register_and_headers(client, "monitor@example.com")

    # Insert isolated synthetic-like monitoring logs across history buckets
    for idx, (hist_cnt, pred, out, ml_pred, days_val) in enumerate(
        [
            (1, 0.80, 1, None, 2.0),
            (2, 0.70, 0, None, 3.0),
            (4, 0.65, 1, 0.62, 5.0),
            (7, 0.30, 0, 0.28, 35.0),
        ]
    ):
        insert_prediction_log(
            settings.db_path,
            {
                "learner_pseudonym": f"pseudo_{idx}",
                "topic_id": "python-fundamentals",
                "level": "beginner",
                "prediction_timestamp": f"2026-12-2{idx}T10:00:00+00:00",
                "scheduled_horizon_days": days_val,
                "model_version": "LogisticRegression-v2-20261223",
                "feature_snapshot": {"days_since_last_review": days_val, "last_quiz_score": 75.0},
                "formula_prediction": pred,
                "ml_prediction": ml_pred,
                "final_prediction": pred,
                "relevant_review_events": {"prior_event_count": hist_cnt},
                "data_source": "real_consented",
                "attempt_kind": "first_unassisted",
                "actual_outcome": out,
                "actual_score_pct": 80.0 if out == 1 else 30.0,
                "assessment_timestamp": f"2026-12-2{idx}T10:05:00+00:00",
            },
        )

    ref_metrics = {"feature_reference_stats": {"days_since_last_review": {"mean": 4.0, "std": 2.0}}}
    report = compute_monitoring_report(settings.db_path, reference_metrics=ref_metrics)

    assert report["counts"]["resolved"] == 4
    assert report["counts"]["first_unassisted"] == 4
    assert report["missing_data"]["ml_fallback_rate"] == 0.5
    assert report["calibration"]["ece"] is not None
    assert len(report["calibration"]["bins"]) == 5
    assert report["prediction_vs_outcome"]["brier_score"] is not None

    # Drift alert triggered on days_since_last_review (mean=11.25 vs ref mean=4.0, std=2.0 -> z > 2)
    days_dist = next(d for d in report["feature_distribution"] if d["feature"] == "days_since_last_review")
    assert days_dist["drift_alert"] is True

    # History buckets populated
    bucket_counts = {b["bucket"]: b["count"] for b in report["performance_by_history_size"]}
    assert bucket_counts["0-2 events (cold start)"] == 2
    assert bucket_counts["3-5 events"] == 1
    assert bucket_counts["6+ events"] == 1

    # Insufficient real data disclosure (< 50 samples)
    assert report["real_data_sufficiency"]["sufficient_for_promotion"] is False
    assert "insufficient" in report["real_data_sufficiency"]["limitation_note"].lower()

    # Endpoint check
    api_res = client.get("/monitoring/summary", headers=headers)
    assert api_res.status_code == 200
    assert api_res.json()["counts"]["resolved"] == 4


def test_isolated_retraining_promotion_gate_and_rollback(tmp_path: Path) -> None:
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    # 1. Train initial candidate on smaller sample and promote it as baseline v1
    res_v1 = retrain_candidate(
        artifacts_dir=artifacts_dir,
        synthetic_events=1000,
        candidate_version="cand-v1",
        model_family="logistic_regression",
        seed=10,
    )
    assert not (artifacts_dir / "model.joblib").exists()  # Never auto-promotes!

    eval_df = generate_dataset(n_histories=250, seed=99, save_csv=False)
    promote_candidate(artifacts_dir, "cand-v1", eval_df=eval_df, sync_backend=False)
    v1_sha = sha256_file(artifacts_dir / "model.joblib")
    assert load_registry(artifacts_dir)["active_version"] == "cand-v1"

    # 2. Register a deliberately degraded dummy candidate -> comparison & promotion must block it
    bad_dir = artifacts_dir / "candidates" / "bad-cand"
    bad_dir.mkdir(parents=True, exist_ok=True)
    features = [f for f in CANDIDATE_FEATURES if f in eval_df.columns]
    dummy = DummyClassifier(strategy="uniform", random_state=1).fit(eval_df[features], eval_df["recalled_correctly"])
    joblib.dump({"model": dummy, "version": "bad-cand", "features": features}, bad_dir / "model.joblib")
    (bad_dir / "metrics.json").write_text(json.dumps({"selected_model": "bad-cand", "brier_score": 0.30}), encoding="utf-8")
    register_candidate(artifacts_dir, bad_dir, version="bad-cand", data_source="synthetic", metrics={"brier_score": 0.30})

    cmp_bad = compare_candidate_against_active(artifacts_dir, "bad-cand", eval_df)
    assert cmp_bad["passed"] is False
    with pytest.raises(RuntimeError, match="Promotion blocked"):
        promote_candidate(artifacts_dir, "bad-cand", eval_df=eval_df, sync_backend=False)

    # 3. Train a stronger v2 candidate on larger sample, promote, and safely roll back to cand-v1
    res_v2 = retrain_candidate(
        artifacts_dir=artifacts_dir,
        synthetic_events=6000,
        candidate_version="cand-v2",
        model_family="logistic_regression",
        seed=10,
    )
    assert res_v2["candidate"]["status"] == "candidate"
    # Active model is still cand-v1 before explicit promotion
    assert load_registry(artifacts_dir)["active_version"] == "cand-v1"

    promote_candidate(artifacts_dir, "cand-v2", eval_df=eval_df, sync_backend=False)
    assert load_registry(artifacts_dir)["active_version"] == "cand-v2"

    rb = rollback_model(artifacts_dir, target_version="cand-v1", sync_backend=False)
    assert rb["restored_version"] == "cand-v1"
    assert load_registry(artifacts_dir)["active_version"] == "cand-v1"
    assert sha256_file(artifacts_dir / "model.joblib") == v1_sha


def test_retrain_refuses_unconsented_real_data(tmp_path: Path) -> None:
    bad_jsonl = tmp_path / "unconsented.jsonl"
    bad_jsonl.write_text(json.dumps({"data_source": "unconsented_scrape", "recalled_correctly": 1}) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="real_consented"):
        retrain_candidate(
            artifacts_dir=tmp_path / "artifacts",
            synthetic_events=0,
            real_jsonl=bad_jsonl,
        )
