from __future__ import annotations
from typing import Optional
from fastapi import APIRouter, Depends, Path, Header, HTTPException, Query, status, Response, Request
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.db import get_db
from app.core.auth import AuthContext, require_action, require_workspace_match
from app.schemas import (
    CreateApprovalRequest,
    ApprovePayload,
    RejectPayload,
    CancelPayload,
    ApprovalRequestOut,
    ApprovalRequestListOut,
)
from app.services import approvals as svc

router = APIRouter(prefix="/api/v1/workspaces/{workspace_id}/approval-requests")


def _ensure_ws(workspace_id: str, ctx: AuthContext) -> None:
    require_workspace_match(workspace_id, ctx)


@router.post("", response_model=ApprovalRequestOut, status_code=status.HTTP_201_CREATED, tags=["approvals"])
def create(
    workspace_id: str = Path(...),
    payload: CreateApprovalRequest = ...,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    ctx: AuthContext = Depends(require_action("approval:create")),
    db: Session = Depends(get_db),
):
    _ensure_ws(workspace_id, ctx)

    if not idempotency_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "missing_idempotency_key", "message": "Idempotency-Key header is required for create"},
        )

    existing = svc.check_idempotency(db, workspace_id=ctx.workspace_id, user_id=ctx.user_id, key=idempotency_key)
    if existing:
        body = existing["body"]
        body["_idempotent_replay"] = True
        return Response(
            content=__import__("json").dumps(body, default=str),
            status_code=existing["status"],
            media_type="application/json",
        )

    req = svc.create_request(db, workspace_id=ctx.workspace_id, actor_user_id=ctx.user_id, payload=payload)
    body = svc.serialize(req)
    try:
        svc.store_idempotency(db, workspace_id=ctx.workspace_id, user_id=ctx.user_id, key=idempotency_key,
                              request_id=req.id, response_status=201, response_body=body)
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = svc.check_idempotency(db, workspace_id=ctx.workspace_id, user_id=ctx.user_id, key=idempotency_key)
        if existing:
            body = existing["body"]
            body["_idempotent_replay"] = True
            return Response(
                content=__import__("json").dumps(body, default=str),
                status_code=existing["status"],
                media_type="application/json",
            )
        raise
    db.refresh(req)
    return body


@router.get("", response_model=ApprovalRequestListOut, tags=["approvals"])
def list_requests(
    workspace_id: str = Path(...),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    ctx: AuthContext = Depends(require_action("approval:read")),
    db: Session = Depends(get_db),
):
    _ensure_ws(workspace_id, ctx)
    rows, total = svc.list_requests(
        db,
        workspace_id=ctx.workspace_id,
        status_filter=status_filter,
        page=page,
        limit=limit,
    )
    return {
        "items": [svc.serialize(r) for r in rows],
        "page": page,
        "limit": limit,
        "total": total,
    }


@router.get("/{request_id}", response_model=ApprovalRequestOut, tags=["approvals"])
def get_one(
    workspace_id: str = Path(...),
    request_id: str = Path(...),
    ctx: AuthContext = Depends(require_action("approval:read")),
    db: Session = Depends(get_db),
):
    _ensure_ws(workspace_id, ctx)
    req = svc.get_request(db, workspace_id=ctx.workspace_id, request_id=request_id)
    return svc.serialize(req)


def _decide_handler(action: str):
    def handler(
        workspace_id: str,
        request_id: str,
        payload,
        ctx: AuthContext,
        db: Session,
    ):
        if action == "approve":
            updated = svc.approve_request(db, workspace_id=ctx.workspace_id, request_id=request_id,
                                          actor_user_id=ctx.user_id, comment=payload.comment)
        elif action == "reject":
            updated = svc.reject_request(db, workspace_id=ctx.workspace_id, request_id=request_id,
                                         actor_user_id=ctx.user_id, reason=payload.reason)
        elif action == "cancel":
            updated = svc.cancel_request(db, workspace_id=ctx.workspace_id, request_id=request_id,
                                         actor_user_id=ctx.user_id, reason=payload.reason)
        else:
            raise HTTPException(status_code=500, detail="unknown action")
        db.commit()
        db.refresh(updated)
        return svc.serialize(updated)
    return handler


@router.post("/{request_id}/approve", response_model=ApprovalRequestOut, tags=["approvals"])
def approve(
    workspace_id: str = Path(...),
    request_id: str = Path(...),
    payload: ApprovePayload = ...,
    ctx: AuthContext = Depends(require_action("approval:decide")),
    db: Session = Depends(get_db),
):
    _ensure_ws(workspace_id, ctx)
    return _decide_handler("approve")(workspace_id, request_id, payload, ctx, db)


@router.post("/{request_id}/reject", response_model=ApprovalRequestOut, tags=["approvals"])
def reject(
    workspace_id: str = Path(...),
    request_id: str = Path(...),
    payload: RejectPayload = ...,
    ctx: AuthContext = Depends(require_action("approval:decide")),
    db: Session = Depends(get_db),
):
    _ensure_ws(workspace_id, ctx)
    return _decide_handler("reject")(workspace_id, request_id, payload, ctx, db)


@router.post("/{request_id}/cancel", response_model=ApprovalRequestOut, tags=["approvals"])
def cancel(
    workspace_id: str = Path(...),
    request_id: str = Path(...),
    payload: CancelPayload = ...,
    ctx: AuthContext = Depends(require_action("approval:cancel")),
    db: Session = Depends(get_db),
):
    _ensure_ws(workspace_id, ctx)
    return _decide_handler("cancel")(workspace_id, request_id, payload, ctx, db)
