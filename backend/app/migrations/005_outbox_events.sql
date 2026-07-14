CREATE TABLE IF NOT EXISTS outbox_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    workspace_id TEXT NOT NULL,
    actor_user_id TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    dispatched_at TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_outbox_undispatched ON outbox_events(dispatched_at);
CREATE INDEX IF NOT EXISTS ix_outbox_workspace ON outbox_events(workspace_id);
