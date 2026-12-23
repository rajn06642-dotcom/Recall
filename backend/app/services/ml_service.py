"""Adaptive hybrid retention prediction service wrapping the trained joblib artifact.

Combines:
1. Mathematical recall probability (adaptive exponential/power-law retention)
2. Machine learning recall probability (with schema & OOD safety checks)
3. Adaptive weighting driven by historical review count, scored assessments,
   missingness, validation calibration quality (ECE), and in-distribution checks.

Falls back safely to the mathematical model on cold start (<3 events), missing or
corrupted artifacts, incompatible feature schemas, NaN/Inf outputs, or extreme OOD inputs.
"""

from __future__ import annotations

import json
import logging
import math
import tempfile
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from app.schemas import RecallSource, RiskTier
from app.services.features import (
    BASELINE_FEATURES,
    CANDIDATE_FEATURES,
    extract_baseline_features,
    extract_features_before_event,
)
from app.services.retention import (
    DEFAULT_PARAMS,
    classify_risk,
    compute_forgetting_window,
    AdaptiveMemoryState,
    RetentionParams,
    project_recall,
    replay_adaptive_memory,
)

logger = logging.getLogger(__name__)

FEATURE_COLUMNS: list[str] = list(BASELINE_FEATURES)
MIN_EVENTS_FOR_BLEND = 3
MAX_ML_WEIGHT = 0.85
TRAIN_MAX_DAYS_IN_DIST = 27.0


@dataclass(frozen=True)
class HybridPrediction:
    """Unified retention prediction combining mathematical and ML evidence."""

    final_recall: float
    formula_recall: float
    ml_recall: float | None
    formula_weight: float
    ml_weight: float
    evidence_quality: str
    risk_tier: RiskTier
    stability_days: float
    next_review_date: str
    prediction_source: RecallSource
    model_version: str
    explanation_factors: list[str]


def build_feature_row(
    difficulty: int,
    events: list[tuple[date | str, float | None, int | None]],
    days_since_last_review: float,
) -> dict[str, float]:
    """Compute the 8 canonical baseline ML features via the shared feature module."""
    return extract_baseline_features(difficulty, events, days_since_last_review)


def build_candidate_feature_row(
    difficulty: int,
    events: list[tuple[date | str, float | None, int | None]],
    days_since_last_review: float,
    **kwargs: Any,
) -> dict[str, float]:
    """Compute the full candidate feature dictionary via the shared feature module."""
    return extract_features_before_event(difficulty, events, days_since_last_review, **kwargs)


class RetentionMLService:
    """Loads the trained retention classifier and provides adaptive hybrid predictions."""

    def __init__(self, model_path: Path, metrics_path: Path | None = None) -> None:
        self.model_path = model_path
        self.metrics_path = metrics_path
        self._model: Any = None
        self._metrics: dict[str, Any] = {}
        self.feature_columns: list[str] = list(FEATURE_COLUMNS)
        self.model_loaded: bool = False
        self.model_version: str = "unavailable"
        self.status_message: str = "ML model not loaded yet."
        self.reload()

    @staticmethod
    def _is_trusted_artifact_path(path: Path) -> bool:
        """Only allow loading joblib artifacts from controlled app artifact dirs or test temp dirs."""
        resolved = path.resolve()
        from app.config import BACKEND_ROOT, PROJECT_ROOT

        allowed_roots = [
            (PROJECT_ROOT / "ml" / "artifacts").resolve(),
            (BACKEND_ROOT / "ml" / "artifacts").resolve(),
            Path(tempfile.gettempdir()).resolve(),
        ]
        return any(root == resolved.parent or root in resolved.parents for root in allowed_roots)

    def reload(self) -> None:
        """Attempt to load model.joblib and metrics.json from disk."""
        self._metrics = {}
        self.feature_columns = list(FEATURE_COLUMNS)
        if not self.model_path.exists():
            self._model = None
            self.model_loaded = False
            self.model_version = "none (formula fallback)"
            self.status_message = (
                f"Model file missing at {self.model_path}; falling back to Ebbinghaus formula."
            )
            logger.warning(self.status_message)
            return

        if not self._is_trusted_artifact_path(self.model_path):
            self._model = None
            self.model_loaded = False
            self.model_version = "untrusted (formula fallback)"
            self.status_message = "Refused to load ML artifact outside controlled application directories."
            logger.error(self.status_message)
            return

        try:
            bundle = joblib.load(self.model_path)
            if isinstance(bundle, dict) and "model" in bundle:
                self._model = bundle["model"]
                self.model_version = str(bundle.get("version", "v1"))
                feats = list(bundle.get("features", FEATURE_COLUMNS))
            else:
                self._model = bundle
                self.model_version = "v1"
                feats = list(FEATURE_COLUMNS)

            # Verify feature schema compatibility against shared feature module
            known = set(CANDIDATE_FEATURES)
            if not feats or any(f not in known for f in feats):
                raise ValueError(f"Incompatible feature schema in model bundle: {feats}")
            if len(set(feats)) != len(feats) or not callable(getattr(self._model, "predict_proba", None)):
                raise ValueError("Invalid classifier or duplicate features")
            if (getattr(self._model, "n_features_in_", len(feats)) != len(feats)
                    or list(getattr(self._model, "feature_names_in_", feats)) != feats
                    or list(getattr(self._model, "classes_", [0, 1])) != [0, 1]):
                raise ValueError("Classifier schema or class order mismatch")
            self.feature_columns = feats
            self.model_loaded = True
            self.status_message = f"Loaded ML model ({self.model_version}) from {self.model_path.name}."
            logger.info(self.status_message)
        except Exception as exc:
            self._model = None
            self.model_loaded = False
            self.model_version = "error (formula fallback)"
            self.status_message = f"Failed to load ML model: {exc}; falling back to formula."
            logger.error(self.status_message)
            return

        if self.metrics_path and self.metrics_path.exists():
            try:
                metrics = json.loads(self.metrics_path.read_text(encoding="utf-8"))
                if not isinstance(metrics, dict) or any(
                    str(metrics.get(key, self.model_version)) != self.model_version
                    for key in ("version", "model_version")
                ):
                    raise ValueError("Metrics do not match the loaded model")
                json.dumps(metrics, allow_nan=False)
                if not 0 <= float(metrics.get("ece", 0.04)) <= 1:
                    raise ValueError("Invalid calibration error")
                importance = metrics.get("feature_importance", [])
                if not isinstance(importance, list) or any(
                    not isinstance(item, dict) or not isinstance(item.get("feature"), str)
                    or not isinstance(item.get("weight"), (int, float)) for item in importance
                ):
                    raise ValueError("Invalid feature importance")
                self._metrics = metrics
            except Exception as exc:
                logger.warning("Could not parse ML metrics.json: %s", exc)
                self._metrics = {}
        else:
            self._metrics = {}

    def get_metrics(self) -> dict[str, Any]:
        """Return saved training/evaluation metrics (or status notice)."""
        return {
            "models": {},
            **self._metrics,
            "model_loaded": self.model_loaded,
            "version": self.model_version,
            "status": self.status_message,
        }

    def compute_adaptive_weights(
        self,
        events: list[tuple[date | str, float | None, int | None]],
        days_since_last_review: float,
        ml_available: bool,
    ) -> tuple[float, float, str, list[str]]:
        """Return (formula_weight, ml_weight, evidence_quality, explanation_factors)."""
        factors: list[str] = []
        n_events = len(events)
        scored_count = sum(1 for e in events if e[1] is not None)
        safe_days = max(0.0, float(days_since_last_review)) if math.isfinite(days_since_last_review) else 999.0

        if not ml_available or not self.model_loaded:
            factors.append("ML model unavailable: using mathematical retention model (100% formula).")
            return 1.0, 0.0, ("insufficient" if n_events == 0 else "low"), factors

        if n_events < MIN_EVENTS_FOR_BLEND:
            factors.append(
                f"Cold start ({n_events}/{MIN_EVENTS_FOR_BLEND} events): relying on mathematical retention model."
            )
            quality = "insufficient" if n_events == 0 else "low"
            return 1.0, 0.0, quality, factors

        review_factor = min(1.0, (n_events - 2) / 3.0)
        score_factor = 0.65 + 0.35 * min(1.0, scored_count / 3.0)
        if scored_count == 0:
            factors.append("No scored quizzes yet: reducing ML weight due to missing assessment history.")
        else:
            factors.append(f"Observed {n_events} review(s) including {scored_count} scored quiz(zes).")

        ece = float(self._metrics.get("ece", 0.04)) if isinstance(self._metrics, dict) else 0.04
        calib_factor = max(0.45, min(1.0, 1.0 - max(0.0, ece - 0.02) * 3.0))

        ood_factor = 1.0
        if safe_days > TRAIN_MAX_DAYS_IN_DIST:
            ood_factor = max(0.25, TRAIN_MAX_DAYS_IN_DIST / safe_days)
            factors.append(
                f"Out-of-distribution elapsed time ({safe_days:.0f}d > {TRAIN_MAX_DAYS_IN_DIST:.0f}d): shifting weight toward mathematical decay."
            )

        ml_w = round(max(0.0, min(MAX_ML_WEIGHT, MAX_ML_WEIGHT * review_factor * score_factor * calib_factor * ood_factor)), 4)
        formula_w = round(1.0 - ml_w, 4)
        quality = "high" if (n_events >= 4 and scored_count >= 2 and ood_factor == 1.0) else "moderate"
        factors.append(f"Adaptive blend weights: {round(formula_w * 100)}% formula / {round(ml_w * 100)}% ML (ECE={ece:.3f}).")
        return formula_w, ml_w, quality, factors

    def predict_recall(
        self,
        difficulty: int,
        events: list[tuple[date, float | None, int | None]],
        days_since_last_review: float,
    ) -> float | None:
        """Predict recall probability in [0, 1], or None if unavailable or invalid."""
        if not self.model_loaded or self._model is None:
            return None
        if not math.isfinite(days_since_last_review):
            return None
        safe_days = max(0.0, min(3650.0, float(days_since_last_review)))
        row = extract_features_before_event(difficulty, events, safe_days)
        cols = self.feature_columns
        frame = pd.DataFrame([[row[col] for col in cols]], columns=cols)
        try:
            prob = float(self._model.predict_proba(frame)[0][1])
            if not 0 <= prob <= 1:
                return None
            return round(max(0.0, min(1.0, prob)), 4)
        except Exception as exc:
            logger.warning("ML predict failed; falling back to formula: %s", exc)
            return None

    def blend_recall(
        self,
        formula_recall: float,
        difficulty: int,
        events: list[tuple[date, float | None, int | None]],
        days_since_last_review: float,
    ) -> tuple[float | None, float, RecallSource]:
        """Return (ml_recall, final_recall, source) using adaptive evidence-based weighting."""
        safe_formula = max(0.0, min(1.0, float(formula_recall))) if math.isfinite(formula_recall) else 0.5
        ml_recall = self.predict_recall(difficulty, events, days_since_last_review)
        formula_w, ml_w, _, _ = self.compute_adaptive_weights(
            events, days_since_last_review, ml_available=(ml_recall is not None)
        )
        if ml_recall is None or ml_w <= 0.0:
            return ml_recall, round(safe_formula, 4), "formula"
        blended = formula_w * safe_formula + ml_w * ml_recall
        return ml_recall, round(max(0.0, min(1.0, blended)), 4), "blend"

    def predict_recall_curve(
        self,
        difficulty: int,
        events: list[tuple[date, float | None, int | None]],
        days_list: list[float],
        formula_recalls: list[float],
    ) -> list[tuple[float | None, float, RecallSource]]:
        """Batched curve inference with adaptive weights and monotonic non-increasing decay."""
        if len(days_list) != len(formula_recalls):
            raise ValueError("Each curve day requires one formula value")
        fallback = [(None, round(max(0.0, min(1.0, fr)), 4), "formula") for fr in formula_recalls]
        if not days_list or not self.model_loaded or self._model is None or len(events) < MIN_EVENTS_FOR_BLEND:
            return fallback

        try:
            rows = [
                extract_features_before_event(difficulty, events, max(0.0, min(3650.0, float(d))))
                for d in days_list
            ]
            frame = pd.DataFrame(rows, columns=self.feature_columns)
            raw_probs = [float(row[1]) for row in self._model.predict_proba(frame)]
            if len(raw_probs) != len(days_list) or any(not 0 <= p <= 1 for p in raw_probs):
                raise ValueError("Invalid classifier probabilities")
        except Exception as exc:
            logger.warning("Batched ML curve predict failed; falling back to formula: %s", exc)
            return fallback

        mono_ml: list[float] = []
        running_min = 1.0
        for p in raw_probs:
            running_min = min(running_min, p)
            mono_ml.append(round(running_min, 4))

        out: list[tuple[float | None, float, RecallSource]] = []
        running_final = 1.0
        for d, ml_p, fr in zip(days_list, mono_ml, formula_recalls):
            formula_w, ml_w, _, _ = self.compute_adaptive_weights(events, float(d), ml_available=True)
            blended = max(0.0, min(1.0, formula_w * fr + ml_w * ml_p))
            running_final = min(running_final, blended)
            src: RecallSource = "blend" if ml_w > 0.0 else "formula"
            out.append((ml_p, round(running_final, 4), src))
        return out

    def predict_memory_curve(
        self, difficulty: int, events: list[tuple[date, float | None, int | None]],
        state: AdaptiveMemoryState, days: list[float],
    ) -> tuple[list[float], list[tuple[float | None, float, RecallSource]]]:
        formula = [
            project_recall(state.immediate_recall, d, state.stability_days, state.model_type)
            if state.review_count else state.retrievability
            for d in days
        ]
        return formula, self.predict_recall_curve(difficulty, events, days, formula)

    def predict_hybrid(
        self,
        difficulty: int,
        events: list[tuple[date, float | None, int | None]],
        as_of: date | None = None,
        target_threshold: float = DEFAULT_PARAMS.target_threshold,
        params: RetentionParams = DEFAULT_PARAMS,
    ) -> HybridPrediction:
        """Compute unified HybridPrediction with consistent next_review_date from the same curve."""
        ref = as_of or date.today()
        events = [event for event in events if event[0] <= ref]
        state = replay_adaptive_memory(difficulty, events, as_of=ref, params=params)
        formula_recall = state.retrievability
        days_elapsed = state.days_since_last_review
        anchor = state.last_review_date or ref
        next_review = compute_forgetting_window(
            anchor, state.stability_days, target_threshold, state.model_type, state.immediate_recall
        ) if events else ref
        ml_recall, final_recall, source = None, formula_recall, "formula"
        if self.model_loaded and len(events) >= MIN_EVENTS_FOR_BLEND:
            days = [float(d) for d in range(91)]
            if days_elapsed > days[-1]:
                days.append(days_elapsed)
            _, curve = self.predict_memory_curve(difficulty, events, state, days)
            ml_recall, final_recall, source = curve[days.index(days_elapsed)]
            if source == "blend":
                crossing = next((d for d, (_, value, _) in zip(days, curve) if value <= target_threshold), None)
                if crossing is not None:
                    next_review = anchor + timedelta(days=min(crossing, (date.max - anchor).days))
        formula_w, ml_w, quality, factors = self.compute_adaptive_weights(
            events, days_elapsed, ml_available=self.model_loaded and (
                len(events) < MIN_EVENTS_FOR_BLEND or ml_recall is not None
            )
        )

        return HybridPrediction(
            final_recall=final_recall,
            formula_recall=round(formula_recall, 4),
            ml_recall=ml_recall,
            formula_weight=formula_w,
            ml_weight=ml_w,
            evidence_quality=quality,
            risk_tier=classify_risk(final_recall),
            stability_days=round(state.stability_days, 1),
            next_review_date=next_review.isoformat(),
            prediction_source=source,
            model_version=self.model_version,
            explanation_factors=factors,
        )
