import React, { useState } from 'react'

const ALL_ACTIONS = ['approval:read', 'approval:create', 'approval:decide', 'approval:cancel']

export default function LoginForm({ onLogin }) {
  const [workspaceId, setWorkspaceId] = useState('ws_alpha')
  const [userId, setUserId] = useState('usr_creator')
  const [actions, setActions] = useState(ALL_ACTIONS)

  const toggle = (a) => {
    setActions((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]))
  }

  return (
    <div className="login-form">
      <h2>Sign in (stub auth)</h2>
      <p className="muted">Local dev only. Choose workspace, user and permitted actions.</p>
      <div className="field">
        <label>Workspace ID</label>
        <input value={workspaceId} onChange={(e) => setWorkspaceId(e.target.value)} />
      </div>
      <div className="field">
        <label>User ID</label>
        <input value={userId} onChange={(e) => setUserId(e.target.value)} />
      </div>
      <div className="field">
        <label>Actions</label>
        <div className="row">
          {ALL_ACTIONS.map((a) => (
            <label key={a} style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
              <input
                type="checkbox"
                style={{ width: 'auto' }}
                checked={actions.includes(a)}
                onChange={() => toggle(a)}
              />
              <span className="muted" style={{ fontSize: 12 }}>{a}</span>
            </label>
          ))}
        </div>
      </div>
      <button
        className="primary"
        disabled={!workspaceId || !userId || actions.length === 0}
        onClick={() => onLogin({ workspaceId, userId, actions })}
      >
        Enter
      </button>
    </div>
  )
}
