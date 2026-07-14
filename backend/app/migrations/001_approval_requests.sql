CREATE TABLE IF NOT EXISTS approval_requests (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL,
    source_type TEXT NOT NULL CHECK (source_type IN ('publication','scenario','edit','external')),
    source_id TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    created_by_user_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected','cancelled')),
    decided_by_user_id TEXT,
    decision_comment TEXT,
    reject_reason TEXT,
    cancel_reason TEXT,
    version INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_approval_requests_workspace ON approval_requests(workspace_id);
CREATE INDEX IF NOT EXISTS ix_approval_requests_ws_status ON approval_requests(workspace_id, status);
CREATE INDEX IF NOT EXISTS ix_approval_requests_ws_source ON approval_requests(workspace_id, source_type, source_id);
