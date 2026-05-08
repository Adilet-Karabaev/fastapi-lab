from pathlib import Path

from fastapi import APIRouter, File, UploadFile, Request, Depends
from validators import validate_image_secure
from lib.rate_limit import limiter

router = APIRouter(prefix="/uploads", tags=["uploads"])

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)


@router.post("/avatar")
@limiter.limit("5/minute")
async def upload_avatar(
    request: Request,
    file: UploadFile = File(...)
):
    """Upload avatar with file type and content validation."""
    await validate_image_secure(file)
    target = UPLOAD_DIR / file.filename
    data = await file.read()
    target.write_bytes(data)
    return {"filename": file.filename, "size": len(data)}
