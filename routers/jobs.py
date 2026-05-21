"""Admin endpoints for background job demonstration."""
from fastapi import APIRouter, Depends

from auth_utils import require_role
from background_jobs import trigger_decay_job_manual, trigger_release_expired_reservations_manual
from email_service import email_queue_status, process_email_once
from models import User, UserRole

router = APIRouter(prefix="/jobs", tags=["background-jobs"])


@router.post("/dead-stock-decay", response_model=dict)
async def run_dead_stock_decay(
    current_user: User = Depends(require_role(UserRole.admin)),
):
    """Manually trigger the dead-stock decay job for defense/demo."""
    return await trigger_decay_job_manual()


@router.post("/reservations/release-expired", response_model=dict)
async def release_expired_reservations(
    current_user: User = Depends(require_role(UserRole.admin)),
):
    """Manually release expired checkout reservations for defense/demo."""
    return await trigger_release_expired_reservations_manual()


@router.get("/email-queue/status", response_model=dict)
async def get_email_queue_status(
    current_user: User = Depends(require_role(UserRole.admin)),
):
    """Show Redis email queue visibility: pending, completed, and failed jobs."""
    return email_queue_status()


@router.post("/email-queue/process-once", response_model=dict)
async def process_email_queue_once(
    current_user: User = Depends(require_role(UserRole.admin)),
):
    """Process one queued email for local demo if the worker is not running."""
    return process_email_once()
