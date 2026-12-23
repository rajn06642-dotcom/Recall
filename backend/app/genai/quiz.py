"""AI-powered MCQ quiz generator with deterministic checks and blind verification.

Pipeline:
1. Gemini generates MCQs using `app/prompts/quiz_generate.md` (structured JSON).
2. Deterministic validator checks: 4 unique options, valid correct_index,
   non-empty explanation, and no duplicate/near-duplicate stems.
3. Blind verifier pass: a second Gemini call answers each question WITHOUT
   seeing the answer key. Questions where the verifier disagrees are dropped
   (and we make up to 1 replenishment attempt if too few remain).
"""

from __future__ import annotations

import logging
import random
import re
import uuid
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from app.genai.gemini_client import GeminiClient, GeminiClientError, load_prompt, sanitize_untrusted_text
from app.schemas import MCQQuestion, QuizPayload, RiskTier, VerifierPayload

logger = logging.getLogger(__name__)


@dataclass
class QuizGenerationStats:
    """Quality telemetry returned alongside generated questions."""

    requested: int = 0
    raw_generated: int = 0
    schema_passed: int = 0
    schema_rejected: int = 0
    duplicates_dropped: int = 0
    verifier_checked: int = 0
    verifier_agreed: int = 0
    verifier_dropped: int = 0
    verifier_skipped_or_failed: bool = False
    source: str = "gemini"
    error_message: str | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def schema_pass_rate(self) -> float:
        return (self.schema_passed / self.raw_generated) if self.raw_generated else 0.0

    @property
    def verifier_agreement_rate(self) -> float:
        return (
            (self.verifier_agreed / self.verifier_checked)
            if self.verifier_checked
            else 0.0
        )

    @property
    def duplicate_rate(self) -> float:
        return (self.duplicates_dropped / self.schema_passed) if self.schema_passed else 0.0


def _normalize_stem(text: str) -> str:
    """Lowercase and strip punctuation so near-duplicates are easy to detect."""
    cleaned = re.sub(r"[^a-z0-9\s]", "", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def validate_raw_questions(
    raw_questions: list[dict[str, object]],
) -> tuple[list[MCQQuestion], int]:
    """Validate raw question dicts with Pydantic; return (valid_list, rejected_count)."""
    valid: list[MCQQuestion] = []
    rejected = 0
    for item in raw_questions:
        try:
            valid.append(MCQQuestion.model_validate(item))
        except ValidationError:
            rejected += 1
    return valid, rejected


def deduplicate_questions(
    questions: list[MCQQuestion],
    similarity_threshold: float = 0.85,
) -> tuple[list[MCQQuestion], int]:
    """Drop exact or near-duplicate question stems using SequenceMatcher."""
    kept: list[MCQQuestion] = []
    seen_stems: list[str] = []
    dropped = 0

    for q in questions:
        norm = _normalize_stem(q.stem)
        is_dup = any(
            SequenceMatcher(None, norm, prev).ratio() >= similarity_threshold
            for prev in seen_stems
        )
        if is_dup:
            dropped += 1
            continue
        seen_stems.append(norm)
        kept.append(q)

    return kept, dropped


def _format_blind_questions(questions: list[MCQQuestion]) -> str:
    """Format questions WITHOUT correct_index or explanation for blind solving."""
    blocks: list[str] = []
    for idx, q in enumerate(questions, start=1):
        opts = "\n".join(f"  {i}. {opt}" for i, opt in enumerate(q.options))
        blocks.append(f"Question {idx}: {q.stem}\n{opts}")
    return "\n\n".join(blocks)


def blind_verify_questions(
    questions: list[MCQQuestion],
    subject: str,
    title: str,
    client: GeminiClient,
) -> tuple[list[MCQQuestion], int, int]:
    """Run a second Gemini call without answer keys and drop disagreements.

    Returns:
        Tuple of (agreed_questions, agreed_count, checked_count).
    """
    if not questions:
        return [], 0, 0

    prompt = load_prompt("quiz_verify.md").format(
        subject=subject,
        title=title,
        questions_text=_format_blind_questions(questions),
    )

    verification = client.generate_structured(
        prompt=prompt,
        schema=VerifierPayload,
        temperature=0.0,
    )

    answers_by_num = {a.question_number: a for a in verification.answers}
    agreed: list[MCQQuestion] = []
    checked = 0
    agreed_count = 0

    for idx, question in enumerate(questions, start=1):
        ver = answers_by_num.get(idx)
        if ver is None:
            # Missing verification answer -> drop defensively
            continue
        checked += 1
        if ver.selected_index == question.correct_index:
            agreed.append(question)
            agreed_count += 1
        else:
            logger.info(
                "Verifier disagreed on Q%d for '%s' (author=%d, verifier=%d); dropping.",
                idx,
                title,
                question.correct_index,
                ver.selected_index,
            )

    return agreed, agreed_count, checked


_STOPWORDS = frozenset({
    "the", "a", "an", "is", "are", "was", "were", "in", "on", "at", "of", "to",
    "for", "with", "that", "this", "what", "which", "how", "when", "does", "do",
    "python", "following", "code", "snippet", "output", "primary", "behavior",
})


def _content_tokens(text: str) -> set[str]:
    return {w for w in _normalize_stem(text).split() if len(w) > 2 and w not in _STOPWORDS}


def _is_similar_to_prior(stem: str, prior_norms: list[str], prior_tokens: list[set[str]]) -> bool:
    norm = _normalize_stem(stem)
    if any(SequenceMatcher(None, norm, p).ratio() >= 0.58 for p in prior_norms):
        return True
    toks = _content_tokens(stem)
    if not toks:
        return False
    for pt in prior_tokens:
        if not pt:
            continue
        jaccard = len(toks & pt) / len(toks | pt)
        if jaccard >= 0.45:
            return True
    return False


_FOCUS_ANGLES = (
    "code output prediction with realistic edge cases",
    "debugging a subtle real-world bug",
    "choosing the right data structure or trade-off",
    "predicting behaviour on empty, None, or boundary inputs",
    "applied data/API transformation scenario",
    "identifying a common misconception",
    "exception handling and error recovery",
    "iteration, slicing, and comprehension behaviour",
)


def _shuffle_question_options(q: MCQQuestion, rng: random.Random) -> MCQQuestion:
    """Randomize option order while keeping correct_index accurate."""
    indexed = list(enumerate(q.options))
    rng.shuffle(indexed)
    new_options = [opt for _, opt in indexed]
    new_correct = next(i for i, (orig_idx, _) in enumerate(indexed) if orig_idx == q.correct_index)
    return q.model_copy(update={"options": new_options, "correct_index": new_correct})


def generate_quiz(
    subject: str,
    title: str,
    difficulty: int = 3,
    risk_tier: RiskTier = "At Risk",
    num_questions: int = 5,
    client: GeminiClient | None = None,
    avoid_stems: list[str] | None = None,
    variation_seed: str | None = None,
) -> tuple[list[MCQQuestion], QuizGenerationStats]:
    """Generate, validate, deduplicate, and blind-verify topic-wise MCQs.

    Never sends learner PII to Gemini (only subject, topic title, difficulty, risk, and opaque seed).
    """
    stats = QuizGenerationStats(requested=num_questions)
    llm = client or GeminiClient()
    rng = random.SystemRandom()
    seed_token = variation_seed or uuid.uuid4().hex[:10]
    chosen_angles = rng.sample(list(_FOCUS_ANGLES), k=min(4, len(_FOCUS_ANGLES)))
    prior_norms = [_normalize_stem(s) for s in (avoid_stems or []) if s and s.strip()]
    prior_tokens = [_content_tokens(s) for s in (avoid_stems or []) if s and s.strip()]

    if not llm.is_configured:
        stats.source = "unconfigured"
        stats.error_message = (
            "Gemini credentials are not configured. Set GOOGLE_CLOUD_PROJECT "
            "(Vertex AI) or GEMINI_API_KEY in .env to generate AI quizzes."
        )
        return [], stats

    template = load_prompt("quiz_generate.md")
    verified_all: list[MCQQuestion] = []

    # Up to 2 rounds: initial request + 1 optional replenishment only if too few remain
    for round_idx in range(2):
        needed = num_questions - len(verified_all)
        if needed <= 0 or (round_idx == 1 and len(verified_all) >= max(3, num_questions - 1)):
            break

        prompt = template.format(
            subject=subject,
            title=title,
            difficulty=difficulty,
            risk_tier=risk_tier,
            num_questions=needed,
        )
        prompt += (
            f"\n\nSESSION VARIATION ({seed_token}-r{round_idx}): "
            f"Create fresh, original questions tailored to this attempt using varied angles: "
            f"{'; '.join(chosen_angles)}. Use distinct variable names, realistic values, and "
            f"avoid cliché examples."
        )
        avoid_block: list[str] = [q.stem for q in verified_all]
        if avoid_stems:
            avoid_block.extend(avoid_stems[:15])
        if avoid_block:
            existing_stems = "\n".join(f"- {s}" for s in avoid_block[:18])
            prompt += f"\n\nDO NOT repeat or paraphrase any of these recent questions:\n{existing_stems}"

        try:
            payload = llm.generate_structured(
                prompt=prompt,
                schema=QuizPayload,
                temperature=0.85 if round_idx == 0 else 0.95,
            )
        except GeminiClientError as exc:
            stats.source = "error"
            stats.error_message = f"Could not generate quiz from Gemini: {exc}"
            return verified_all, stats

        raw_dicts = [q.model_dump() for q in payload.questions]
        stats.raw_generated += len(raw_dicts)

        valid_batch, rejected = validate_raw_questions(raw_dicts)
        stats.schema_passed += len(valid_batch)
        stats.schema_rejected += rejected

        # Deduplicate against already accepted questions + within the new batch
        combined_dedup, dup_count = deduplicate_questions(verified_all + valid_batch)
        stats.duplicates_dropped += dup_count
        new_candidates = combined_dedup[len(verified_all) :]

        if prior_norms and new_candidates:
            fresh = [
                q for q in new_candidates
                if not _is_similar_to_prior(q.stem, prior_norms, prior_tokens)
            ]
            if fresh:
                new_candidates = fresh

        if not new_candidates:
            continue

        try:
            agreed, agreed_count, checked_count = blind_verify_questions(
                new_candidates,
                subject=subject,
                title=title,
                client=llm,
            )
            stats.verifier_checked += checked_count
            stats.verifier_agreed += agreed_count
            stats.verifier_dropped += len(new_candidates) - len(agreed)
            verified_all.extend(agreed)
        except GeminiClientError as exc:
            stats.verifier_skipped_or_failed = True
            stats.notes.append(
                f"Blind verification unavailable ({exc}); keeping structurally valid items with warning."
            )
            verified_all.extend(new_candidates)
            break

    final_qs = [_shuffle_question_options(q, rng) for q in verified_all[:num_questions]]
    rng.shuffle(final_qs)
    return final_qs, stats


def build_offline_demo_quiz(subject: str, title: str, difficulty: int = 3) -> list[MCQQuestion]:
    """Return a clearly labeled offline practice quiz for local demos without credentials.

    Used ONLY when the learner explicitly clicks 'Load Offline Demo Quiz' in the UI.
    """
    return [
        MCQQuestion(
            stem=f"What is the most effective study strategy to strengthen long-term recall for '{title}'?",
            options=[
                "Passive re-reading once right before the exam",
                "Active recall spaced across increasing intervals",
                "Highlighting every sentence in the textbook",
                "Reviewing only topics you already feel confident about",
            ],
            correct_index=1,
            explanation="Active recall paired with spaced repetition increases memory stability and slows forgetting.",
            difficulty=max(1, min(5, difficulty)),
        ),
        MCQQuestion(
            stem=f"In the forgetting curve R(t) = exp(-t / S), what happens when memory stability S increases for '{title}'?",
            options=[
                "Recall drops to zero immediately",
                "Recall decays more slowly over time",
                "Topic difficulty automatically becomes 1",
                "Elapsed time t resets without reviewing",
            ],
            correct_index=1,
            explanation="A larger stability S decreases the exponent magnitude t/S, so R(t) stays higher for longer.",
            difficulty=max(1, min(5, difficulty)),
        ),
        MCQQuestion(
            stem=f"If your predicted recall for '{title}' ({subject}) is 42%, which risk tier and action apply?",
            options=[
                "Mastered — skip revision completely",
                "Stable — wait two months before reviewing",
                "Critical — revise immediately with active recall",
                "At Risk — only update your syllabus title",
            ],
            correct_index=2,
            explanation="Scores below 50% fall into the Critical tier, signalling immediate active recall practice.",
            difficulty=max(1, min(5, difficulty)),
        ),
    ]


class MixedQuestion(BaseModel):
    question_type: Literal["mcq", "multi_select", "code_output", "bug_fix", "scenario"]
    prompt: str = Field(..., min_length=10)
    concept_id: str = Field(default="core-concept", min_length=2, max_length=80)
    difficulty: int = Field(default=3, ge=1, le=5)
    hint: str = Field(default="", max_length=300)
    code_language: str | None = None
    code_source: str | None = None
    scenario_industry: str | None = None
    scenario_text: str | None = None
    options: list[str] = Field(..., min_length=4, max_length=4)
    correct_indices: list[int] = Field(..., min_length=1, max_length=3)
    explanation: str = Field(..., min_length=8)
    real_world_takeaway: str = Field(..., min_length=5)


@dataclass
class AdaptiveQuizContext:
    """Non-PII learner-topic signals used to adapt generated assessment focus."""

    topic_mastery_pct: float | None = None
    recent_accuracy_pct: float | None = None
    weak_concepts: list[str] = field(default_factory=list)
    historical_mistakes: list[str] = field(default_factory=list)
    days_since_last_success: float | None = None


class MixedQuizPayload(BaseModel):
    questions: list[MixedQuestion] = Field(..., min_length=1, max_length=12)


class MixedVerifyItem(BaseModel):
    question_number: int = Field(..., ge=1)
    correct_indices: list[int] = Field(..., min_length=1, max_length=3)


class MixedVerifyPayload(BaseModel):
    answers: list[MixedVerifyItem] = Field(..., min_length=1)


def _verify_mixed_questions_blind(
    questions: list[dict[str, object]],
    subject: str,
    topic_name: str,
    client: GeminiClient,
) -> tuple[list[dict[str, object]], int, int]:
    """Run a second independent Gemini pass without answer keys and drop disagreements."""
    if not questions:
        return [], 0, 0

    blocks: list[str] = []
    for idx, q in enumerate(questions, start=1):
        opts = q.get("options") or []
        opts_txt = "\n".join(f"  {i}. {opt}" for i, opt in enumerate(opts))
        q_type = str(q.get("type", "mcq"))
        extra = ""
        code = q.get("code")
        if isinstance(code, dict) and code.get("source"):
            extra += f"\nCode ({code.get('language', 'python')}):\n{code['source']}\n"
        scen = q.get("scenario")
        if isinstance(scen, dict) and scen.get("text"):
            extra += f"\nScenario ({scen.get('industry', '')}): {scen['text']}\n"
        rule = "Select ALL 2-3 correct option indices." if q_type == "multi_select" else "Select the single best option index."
        blocks.append(f"Q{idx} [{q_type}] ({rule}): {q.get('prompt')}{extra}\n{opts_txt}")

    prompt = (
        f"You are an independent STEM reviewer verifying quiz questions for {subject} — {topic_name}.\n"
        f"Answer each question independently from scratch using 0-based option indices (0..3).\n\n"
        + "\n\n".join(blocks)
    )
    verification = client.generate_structured(
        prompt=prompt,
        schema=MixedVerifyPayload,
        temperature=0.0,
    )
    answers_by_num = {a.question_number: sorted({i for i in a.correct_indices if 0 <= i < 4}) for a in verification.answers}

    agreed: list[dict[str, object]] = []
    checked = 0
    agreed_count = 0
    for idx, q in enumerate(questions, start=1):
        ver_indices = answers_by_num.get(idx)
        if not ver_indices:
            continue
        checked += 1
        opts = list(q.get("options") or [])
        if q.get("type") == "multi_select":
            expected = sorted(opts.index(ans) for ans in (q.get("correct_answers") or []) if ans in opts)
        else:
            ans = q.get("correct_answer")
            expected = [opts.index(ans)] if ans in opts else []
        if ver_indices == expected:
            agreed.append(q)
            agreed_count += 1
        else:
            logger.info(
                "Mixed quiz verifier disagreed on Q%d for '%s' (author=%s, verifier=%s); dropping.",
                idx,
                topic_name,
                expected,
                ver_indices,
            )
    return agreed, agreed_count, checked


def generate_mixed_kp_quiz(
    *,
    subject: str,
    topic_name: str,
    level: str,
    difficulty: int,
    num_questions: int = 6,
    client: GeminiClient | None = None,
    avoid_stems: list[str] | None = None,
    variation_seed: str | None = None,
    adaptive_context: AdaptiveQuizContext | None = None,
) -> tuple[list[dict[str, object]], QuizGenerationStats]:
    """Generate a mixed-type AI quiz (mcq, multi_select, code_output, bug_fix, scenario)."""
    stats = QuizGenerationStats(requested=num_questions)
    llm = client or GeminiClient()
    if not llm.is_configured:
        stats.source = "unconfigured"
        return [], stats

    rng = random.SystemRandom()
    seed_token = variation_seed or uuid.uuid4().hex[:10]
    chosen_angles = rng.sample(list(_FOCUS_ANGLES), k=min(4, len(_FOCUS_ANGLES)))
    prior_norms = [_normalize_stem(s) for s in (avoid_stems or []) if s and s.strip()]
    prior_tokens = [_content_tokens(s) for s in (avoid_stems or []) if s and s.strip()]

    multi_target = 2 if num_questions >= 8 else 1
    code_target = 2 if num_questions >= 8 else 1
    lang_hint = "sql" if "sql" in subject.lower() or "database" in subject.lower() else "python"

    prompt = (
        f"You are an expert STEM educator creating a {num_questions}-question formative assessment.\n"
        f"Subject: {subject}\n"
        f"Topic: {topic_name} ({level.title()} level, difficulty {difficulty}/5)\n"
        f"SESSION VARIATION ({seed_token}): Use fresh scenarios, varied angles ({'; '.join(chosen_angles)}), "
        f"and distinct variable names.\n\n"
        f"REQUIRED QUESTION TYPE MIX across the {num_questions} questions:\n"
        f"- Include {multi_target} `multi_select` question(s) where 2 or 3 of the 4 options are correct "
        f"(put all correct 0-based indices in `correct_indices`).\n"
        f"- Include {code_target} `code_output` or `bug_fix` question(s) with `code_language`='{lang_hint}' "
        f"and a short runnable `code_source` snippet.\n"
        f"- Include 1 `scenario` question with `scenario_industry` (e.g. FinTech, Healthcare, E-commerce) "
        f"and `scenario_text`.\n"
        f"- Fill the rest with crisp `mcq` single-choice questions (1 index in `correct_indices`).\n\n"
        f"RULES:\n"
        f"- Every question must have exactly 4 distinct, non-empty `options`.\n"
        f"- For `multi_select`, `correct_indices` must have 2 or 3 unique indices in 0..3.\n"
        f"- For `mcq`, `code_output`, `bug_fix`, `scenario`, `correct_indices` must have exactly 1 index in 0..3.\n"
        f"- Provide a concise `concept_id` (slug like `list-comprehension`), `difficulty` (1-5), optional `hint`, `explanation`, and `real_world_takeaway`.\n"
    )
    if adaptive_context is not None:
        ctx_lines: list[str] = []
        if adaptive_context.topic_mastery_pct is not None:
            ctx_lines.append(f"- Current topic mastery: {adaptive_context.topic_mastery_pct:.0f}%")
        if adaptive_context.recent_accuracy_pct is not None:
            ctx_lines.append(f"- Recent assessment accuracy: {adaptive_context.recent_accuracy_pct:.0f}%")
        if adaptive_context.days_since_last_success is not None:
            ctx_lines.append(f"- Days since last successful review: {adaptive_context.days_since_last_success:.0f}")
        if adaptive_context.weak_concepts:
            ctx_lines.append("- Focus on weak concepts: " + ", ".join(sanitize_untrusted_text(c, 50) for c in adaptive_context.weak_concepts[:4]))
        if adaptive_context.historical_mistakes:
            ctx_lines.append("- Address prior mistake themes: " + "; ".join(sanitize_untrusted_text(m, 90) for m in adaptive_context.historical_mistakes[:3]))
        if ctx_lines:
            prompt += "\nADAPTIVE LEARNER SIGNALS (NO PII):\n" + "\n".join(ctx_lines) + "\n"
    if avoid_stems:
        stems_text = "\n".join(f"- {s}" for s in avoid_stems[:15])
        prompt += f"\nDO NOT repeat or paraphrase any of these recent questions:\n{stems_text}\n"

    try:
        payload = llm.generate_structured(prompt=prompt, schema=MixedQuizPayload, temperature=0.85)
    except GeminiClientError as exc:
        stats.source = "error"
        stats.error_message = str(exc)
        return [], stats

    raw_list = payload.questions
    stats.raw_generated = len(raw_list)
    out: list[dict[str, object]] = []
    seen_norms: list[str] = []

    for i, item in enumerate(raw_list):
        opts = [o.strip() for o in item.options if o and o.strip()]
        if len(opts) != 4 or len(set(o.lower() for o in opts)) != 4:
            stats.schema_rejected += 1
            continue
        indices = sorted({idx for idx in item.correct_indices if 0 <= idx < 4})
        if item.question_type == "multi_select" and len(indices) < 2:
            stats.schema_rejected += 1
            continue
        if item.question_type != "multi_select":
            if not indices:
                stats.schema_rejected += 1
                continue
            indices = [indices[0]]

        norm = _normalize_stem(item.prompt)
        if any(SequenceMatcher(None, norm, prev).ratio() >= 0.80 for prev in seen_norms):
            stats.duplicates_dropped += 1
            continue
        if prior_norms and _is_similar_to_prior(item.prompt, prior_norms, prior_tokens) and len(raw_list) > num_questions:
            stats.duplicates_dropped += 1
            continue
        seen_norms.append(norm)
        stats.schema_passed += 1

        # Shuffle options while preserving correct answers
        correct_set = {opts[idx] for idx in indices}
        shuffled_opts = list(opts)
        rng.shuffle(shuffled_opts)

        q_dict: dict[str, object] = {
            "id": f"ai-{uuid.uuid4().hex[:8]}-{i}",
            "type": item.question_type,
            "level": level,
            "concept_id": item.concept_id.strip().lower().replace(" ", "-")[:60] or "core-concept",
            "difficulty": int(item.difficulty),
            "hint": item.hint.strip() if item.hint and item.hint.strip() else None,
            "prompt": item.prompt.strip(),
            "options": shuffled_opts,
            "explanation": item.explanation.strip(),
            "real_world_takeaway": item.real_world_takeaway.strip(),
            "wrong_option_reasons": {},
            "tags": ["ai-generated", item.question_type],
        }
        if item.code_source and item.code_source.strip():
            q_dict["code"] = {
                "language": (item.code_language or lang_hint).strip().lower(),
                "source": item.code_source.strip(),
            }
        if item.scenario_text and item.scenario_text.strip():
            q_dict["scenario"] = {
                "industry": (item.scenario_industry or "Engineering").strip(),
                "text": item.scenario_text.strip(),
            }
        if item.question_type == "multi_select":
            q_dict["correct_answers"] = [o for o in shuffled_opts if o in correct_set]
        else:
            q_dict["correct_answer"] = next(iter(correct_set))
        out.append(q_dict)

    candidates = out[:num_questions]
    try:
        agreed, agreed_count, checked = _verify_mixed_questions_blind(
            candidates, subject, topic_name, llm
        )
        stats.verifier_checked = checked
        stats.verifier_agreed = agreed_count
        stats.verifier_dropped = max(0, len(candidates) - len(agreed))
        if checked == 0:
            stats.verifier_skipped_or_failed = True
            for q in candidates:
                q["verified"] = False
                q["ai_claim_unverified"] = True
            rng.shuffle(candidates)
            return candidates, stats
        for q in agreed:
            q["verified"] = True
            q["ai_claim_unverified"] = False
        rng.shuffle(agreed)
        return agreed, stats
    except GeminiClientError as exc:
        logger.warning("Blind verification skipped for mixed quiz '%s': %s", topic_name, exc)
        stats.verifier_skipped_or_failed = True
        for q in candidates:
            q["verified"] = False
            q["ai_claim_unverified"] = True
        rng.shuffle(candidates)
        return candidates, stats
