"""Offline tests for quiz validation, deduplication, and blind verification."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.genai.quiz import (
    blind_verify_questions,
    deduplicate_questions,
    generate_quiz,
    validate_raw_questions,
)
from app.schemas import MCQQuestion, QuizPayload, VerifierAnswer, VerifierPayload


def test_validate_raw_questions_rejects_bad_items() -> None:
    raw = [
        {
            "stem": "Which data structure operates in FIFO order?",
            "options": ["Stack", "Queue", "Tree", "Graph"],
            "correct_index": 1,
            "explanation": "Queues serve elements First-In, First-Out.",
            "difficulty": 1,
        },
        {
            # Duplicate options (case-insensitive)
            "stem": "Pick a valid sorting algorithm.",
            "options": ["Merge", "merge", "Quick", "Heap"],
            "correct_index": 0,
            "explanation": "Duplicate option must fail.",
            "difficulty": 2,
        },
        {
            # Bad correct_index
            "stem": "What port does HTTPS use by default?",
            "options": ["22", "80", "443", "8080"],
            "correct_index": 5,
            "explanation": "Index 5 is out of bounds.",
            "difficulty": 1,
        },
    ]
    valid, rejected = validate_raw_questions(raw)
    assert len(valid) == 1
    assert rejected == 2


def test_deduplicate_questions_drops_near_duplicates() -> None:
    q1 = MCQQuestion(
        stem="What is the average time complexity of hash table lookup?",
        options=["O(1)", "O(log n)", "O(n)", "O(n^2)"],
        correct_index=0,
        explanation="Good hashing gives constant average-case lookup.",
        difficulty=2,
    )
    q2 = MCQQuestion(
        stem="What is the average time complexity of a hash table lookup?",
        options=["O(1)", "O(log n)", "O(n)", "O(n log n)"],
        correct_index=0,
        explanation="Near-duplicate stem should be dropped.",
        difficulty=2,
    )
    kept, dropped = deduplicate_questions([q1, q2])
    assert len(kept) == 1
    assert dropped == 1


def test_blind_verifier_drops_disagreements() -> None:
    q1 = MCQQuestion(
        stem="Which SQL clause removes duplicate rows from output?",
        options=["UNIQUE", "DISTINCT", "GROUP", "ONLY"],
        correct_index=1,
        explanation="SELECT DISTINCT removes duplicate result rows.",
        difficulty=1,
    )
    q2 = MCQQuestion(
        stem="Which metric penalizes false negatives more when recall matters?",
        options=["Precision", "Recall", "Specificity", "Accuracy"],
        correct_index=1,
        explanation="Recall measures how many actual positives were caught.",
        difficulty=2,
    )

    mock_client = MagicMock()
    mock_client.generate_structured.return_value = VerifierPayload(
        answers=[
            VerifierAnswer(question_number=1, selected_index=1, confidence="high"),
            # Disagreement with author's answer key (1 vs 0)
            VerifierAnswer(question_number=2, selected_index=0, confidence="medium"),
        ]
    )

    agreed, agreed_count, checked = blind_verify_questions(
        [q1, q2], subject="SQL", title="Queries", client=mock_client
    )
    assert checked == 2
    assert agreed_count == 1
    assert len(agreed) == 1
    assert agreed[0].stem == q1.stem

    # Ensure answer key was NOT leaked into the verifier prompt
    sent_prompt = mock_client.generate_structured.call_args.kwargs["prompt"]
    assert "correct_index" not in sent_prompt
    assert "explanation" not in sent_prompt.lower()


def test_generate_quiz_end_to_end_with_mock() -> None:
    q_good = MCQQuestion(
        stem="Which gradient descent variant updates weights using one sample at a time?",
        options=["Batch GD", "Stochastic GD", "Momentum", "Grid Search"],
        correct_index=1,
        explanation="SGD computes the gradient on a single training sample per step.",
        difficulty=3,
    )
    q_bad = MCQQuestion(
        stem="Which optimizer adapts learning rates per parameter?",
        options=["Adam", "SGD", "Dropout", "ReLU"],
        correct_index=0,
        explanation="Adam keeps per-parameter moment estimates.",
        difficulty=3,
    )

    mock_client = MagicMock()
    mock_client.is_configured = True
    # Round 1 generate -> Round 1 verify (1 agrees, 1 disagrees)
    # Round 2 generate -> Round 2 verify (returns 1 new valid that agrees)
    q_repl = MCQQuestion(
        stem="What happens when the learning rate is far too large?",
        options=[
            "Training always reaches global minimum faster",
            "Loss may oscillate or diverge instead of converging",
            "The model removes all regularization automatically",
            "Memory stability drops to zero",
        ],
        correct_index=1,
        explanation="Oversized updates overshoot the minimum and cause divergence.",
        difficulty=3,
    )
    mock_client.generate_structured.side_effect = [
        QuizPayload(topic_title="Gradient Descent", questions=[q_good, q_bad]),
        VerifierPayload(
            answers=[
                VerifierAnswer(question_number=1, selected_index=1),
                VerifierAnswer(question_number=2, selected_index=2),  # disagrees
            ]
        ),
        QuizPayload(topic_title="Gradient Descent", questions=[q_repl]),
        VerifierPayload(
            answers=[VerifierAnswer(question_number=1, selected_index=1)]
        ),
    ]

    questions, stats = generate_quiz(
        subject="ML",
        title="Gradient Descent",
        difficulty=3,
        risk_tier="Critical",
        num_questions=2,
        client=mock_client,
    )
    assert len(questions) == 2
    assert stats.verifier_dropped == 1
    assert stats.verifier_agreed == 2
    assert stats.verifier_checked == 3
