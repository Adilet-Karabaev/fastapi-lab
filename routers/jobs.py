"""Admin endpoints for background job demonstration."""
from fastapi import APIRouter, Depends

from auth_utils import require_role
from background_jobs import trigger_decay_job_manual
from models import User, UserRole

router = APIRouter(prefix="/jobs", tags=["background-jobs"])


@router.post("/dead-stock-decay", response_model=dict)
async def run_dead_stock_decay(
    current_user: User = Depends(require_role(UserRole.admin)),
):
    """Manually trigger the dead-stock decay job for defense/demo."""
    return await trigger_decay_job_manual()
