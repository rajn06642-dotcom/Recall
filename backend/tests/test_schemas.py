"""Unit tests for Pydantic JSON contracts (RevisionPlan and MCQ/QuizPayload)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.schemas import MCQQuestion, QuizPayload, RevisionPlan


class TestRevisionPlanSchema:
    def test_valid_revision_plan(self) -> None:
        plan = RevisionPlan(
            plan_date="2026-12-20",
            total_minutes=45,
            strategy_summary="Prioritize the overdue critical topic first.",
            items=[
                {
                    "topic_id": "t-1",
                    "title": "Binary Search Trees",
                    "risk_tier": "Critical",
                    "allocated_minutes": 25,
                    "recommended_method": "Active Recall + Practice",
                    "focus_subtopics": ["Deletion", "Balancing"],
                    "why_now": "Recall dropped to 42% after 9 days without review.",
                },
                {
                    "topic_id": "t-2",
                    "title": "HTTP Caching",
                    "risk_tier": "At Risk",
                    "allocated_minutes": 20,
                    "recommended_method": "Self-quiz",
                    "focus_subtopics": ["ETag", "Cache-Control"],
                    "why_now": "Crossing 70% threshold tomorrow.",
                },
            ],
            deferred_topics=[
                {
                    "topic_id": "t-3",
                    "title": "Python Lists",
                    "reason": "Already Mastered (92% recall).",
                }
            ],
        )
        assert plan.total_minutes == 45
        assert len(plan.items) == 2

    def test_mismatched_total_minutes_rejected(self) -> None:
        with pytest.raises(ValidationError):
            RevisionPlan(
                plan_date="2026-12-20",
                total_minutes=60,  # does not match 25
                strategy_summary="Invalid sum test.",
                items=[
                    {
                        "topic_id": "t-1",
                        "title": "Topic A",
                        "risk_tier": "Critical",
                        "allocated_minutes": 25,
                        "recommended_method": "Active Recall",
                        "why_now": "Overdue by 5 days.",
                    }
                ],
            )

    def test_invalid_date_rejected(self) -> None:
        with pytest.raises(ValidationError):
            RevisionPlan(
                plan_date="not-a-date",
                total_minutes=0,
                strategy_summary="Bad date.",
                items=[],
            )

    def test_invalid_risk_tier_rejected(self) -> None:
        with pytest.raises(ValidationError):
            RevisionPlan(
                plan_date="2026-12-20",
                total_minutes=20,
                strategy_summary="Invalid tier.",
                items=[
                    {
                        "topic_id": "t-1",
                        "title": "Topic A",
                        "risk_tier": "SuperUrgent",
                        "allocated_minutes": 20,
                        "recommended_method": "Flashcards",
                        "why_now": "Recall is very low.",
                    }
                ],
            )


class TestQuizSchema:
    def test_valid_mcq(self) -> None:
        q = MCQQuestion(
            stem="What is the average time complexity of binary search?",
            options=["O(1)", "O(log n)", "O(n)", "O(n log n)"],
            correct_index=1,
            explanation="Binary search halves the search space at each step.",
            difficulty=2,
        )
        payload = QuizPayload(topic_title="Binary Search", questions=[q])
        assert len(payload.questions) == 1

    def test_duplicate_options_rejected(self) -> None:
        with pytest.raises(ValidationError):
            MCQQuestion(
                stem="Which structure uses LIFO ordering?",
                options=["Stack", "stack", "Queue", "Heap"],
                correct_index=0,
                explanation="Stacks remove the most recently added item first.",
                difficulty=1,
            )

    def test_bad_correct_index_rejected(self) -> None:
        with pytest.raises(ValidationError):
            MCQQuestion(
                stem="Which HTTP status means Not Found?",
                options=["200", "301", "404", "500"],
                correct_index=4,
                explanation="404 indicates the resource was not found.",
                difficulty=1,
            )

    def test_empty_explanation_rejected(self) -> None:
        with pytest.raises(ValidationError):
            MCQQuestion(
                stem="Which SQL clause filters grouped rows?",
                options=["WHERE", "HAVING", "ORDER BY", "LIMIT"],
                correct_index=1,
                explanation="   ",
                difficulty=2,
            )

    def test_wrong_option_count_rejected(self) -> None:
        with pytest.raises(ValidationError):
            MCQQuestion(
                stem="Pick the prime number below.",
                options=["4", "7", "9"],
                correct_index=1,
                explanation="7 is divisible only by 1 and 7.",
                difficulty=1,
            )
