from __future__ import annotations
import json
import logging
from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from fastapi import HTTPException, status

from app.models import (
    ApprovalRequest,
    ApprovalRequestReviewer,
    AuditEntry,
    IdempotencyKey,
    ApprovalStatus,
    SourceType,
)
from app.schemas import CreateApprovalRequest
from app.services.events import emit_event

logger = logging.getLogger(__name__)


TERMINAL_STATUSES = {ApprovalStatus.approved, ApprovalStatus.rejected, ApprovalStatus.cancelled}


def _serialize_for_api(req: ApprovalRequest) -> dict:
    return {
        "id": req.id,
        "workspaceId": req.workspace_id,
        "sourceType": req.source_type.value if hasattr(req.source_type, "value") else req.source_type,
        "sourceId": req.source_id,
        "title": req.title,
        "description": req.description,
        "createdByUserId": req.created_by_user_id,
        "status": req.status.value if hasattr(req.status, "value") else req.status,
        "decidedByUserId": req.decided_by_user_id,
        "decisionComment": req.decision_comment,
        "rejectReason": req.reject_reason,
        "cancelReason": req.cancel_reason,
        "version": req.version,
        "createdAt": req.created_at,
        "updatedAt": req.updated_at,
        "reviewers": [{"userId": r.reviewer_user_id} for r in req.reviewers],
    }


def _audit(db: Session, req: ApprovalRequest, actor_user_id: str, action: str, payload: Optional[dict] = None) -> None:
    safe_payload = payload or {}
    db.add(
        AuditEntry(
            request_id=req.id,
            workspace_id=req.workspace_id,
            actor_user_id=actor_user_id,
            action=action,
            payload=json.dumps(safe_payload, ensure_ascii=False, default=str),
        )
    )


def check_idempotency(db: Session, *, workspace_id: str, user_id: str, key: Optional[str]):
    if not key:
        return None
    row = db.execute(
        select(IdempotencyKey).where(
            IdempotencyKey.workspace_id == workspace_id,
            IdempotencyKey.user_id == user_id,
            IdempotencyKey.key == key,
        )
    ).scalar_one_or_none()
    if row:
        return {"status": row.response_status, "body": json.loads(row.response_body)}
    return None


def store_idempotency(db: Session, *, workspace_id: str, user_id: str, key: Optional[str], request_id: str, response_status: int, response_body: dict) -> None:
    if not key:
        return
    db.add(
        IdempotencyKey(
            workspace_id=workspace_id,
            user_id=user_id,
            key=key,
            request_id=request_id,
            response_status=response_status,
            response_body=json.dumps(response_body, ensure_ascii=False, default=str),
        )
    )
    db.flush()


def create_request(
    db: Session,
    *,
    workspace_id: str,
    actor_user_id: str,
    payload: CreateApprovalRequest,
) -> ApprovalRequest:
    src_type = SourceType(payload.sourceType)
    req = ApprovalRequest(
        workspace_id=workspace_id,
        source_type=src_type,
        source_id=payload.sourceId,
        title=payload.title,
        description=payload.description,
        created_by_user_id=actor_user_id,
        status=ApprovalStatus.pending,
    )
    db.add(req)
    db.flush()

    for uid in payload.reviewerUserIds:
        db.add(ApprovalRequestReviewer(request_id=req.id, reviewer_user_id=uid))
    db.flush()

    _audit(db, req, actor_user_id, "created", {
        "sourceType": payload.sourceType,
        "sourceId": payload.sourceId,
        "title": payload.title,
        "reviewerUserIds": payload.reviewerUserIds,
    })
    emit_event(
        db,
        event_type="approval.request.created",
        aggregate_id=req.id,
        workspace_id=workspace_id,
        actor_user_id=actor_user_id,
        payload={
            "id": req.id,
            "workspaceId": workspace_id,
            "sourceType": payload.sourceType,
            "sourceId": payload.sourceId,
            "title": payload.title,
            "reviewerUserIds": payload.reviewerUserIds,
            "createdByUserId": actor_user_id,
            "status": "pending",
            "createdAt": req.created_at.isoformat(),
        },
    )
    return req


def list_requests(db: Session, *, workspace_id: str, status_filter: Optional[str], page: int, limit: int):
    base = select(ApprovalRequest).where(ApprovalRequest.workspace_id == workspace_id)
    if status_filter:
        base = base.where(ApprovalRequest.status == status_filter)
    total = db.execute(select(func.count()).select_from(base.subquery())).scalar_one()
    rows = db.execute(
        base.order_by(ApprovalRequest.created_at.desc()).offset((page - 1) * limit).limit(limit)
    ).scalars().all()
    return rows, int(total)


def get_request(db: Session, *, workspace_id: str, request_id: str) -> ApprovalRequest:
    req = db.execute(
        select(ApprovalRequest).where(
            ApprovalRequest.id == request_id,
            ApprovalRequest.workspace_id == workspace_id,
        )
    ).scalar_one_or_none()
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"error": "not_found", "message": "Approval request not found"})
    return req


def _ensure_reviewer(req: ApprovalRequest, user_id: str) -> None:
    if not any(r.reviewer_user_id == user_id for r in req.reviewers):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail={"error": "not_reviewer", "message": "User is not a reviewer for this request"})


def _ensure_pending(req: ApprovalRequest) -> None:
    cur = req.status.value if hasattr(req.status, "value") else req.status
    if cur in {s.value for s in TERMINAL_STATUSES}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": "already_finalized", "message": f"Request already in terminal state: {cur}"},
        )


def _set_status(db: Session, req: ApprovalRequest, new_status: ApprovalStatus, actor_user_id: str, action: str, payload: dict) -> None:
    req.status = new_status
    req.decided_by_user_id = actor_user_id
    req.version = req.version + 1
    req.updated_at = datetime.utcnow()
    _audit(db, req, actor_user_id, action, payload)
    emit_event(
        db,
        event_type=f"approval.request.{action}",
        aggregate_id=req.id,
        workspace_id=req.workspace_id,
        actor_user_id=actor_user_id,
        payload={
            "id": req.id,
            "workspaceId": req.workspace_id,
            "status": new_status.value,
            "actorUserId": actor_user_id,
            "updatedAt": req.updated_at.isoformat(),
            **payload,
        },
    )


def approve_request(db: Session, *, workspace_id: str, request_id: str, actor_user_id: str, comment: str) -> ApprovalRequest:
    req = get_request(db, workspace_id=workspace_id, request_id=request_id)
    _ensure_pending(req)
    _ensure_reviewer(req, actor_user_id)
    req.decision_comment = comment
    _set_status(db, req, ApprovalStatus.approved, actor_user_id, "approved", {"comment": comment})
    return req


def reject_request(db: Session, *, workspace_id: str, request_id: str, actor_user_id: str, reason: str) -> ApprovalRequest:
    req = get_request(db, workspace_id=workspace_id, request_id=request_id)
    _ensure_pending(req)
    _ensure_reviewer(req, actor_user_id)
    req.reject_reason = reason
    _set_status(db, req, ApprovalStatus.rejected, actor_user_id, "rejected", {"reason": reason})
    return req


def cancel_request(db: Session, *, workspace_id: str, request_id: str, actor_user_id: str, reason: str) -> ApprovalRequest:
    req = get_request(db, workspace_id=workspace_id, request_id=request_id)
    _ensure_pending(req)
    if req.created_by_user_id != actor_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": "not_creator", "message": "Only the request creator can cancel the request"},
        )
    req.cancel_reason = reason
    _set_status(db, req, ApprovalStatus.cancelled, actor_user_id, "cancelled", {"reason": reason})
    return req


def serialize(req: ApprovalRequest) -> dict:
    return _serialize_for_api(req)
