from __future__ import annotations
from typing import Optional
from fastapi import Header, HTTPException, status, Depends
from dataclasses import dataclass

ALLOWED_ACTIONS = {
    "approval:read",
    "approval:create",
    "approval:decide",
    "approval:cancel",
}


@dataclass
class AuthContext:
    workspace_id: str
    user_id: str
    actions: set

    def has_action(self, action: str) -> bool:
        return action in self.actions


def parse_actions_header(raw: str):
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    unknown = [p for p in parts if p not in ALLOWED_ACTIONS]
    if unknown:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "invalid_actions", "message": f"Unknown actions: {unknown}"},
        )
    return set(parts)


def get_auth_context(
    x_auth_workspace: Optional[str] = Header(default=None, alias="X-Auth-Workspace"),
    x_auth_user: Optional[str] = Header(default=None, alias="X-Auth-User"),
    x_auth_actions: Optional[str] = Header(default=None, alias="X-Auth-Actions"),
) -> AuthContext:
    if not x_auth_workspace or not x_auth_user or not x_auth_actions:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "unauthenticated", "message": "Missing X-Auth-Workspace / X-Auth-User / X-Auth-Actions headers"},
        )
    actions = parse_actions_header(x_auth_actions)
    return AuthContext(workspace_id=x_auth_workspace, user_id=x_auth_user, actions=actions)


def require_action(action: str):
    def _dep(ctx: AuthContext = Depends(get_auth_context)) -> AuthContext:
        if not ctx.has_action(action):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"error": "forbidden", "message": f"Action {action} required"},
            )
        return ctx
    return _dep


def require_workspace_match(path_workspace_id: str, ctx: AuthContext) -> None:
    if path_workspace_id != ctx.workspace_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": "workspace_mismatch", "message": "Workspace id does not match auth context"},
        )
