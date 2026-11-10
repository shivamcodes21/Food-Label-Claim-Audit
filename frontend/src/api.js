// All calls to the backend go through here.
// Requests use relative URLs ("/api/..."); Vite forwards them to http://localhost:8000 (see vite.config.js).

const TOKEN_KEY = 'fla_token'

export const getToken = () => localStorage.getItem(TOKEN_KEY)
export const setToken = (t) => (t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY))

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

async function request(path, { method = 'GET', body, form, raw } = {}) {
  const headers = {}
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  if (body !== undefined) headers['Content-Type'] = 'application/json'

  let res
  try {
    res = await fetch(`/api${path}`, { method, headers, body: form ?? (body !== undefined ? JSON.stringify(body) : undefined) })
  } catch {
    throw new ApiError('Can’t reach the server. Is the backend running (python run.py)?', 0)
  }

  if (res.status === 401 && token) {
    setToken(null)
    window.location.assign('/login')
  }
  if (!res.ok) {
    let message = `Something went wrong (error ${res.status}).`
    try {
      const data = await res.json()
      if (typeof data.detail === 'string') message = data.detail
      else if (Array.isArray(data.detail)) message = data.detail.map((d) => d.msg).join(', ')
    } catch { /* not JSON — e.g. the proxy couldn't reach the backend */
      if (res.status >= 500) message = 'The backend isn’t responding. Is it running (python run.py)?'
    }
    throw new ApiError(message, res.status)
  }
  return raw ? res : res.json()
}

export const api = {
  // login
  login: (email, password) => request('/auth/login', { method: 'POST', body: { email, password } }),
  register: (data) => request('/auth/register', { method: 'POST', body: data }),
  demo: () => request('/auth/demo', { method: 'POST' }),
  me: () => request('/auth/me'),
  updateProfile: (data) => request('/users/me', { method: 'PUT', body: data }),

  // scanning
  scanBarcode: (barcode) => request('/scans/barcode', { method: 'POST', body: { barcode } }),
  scanLabel: (files, barcode) => {
    const form = new FormData()
    files.forEach((f) => form.append('files', f))
    if (barcode) form.append('barcode', barcode)
    return request('/scans/label', { method: 'POST', form })
  },
  readBarcode: (file) => {
    const form = new FormData()
    form.append('file', file)
    return request('/scans/read-barcode', { method: 'POST', form })
  },
  history: () => request('/scans'),
  report: (id) => request(`/scans/${id}`),
  deleteScan: (id) => request(`/scans/${id}`, { method: 'DELETE' }),
  downloadPdf: async (id, filename) => {
    const res = await request(`/scans/${id}/pdf`, { raw: true })
    const url = URL.createObjectURL(await res.blob())
    const a = Object.assign(document.createElement('a'), { href: url, download: filename })
    a.click()
    URL.revokeObjectURL(url)
  },
  samples: () => request('/products/samples'),

  // AI helper
  ask: (message, scanId) => request('/assistant/chat', { method: 'POST', body: { message, scanId } }),
  chatHistory: (scanId) => request(`/assistant/history${scanId ? `?scanId=${scanId}` : ''}`),

  // info
  rules: () => request('/rules'),
  health: () => request('/health'),
}
