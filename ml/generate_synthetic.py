"""Generate 1,600+ realistic learner-topic histories for retention ML training.

Key realism properties (avoids circular leakage with our heuristic formula):
- Per-learner latent forgetting speed and overconfidence bias
- Per-topic latent difficulty noise beyond the 1-5 label
- Cramming (<=1 day gaps) weakens long-term retention
- Procrastination produces long irregular intervals
- Self-rating noise (learners sometimes overestimate mastery)
- Stochastic Bernoulli outcome with logistic noise

Usage:
    python -m ml.generate_synthetic
"""

from __future__ import annotations

import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"
DEFAULT_OUTPUT = ARTIFACTS_DIR / "synthetic_dataset.csv"

FEATURE_COLUMNS = [
    "days_since_last_review",
    "review_count",
    "mean_interval_days",
    "last_quiz_score",
    "quiz_score_trend",
    "difficulty",
    "self_rating_minus_score",
    "cramming_flag",
]


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, x))))


def generate_dataset(
    n_histories: int = 1600,
    seed: int = 42,
    output_path: Path = DEFAULT_OUTPUT,
) -> Path:
    """Simulate chronological learner-topic review checkpoints and save CSV."""
    rng = np.random.default_rng(seed)
    start_anchor = date(2026, 6, 1)
    rows: list[dict[str, object]] = []

    for h_idx in range(n_histories):
        learner_id = h_idx // 8  # ~200 distinct learners, ~8 topics each
        topic_id = h_idx

        # Latent learner traits (unobserved by the Ebbinghaus formula!)
        learner_stability_mult = float(rng.lognormal(mean=0.0, sigma=0.35))
        cram_tendency = float(rng.uniform(0.0, 0.55))
        overconfidence_bias = float(rng.normal(0.05, 0.14))

        # Topic difficulty (1..5) + hidden topic noise
        difficulty = int(rng.integers(1, 6))
        hidden_topic_mult = float(rng.lognormal(mean=0.0, sigma=0.18))

        # Start date spread over ~120 days so chronological splits cover all traits
        current_date = start_anchor + timedelta(days=int(rng.integers(0, 120)))
        true_stability = 7.5 * (1.28 - 0.11 * difficulty) * learner_stability_mult * hidden_topic_mult
        true_stability = max(1.5, true_stability)

        # Heuristic Ebbinghaus formula tracking (for baseline comparison)
        formula_s = 8.0 * (1.0 + (3 - difficulty) * 0.08)

        n_checkpoints = int(rng.integers(3, 7))
        intervals: list[float] = []
        quiz_scores: list[float] = []
        last_score = float(np.clip(rng.normal(0.76 - 0.06 * difficulty, 0.16), 0.15, 0.99))

        for step in range(1, n_checkpoints + 1):
            # Decide gap: cramming vs normal spacing vs procrastination
            roll = rng.random()
            if roll < cram_tendency * 0.6:
                gap = float(rng.choice([0.5, 1.0]))
            elif roll < 0.80:
                gap = float(rng.integers(2, 11))
            else:
                gap = float(rng.integers(11, 28))

            current_date = current_date + timedelta(days=max(1, round(gap)))
            intervals.append(gap)
            mean_interval = sum(intervals) / len(intervals)
            cramming_flag = 1.0 if any(g <= 1.0 for g in intervals) else 0.0
            quiz_trend = (quiz_scores[-1] - quiz_scores[-2]) if len(quiz_scores) >= 2 else 0.0

            # Noisy learner self-rating (0.25..1.00)
            self_rating_norm = float(
                np.clip(last_score + overconfidence_bias + rng.normal(0.0, 0.12), 0.25, 1.0)
            )
            self_rating_minus_score = self_rating_norm - last_score

            # True noisy recall probability (NOT identical to exp(-t/S)!)
            base_decay = math.exp(-gap / true_stability)
            logit = (
                2.7 * (base_decay - 0.5)
                - 0.75 * cramming_flag
                + 0.45 * math.log1p(step)
                + 1.35 * (last_score - 0.65)
                + 0.65 * quiz_trend
                - 0.22 * (difficulty - 3)
                - 0.55 * max(0.0, self_rating_minus_score)
                + float(rng.normal(0.0, 0.55))
            )
            true_prob = _sigmoid(logit)
            recalled = int(rng.random() < true_prob)

            # Simple heuristic Ebbinghaus baseline prediction
            ebbinghaus_pred = math.exp(-gap / max(1.0, formula_s))

            rows.append(
                {
                    "learner_id": learner_id,
                    "topic_id": topic_id,
                    "event_date": current_date.isoformat(),
                    "days_since_last_review": round(gap, 2),
                    "review_count": step,
                    "mean_interval_days": round(mean_interval, 2),
                    "last_quiz_score": round(last_score, 4),
                    "quiz_score_trend": round(quiz_trend, 4),
                    "difficulty": difficulty,
                    "self_rating_minus_score": round(self_rating_minus_score, 4),
                    "cramming_flag": int(cramming_flag),
                    "ebbinghaus_baseline": round(ebbinghaus_pred, 4),
                    "recalled_correctly": recalled,
                }
            )

            # Update latent & formula stability after this check
            observed_score = float(
                np.clip((0.80 if recalled else 0.38) + rng.normal(0.0, 0.14), 0.05, 1.0)
            )
            quiz_scores.append(observed_score)
            last_score = observed_score

            # Spaced success grows true stability; cramming weakens growth
            growth = (1.55 if recalled else 0.78) * (0.72 if gap <= 1.0 else 1.0)
            true_stability = float(np.clip(true_stability * growth, 1.5, 180.0))

            # Update heuristic Ebbinghaus baseline identically to app/services/retention.py
            perf_mult = 0.70 + observed_score * (2.20 - 0.70)
            diff_factor = 1.0 + (3 - difficulty) * 0.06
            rep_bonus = 1.0 + min(0.30, max(0, step - 1) * 0.06)
            formula_s = float(np.clip(formula_s * perf_mult * diff_factor * rep_bonus, 1.0, 180.0))

    df = pd.DataFrame(rows).sort_values("event_date").reset_index(drop=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    print(
        f"Generated {len(df)} checkpoint rows across {n_histories} histories -> {output_path}"
    )
    return output_path


if __name__ == "__main__":
    generate_dataset()
