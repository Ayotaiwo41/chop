from fastapi import APIRouter

from app.models.targets import TargetsRequest, TargetsResponse
from app.nutrition.targets import calculate_targets

router = APIRouter()


@router.post("/targets")
def targets(request: TargetsRequest) -> TargetsResponse:
    return calculate_targets(request)
