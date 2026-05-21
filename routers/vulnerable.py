"""Legacy security-lab router kept disabled."""
from fastapi import APIRouter

router = APIRouter(prefix="/legacy-security-lab", tags=["legacy-security-lab"])


@router.get("/status")
def legacy_security_lab_status():
    return {"status": "disabled", "reason": "legacy classroom examples removed for final project"}
