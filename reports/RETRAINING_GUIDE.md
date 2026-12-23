# Model Retraining, Promotion & Rollback Guide — Knowledge Plus

**Modules:** `ml/retrain.py`, `ml/registry.py`, `ml/sync_artifacts.py`, `backend/app/services/training_export.py`  
**Registry File:** `ml/artifacts/registry.json`

---

## 1. Core Safety Rules

1. **No automatic deployment:** Running `retrain` saves a candidate under `ml/artifacts/candidates/<version>/` and registers it with `status: "candidate"`. It **never** overwrites `ml/artifacts/model.joblib` automatically.
2. **Validation gate before promotion:** `promote` compares the candidate against the current active model on an identical held-out evaluation dataset and blocks promotion if Brier Score, Calibration ECE, or ROC-AUC degrades beyond tolerance.
3. **Strict dataset provenance:** Synthetic data is labeled `"synthetic"`; consented learner exports from `export_consented_student_rows()` must carry `data_source="real_consented"`. Unconsented learner records are never exported or used for training.
4. **Checksum-verified rollback:** Every active model is archived under `ml/artifacts/versions/<version>/` with its SHA-256 hash so rollback is instant and verified.

---

## 2. Offline CLI Workflow

Run all commands from `knowledge-retention-predictor/`:

### Check Registry Status
```bash
.venv/Scripts/python.exe ml/retrain.py status
```

### Train a Candidate Model (Offline, No Auto-Promote)
Synthetic only:
```bash
.venv/Scripts/python.exe ml/retrain.py retrain --synthetic-events 12000 --family logistic_regression
```

With consented real-world JSONL export (`data_source="real_consented"`):
```bash
.venv/Scripts/python.exe ml/retrain.py retrain --synthetic-events 12000 --real-jsonl path/to/consented_rows.jsonl
```

### Compare Candidate vs. Active Model
```bash
.venv/Scripts/python.exe ml/retrain.py compare --version <candidate_version>
```
Promotion gates checked:
- `candidate_brier <= active_brier + 0.002`
- `candidate_ece <= active_ece + 0.01`
- `candidate_roc_auc >= active_roc_auc - 0.005`
- Zero NaN/Inf probabilities and full `CANDIDATE_FEATURES` schema compatibility.

### Promote Validated Candidate & Sync to Backend
```bash
.venv/Scripts/python.exe ml/retrain.py promote --version <candidate_version>
```
Promoting updates `ml/artifacts/model.joblib`, `ml/artifacts/metrics.json`, `ml/artifacts/registry.json`, and runs `sync_deployment_artifacts()` to copy checksum-verified artifacts into `backend/ml/artifacts/`.

### Safe Rollback to Previous Version
Roll back to the most recent archived version:
```bash
.venv/Scripts/python.exe ml/retrain.py rollback
```
Or target a specific archived version:
```bash
.venv/Scripts/python.exe ml/retrain.py rollback --to-version LogisticRegression-v2-20261223
```
`rollback` verifies the archived artifact's SHA-256 checksum against `registry.json` before restoring `ml/artifacts/` and syncing `backend/ml/artifacts/`.
