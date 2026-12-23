"""Configurable synthetic learner-topic dataset generator using shared feature parity.

Uses `app.services.features.extract_features_before_event` so training and live
serving share identical feature definitions, ordering, normalization, and missingness.

Usage:
    python -m ml.generate_synthetic
    python -m ml.generate_synthetic --n-histories 12000 --seed 42
"""

from __future__ import annotations

import argparse
import math
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.features import (  # noqa: E402
    BASELINE_FEATURES,
    CANDIDATE_FEATURES,
    extract_features_before_event,
)
from app.services.retention import compute_retention, initial_stability_for_difficulty, update_stability  # noqa: E402

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"
DEFAULT_OUTPUT = ARTIFACTS_DIR / "synthetic_dataset.csv"
FEATURE_COLUMNS = list(BASELINE_FEATURES)


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, x))))


def generate_dataset(
    n_histories: int = 1600,
    seed: int = 42,
    output_path: Path = DEFAULT_OUTPUT,
    save_csv: bool = True,
) -> Path | pd.DataFrame:
    """Simulate chronological learner-topic review checkpoints using shared feature extraction."""
    rng = np.random.default_rng(seed)
    start_anchor = date(2026, 6, 1)
    rows: list[dict[str, object]] = []

    for h_idx in range(n_histories):
        learner_id = h_idx // 8  # ~8 topics per learner
        topic_id = h_idx

        # Latent learner traits (unobserved by the Ebbinghaus formula!)
        learner_stability_mult = float(rng.lognormal(mean=0.0, sigma=0.35))
        learner_ability = float(rng.normal(0.0, 0.25))
        cram_tendency = float(rng.uniform(0.0, 0.55))
        overconfidence_bias = float(rng.normal(0.05, 0.14))

        # Topic difficulty (1..5) + hidden topic noise
        difficulty = int(rng.integers(1, 6))
        hidden_topic_mult = float(rng.lognormal(mean=0.0, sigma=0.18))

        current_date = start_anchor + timedelta(days=int(rng.integers(0, 120)))
        true_stability = 7.5 * (1.28 - 0.11 * difficulty) * learner_stability_mult * hidden_topic_mult
        true_stability = max(1.5, true_stability)

        formula_s = initial_stability_for_difficulty(difficulty)
        n_checkpoints = int(rng.integers(3, 7))

        # Initial baseline study event before first prediction checkpoint
        init_score = float(np.clip(rng.normal(76.0 - 6.0 * difficulty + learner_ability * 12.0, 15.0), 10.0, 99.0))
        init_rating = int(np.clip(round((init_score / 100.0 + overconfidence_bias) * 4.0), 1, 4)) if rng.random() > 0.20 else None
        prior_events: list[tuple[date, float | None, int | None]] = [(current_date, init_score, init_rating)]
        prior_hints: list[float] = []
        prior_rts: list[float] = []
        formula_s = update_stability(formula_s, difficulty, quiz_score_pct=init_score, review_count=1)

        for step in range(2, n_checkpoints + 2):
            roll = rng.random()
            if roll < cram_tendency * 0.6:
                gap = int(rng.choice([0, 1]))
            elif roll < 0.80:
                gap = int(rng.integers(2, 11))
            else:
                gap = int(rng.integers(11, 28))

            current_date = current_date + timedelta(days=max(1, gap))

            # Extract ALL features strictly BEFORE this target assessment
            feats = extract_features_before_event(
                difficulty=difficulty,
                prior_events=prior_events,
                days_since_last_review=float(gap),
                as_of=current_date,
                hint_rates=prior_hints or None,
                response_times_s=prior_rts or None,
            )

            # True stochastic recall outcome (never deterministic from features)
            base_decay = math.exp(-max(0.5, float(gap)) / true_stability)
            cram_flag = feats["cramming_flag"]
            last_score = feats["last_quiz_score"]
            trend = feats["quiz_score_trend"]
            sr_gap = feats["self_rating_minus_score"]
            logit = (
                2.7 * (base_decay - 0.5)
                + learner_ability
                - 0.75 * cram_flag
                + 0.45 * math.log1p(step)
                + 1.35 * (last_score - 0.65)
                + 0.65 * trend
                - 0.22 * (difficulty - 3)
                - 0.55 * max(0.0, sr_gap)
                + float(rng.normal(0.0, 0.55))
            )
            true_prob = _sigmoid(logit)
            recalled = int(rng.random() < true_prob)
            ebbinghaus_pred = compute_retention(float(gap), formula_s)

            row: dict[str, object] = {
                "learner_id": learner_id,
                "topic_id": topic_id,
                "event_date": current_date.isoformat(),
                "data_source": "synthetic",
                **{col: feats[col] for col in CANDIDATE_FEATURES},
                "ebbinghaus_baseline": round(ebbinghaus_pred, 4),
                "recalled_correctly": recalled,
            }
            rows.append(row)

            # Reveal target assessment outcome ONLY AFTER features & label are recorded
            observed_score = float(
                np.clip((80.0 if recalled else 36.0) + rng.normal(0.0, 14.0), 0.0, 100.0)
            )
            obs_rating = (
                int(np.clip(round((observed_score / 100.0 + overconfidence_bias + rng.normal(0.0, 0.10)) * 4.0), 1, 4))
                if rng.random() > 0.25
                else None
            )
            prior_events.append((current_date, observed_score, obs_rating))
            if rng.random() > 0.30:
                prior_hints.append(float(np.clip((0.15 if recalled else 0.45) + rng.normal(0.0, 0.12), 0.0, 1.0)))
            if rng.random() > 0.25:
                prior_rts.append(float(np.clip((11.0 if recalled else 19.0) + difficulty * 1.8 + rng.normal(0.0, 4.0), 3.0, 30.0)))

            growth = (1.55 if recalled else 0.78) * (0.72 if gap <= 1 else 1.0)
            true_stability = float(np.clip(true_stability * growth, 1.5, 180.0))
            formula_s = update_stability(
                formula_s,
                difficulty,
                quiz_score_pct=observed_score,
                self_rating=obs_rating,
                review_count=step,
                gap_days=float(gap),
            )

    df = pd.DataFrame(rows).sort_values("event_date").reset_index(drop=True)
    if save_csv:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(output_path, index=False)
        print(f"Generated {len(df)} checkpoint rows across {n_histories} histories -> {output_path}")
        return output_path
    return df


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate synthetic learner-topic retention dataset.")
    parser.add_argument("--n-histories", type=int, default=1600, help="Number of learner-topic histories.")
    parser.add_argument("--seed", type=int, default=42, help="Reproducible random seed.")
    args = parser.parse_args()
    generate_dataset(n_histories=args.n_histories, seed=args.seed)
