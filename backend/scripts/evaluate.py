"""LIVE evaluation script for the refactored backend (planner + quizzes).

Evaluates:
1. Revision planner across 5 diverse learner profiles.
2. Quiz generator + blind verifier across 3 topics (5 questions each).
Reports clearly whether every row came from `gemini` or `fallback`, and why
any fallback occurred. Writes results to `<project_root>/reports/evaluation.md`.

Usage (from `backend/`):
    python -m scripts.evaluate
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from app.config import PROJECT_ROOT, load_settings
from app.genai.gemini_client import GeminiClient
from app.genai.planner import generate_revision_plan, validate_plan_constraints
from app.genai.quiz import generate_quiz
from app.schemas import RevisionPlan, TopicRiskSnapshot


def _build_learner_profiles() -> list[tuple[str, int, list[TopicRiskSnapshot]]]:
    today = date.today()

    def snap(tid: int, subj: str, title: str, diff: int, ret: float, tier: str, days: int):
        return TopicRiskSnapshot(
            topic_id=tid,
            subject=subj,
            title=title,
            difficulty=diff,
            last_revision_date=today - timedelta(days=days),
            days_since_revision=days,
            stability_days=12.0,
            retention=ret,
            risk_tier=tier,
            forgetting_window_date=today + timedelta(days=-3 if tier in ("Critical", "At Risk") else 4),
            last_quiz_score_pct=round(ret * 100, 1),
            review_count=3,
        )

    return [
        (
            "Tight budget (30m) — exam cram",
            30,
            [
                snap(1, "ML", "Gradient Descent", 4, 0.36, "Critical", 14),
                snap(2, "ML", "Regularization", 4, 0.42, "Critical", 11),
                snap(3, "DSA", "Dynamic Programming", 5, 0.61, "At Risk", 7),
                snap(4, "SQL", "Window Functions", 2, 0.92, "Mastered", 1),
            ],
        ),
        (
            "Standard day (60m) — mixed tiers",
            60,
            [
                snap(1, "DSA", "Binary Search Trees", 3, 0.44, "Critical", 10),
                snap(2, "SQL", "Indexing & Plans", 4, 0.59, "At Risk", 6),
                snap(3, "ML", "Bias-Variance", 3, 0.78, "Stable", 4),
                snap(4, "SQL", "Joins", 2, 0.93, "Mastered", 2),
            ],
        ),
        (
            "Weekend sprint (120m) — backlog",
            120,
            [
                snap(1, "ML", "Backpropagation", 5, 0.32, "Critical", 16),
                snap(2, "ML", "ROC-AUC", 3, 0.48, "Critical", 11),
                snap(3, "DSA", "Graphs BFS/DFS", 3, 0.62, "At Risk", 6),
                snap(4, "SQL", "Normalization", 3, 0.67, "At Risk", 5),
                snap(5, "SQL", "ACID Isolation", 4, 0.79, "Stable", 3),
            ],
        ),
        (
            "Light check-in (20m) — mostly mastered",
            20,
            [
                snap(1, "ML", "Cross-Validation", 2, 0.79, "Stable", 4),
                snap(2, "DSA", "Hash Tables", 2, 0.89, "Mastered", 2),
                snap(3, "SQL", "SELECT Basics", 1, 0.96, "Mastered", 1),
            ],
        ),
        (
            "Cold-start student (45m) — unstudied",
            45,
            [
                snap(1, "ML", "Linear Regression", 2, 0.0, "Critical", 0),
                snap(2, "DSA", "Arrays & Strings", 1, 0.0, "Critical", 0),
                snap(3, "SQL", "WHERE & GROUP BY", 2, 0.0, "Critical", 0),
            ],
        ),
    ]


def evaluate(output_path: Path | None = None) -> Path:
    settings = load_settings()
    client = GeminiClient(settings)
    mode = (
        f"LIVE ({settings.llm_backend}, model={settings.gemini_model})"
        if client.is_configured
        else "OFFLINE (no credentials configured)"
    )

    # 1. Planner evaluation (5 profiles)
    profiles = _build_learner_profiles()
    planner_rows: list[dict[str, object]] = []
    schema_pass = 0
    budget_pass = 0
    gemini_plans = 0

    for name, budget, snaps in profiles:
        plan, source = generate_revision_plan(
            snapshots=snaps,
            daily_budget_minutes=budget,
            client=client,
        )
        valid_schema = isinstance(plan, RevisionPlan)
        issues = validate_plan_constraints(plan, snaps, budget)
        within_budget = plan.total_minutes <= budget
        schema_pass += int(valid_schema)
        budget_pass += int(within_budget)
        gemini_plans += int(source == "gemini")

        if source == "gemini":
            reason = "Gemini passed schema & constraints"
        elif not client.is_configured:
            reason = "No Gemini credentials configured"
        else:
            reason = "Gemini error or constraint violation; rule-based fallback triggered"

        planner_rows.append(
            {
                "profile": name,
                "budget": budget,
                "allocated": plan.total_minutes,
                "source": source,
                "schema_ok": valid_schema,
                "budget_ok": within_budget,
                "issues": len(issues),
                "reason": reason,
            }
        )

    # 2. Quiz evaluation (3 topics, 5 questions each)
    quiz_topics = [
        ("Machine Learning", "Gradient Descent & Learning Rates", 4, "Critical"),
        ("Data Structures", "Binary Search Trees", 3, "At Risk"),
        ("Databases & SQL", "SQL Joins & Subqueries", 2, "Stable"),
    ]
    quiz_rows: list[dict[str, object]] = []
    tot_raw = tot_schema = tot_dup = tot_chk = tot_agree = 0
    gemini_quizzes = 0

    for subject, title, diff, tier in quiz_topics:
        questions, stats = generate_quiz(
            subject=subject,
            title=title,
            difficulty=diff,
            risk_tier=tier,
            num_questions=5,
            client=client,
        )
        tot_raw += stats.raw_generated
        tot_schema += stats.schema_passed
        tot_dup += stats.duplicates_dropped
        tot_chk += stats.verifier_checked
        tot_agree += stats.verifier_agreed

        src = "gemini" if (stats.source == "gemini" and len(questions) > 0) else "fallback"
        gemini_quizzes += int(src == "gemini")
        verified = (not stats.verifier_skipped_or_failed) and stats.verifier_checked > 0

        if stats.error_message:
            reason = stats.error_message.replace("|", "/")[:140]
        elif stats.verifier_skipped_or_failed:
            reason = "Blind verifier unavailable; unverified items kept"
        else:
            reason = "Gemini generated & blind-verified"

        quiz_rows.append(
            {
                "topic": title,
                "source": src,
                "requested": 5,
                "kept": len(questions),
                "verified": verified,
                "schema_rate": stats.schema_pass_rate,
                "dup_rate": stats.duplicate_rate,
                "verifier_rate": stats.verifier_agreement_rate,
                "reason": reason,
            }
        )

    overall_schema_rate = (tot_schema / tot_raw) * 100 if tot_raw else 0.0
    overall_dup_rate = (tot_dup / tot_schema) * 100 if tot_schema else 0.0
    overall_ver_rate = (tot_agree / tot_chk) * 100 if tot_chk else 0.0

    lines = [
        "# Live Evaluation Report — Knowledge Retention Predictor",
        "",
        f"- **Date:** {date.today().isoformat()}",
        f"- **Mode:** {mode}",
        "",
        "## 1. Revision Planner Evaluation (5 Learner Profiles)",
        "",
        f"- **Gemini Live Plans:** {gemini_plans}/{len(profiles)}",
        f"- **Schema Pass Rate:** {schema_pass}/{len(profiles)} ({schema_pass / len(profiles) * 100:.0f}%)",
        f"- **Budget Compliance Rate:** {budget_pass}/{len(profiles)} ({budget_pass / len(profiles) * 100:.0f}%)",
        "",
        "| Profile | Budget (min) | Scheduled (min) | Source | Schema Valid | Budget OK | Issues | Notes |",
        "|---|---:|---:|---|:---:|:---:|---:|---|",
    ]
    for r in planner_rows:
        lines.append(
            f"| {r['profile']} | {r['budget']} | {r['allocated']} | **{r['source']}** | "
            f"{'Yes' if r['schema_ok'] else 'No'} | {'Yes' if r['budget_ok'] else 'No'} | "
            f"{r['issues']} | {r['reason']} |"
        )

    lines.extend(
        [
            "",
            "## 2. Quiz Generation & Blind Verification (3 Topics × 5 Questions)",
            "",
            f"- **Gemini Live Quizzes:** {gemini_quizzes}/{len(quiz_topics)}",
            f"- **Schema Pass Rate:** {tot_schema}/{tot_raw} ({overall_schema_rate:.1f}%)",
            f"- **Duplicate Rate:** {tot_dup}/{tot_schema} ({overall_dup_rate:.1f}%)",
            f"- **Blind Verifier Agreement Rate:** {tot_agree}/{tot_chk} ({overall_ver_rate:.1f}%)",
            "",
            "| Topic | Source | Req | Kept | Verified | Schema Pass | Dup Rate | Verifier Agree | Notes |",
            "|---|---|---:|---:|:---:|---:|---:|---:|---|",
        ]
    )
    for q in quiz_rows:
        lines.append(
            f"| {q['topic']} | **{q['source']}** | {q['requested']} | {q['kept']} | "
            f"{'Yes' if q['verified'] else 'No'} | {q['schema_rate'] * 100:.1f}% | "
            f"{q['dup_rate'] * 100:.1f}% | {q['verifier_rate'] * 100:.1f}% | {q['reason']} |"
        )

    lines.extend(
        [
            "",
            "> **Honesty Note:** Each row explicitly records whether output came from `gemini` "
            "or `fallback`. For `AQ.*` API keys, `GeminiClient` tries `vertexai=True` first "
            "and falls back to the standard Generative Language endpoint if `aiplatform.googleapis.com` "
            "is disabled (`403 SERVICE_DISABLED`) on the GCP project.",
            "",
        ]
    )

    out_path = output_path or (PROJECT_ROOT / "reports" / "evaluation.md")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")

    import json as _json
    json_path = out_path.with_suffix(".json")
    json_payload = {
        "date": date.today().isoformat(),
        "mode": mode,
        "planner": {
            "gemini_count": gemini_plans,
            "total": len(profiles),
            "schema_pass_rate": round(schema_pass / len(profiles), 4),
            "budget_compliance_rate": round(budget_pass / len(profiles), 4),
            "rows": planner_rows,
        },
        "quiz": {
            "gemini_count": gemini_quizzes,
            "total": len(quiz_topics),
            "schema_pass_rate": round(overall_schema_rate / 100, 4),
            "duplicate_rate": round(overall_dup_rate / 100, 4),
            "verifier_agreement_rate": round(overall_ver_rate / 100, 4),
            "rows": quiz_rows,
        },
    }
    json_path.write_text(_json.dumps(json_payload, indent=2), encoding="utf-8")
    print(f"Live evaluation complete -> {out_path} and {json_path}")
    print(f"Planner Gemini: {gemini_plans}/{len(profiles)} | Quiz Gemini: {gemini_quizzes}/{len(quiz_topics)}")
    return out_path


if __name__ == "__main__":
    evaluate()
