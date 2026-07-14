CREATE TABLE IF NOT EXISTS approval_request_reviewers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT NOT NULL REFERENCES approval_requests(id) ON DELETE CASCADE,
    reviewer_user_id TEXT NOT NULL,
    UNIQUE (request_id, reviewer_user_id)
);
CREATE INDEX IF NOT EXISTS ix_arr_req ON approval_request_reviewers(request_id);
CREATE INDEX IF NOT EXISTS ix_arr_reviewer ON approval_request_reviewers(reviewer_user_id);
