# Machine Learning Pipeline — Knowledge Plus

**Modules:** `backend/app/services/features.py`, `ml/generate_synthetic.py`, `ml/train.py`, `ml/evaluate.py`, `ml/registry.py`, `ml/retrain.py`

## 1. Shared Feature Engineering (`features.py`)
Both offline training and live inference call `extract_features_before_event()` (35 features across temporal, performance, memory, behavioral, difficulty, and explicit missingness indicator groups), guaranteeing training-serving parity and zero target leakage.

## 2. Synthetic Data & Provenance
- `ml/generate_synthetic.py` simulates `1,600` learner-topic trajectories with heterogeneous forgetting rates, learning abilities, irregular intervals, cramming, missing observations, and stochastic recall outcomes.
- Synthetic rows carry `data_source="synthetic"`; consented real exports from `training_export.py` carry `data_source="real_consented"`.

## 3. Model Comparison & Calibration
`ml/train.py` and `ml/evaluate.py` compare 9 baselines/models on identical **learner-disjoint** splits (`train` / `val` / `test`), prioritizing **Brier Score** and **Expected Calibration Error (ECE)**:
- **Selected Active Model:** `LogisticRegression-v2-20261223` (`StandardScaler` + L2 `LogisticRegression`, sigmoid-calibrated on validation split):
  - Synthetic test **ROC-AUC:** `0.7680` (vs Ebbinghaus baseline `0.7049`)
  - Synthetic test **Brier Score:** `0.1939` (vs Ebbinghaus baseline `0.2625`)
  - Synthetic test **ECE:** `0.0228` (vs Ebbinghaus baseline `0.2042`)

## 4. Hybrid Prediction (`ml_service.py`)
`RetentionMLService.predict_hybrid()` blends mathematical recall and ML recall dynamically using review count, scored assessments, feature missingness, validation ECE, and out-of-distribution checks, falling back to the mathematical engine on cold start (`< 3` events) or missing/untrusted artifacts.
