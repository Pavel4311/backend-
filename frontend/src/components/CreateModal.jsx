import React, { useEffect, useState } from 'react'
import { api } from '../services/api.js'

export default function CreateModal({ auth, onClose, onCreated }) {
  const [sourceType, setSourceType] = useState('publication')
  const [sourceId, setSourceId] = useState('')
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [reviewers, setReviewers] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const submit = async (e) => {
    e.preventDefault()
    setError(null)
    const reviewerUserIds = reviewers.split(',').map((x) => x.trim()).filter(Boolean)
    if (reviewerUserIds.length === 0) {
      setError('At least one reviewer is required')
      return
    }
    setBusy(true)
    try {
      const created = await api.create(auth.workspaceId, {
        sourceType,
        sourceId,
        title,
        description: description || null,
        reviewerUserIds,
      }, auth)
      onCreated(created)
    } catch (err) {
      setError(err.message || 'Failed to create')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="modal-back" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <h2>New approval request</h2>
        {error && <div className="error">{error}</div>}
        <form onSubmit={submit}>
          <div className="field">
            <label>Source type</label>
            <select value={sourceType} onChange={(e) => setSourceType(e.target.value)}>
              <option value="publication">publication</option>
              <option value="scenario">scenario</option>
              <option value="edit">edit</option>
              <option value="external">external</option>
            </select>
          </div>
          <div className="field">
            <label>Source ID</label>
            <input value={sourceId} onChange={(e) => setSourceId(e.target.value)} required />
          </div>
          <div className="field">
            <label>Title</label>
            <input value={title} onChange={(e) => setTitle(e.target.value)} required />
          </div>
          <div className="field">
            <label>Description</label>
            <textarea value={description} onChange={(e) => setDescription(e.target.value)} rows={3} />
          </div>
          <div className="field">
            <label>Reviewer user IDs (comma separated)</label>
            <input
              value={reviewers}
              onChange={(e) => setReviewers(e.target.value)}
              placeholder="usr_reviewer"
              required
            />
          </div>
          <div className="actions">
            <button type="button" onClick={onClose} disabled={busy}>Cancel</button>
            <button type="submit" className="primary" disabled={busy}>
              {busy ? 'Creating…' : 'Create'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
