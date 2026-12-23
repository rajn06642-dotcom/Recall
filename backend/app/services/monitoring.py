"""Privacy-conscious model monitoring and prediction-outcome logging service.

Records pre-assessment predictions using pseudonymous learner IDs (HMAC-SHA256)
only when consent is granted, strictly before assessment outcomes become available.
Clearly distinguishes `first_unassisted` recall from `assisted_or_repeated` attempts,
and monitors Brier score, calibration (ECE), feature drift, missingness/fallback rates,
performance by learner-history size, and model version performance.
"""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.repository import (
    get_learner_consent,
    insert_prediction_log,
    list_prediction_logs,
    resolve_latest_prediction_log,
)
from app.services.features import extract_features_before_event
from app.services.ml_service import RetentionMLService
from app.services.retention import DEFAULT_PARAMS, initial_stability_for_difficulty, recompute_topic_stability
from app.services.training_export import anonymize_student_id

PRIMARY_RECALL_PASS_PCT = 60.0
MIN_REAL_SAMPLES_FOR_PROMOTION = 50
MIN_CLASS_SAMPLES_FOR_PROMOTION = 10
BRIER_ALERT_THRESHOLD = 0.25


def classify_attempt_kind(
    prior_events: list[tuple[date, float | None, int | None]],
    hints_used_count: int,
    assessment_date: date,
) -> str:
    """Distinguish primary unassisted recall from assisted or same-day repeated attempts."""
    if hints_used_count > 0:
        return "assisted_or_repeated"
    scored_dates = [ev[0] for ev in prior_events if ev[1] is not None]
    if assessment_date in scored_dates:
        return "assisted_or_repeated"
    return "first_unassisted"


def _parse_unit_events(unit: dict[str, Any] | None) -> list[tuple[date, float | None, int | None]]:
    if not unit or not unit.get("events"):
        return []
    parsed: list[tuple[date, float | None, int | None]] = []
    for item in unit["events"]:
        d = date.fromisoformat(str(item[0]))
        score = float(item[1]) if item[1] is not None else None
        rating = int(item[2]) if len(item) > 2 and item[2] is not None else None
        parsed.append((d, score, rating))
    parsed.sort(key=lambda e: e[0])
    return parsed


def record_pre_assessment_prediction(
    db_path: Path,
    *,
    student_id: str,
    topic_id: str,
    level: str,
    difficulty: int,
    unit: dict[str, Any] | None,
    ml_service: RetentionMLService,
    as_of: date | None = None,
    prediction_ts: str | None = None,
    data_source: str = "real_consented",
) -> int | None:
    """Log a pre-assessment prediction if the learner granted monitoring consent."""
    consent = get_learner_consent(db_path, student_id)
    if not consent.get("consent_granted"):
        return None

    ref_date = as_of or date.today()
    prior_events = [event for event in _parse_unit_events(unit) if event[0] <= ref_date]
    if prior_events:
        stability, last_date = recompute_topic_stability(difficulty, prior_events)
        horizon_days = max(0.0, float((ref_date - last_date).days)) if last_date else 0.0
    else:
        stability = initial_stability_for_difficulty(difficulty)
        horizon_days = 0.0

    pred = ml_service.predict_hybrid(
        difficulty=difficulty,
        events=prior_events,
        as_of=ref_date,
    )
    feats = extract_features_before_event(
        difficulty=difficulty,
        prior_events=prior_events,
        days_since_last_review=horizon_days,
        as_of=ref_date,
    )
    review_summary = {
        "prior_event_count": len(prior_events),
        "prior_scored_count": sum(1 for e in prior_events if e[1] is not None),
        "prior_dates": [e[0].isoformat() for e in prior_events[-10:]],
        "estimated_stability_days": round(stability, 3),
    }

    ts = prediction_ts or datetime.now(timezone.utc).isoformat()
    return insert_prediction_log(
        db_path,
        {
            "learner_pseudonym": anonymize_student_id(student_id),
            "topic_id": topic_id,
            "level": level,
            "prediction_timestamp": ts,
            "scheduled_horizon_days": round(horizon_days, 3),
            "model_version": pred.model_version,
            "feature_snapshot": feats,
            "formula_prediction": round(pred.formula_recall, 6),
            "ml_prediction": round(pred.ml_recall, 6) if pred.ml_recall is not None else None,
            "final_prediction": round(pred.final_recall, 6),
            "relevant_review_events": review_summary,
            "data_source": data_source,
        },
    )


def resolve_assessment_outcome(
    db_path: Path,
    *,
    student_id: str,
    topic_id: str,
    level: str,
    difficulty: int,
    prior_unit: dict[str, Any] | None,
    ml_service: RetentionMLService,
    score_pct: float,
    hints_used_count: int = 0,
    assessment_date: date | None = None,
    assessment_ts: str | None = None,
) -> bool:
    """Attach an assessment outcome to an existing pre-assessment prediction log."""
    consent = get_learner_consent(db_path, student_id)
    if not consent.get("consent_granted"):
        return False

    ref_date = assessment_date or date.today()
    now_dt = datetime.now(timezone.utc)
    assess_iso = assessment_ts or now_dt.isoformat()
    prior_events = [event for event in _parse_unit_events(prior_unit) if event[0] <= ref_date]
    attempt_kind = classify_attempt_kind(prior_events, hints_used_count, ref_date)
    outcome = 1 if float(score_pct) >= PRIMARY_RECALL_PASS_PCT else 0
    pseudo = anonymize_student_id(student_id)

    resolved = resolve_latest_prediction_log(
        db_path,
        learner_pseudonym=pseudo,
        topic_id=topic_id,
        level=level,
        actual_outcome=outcome,
        actual_score_pct=float(score_pct),
        assessment_timestamp=assess_iso,
        attempt_kind=attempt_kind,
    )
    if resolved:
        return True

    # If the learner submitted without hitting GET /quiz first, record the
    # pre-assessment prediction timestamp strictly prior to assessment_ts.
    pre_ts = (now_dt - timedelta(milliseconds=1)).isoformat()
    row_id = record_pre_assessment_prediction(
        db_path,
        student_id=student_id,
        topic_id=topic_id,
        level=level,
        difficulty=difficulty,
        unit=prior_unit,
        ml_service=ml_service,
        as_of=ref_date,
        prediction_ts=pre_ts,
    )
    if row_id is None:
        return False
    return resolve_latest_prediction_log(
        db_path,
        learner_pseudonym=pseudo,
        topic_id=topic_id,
        level=level,
        actual_outcome=outcome,
        actual_score_pct=float(score_pct),
        assessment_timestamp=assess_iso,
        attempt_kind=attempt_kind,
    )


def _brier(y_true: list[int], y_prob: list[float]) -> float | None:
    if not y_true:
        return None
    return round(sum((p - y) ** 2 for y, p in zip(y_true, y_prob)) / len(y_true), 4)


def _log_loss(y_true: list[int], y_prob: list[float]) -> float | None:
    if not y_true:
        return None
    eps = 1e-6
    total = 0.0
    for y, p in zip(y_true, y_prob):
        pc = max(eps, min(1.0 - eps, p))
        total -= y * math.log(pc) + (1 - y) * math.log(1.0 - pc)
    return round(total / len(y_true), 4)


def _roc_auc_simple(y_true: list[int], y_prob: list[float]) -> float | None:
    pos = [p for y, p in zip(y_true, y_prob) if y == 1]
    neg = [p for y, p in zip(y_true, y_prob) if y == 0]
    if not pos or not neg:
        return None
    wins = 0.0
    total = len(pos) * len(neg)
    for pp in pos:
        for np_ in neg:
            if pp > np_:
                wins += 1.0
            elif pp == np_:
                wins += 0.5
    return round(wins / total, 4)


def _calibration_summary(y_true: list[int], y_prob: list[float], n_bins: int = 5) -> dict[str, Any]:
    if not y_true:
        return {"ece": None, "bins": []}
    step = 1.0 / n_bins
    bins: list[dict[str, Any]] = []
    ece = 0.0
    n = len(y_true)
    for i in range(n_bins):
        lo = i * step
        hi = (i + 1) * step
        idxs = [
            j
            for j, p in enumerate(y_prob)
            if (p >= lo and (p < hi if i < n_bins - 1 else p <= hi))
        ]
        count = len(idxs)
        if count > 0:
            mean_p = sum(y_prob[j] for j in idxs) / count
            obs = sum(y_true[j] for j in idxs) / count
            ece += (count / n) * abs(mean_p - obs)
        else:
            mean_p = (lo + hi) / 2.0
            obs = 0.0
        bins.append(
            {
                "range": f"{lo:.1f}-{hi:.1f}",
                "count": count,
                "mean_predicted": round(mean_p, 4),
                "observed_rate": round(obs, 4),
            }
        )
    return {"ece": round(ece, 4), "bins": bins}


def compute_monitoring_report(
    db_path: Path,
    *,
    data_source: str = "all",
    attempt_kind: str = "all",
    reference_metrics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute comprehensive monitoring metrics from logged predictions and outcomes."""
    all_logs = list_prediction_logs(db_path, data_source=data_source, only_resolved=False, limit=10000)
    resolved_logs = [row for row in all_logs if row["actual_outcome"] is not None]
    if attempt_kind != "all":
        resolved_logs = [row for row in resolved_logs if row.get("attempt_kind") == attempt_kind]

    by_source: dict[str, int] = {}
    for row in all_logs:
        src = str(row.get("data_source") or "unknown")
        by_source[src] = by_source.get(src, 0) + 1

    first_unassisted_count = sum(1 for r in resolved_logs if r.get("attempt_kind") == "first_unassisted")
    assisted_count = sum(1 for r in resolved_logs if r.get("attempt_kind") == "assisted_or_repeated")

    y_true = [int(r["actual_outcome"]) for r in resolved_logs]
    y_final = [float(r["final_prediction"]) for r in resolved_logs]
    y_formula = [float(r["formula_prediction"]) for r in resolved_logs]
    ml_pairs = [(int(r["actual_outcome"]), float(r["ml_prediction"])) for r in resolved_logs if r["ml_prediction"] is not None]

    brier_final = _brier(y_true, y_final)
    brier_formula = _brier(y_true, y_formula)
    brier_ml = _brier([p[0] for p in ml_pairs], [p[1] for p in ml_pairs])

    accuracy = (
        round(sum(1 for y, p in zip(y_true, y_final) if (1 if p >= 0.5 else 0) == y) / len(y_true), 4)
        if y_true
        else None
    )

    # Feature distribution & missingness monitoring
    ref_stats = (reference_metrics or {}).get("feature_reference_stats") or {}
    feature_keys: list[str] = sorted(
        {k for r in all_logs for k in (r.get("feature_snapshot") or {}).keys()}
    )
    feature_distribution: list[dict[str, Any]] = []
    missing_rates: dict[str, float] = {}

    for key in feature_keys:
        vals: list[float] = []
        missing = 0
        for r in all_logs:
            raw = (r.get("feature_snapshot") or {}).get(key)
            if raw is None or (isinstance(raw, float) and (math.isnan(raw) or math.isinf(raw))):
                missing += 1
            else:
                vals.append(float(raw))
        n_total = max(1, len(all_logs))
        missing_rates[key] = round(missing / n_total, 4)
        if vals:
            mean_v = sum(vals) / len(vals)
            var_v = sum((v - mean_v) ** 2 for v in vals) / len(vals)
            std_v = math.sqrt(var_v)
            ref = ref_stats.get(key)
            z_shift = None
            drift_alert = False
            if isinstance(ref, dict) and "mean" in ref and "std" in ref:
                z_shift = round(abs(mean_v - float(ref["mean"])) / max(float(ref["std"]), 1e-6), 3)
                drift_alert = z_shift > 2.0
            feature_distribution.append(
                {
                    "feature": key,
                    "count": len(vals),
                    "mean": round(mean_v, 4),
                    "std": round(std_v, 4),
                    "min": round(min(vals), 4),
                    "max": round(max(vals), 4),
                    "z_shift_vs_train": z_shift,
                    "drift_alert": drift_alert,
                }
            )

    ml_fallback_count = sum(1 for r in all_logs if r.get("ml_prediction") is None)
    ml_fallback_rate = round(ml_fallback_count / len(all_logs), 4) if all_logs else None

    # Performance by learner-history size
    buckets: dict[str, list[dict[str, Any]]] = {
        "0-2 events (cold start)": [],
        "3-5 events": [],
        "6+ events": [],
    }
    for r in resolved_logs:
        cnt = int((r.get("relevant_review_events") or {}).get("prior_event_count") or 0)
        if cnt <= 2:
            buckets["0-2 events (cold start)"].append(r)
        elif cnt <= 5:
            buckets["3-5 events"].append(r)
        else:
            buckets["6+ events"].append(r)

    history_breakdown: list[dict[str, Any]] = []
    for label, group in buckets.items():
        yt = [int(x["actual_outcome"]) for x in group]
        yp = [float(x["final_prediction"]) for x in group]
        history_breakdown.append(
            {
                "bucket": label,
                "count": len(group),
                "mean_predicted": round(sum(yp) / len(yp), 4) if yp else None,
                "observed_recall": round(sum(yt) / len(yt), 4) if yt else None,
                "brier_score": _brier(yt, yp),
            }
        )

    # Model version tracking
    version_groups: dict[str, list[dict[str, Any]]] = {}
    for r in all_logs:
        ver = str(r.get("model_version") or "unknown")
        version_groups.setdefault(ver, []).append(r)
    model_versions: list[dict[str, Any]] = []
    for ver, rows in version_groups.items():
        res = [x for x in rows if x["actual_outcome"] is not None]
        model_versions.append(
            {
                "model_version": ver,
                "total_predictions": len(rows),
                "resolved_outcomes": len(res),
                "brier_score": _brier([int(x["actual_outcome"]) for x in res], [float(x["final_prediction"]) for x in res]),
                "first_seen": min(str(x["prediction_timestamp"]) for x in rows),
                "last_seen": max(str(x["prediction_timestamp"]) for x in rows),
            }
        )

    # Real-world data sufficiency check
    real_first_unassisted = [
        r
        for r in resolved_logs
        if r.get("data_source") == "real_consented" and r.get("attempt_kind") == "first_unassisted"
    ]
    real_pos = sum(1 for r in real_first_unassisted if int(r["actual_outcome"]) == 1)
    real_neg = sum(1 for r in real_first_unassisted if int(r["actual_outcome"]) == 0)
    sufficient_real = (
        len(real_first_unassisted) >= MIN_REAL_SAMPLES_FOR_PROMOTION
        and real_pos >= MIN_CLASS_SAMPLES_FOR_PROMOTION
        and real_neg >= MIN_CLASS_SAMPLES_FOR_PROMOTION
    )

    return {
        "counts": {
            "total_logged": len(all_logs),
            "resolved": len(resolved_logs),
            "pending": len(all_logs) - len(resolved_logs),
            "first_unassisted": first_unassisted_count,
            "assisted_or_repeated": assisted_count,
            "by_data_source": by_source,
        },
        "prediction_vs_outcome": {
            "mean_predicted_recall": round(sum(y_final) / len(y_final), 4) if y_final else None,
            "observed_recall_rate": round(sum(y_true) / len(y_true), 4) if y_true else None,
            "accuracy": accuracy,
            "brier_score": brier_final,
            "formula_brier_score": brier_formula,
            "ml_brier_score": brier_ml,
            "log_loss": _log_loss(y_true, y_final),
            "roc_auc": _roc_auc_simple(y_true, y_final),
            "brier_alert": bool(brier_final is not None and brier_final > BRIER_ALERT_THRESHOLD),
        },
        "calibration": _calibration_summary(y_true, y_final),
        "feature_distribution": feature_distribution,
        "missing_data": {
            "ml_fallback_rate": ml_fallback_rate,
            "per_feature_missing_rate": missing_rates,
        },
        "performance_by_history_size": history_breakdown,
        "model_versions": model_versions,
        "real_data_sufficiency": {
            "resolved_real_first_unassisted": len(real_first_unassisted),
            "positive_outcomes": real_pos,
            "negative_outcomes": real_neg,
            "sufficient_for_promotion": sufficient_real,
            "limitation_note": (
                "Sufficient consented real-world samples collected for candidate evaluation."
                if sufficient_real
                else (
                    f"Insufficient real-world consented observations ({len(real_first_unassisted)}/"
                    f"{MIN_REAL_SAMPLES_FOR_PROMOTION} resolved first-unassisted assessments). "
                    "Do not claim real-world generalization yet; rely on synthetic validation until threshold is met."
                )
            ),
        },
    }
