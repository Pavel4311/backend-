import React, { useEffect, useState } from 'react'
import { api, ApiError } from '../services/api.js'

export default function DetailView({ auth, requestId, onBack }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [comment, setComment] = useState('')
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState(null)

  const refresh = async () => {
    try {
      const r = await api.get(auth.workspaceId, requestId, auth)
      setData(r)
    } catch (e) {
      setError(e.message)
    }
  }

  useEffect(() => {
    refresh()
    // eslint-disable-next-line
  }, [requestId])

  const withAction = async (fn) => {
    setBusy(true)
    setActionError(null)
    try {
      const r = await fn()
      setData(r)
    } catch (e) {
      if (e instanceof ApiError) {
        setActionError(`${e.status}: ${e.message}`)
      } else {
        setActionError(e.message)
      }
    } finally {
      setBusy(false)
    }
  }

  if (error) return <div className="error">{error}</div>
  if (!data) return <p className="muted">Loading…</p>

  const isPending = data.status === 'pending'
  const isReviewer = data.reviewers.some((r) => r.userId === auth.userId)
  const isCreator = data.createdByUserId === auth.userId

  const callApprove = () => withAction(() => api.approve(auth.workspaceId, requestId, comment || 'Approved', {
    ...auth,
    actions: [...new Set([...auth.actions, 'approval:decide'])],
  }))
  const callReject = () => withAction(() => api.reject(auth.workspaceId, requestId, reason || 'No', {
    ...auth,
    actions: [...new Set([...auth.actions, 'approval:decide'])],
  }))
  const callCancel = () => withAction(() => api.cancel(auth.workspaceId, requestId, reason || 'Cancelled', {
    ...auth,
    actions: [...new Set([...auth.actions, 'approval:cancel'])],
  }))

  return (
    <div>
      <div className="row" style={{ marginBottom: 12 }}>
        <button onClick={onBack}>← Back</button>
        <span className={`badge ${data.status}`}>{data.status}</span>
      </div>
      {actionError && <div className="error">{actionError}</div>}
      <div className="card">
        <h2 style={{ marginTop: 0 }}>{data.title}</h2>
        <div className="detail-grid">
          <div className="k">ID</div><div>{data.id}</div>
          <div className="k">Source</div><div>{data.sourceType} / {data.sourceId}</div>
          <div className="k">Workspace</div><div>{data.workspaceId}</div>
          <div className="k">Created by</div><div>{data.createdByUserId}</div>
          <div className="k">Created at</div><div>{new Date(data.createdAt).toLocaleString()}</div>
          <div className="k">Updated at</div><div>{new Date(data.updatedAt).toLocaleString()}</div>
          <div className="k">Reviewers</div>
          <div className="reviewers-chips">
            {data.reviewers.map((r) => (
              <span key={r.userId}>{r.userId}</span>
            ))}
          </div>
          {data.description && (
            <>
              <div className="k">Description</div>
              <div>{data.description}</div>
            </>
          )}
          {data.decidedByUserId && (
            <>
              <div className="k">Decided by</div>
              <div>{data.decidedByUserId}</div>
            </>
          )}
          {data.decisionComment && (
            <>
              <div className="k">Approve comment</div>
              <div>{data.decisionComment}</div>
            </>
          )}
          {data.rejectReason && (
            <>
              <div className="k">Reject reason</div>
              <div>{data.rejectReason}</div>
            </>
          )}
          {data.cancelReason && (
            <>
              <div className="k">Cancel reason</div>
              <div>{data.cancelReason}</div>
            </>
          )}
        </div>
      </div>

      {isPending && (
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Actions</h3>
          {isReviewer && (
            <>
              <div className="field">
                <label>Approval comment</label>
                <input value={comment} onChange={(e) => setComment(e.target.value)} />
              </div>
              <div className="field">
                <label>Reject reason</label>
                <input value={reason} onChange={(e) => setReason(e.target.value)} />
              </div>
              <div className="actions">
                <button className="primary" disabled={busy} onClick={callApprove}>Approve</button>
                <button className="danger" disabled={busy} onClick={callReject}>Reject</button>
              </div>
            </>
          )}
          {isCreator && (
            <>
              <div className="field">
                <label>Cancel reason</label>
                <input value={reason} onChange={(e) => setReason(e.target.value)} />
              </div>
              <div className="actions">
                <button className="warn" disabled={busy} onClick={callCancel}>Cancel</button>
              </div>
            </>
          )}
          {!isReviewer && !isCreator && (
            <p className="muted">You don't have any actions available on this request.</p>
          )}
        </div>
      )}
    </div>
  )
}
