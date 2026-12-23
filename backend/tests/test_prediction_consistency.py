"""Cross-check stored history, forecast curves and classifier fallback behavior."""

from datetime import date, timedelta
from unittest.mock import MagicMock

import joblib
import pytest

from app import mongo_store, repository
from app.services import ml_service
from app.services.features import extract_features_before_event
from app.services.ml_service import RetentionMLService
from app.services.retention import replay_adaptive_memory

DAY = date(2026, 1, 20)
EVENTS = [(DAY - timedelta(days=d), 85.0, None) for d in (6, 3, 0)]


class Classifier:
    def predict_proba(self, frame):
        return [[0.15, 0.85] for _ in range(len(frame))]


def service(tmp_path):
    path = tmp_path / "model.joblib"
    joblib.dump({"model": Classifier(), "version": "test"}, path)
    return RetentionMLService(path, tmp_path / "metrics.json")


def test_rolling_windows_advance_and_exclude_future():
    assert extract_features_before_event(3, EVENTS, 8)["reviews_last_7d"] == 0
    assert extract_features_before_event(3, EVENTS, 31)["reviews_last_30d"] == 0
    assert extract_features_before_event(3, EVENTS, 2, as_of=DAY - timedelta(days=1))["review_count"] == 2


def test_curve_matches_today_and_excludes_future(tmp_path):
    svc = service(tmp_path)
    today = DAY + timedelta(days=2)
    future = [(today + timedelta(days=1), 0, None)]
    pred = svc.predict_hybrid(3, EVENTS + future, today)
    assert pred == svc.predict_hybrid(3, EVENTS, today)
    assert svc.predict_hybrid(3, future, today).final_recall == 0.5
    state = replay_adaptive_memory(3, EVENTS, as_of=today)
    formula, curve = svc.predict_memory_curve(3, EVENTS, state, list(range(91)))
    assert pred.formula_recall == formula[2]
    assert pred.final_recall == curve[2][1]
    assert pred.ml_weight > 0
    due = next(i for i, point in enumerate(curve) if point[1] <= 0.7)
    assert pred.next_review_date == (DAY + timedelta(days=due)).isoformat()


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -0.1, 1.1])
def test_invalid_probability_falls_back(tmp_path, monkeypatch, bad):
    svc = service(tmp_path)
    monkeypatch.setattr(svc._model, "predict_proba", lambda frame: [[0, bad]] * len(frame))
    pred = svc.predict_hybrid(3, EVENTS, DAY)
    assert pred.final_recall == pred.formula_recall
    assert pred.ml_weight == 0
    assert svc.predict_recall(3, EVENTS, 1) is None


def test_curve_builds_one_feature_row_per_day(tmp_path, monkeypatch):
    svc = service(tmp_path)
    extract = MagicMock(wraps=extract_features_before_event)
    monkeypatch.setattr(ml_service, "extract_features_before_event", extract)
    svc.predict_recall_curve(3, EVENTS, [0, 1, 2], [0.9, 0.8, 0.7])
    assert extract.call_count == 3


def test_model_reload_drops_stale_metrics(tmp_path):
    svc = service(tmp_path)
    for invalid in ('{"ece":null}', '[]', '{"version":"old","ece":0.7}'):
        svc.metrics_path.write_text(invalid)
        svc.reload()
        assert "ece" not in svc.get_metrics()
    svc.metrics_path.write_text('{"ece":0.2}')
    svc.reload()
    assert svc.get_metrics()["ece"] == 0.2
    svc.model_path.unlink()
    svc.reload()
    assert not svc.get_metrics()["model_loaded"]
    assert "ece" not in svc.get_metrics()
    joblib.dump({"model": None}, svc.model_path)
    svc.reload()
    assert not svc.model_loaded


def test_failed_quiz_and_historical_cutoff(tmp_path):
    db = tmp_path / "review.db"
    tid = repository.add_topic(db, "Math", "Sequences", difficulty=3)
    repository.log_quiz_attempt(db, tid, DAY.isoformat(), 0, 5)
    repository.log_quiz_attempt(db, tid, (DAY + timedelta(days=1)).isoformat(), 100, 5)
    snap, = repository.get_topic_risk_snapshots(db, as_of=DAY)
    assert snap.retention == 0.1
    assert snap.last_quiz_score_pct == 0
    assert snap.forgetting_window_date == DAY.isoformat()
    assert len(snap.history) == len(snap.events) == 1
    series, _, _ = repository.get_progress_series(db, days=1, as_of=DAY)
    assert series[0]["avg_retention"] == snap.retention


def test_mongo_progress_uses_historical_events(monkeypatch, tmp_path):
    db = {name: MagicMock() for name in ("topics", "quiz_attempts", "flagged_questions")}
    db["topics"].find.return_value = [{"id": "1", "title": "Topic", "difficulty": 3}]
    monkeypatch.setattr(mongo_store, "is_mongo_enabled", lambda: True)
    monkeypatch.setattr(mongo_store, "get_mongo_db", lambda: db)
    monkeypatch.setattr(mongo_store, "_fetch_events", lambda *args: [(DAY, 0, None)])
    series, _, _ = repository.get_progress_series(tmp_path / "unused", days=2, as_of=DAY)
    assert series == [{"date": DAY.isoformat(), "avg_retention": 0.1}]


def test_monitoring_logs_actual_same_day_features(tmp_path, monkeypatch):
    from app.services import monitoring

    monkeypatch.setattr(monitoring, "get_learner_consent", lambda *args: {"consent_granted": True})
    monkeypatch.setattr(monitoring, "insert_prediction_log", lambda db, row: row)
    unit = {"events": [[DAY.isoformat(), 0, None], [(DAY + timedelta(days=1)).isoformat(), 90, None]]}
    row = monitoring.record_pre_assessment_prediction(
        tmp_path / "unused", student_id="test", topic_id="1", level="beginner",
        difficulty=3, unit=unit, ml_service=service(tmp_path), as_of=DAY,
    )
    assert row["feature_snapshot"]["days_since_last_review"] == row["scheduled_horizon_days"] == 0
    assert row["relevant_review_events"]["prior_event_count"] == 1
