# Future Improvements — Knowledge Plus

1. **Real-World Longitudinal Validation:** Once `>= 50` consented `first_unassisted` real-world assessments accumulate in `prediction_logs`, run `ml/retrain.py` with `--real-jsonl` to evaluate and calibrate against real learner decay.
2. **Redis-Backed Rate Limiting:** Replace in-memory `SlidingWindowLimiter` with Redis when scaling across multiple backend worker processes.
3. **Retire or Protect Legacy `/api/*` Routes:** Gate or remove unauthenticated `/api/*` endpoints once no external clients depend on them.
4. **Tablet Modal Spacing (`~844px`):** Adjust modal horizontal offset when the fixed sidebar is expanded at mid-tablet widths.
5. **Expanded Offline Question Bank:** Add deeper multi-question bank coverage for every topic/level when Gemini is offline.
