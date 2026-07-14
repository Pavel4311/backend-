const BASE = ''

function uuidv4() {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) return crypto.randomUUID()
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0
    const v = c === 'x' ? r : (r & 0x3) | 0x8
    return v.toString(16)
  })
}

export class ApiError extends Error {
  constructor(status, body) {
    super(body?.message || body?.error || `HTTP ${status}`)
    this.status = status
    this.body = body
  }
}

async function request(path, { method = 'GET', headers = {}, body, auth } = {}) {
  const h = { 'Content-Type': 'application/json', ...headers }
  if (auth) {
    h['X-Auth-Workspace'] = auth.workspaceId
    h['X-Auth-User'] = auth.userId
    h['X-Auth-Actions'] = auth.actions.join(',')
  }
  const init = { method, headers: h }
  if (body !== undefined && body !== null && method !== 'GET') {
    init.body = JSON.stringify(body)
  }
  const res = await fetch(BASE + path, init)
  const text = await res.text()
  let json = null
  try {
    json = text ? JSON.parse(text) : null
  } catch (e) {
    json = { error: 'parse_error', message: text }
  }
  if (!res.ok) {
    throw new ApiError(res.status, json)
  }
  return json
}

export const api = {
  health: () => request('/health'),
  list: (workspaceId, auth, query = {}) => {
    const q = new URLSearchParams(query).toString()
    return request(`/api/v1/workspaces/${workspaceId}/approval-requests${q ? `?${q}` : ''}`, { auth })
  },
  get: (workspaceId, id, auth) =>
    request(`/api/v1/workspaces/${workspaceId}/approval-requests/${id}`, { auth }),
  create: (workspaceId, body, auth) =>
    request(`/api/v1/workspaces/${workspaceId}/approval-requests`, {
      method: 'POST',
      auth,
      headers: { 'Idempotency-Key': uuidv4() },
      body,
    }),
  approve: (workspaceId, id, comment, auth) =>
    request(`/api/v1/workspaces/${workspaceId}/approval-requests/${id}/approve`, {
      method: 'POST',
      auth,
      body: { comment },
    }),
  reject: (workspaceId, id, reason, auth) =>
    request(`/api/v1/workspaces/${workspaceId}/approval-requests/${id}/reject`, {
      method: 'POST',
      auth,
      body: { reason },
    }),
  cancel: (workspaceId, id, reason, auth) =>
    request(`/api/v1/workspaces/${workspaceId}/approval-requests/${id}/cancel`, {
      method: 'POST',
      auth,
      body: { reason },
    }),
}
