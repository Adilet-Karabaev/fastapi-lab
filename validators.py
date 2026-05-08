from fastapi import HTTPException, UploadFile

try:
    import magic  # type: ignore
except ImportError:  # pragma: no cover
    magic = None

ALLOWED_MIME_TYPES = {
    "image/jpeg": [".jpg", ".jpeg"],
    "image/png": [".png"],
    "image/gif": [".gif"],
    "image/webp": [".webp"],
}


async def validate_image_secure(file: UploadFile) -> UploadFile:
    if file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(status_code=400, detail="Invalid file type")

    content = await file.read(2048)
    await file.seek(0)

    if magic is not None:
        mime = magic.from_buffer(content, mime=True)
        if mime not in ALLOWED_MIME_TYPES:
            raise HTTPException(status_code=400, detail=f"File content mismatch. Detected: {mime}")

    lower = content.lower()
    if b"<?php" in lower or b"<script" in lower:
        raise HTTPException(status_code=400, detail="Malicious content detected")

    return file
