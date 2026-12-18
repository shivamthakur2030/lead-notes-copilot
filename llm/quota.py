
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from models import LLMCallDB


MAX_REQUESTS_PER_MINUTE = 4
MAX_REQUESTS_PER_LEAD_PER_DAY = 10


class LLMQuotaExceeded(Exception):
    pass


def check_llm_quota(db: Session, lead_id: int):

    now = datetime.now(timezone.utc)

    # Global requests-per-minute limit
    minute_start = now - timedelta(minutes=1)

    requests_last_minute = (
        db.query(LLMCallDB)
        .filter(
            LLMCallDB.created_at >= minute_start
        )
        .count()
    )

    if requests_last_minute >= MAX_REQUESTS_PER_MINUTE:
        raise LLMQuotaExceeded(
            "Application request-per-minute limit reached."
        )

    # Per-lead daily limit (India timezone)
    india_tz = ZoneInfo("Asia/Kolkata")

    local_now = now.astimezone(india_tz)

    midnight = local_now.replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0
    )

    day_start = midnight.astimezone(timezone.utc)

    requests_today = (
        db.query(LLMCallDB)
        .filter(
            LLMCallDB.lead_id == lead_id,
            LLMCallDB.created_at >= day_start
        )
        .count()
    )

    if requests_today >= MAX_REQUESTS_PER_LEAD_PER_DAY:
        raise LLMQuotaExceeded(
            f"Daily AI request limit reached for lead {lead_id}."
        )
