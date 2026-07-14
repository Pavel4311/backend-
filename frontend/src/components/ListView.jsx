import React, { useEffect, useState } from 'react'
import { api, ApiError } from '../services/api.js'

export default function ListView({ auth, reloadKey, onOpen, onCreate, onLogout }) {
  const [items, setItems] = useState([])
  const [error, setError] = useState(null)
  const [filter, setFilter] = useState('')
  const [loading, setLoading] = useState(false)

  const refresh = async () => {
    setLoading(true)
    setError(null)
    try {
      const rr = await api.list(auth.workspaceId, auth, filter ? { status: filter } : {})
      setItems(rr.items)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    refresh()
    // eslint-disable-next-line
  }, [filter, auth.workspaceId, reloadKey])

  return (
    <div>
      <header className="top">
        <div>
          <h1>Approval requests</h1>
          <div className="muted">
            Workspace: <b>{auth.workspaceId}</b> · User: <b>{auth.userId}</b>
          </div>
        </div>
        <div className="row">
          <select value={filter} onChange={(e) => setFilter(e.target.value)} style={{ width: 'auto' }}>
            <option value="">All statuses</option>
            <option value="pending">pending</option>
            <option value="approved">approved</option>
            <option value="rejected">rejected</option>
            <option value="cancelled">cancelled</option>
          </select>
          <button onClick={refresh} disabled={loading}>{loading ? 'Loading…' : 'Refresh'}</button>
          <button className="primary" onClick={onCreate} disabled={!auth.actions.includes('approval:create')}>
            + New
          </button>
          <button onClick={onLogout}>Sign out</button>
        </div>
      </header>

      {error && <div className="error">{error}</div>}

      {items.length === 0 && !loading && (
        <div className="card muted">No requests yet. Create the first one.</div>
      )}

      {items.map((it) => (
        <div key={it.id} className="list-item" onClick={() => onOpen(it.id)}>
          <div>
            <h3>{it.title}</h3>
            <small>
              {it.sourceType}/{it.sourceId} · created by {it.createdByUserId} · {new Date(it.createdAt).toLocaleString()}
            </small>
          </div>
          <span className={`badge ${it.status}`}>{it.status}</span>
        </div>
      ))}
    </div>
  )
}
