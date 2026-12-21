"""Level-wise study materials (Beginner, Intermediate, Hard) for each curriculum topic."""

from __future__ import annotations

from typing import Any

STUDY_MATERIALS: dict[str, dict[str, list[dict[str, Any]]]] = {
    "python-fundamentals": {
        "beginner": [
            {
                "title": "Lists, Dicts & Safe Lookups",
                "kind": "concept",
                "summary": "Store ordered items in lists and key-value records in dictionaries. Always use .get(key, default) when a key might be missing.",
                "key_points": [
                    "dict[key] raises KeyError if missing; dict.get(key, default) returns default safely.",
                    "List slicing s[start:stop] is exclusive of stop and never raises IndexError on out-of-range bounds.",
                    "Sets store unique items with O(1) membership checks (`x in seen`).",
                ],
                "language": "python",
                "code_example": 'user = {"name": "Maya", "role": "analyst"}\nteam = user.get("team", "general")  # "general"\npages = [10, 20, 30, 40][1:3]       # [20, 30]',
            },
            {
                "title": "Functions & Clean Control Flow",
                "kind": "guide",
                "summary": "Write small functions with explicit return values and guard clauses so edge cases fail cleanly.",
                "key_points": [
                    "Functions without a return statement return None.",
                    "Use `enumerate(items)` instead of manual index counters.",
                    "Catch specific exceptions (`ValueError`, `KeyError`) rather than bare `except:`.",
                ],
                "language": "python",
                "code_example": 'def safe_divide(a: float, b: float) -> float | None:\n    if b == 0:\n        return None\n    return a / b',
            },
        ],
        "intermediate": [
            {
                "title": "Mutable Default Arguments Pitfall",
                "kind": "pattern",
                "summary": "Default arguments in Python are evaluated once when `def` runs, not on every call. Never use `[]` or `{}` as a default parameter.",
                "key_points": [
                    "Use `tags=None` and initialize `tags = [] if tags is None else list(tags)` inside the function.",
                    "Sharing a mutable default leaks state across unrelated function calls.",
                ],
                "language": "python",
                "code_example": 'def add_tag(tag: str, tags: list[str] | None = None) -> list[str]:\n    if tags is None:\n        tags = []\n    tags.append(tag)\n    return tags',
            },
            {
                "title": "Comprehensions & Grouping Data",
                "kind": "pattern",
                "summary": "Transform sequences concisely with list/dict comprehensions and group records cleanly with `dict.setdefault` or `collections.defaultdict`.",
                "key_points": [
                    "Dictionary comprehensions overwrite duplicate keys with later items.",
                    "Prefer generator expressions `(x for x in items)` for large aggregations like `sum(...)`.",
                ],
                "language": "python",
                "code_example": 'totals: dict[str, int] = {}\nfor cust, amt in [("C1", 20), ("C2", 50), ("C1", 30)]:\n    totals[cust] = totals.get(cust, 0) + amt',
            },
        ],
        "hard": [
            {
                "title": "Closures & Late Binding in Loops",
                "kind": "architecture",
                "summary": "Inner functions capture variables by reference, not value. Loop-created lambdas/closures share the loop variable's final value unless bound explicitly.",
                "key_points": [
                    "Bind the loop value with a default parameter (`lambda x, i=i: ...`) or a factory function.",
                    "Understand LEGB scope resolution (Local -> Enclosing -> Global -> Built-in).",
                ],
                "language": "python",
                "code_example": 'validators = [lambda x, limit=n: x <= limit for n in (5, 10, 20)]\nprint([fn(8) for fn in validators])  # [False, True, True]',
            },
            {
                "title": "Decorators, Context Managers & Performance",
                "kind": "architecture",
                "summary": "Use `functools.wraps` in decorators to preserve metadata, and `with` context managers to guarantee resource cleanup.",
                "key_points": [
                    "Always decorate wrapper functions with `@functools.wraps(fn)`.",
                    "Generators (`yield`) stream large datasets with O(1) memory instead of materializing full lists.",
                ],
                "language": "python",
                "code_example": 'from functools import wraps\n\ndef log_calls(fn):\n    @wraps(fn)\n    def wrapper(*args, **kwargs):\n        return fn(*args, **kwargs)\n    return wrapper',
            },
        ],
    },
    "pandas-analysis": {
        "beginner": [
            {
                "title": "Selecting Rows & Columns Safely",
                "kind": "concept",
                "summary": "Use `.loc[rows, cols]` for label-based selection and `.iloc[rows, cols]` for integer positions.",
                "key_points": [
                    "Boolean masks filter rows cleanly: `df[df['score'] >= 70]`.",
                    "Combine multiple conditions with `&` and `|` wrapped in parentheses.",
                    "Inspect shape and missing values first with `df.info()` and `df.isna().sum()`.",
                ],
                "language": "python",
                "code_example": 'passing = df.loc[df["score"] >= 70, ["student", "score"]]\nmissing = df["score"].fillna(df["score"].median())',
            },
        ],
        "intermediate": [
            {
                "title": "GroupBy Aggregations & Merges",
                "kind": "pattern",
                "summary": "Summarize grouped metrics with `.groupby(...).agg(...)` and combine tables safely with `pd.merge(..., validate=...)`.",
                "key_points": [
                    "Avoid `SettingWithCopyWarning` by assigning on `.copy()` or using `.loc[mask, col] = val`.",
                    "Specify `how='left'` and `validate='many_to_one'` to catch unexpected join key duplicates.",
                ],
                "language": "python",
                "code_example": 'summary = (\n    df.groupby("subject", as_index=False)\n      .agg(avg_score=("score", "mean"), attempts=("score", "count"))\n)',
            },
        ],
        "hard": [
            {
                "title": "Window Functions, Vectorization & Memory",
                "kind": "architecture",
                "summary": "Replace slow `.iterrows()` loops with vectorized operations, `.transform()`, and rolling/expanding windows.",
                "key_points": [
                    "Use `groupby(...).transform('mean')` to broadcast group stats back to original row shape.",
                    "Convert low-cardinality string columns to `category` dtype to cut memory usage dramatically.",
                ],
                "language": "python",
                "code_example": 'df["dept_avg"] = df.groupby("dept")["salary"].transform("mean")\ndf["rolling_3d"] = df.sort_values("date").groupby("user")["val"].transform(lambda s: s.rolling(3, min_periods=1).mean())',
            },
        ],
    },
    "ml-basics": {
        "beginner": [
            {
                "title": "Train/Test Split & Overfitting",
                "kind": "concept",
                "summary": "Always evaluate models on unseen test data. High training accuracy with low test accuracy signals overfitting.",
                "key_points": [
                    "Supervised learning maps input features `X` to target `y` (classification vs regression).",
                    "Fit scalers and encoders ONLY on training data (`fit_transform` on train, `transform` on test).",
                ],
                "language": "python",
                "code_example": 'from sklearn.model_selection import train_test_split\nX_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)',
            },
        ],
        "intermediate": [
            {
                "title": "Metrics Beyond Accuracy (Precision, Recall, ROC-AUC)",
                "kind": "pattern",
                "summary": "Accuracy misleads on imbalanced datasets. Use Precision, Recall, F1, ROC-AUC, and Brier score for probability calibration.",
                "key_points": [
                    "High Recall catches positive cases (fewer false negatives); high Precision avoids false alarms.",
                    "Brier score measures how close predicted probabilities are to true binary outcomes.",
                ],
                "language": "python",
                "code_example": 'from sklearn.metrics import roc_auc_score, brier_score_loss\nauc = roc_auc_score(y_test, y_prob)\nbrier = brier_score_loss(y_test, y_prob)',
            },
        ],
        "hard": [
            {
                "title": "Time-Based Splits & Leakage Prevention",
                "kind": "architecture",
                "summary": "For sequential learner histories, random splits leak future information into training. Use chronological splits and pipelines.",
                "key_points": [
                    "Never include future outcomes or post-event aggregates in feature rows.",
                    "Use `sklearn.pipeline.Pipeline` to bundle preprocessing and modeling safely.",
                ],
                "language": "python",
                "code_example": 'cutoff = df["event_date"].quantile(0.75)\ntrain_df = df[df["event_date"] <= cutoff]\ntest_df = df[df["event_date"] > cutoff]',
            },
        ],
    },
    "sql-applications": {
        "beginner": [
            {
                "title": "Filtering, Grouping & Having",
                "kind": "concept",
                "summary": "Use `WHERE` to filter individual rows before grouping, and `HAVING` to filter aggregated groups.",
                "key_points": [
                    "SQL execution order: FROM -> WHERE -> GROUP BY -> HAVING -> SELECT -> ORDER BY -> LIMIT.",
                    "Use `COUNT(col)` to ignore NULLs vs `COUNT(*)` to count all rows.",
                ],
                "language": "sql",
                "code_example": 'SELECT subject, COUNT(*) AS attempts, AVG(score) AS avg_score\nFROM quiz_attempts\nWHERE created_at >= DATE("now", "-30 days")\nGROUP BY subject\nHAVING COUNT(*) >= 3;',
            },
        ],
        "intermediate": [
            {
                "title": "Joins & NULL Pitfalls",
                "kind": "pattern",
                "summary": "Prefer explicit `INNER JOIN` / `LEFT JOIN` syntax, and watch out for `WHERE right.col = ...` turning a `LEFT JOIN` into an inner join.",
                "key_points": [
                    "Put right-table filters inside the `ON` clause of a `LEFT JOIN` to preserve unmatched left rows.",
                    "Use `COALESCE(col, 0)` to replace NULLs in aggregations or outputs.",
                ],
                "language": "sql",
                "code_example": 'SELECT s.name, COALESCE(COUNT(a.id), 0) AS attempts\nFROM students s\nLEFT JOIN attempts a ON a.student_id = s.id AND a.accuracy >= 70\nGROUP BY s.id, s.name;',
            },
        ],
        "hard": [
            {
                "title": "Window Functions & CTEs",
                "kind": "architecture",
                "summary": "Use `ROW_NUMBER()`, `LAG()`, and `SUM() OVER (PARTITION BY ... ORDER BY ...)` to analyze sequences without collapsing rows.",
                "key_points": [
                    "Use `WITH cte AS (...)` to break complex multi-step queries into readable stages.",
                    "`ROW_NUMBER() OVER (PARTITION BY student_id ORDER BY created_at DESC)` cleanly grabs latest attempts.",
                ],
                "language": "sql",
                "code_example": 'WITH ranked AS (\n  SELECT *, ROW_NUMBER() OVER (PARTITION BY student_id, topic_id ORDER BY created_at DESC) AS rn\n  FROM attempts\n)\nSELECT * FROM ranked WHERE rn = 1;',
            },
        ],
    },
    "prompt-engineering": {
        "beginner": [
            {
                "title": "Role, Constraints & Structured Output",
                "kind": "concept",
                "summary": "Specify the role, exact task, constraints, and JSON schema instead of open-ended prompts.",
                "key_points": [
                    "Lower temperature (0.1–0.3) improves JSON and classification consistency.",
                    "Explicitly list required fields and value bounds.",
                ],
                "language": "python",
                "code_example": 'prompt = "Extract {topic, difficulty (1-5)} as JSON from: Review SQL joins."',
            },
        ],
        "intermediate": [
            {
                "title": "Few-Shot Prompting & Delimiters",
                "kind": "pattern",
                "summary": "Include 2–4 diverse input/output examples and wrap untrusted user text in clear XML-style delimiters.",
                "key_points": [
                    "Examples resolve edge-case ambiguity faster than long prose rules.",
                    "Use `<user_input>...</user_input>` to prevent prompt injection.",
                ],
                "language": "python",
                "code_example": 'prompt = f"Classify into [billing, bug].\\nExample: \'Invoice missing\' -> billing\\n<text>{user_msg}</text>"',
            },
        ],
        "hard": [
            {
                "title": "Generator-Verifier Guardrails",
                "kind": "architecture",
                "summary": "Separate generation from verification: have a second LLM call validate answers blindly without seeing the answer key.",
                "key_points": [
                    "Drop any generated item where the blind verifier disagrees.",
                    "Always pair LLM outputs with deterministic schema + rule checks.",
                ],
                "language": "python",
                "code_example": 'if verifier_answer != author_answer:\n    drop_item()',
            },
        ],
    },
    "data-structures-algorithms": {
        "beginner": [
            {
                "title": "Hash Maps & Sets for O(1) Lookups",
                "kind": "concept",
                "summary": "Use `dict` and `set` for constant-time membership checks and frequency counting.",
                "key_points": [
                    "Scanning a list is O(n); checking `x in my_set` is O(1) average.",
                    "Two-Sum becomes O(n) by storing `value -> index` as you iterate.",
                ],
                "language": "python",
                "code_example": 'seen = {}\nfor i, x in enumerate(nums):\n    if target - x in seen:\n        return (seen[target - x], i)\n    seen[x] = i',
            },
        ],
        "intermediate": [
            {
                "title": "Stacks, Queues & BFS",
                "kind": "pattern",
                "summary": "Use a stack (`list`) for balanced brackets/DFS and `collections.deque` for FIFO BFS.",
                "key_points": [
                    "Avoid `list.pop(0)` which is O(n); use `deque.popleft()` in O(1).",
                    "BFS finds shortest paths in unweighted graphs.",
                ],
                "language": "python",
                "code_example": 'from collections import deque\nq = deque([start])\nseen = {start}',
            },
        ],
        "hard": [
            {
                "title": "Sliding Window & Two Pointers",
                "kind": "architecture",
                "summary": "Maintain a dynamic window `[left, right]` that expands and shrinks monotonically in O(n) time.",
                "key_points": [
                    "Each pointer moves at most n times total.",
                    "Track window state with a counter dict or running sum.",
                ],
                "language": "python",
                "code_example": 'left = 0\nfor right, ch in enumerate(s):\n    while ch in window:\n        window.remove(s[left]); left += 1\n    window.add(ch)',
            },
        ],
    },
    "fastapi-backend": {
        "beginner": [
            {
                "title": "Pydantic Models & Status Codes",
                "kind": "concept",
                "summary": "FastAPI validates incoming JSON against Pydantic models and automatically returns 422 on invalid fields.",
                "key_points": [
                    "Use `Field(..., min_length=1, ge=1)` for tight input bounds.",
                    "Return 201 for creation, 404 when missing, 401/403 for auth.",
                ],
                "language": "python",
                "code_example": 'class QuizQuery(BaseModel):\n    count: int = Field(6, ge=1, le=10)',
            },
        ],
        "intermediate": [
            {
                "title": "JWT Auth & Ownership Guards",
                "kind": "pattern",
                "summary": "Authenticate via `Depends(get_current_student)` and verify `path_student_id == token_student['id']` (403 otherwise).",
                "key_points": [
                    "Never trust client-supplied `student_id` without checking the signed JWT.",
                    "Hash passwords with salted PBKDF2/bcrypt.",
                ],
                "language": "python",
                "code_example": 'if path_id != student["id"]:\n    raise HTTPException(status_code=403, detail="Forbidden")',
            },
        ],
        "hard": [
            {
                "title": "Async Safety, Timeouts & Fallbacks",
                "kind": "architecture",
                "summary": "Never run blocking I/O inside `async def` routes; wrap external LLM/DB calls with explicit timeouts and fallbacks.",
                "key_points": [
                    "Sync `def` endpoints run safely in FastAPI's threadpool.",
                    "Return deterministic fallbacks when upstream LLM APIs fail.",
                ],
                "language": "python",
                "code_example": '@router.post("/plan")\ndef create_plan():  # threadpool-safe for blocking SDK calls\n    ...',
            },
        ],
    },
    "deep-learning-nlp": {
        "beginner": [
            {
                "title": "Embeddings & Cosine Similarity",
                "kind": "concept",
                "summary": "Embeddings represent words or sentences as dense vectors where semantic similarity corresponds to small angles.",
                "key_points": [
                    "Cosine similarity ranges from -1 to 1 and ignores vector magnitude.",
                    "Powers semantic search, clustering, and duplicate detection.",
                ],
                "language": "python",
                "code_example": 'sim = dot(a, b) / (norm(a) * norm(b))',
            },
        ],
        "intermediate": [
            {
                "title": "Softmax Stability & Cross-Entropy",
                "kind": "pattern",
                "summary": "Subtract `max(logits)` before computing `exp(x)` so probabilities sum to 1 without numerical overflow.",
                "key_points": [
                    "Cross-entropy heavily penalizes confident wrong predictions.",
                    "Temperature scaling adjusts softmax sharpness.",
                ],
                "language": "python",
                "code_example": 'm = max(logits)\nexps = [math.exp(x - m) for x in logits]\nprobs = [e / sum(exps) for e in exps]',
            },
        ],
        "hard": [
            {
                "title": "RAG Chunking & Attention Intuition",
                "kind": "architecture",
                "summary": "Split long documents with 10–20% token overlap for retrieval, and understand how self-attention weighs context tokens.",
                "key_points": [
                    "Chunk overlap prevents splitting key facts across boundaries.",
                    "Self-attention computes `softmax(QK^T / sqrt(d_k)) V`.",
                ],
                "language": "python",
                "code_example": 'step = size - overlap\nchunks = [words[i:i+size] for i in range(0, len(words), step)]',
            },
        ],
    },
}


def get_study_materials(topic_id: str) -> dict[str, list[dict[str, Any]]]:
    return STUDY_MATERIALS.get(topic_id, {"beginner": [], "intermediate": [], "hard": []})
