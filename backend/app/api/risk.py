"""Risk endpoint blending Ebbinghaus formula and trained ML model predictions."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.api.topics import _build_risk_item
from app.repository import get_topic_risk_snapshots
from app.schemas import RiskItemOut
from app.services.retention import RISK_PRIORITY, RetentionParams

router = APIRouter(prefix="/api", tags=["risk"])


@router.get("/risk", response_model=list[RiskItemOut])
def get_risk_table(request: Request, threshold: float | None = None) -> list[RiskItemOut]:
    settings = request.app.state.settings
    ml_service = request.app.state.ml_service
    target = threshold if threshold is not None else settings.target_recall_threshold
    if not (0.05 < target < 0.99):
        raise HTTPException(status_code=400, detail="threshold must be between 0.05 and 0.99.")

    params = RetentionParams(
        default_initial_stability=settings.default_initial_stability,
        target_threshold=target,
    )
    snapshots = get_topic_risk_snapshots(settings.db_path, params=params)
    items = [_build_risk_item(snap, ml_service, params) for snap in snapshots]
    items.sort(key=lambda r: (RISK_PRIORITY[r.tier], r.final_recall, r.forgetting_window_date))
    return items
