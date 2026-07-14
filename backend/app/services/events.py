import json
import logging
from datetime import datetime
from sqlalchemy.orm import Session

from app.models import OutboxEvent
from app.core.sanitize import sanitize_value

logger = logging.getLogger(__name__)


def emit_event(
    db: Session,
    *,
    event_type: str,
    aggregate_id: str,
    workspace_id: str,
    actor_user_id: str,
    payload: dict,
) -> OutboxEvent:
    safe_payload = sanitize_value(payload)
    evt = OutboxEvent(
        event_type=event_type,
        aggregate_id=aggregate_id,
        workspace_id=workspace_id,
        actor_user_id=actor_user_id,
        payload=json.dumps(safe_payload, ensure_ascii=False, default=str),
    )
    db.add(evt)
    db.flush()
    logger.info(
        "event emitted type=%s aggregate=%s workspace=%s actor=%s",
        event_type, aggregate_id, workspace_id, actor_user_id,
    )
    return evt
