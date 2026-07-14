import json
import uuid
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

WORKSPACE = "ws_alpha"
USER_REQ = "usr_creator"
USER_REV = "usr_reviewer"
USER_OUTSIDER = "usr_outsider"


def _headers(workspace_id=WORKSPACE, user_id=USER_REQ, actions="approval:read,approval:create,approval:decide,approval:cancel", idem_key=None):
    h = {
        "X-Auth-Workspace": workspace_id,
        "X-Auth-User": user_id,
        "X-Auth-Actions": actions,
    }
    if idem_key:
        h["Idempotency-Key"] = idem_key
    return h


def test_health_and_ready():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
    r = client.get("/ready")
    assert r.status_code == 200
    assert r.json()["status"] == "ready"


def test_missing_auth_returns_401():
    r = client.get(f"/api/v1/workspaces/{WORKSPACE}/approval-requests")
    assert r.status_code == 401


def test_workspace_mismatch_returns_403():
    r = client.get(
        f"/api/v1/workspaces/{WORKSPACE}/approval-requests",
        headers=_headers(workspace_id="ws_other"),
    )
    assert r.status_code == 403


def test_create_requires_idempotency_key():
    body = {
        "sourceType": "publication",
        "sourceId": "pub_1",
        "title": "Insta reel",
        "description": "needs approval",
        "reviewerUserIds": [USER_REV],
    }
    r = client.post(
        f"/api/v1/workspaces/{WORKSPACE}/approval-requests",
        headers=_headers(),
        json=body,
    )
    assert r.status_code == 400
    assert "missing_idempotency_key" in str(r.json())


def test_create_idempotency_returns_same_request():
    body = {
        "sourceType": "publication",
        "sourceId": "pub_2",
        "title": "Insta reel 2",
        "reviewerUserIds": [USER_REV],
    }
    key = str(uuid.uuid4())
    r1 = client.post(
        f"/api/v1/workspaces/{WORKSPACE}/approval-requests",
        headers=_headers(idem_key=key),
        json=body,
    )
    assert r1.status_code == 201, r1.text
    r2 = client.post(
        f"/api/v1/workspaces/{WORKSPACE}/approval-requests",
        headers=_headers(idem_key=key),
        json=body,
    )
    assert r2.status_code == 201, r2.text
    assert r1.json()["id"] == r2.json()["id"]


def test_full_flow_approve():
    body = {
        "sourceType": "scenario",
        "sourceId": "scn_1",
        "title": "Scenario draft",
        "description": "scenario approval",
        "reviewerUserIds": [USER_REV],
    }
    key = str(uuid.uuid4())
    r = client.post(
        f"/api/v1/workspaces/{WORKSPACE}/approval-requests",
        headers=_headers(idem_key=key),
        json=body,
    )
    assert r.status_code == 201
    rid = r.json()["id"]

    r_list = client.get(
        f"/api/v1/workspaces/{WORKSPACE}/approval-requests",
        headers=_headers(actions="approval:read"),
    )
    assert r_list.status_code == 200
    assert any(item["id"] == rid for item in r_list.json()["items"])

    r_one = client.get(
        f"/api/v1/workspaces/{WORKSPACE}/approval-requests/{rid}",
        headers=_headers(actions="approval:read"),
    )
    assert r_one.status_code == 200
    assert r_one.json()["id"] == rid

    r_app = client.post(
        f"/api/v1/workspaces/{WORKSPACE}/approval-requests/{rid}/approve",
        headers=_headers(user_id=USER_REV, actions="approval:decide"),
        json={"comment": "LGTM"},
    )
    assert r_app.status_code == 200, r_app.text
    assert r_app.json()["status"] == "approved"

    r_app2 = client.post(
        f"/api/v1/workspaces/{WORKSPACE}/approval-requests/{rid}/approve",
        headers=_headers(user_id=USER_REV, actions="approval:decide"),
        json={"comment": "again"},
    )
    assert r_app2.status_code == 409


def test_reject_by_non_reviewer_forbidden():
    body = {
        "sourceType": "edit",
        "sourceId": "edit_1",
        "title": "Edit draft",
        "reviewerUserIds": [USER_REV],
    }
    key = str(uuid.uuid4())
    r = client.post(
        f"/api/v1/workspaces/{WORKSPACE}/approval-requests",
        headers=_headers(idem_key=key),
        json=body,
    )
    assert r.status_code == 201
    rid = r.json()["id"]

    r_rej = client.post(
        f"/api/v1/workspaces/{WORKSPACE}/approval-requests/{rid}/reject",
        headers=_headers(user_id=USER_OUTSIDER, actions="approval:decide"),
        json={"reason": "no"},
    )
    assert r_rej.status_code == 403


def test_cancel_by_creator_only():
    body = {
        "sourceType": "external",
        "sourceId": "ext_1",
        "title": "External",
        "reviewerUserIds": [USER_REV],
    }
    key = str(uuid.uuid4())
    r = client.post(
        f"/api/v1/workspaces/{WORKSPACE}/approval-requests",
        headers=_headers(idem_key=key),
        json=body,
    )
    rid = r.json()["id"]

    r_can = client.post(
        f"/api/v1/workspaces/{WORKSPACE}/approval-requests/{rid}/cancel",
        headers=_headers(user_id=USER_REQ, actions="approval:cancel"),
        json={"reason": "draft gone"},
    )
    assert r_can.status_code == 200
    assert r_can.json()["status"] == "cancelled"

    r_can2 = client.post(
        f"/api/v1/workspaces/{WORKSPACE}/approval-requests/{rid}/cancel",
        headers=_headers(user_id=USER_REQ, actions="approval:cancel"),
        json={"reason": "again"},
    )
    assert r_can2.status_code == 409


def test_workspace_isolation():
    body = {
        "sourceType": "publication",
        "sourceId": "pub_iso",
        "title": "Iso",
        "reviewerUserIds": [USER_REV],
    }
    key = str(uuid.uuid4())
    r = client.post(
        f"/api/v1/workspaces/{WORKSPACE}/approval-requests",
        headers=_headers(idem_key=key),
        json=body,
    )
    rid = r.json()["id"]

    r_other = client.get(
        f"/api/v1/workspaces/ws_other/approval-requests/{rid}",
        headers=_headers(workspace_id="ws_other", actions="approval:read"),
    )
    assert r_other.status_code == 404


def test_audit_log_records_changes():
    body = {
        "sourceType": "publication",
        "sourceId": "pub_aud",
        "title": "Audited",
        "reviewerUserIds": [USER_REV],
    }
    key = str(uuid.uuid4())
    r = client.post(
        f"/api/v1/workspaces/{WORKSPACE}/approval-requests",
        headers=_headers(idem_key=key),
        json=body,
    )
    rid = r.json()["id"]

    r_rej = client.post(
        f"/api/v1/workspaces/{WORKSPACE}/approval-requests/{rid}/reject",
        headers=_headers(user_id=USER_REV, actions="approval:decide"),
        json={"reason": "tone"},
    )
    assert r_rej.status_code == 200

    from app.core.db import engine
    from sqlalchemy import text

    with engine.connect() as conn:
        rows = conn.execute(text("SELECT action, actor_user_id FROM audit_log WHERE request_id = :r ORDER BY id"),
                            {"r": rid}).fetchall()
    actions = [row[0] for row in rows]
    assert actions == ["created", "rejected"]
    assert rows[1][1] == USER_REV


def test_outbox_events_written():
    body = {
        "sourceType": "scenario",
        "sourceId": "scn_evt",
        "title": "Evented",
        "reviewerUserIds": [USER_REV],
    }
    key = str(uuid.uuid4())
    r = client.post(
        f"/api/v1/workspaces/{WORKSPACE}/approval-requests",
        headers=_headers(idem_key=key),
        json=body,
    )
    rid = r.json()["id"]

    from app.core.db import engine
    from sqlalchemy import text

    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT event_type, aggregate_id FROM outbox_events WHERE aggregate_id = :r ORDER BY id"),
            {"r": rid},
        ).fetchall()
    types = [r[0] for r in rows]
    assert "approval.request.created" in types
