# Model Card — `LogisticRegression-v2-20261223`

- **Model Type:** L2-regularized Logistic Regression (`StandardScaler` + `LogisticRegression`) with sigmoid probability calibration (`CalibratedClassifierCV`).
- **Task:** Binary classification predicting probability of successful recall (`score >= 60%`) on next topic-level assessment.
- **Input Features:** 35 leak-free temporal, performance, memory, behavioral, difficulty, and missingness indicator features (`backend/app/services/features.py`).
- **Training Data Provenance:** `1,600` synthetic learner-topic trajectories (`data_source="synthetic"`), split on learner-disjoint groups (`train`/`val`/`test`).
- **Synthetic Test Metrics:** ROC-AUC `0.7680`, PR-AUC `0.7908`, Brier Score `0.1939`, ECE `0.0228`, Accuracy `0.7057`, F1 Macro `0.6943`.
- **Intended Use:** Combined adaptively with the mathematical retention engine (`ml_service.py`) for learners with `>= 3` prior events; cold-start (`< 3` events) uses the mathematical engine only.
- **Limitations:** Trained exclusively on synthetic trajectories; real-world accuracy is unvalidated until sufficient consented `first_unassisted` real observations (`>= 50`) are logged and evaluated.
