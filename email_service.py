"""Redis-backed email queue with SendGrid delivery support."""
from __future__ import annotations

import json
import logging
import secrets
from datetime import datetime
from typing import Any

import httpx

try:
    from redis import Redis
except ImportError:  # Local defense venv may not have redis installed yet.
    Redis = None

from config import settings

logger = logging.getLogger(__name__)

PENDING_QUEUE = "leanstock:email:pending"
COMPLETED_QUEUE = "leanstock:email:completed"
FAILED_QUEUE = "leanstock:email:failed"


def generate_url_token() -> str:
    return secrets.token_urlsafe(32)


def _redis_client():
    if Redis is None:
        logger.warning("redis package is not installed, email will be logged only")
        return None
    try:
        client = Redis.from_url(settings.REDIS_URL, decode_responses=True)
        client.ping()
        return client
    except Exception as exc:
        logger.warning("Redis unavailable, email will be logged only: %s", exc)
        return None


def enqueue_email(to_email: str, subject: str, body: str, event_type: str) -> dict[str, Any]:
    """Push email work into Redis so API endpoints do not block on provider I/O."""
    job = {
        "to": to_email,
        "subject": subject,
        "body": body,
        "event_type": event_type,
        "attempts": 0,
        "created_at": datetime.utcnow().isoformat(),
    }
    payload = json.dumps(job)
    client = _redis_client()
    if client:
        client.rpush(PENDING_QUEUE, payload)
        queued = True
    else:
        logger.info("EMAIL DEV LOG [%s] to=%s subject=%s body=%s", event_type, to_email, subject, body)
        queued = False
    return {"queued": queued, "event_type": event_type, "to": to_email}


def send_email_now(job: dict[str, Any]) -> None:
    """Send one email through SendGrid when EMAIL_API_KEY is configured."""
    if not settings.EMAIL_API_KEY:
        logger.info("EMAIL DRY RUN to=%s subject=%s body=%s", job["to"], job["subject"], job["body"])
        return

    if settings.EMAIL_PROVIDER.lower() != "sendgrid":
        raise RuntimeError(f"Unsupported EMAIL_PROVIDER: {settings.EMAIL_PROVIDER}")

    response = httpx.post(
        "https://api.sendgrid.com/v3/mail/send",
        headers={
            "Authorization": f"Bearer {settings.EMAIL_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "personalizations": [{"to": [{"email": job["to"]}]}],
            "from": {"email": settings.EMAIL_FROM_ADDRESS},
            "subject": job["subject"],
            "content": [{"type": "text/plain", "value": job["body"]}],
        },
        timeout=15,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"Email provider error {response.status_code}: {response.text[:300]}")


def process_email_once() -> dict[str, Any]:
    """Process one queued email. Useful for worker loop and demo endpoint."""
    client = _redis_client()
    if not client:
        return {"processed": 0, "reason": "redis_unavailable"}

    payload = client.lpop(PENDING_QUEUE)
    if not payload:
        return {"processed": 0, "reason": "queue_empty"}

    job = json.loads(payload)
    try:
        job["attempts"] = int(job.get("attempts", 0)) + 1
        send_email_now(job)
        job["sent_at"] = datetime.utcnow().isoformat()
        client.lpush(COMPLETED_QUEUE, json.dumps(job))
        return {"processed": 1, "status": "sent", "event_type": job.get("event_type")}
    except Exception as exc:
        job["last_error"] = str(exc)
        job["failed_at"] = datetime.utcnow().isoformat()
        target_queue = FAILED_QUEUE if job["attempts"] >= 3 else PENDING_QUEUE
        client.rpush(target_queue, json.dumps(job))
        return {"processed": 1, "status": "retry" if target_queue == PENDING_QUEUE else "failed", "error": str(exc)}


def email_queue_status() -> dict[str, int]:
    client = _redis_client()
    if not client:
        return {"pending": 0, "completed": 0, "failed": 0}
    return {
        "pending": client.llen(PENDING_QUEUE),
        "completed": client.llen(COMPLETED_QUEUE),
        "failed": client.llen(FAILED_QUEUE),
    }
