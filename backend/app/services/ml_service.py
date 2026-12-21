"""ML retention prediction service wrapping the trained joblib artifact.

Features (exact order shared with ml/train.py):
    1. days_since_last_review
    2. review_count
    3. mean_interval_days
    4. last_quiz_score          (0..1, defaults to 0.70 when missing)
    5. quiz_score_trend         (last - previous, 0.0 when <2 quizzes)
    6. difficulty               (1..5)
    7. self_rating_minus_score  (normalized self-rating - quiz score, 0.0 when missing)
    8. cramming_flag            (1 if >=2 reviews within <=1 day gap, else 0)

Blend policy:
    - If ML model is missing or topic has < 3 events: use formula only ("formula").
    - Otherwise: blend 0.5 * formula_recall + 0.5 * ml_recall ("blend").
"""

from __future__ import annotations

import json
import logging
from datetime import date
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from app.schemas import RecallSource

logger = logging.getLogger(__name__)

FEATURE_COLUMNS: list[str] = [
    "days_since_last_review",
    "review_count",
    "mean_interval_days",
    "last_quiz_score",
    "quiz_score_trend",
    "difficulty",
    "self_rating_minus_score",
    "cramming_flag",
]

MIN_EVENTS_FOR_BLEND = 3
BLEND_WEIGHT_FORMULA = 0.5
BLEND_WEIGHT_ML = 0.5


def build_feature_row(
    difficulty: int,
    events: list[tuple[date | str, float | None, int | None]],
    days_since_last_review: float,
) -> dict[str, float]:
    """Compute the 8 ML features from chronological topic events."""
    parsed_events = [
        (date.fromisoformat(e[0]) if isinstance(e[0], str) else e[0], e[1], e[2])
        for e in events
    ]
    ordered = sorted(parsed_events, key=lambda e: e[0])
    review_count = len(ordered)

    # Intervals between consecutive reviews
    intervals: list[float] = []
    for prev, curr in zip(ordered, ordered[1:]):
        intervals.append(max(0.0, float((curr[0] - prev[0]).days)))
    mean_interval = sum(intervals) / len(intervals) if intervals else max(1.0, days_since_last_review)
    cramming_flag = 1.0 if any(gap <= 1.0 for gap in intervals) else 0.0

    # Quiz scores normalized 0..1
    quiz_scores = [e[1] / 100.0 for e in ordered if e[1] is not None]
    last_quiz_score = quiz_scores[-1] if quiz_scores else 0.70
    quiz_score_trend = (quiz_scores[-1] - quiz_scores[-2]) if len(quiz_scores) >= 2 else 0.0

    # Self-rating normalized 0..1 (1->0.25, 2->0.50, 3->0.75, 4->1.00)
    ratings = [e[2] / 4.0 for e in ordered if e[2] is not None]
    if ratings:
        self_rating_minus_score = ratings[-1] - last_quiz_score
    else:
        self_rating_minus_score = 0.0

    return {
        "days_since_last_review": float(max(0.0, days_since_last_review)),
        "review_count": float(review_count),
        "mean_interval_days": float(mean_interval),
        "last_quiz_score": float(max(0.0, min(1.0, last_quiz_score))),
        "quiz_score_trend": float(quiz_score_trend),
        "difficulty": float(difficulty),
        "self_rating_minus_score": float(self_rating_minus_score),
        "cramming_flag": float(cramming_flag),
    }


class RetentionMLService:
    """Loads the trained retention classifier and safely falls back to formula."""

    def __init__(self, model_path: Path, metrics_path: Path | None = None) -> None:
        self.model_path = model_path
        self.metrics_path = metrics_path
        self._model: Any = None
        self._metrics: dict[str, Any] = {}
        self.model_loaded: bool = False
        self.model_version: str = "unavailable"
        self.status_message: str = "ML model not loaded yet."
        self.reload()

    def reload(self) -> None:
        """Attempt to load model.joblib and metrics.json from disk."""
        if not self.model_path.exists():
            self._model = None
            self.model_loaded = False
            self.model_version = "none (formula fallback)"
            self.status_message = (
                f"Model file missing at {self.model_path}; falling back to Ebbinghaus formula."
            )
            logger.warning(self.status_message)
            return

        try:
            bundle = joblib.load(self.model_path)
            if isinstance(bundle, dict) and "model" in bundle:
                self._model = bundle["model"]
                self.model_version = str(bundle.get("version", "v1"))
            else:
                self._model = bundle
                self.model_version = "v1"
            self.model_loaded = True
            self.status_message = f"Loaded ML model ({self.model_version}) from {self.model_path.name}."
            logger.info(self.status_message)
        except Exception as exc:
            self._model = None
            self.model_loaded = False
            self.model_version = "error (formula fallback)"
            self.status_message = f"Failed to load ML model: {exc}; falling back to formula."
            logger.error(self.status_message)

        if self.metrics_path and self.metrics_path.exists():
            try:
                self._metrics = json.loads(self.metrics_path.read_text(encoding="utf-8"))
            except Exception as exc:
                logger.warning("Could not parse ML metrics.json: %s", exc)
                self._metrics = {}
        else:
            self._metrics = {}

    def get_metrics(self) -> dict[str, Any]:
        """Return saved training/evaluation metrics (or status notice)."""
        if self._metrics:
            return self._metrics
        return {
            "model_loaded": self.model_loaded,
            "version": self.model_version,
            "status": self.status_message,
            "models": {},
        }

    def predict_recall(
        self,
        difficulty: int,
        events: list[tuple[date, float | None, int | None]],
        days_since_last_review: float,
    ) -> float | None:
        """Predict recall probability in [0, 1], or None if model unavailable."""
        if not self.model_loaded or self._model is None:
            return None
        row = build_feature_row(difficulty, events, days_since_last_review)
        frame = pd.DataFrame([[row[col] for col in FEATURE_COLUMNS]], columns=FEATURE_COLUMNS)
        try:
            prob = float(self._model.predict_proba(frame)[0][1])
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
        """Return (ml_recall, final_recall, source).

        Uses 'formula' when model is missing OR topic has fewer than 3 events.
        Otherwise blends 0.5 * formula_recall + 0.5 * ml_recall ('blend').
        """
        ml_recall = self.predict_recall(difficulty, events, days_since_last_review)
        if ml_recall is None or len(events) < MIN_EVENTS_FOR_BLEND:
            return ml_recall, round(formula_recall, 4), "formula"
        blended = BLEND_WEIGHT_FORMULA * formula_recall + BLEND_WEIGHT_ML * ml_recall
        return ml_recall, round(max(0.0, min(1.0, blended)), 4), "blend"
