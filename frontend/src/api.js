const API_URL = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '')

async function request(path, options = {}) {
  const token = localStorage.getItem('smartcampus_token')
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...options.headers },
  })
  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    let detail = 'Données invalides ou requête refusée.'
    if (typeof body.detail === 'string') {
      detail = body.detail
    } else if (Array.isArray(body.detail)) {
      detail = body.detail.map(e => `${e.loc ? e.loc.filter(x => x !== 'body').join('.') + ': ' : ''}${e.msg}`).join(', ')
    } else if (typeof body.message === 'string') {
      detail = body.message
    }
    throw new Error(detail)
  }
  return body
}

export const api = {
  login: (email, password) => request('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
  register: (data) => request('/api/auth/register', { method: 'POST', body: JSON.stringify(data) }),
  googleConfig: () => request('/api/auth/google/config'),
  googleLogin: (credential) => request('/api/auth/google', { method: 'POST', body: JSON.stringify({ credential }) }),
  programs: () => request('/api/programs'),
  programCatalogue: () => request('/api/program-catalogue'),

  recommendations: () => request('/api/recommendations'),
  profile: () => request('/api/profile'),
  profileOptions: () => request('/api/profile/options'),
  updateProfile: (data) => request('/api/profile', { method: 'PUT', body: JSON.stringify(data) }),
  applications: () => request('/api/applications'),
  application: (id) => request(`/api/applications/${id}`),
  apply: (program_id, phone) => request('/api/applications', { method: 'POST', body: JSON.stringify({ program_id, phone, consent: true }) }),
  myQuizzes: () => request('/api/quizzes/mine'),
  startPersonalizedQuiz: (orientation, filiere_id, conversation_context = []) => request('/api/quizzes', { method: 'POST', body: JSON.stringify({ orientation, filiere_id: filiere_id || null, conversation_context }) }),
  adminQuizzes: () => request('/api/admin/quizzes'),
  // SA-73 — Rendez-vous (candidat)
  requestAppointment: (applicationId, scheduledAt) => request(`/api/applications/${applicationId}/appointment`, { method: 'POST', body: JSON.stringify({ scheduled_at: scheduledAt }) }),
  rescheduleAppointment: (applicationId, scheduledAt) => request(`/api/applications/${applicationId}/appointment`, { method: 'PUT', body: JSON.stringify({ scheduled_at: scheduledAt }) }),
  acceptAppointmentProposal: (applicationId) => request(`/api/applications/${applicationId}/appointment/accept-proposal`, { method: 'POST' }),
  cancelAppointment: (applicationId) => request(`/api/applications/${applicationId}/appointment`, { method: 'DELETE' }),
  createQuiz: (applicationId) => request(`/api/applications/${applicationId}/quiz`, { method: 'POST' }),
  submitQuiz: (quizId, answers) => request(`/api/quizzes/${quizId}/submit`, { method: 'POST', body: JSON.stringify({ answers }) }),
  // SA-73 — Rendez-vous et candidatures (staff)
  adminAppointments: (status) => request(`/api/admin/appointments${status ? `?status=${encodeURIComponent(status)}` : ''}`),
  updateAdminAppointment: (id, payload) => request(`/api/admin/appointments/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
  adminRescheduleAppointment: (id, payload) => request(`/api/admin/appointments/${id}/reschedule`, { method: 'PUT', body: JSON.stringify(payload) }),
  adminApplication: (id) => request(`/api/admin/applications/${id}`),
  conversations: () => request('/api/conversations'),
  chat: (message, conversation_id) => request('/api/chat', { method: 'POST', body: JSON.stringify({ message, conversation_id }) }),
  dashboard: () => request('/api/dashboard'),

  // --- RAG (base de connaissances IIT Sfax) ---
  ragStatus: () => request('/api/rag/status'),
  ragDepartments: () => request('/api/rag/departments'),
  ragDocuments: () => request('/api/rag/documents'),
  ragChat: (message, conversation_id) => request('/api/rag/chat', { method: 'POST', body: JSON.stringify({ message, conversation_id }) }),
  ragChatGuest: (message, history = []) => request('/api/rag/chat/guest', { method: 'POST', body: JSON.stringify({ message, history }) }),
  ragRebuild: () => request('/api/rag/rebuild', { method: 'POST' }),
  // SA-56/SA-58 — Évaluation qualité RAG (questions SA-57 déjà préparées dans rag_eval_questions.json)
  ragEval: () => request('/api/rag/eval', { method: 'POST' }),

  // --- Admin filières ---
  filieres: () => request('/api/admin/filieres'),
  createFiliere: (payload) => request('/api/admin/filieres', { method: 'POST', body: JSON.stringify(payload) }),
  updateFiliere: (filiereId, payload) => request(`/api/admin/filieres/${filiereId}`, { method: 'PUT', body: JSON.stringify(payload) }),
  deleteFiliere: (slug) => request(`/api/admin/filieres/${slug}`, { method: 'DELETE' }),
  filiereOptions: (filiereId) => request(`/api/admin/filieres/${filiereId}/options`),
  createOption: (filiereId, payload) => request(`/api/admin/filieres/${filiereId}/options`, { method: 'POST', body: JSON.stringify(payload) }),
  updateOption: (optionId, payload) => request(`/api/admin/options/${optionId}`, { method: 'PUT', body: JSON.stringify(payload) }),
  deleteOption: (optionId) => request(`/api/admin/options/${optionId}`, { method: 'DELETE' }),
  filiereDocs: (slug) => request(`/api/admin/filieres/${slug}/docs`),
  adminRagDocuments: () => request('/api/admin/rag/documents'),
  adminRagDocument: (documentId) => request(`/api/admin/rag/documents/${documentId}`),
  updateRagDocument: (documentId, payload) => {
    const token = localStorage.getItem('smartcampus_token')
    const formData = new FormData()
    Object.entries(payload).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== '') {
        formData.append(key, value instanceof File ? value : String(value))
      }
    })
    return fetch(`${API_URL}/api/admin/rag/documents/${documentId}`, {
      method: 'PUT',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
    }).then(async response => {
      const body = await response.json().catch(() => ({}))
      if (!response.ok) {
        throw new Error(typeof body.detail === 'string' ? body.detail : 'Erreur lors de la modification.')
      }
      return body
    })
  },
  deleteRagDocument: (documentId) => request(`/api/admin/rag/documents/${documentId}`, { method: 'DELETE' }),
  reindexRagDocument: (documentId) => request(`/api/admin/rag/documents/${documentId}/reindex`, { method: 'POST' }),
  adminStats: () => request('/api/admin/stats'),
  createRagDocument: (payload) => {
    const token = localStorage.getItem('smartcampus_token')
    const formData = new FormData()
    Object.entries(payload).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') formData.append(k, v instanceof File ? v : String(v))
    })
    return fetch(`${API_URL}/api/admin/rag/documents`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
    }).then(async res => {
      const body = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'Erreur lors de la création.')
      return body
    })
  },
  downloadRagDocument: async (documentId, filename) => {
    const token = localStorage.getItem('smartcampus_token')
    const response = await fetch(`${API_URL}/api/admin/rag/documents/${documentId}/file`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (!response.ok) {
      const body = await response.json().catch(() => ({}))
      throw new Error(typeof body.detail === 'string' ? body.detail : 'Téléchargement impossible.')
    }
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename || `document-${documentId}.pdf`
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  },
  uploadDoc: (slug, file, optionId) => {
    const token = localStorage.getItem('smartcampus_token')
    const formData = new FormData()
    formData.append('file', file)
    if (optionId) formData.append('option_id', String(optionId))
    return fetch(`${API_URL}/api/admin/filieres/${slug}/docs`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
    }).then(async res => {
      const body = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(body.detail || 'Erreur lors de l\'upload.')
      return body
    })
  },
  deleteDoc: (slug, filename) => request(`/api/admin/filieres/${slug}/docs/${encodeURIComponent(filename)}`, { method: 'DELETE' }),
  rebuildFiliereIndex: (slug) => request(`/api/admin/filieres/${slug}/rebuild`, { method: 'POST' }),
  adminPrograms: () => request('/api/admin/programs'),
  adminDashboard: () => request('/api/dashboard'),

  // --- SA-69 : équivalences académiques ---
  equivalencePrograms: () => request('/api/equivalences/programs'),
  equivalences: () => request('/api/equivalences'),
  equivalence: (id) => request(`/api/equivalences/${id}`),
  createEquivalence: (payload) => request('/api/equivalences', { method: 'POST', body: JSON.stringify(payload) }),
  updateEquivalence: (id, payload) => request(`/api/equivalences/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
  analyzeEquivalence: (id) => request(`/api/equivalences/${id}/analyze`, { method: 'POST' }),
  submitEquivalence: (id) => request(`/api/equivalences/${id}/submit`, { method: 'POST' }),
  uploadEquivalenceTranscript: (id, file) => uploadFile(`/api/equivalences/${id}/transcript`, file),
  downloadEquivalenceReport: (id) => downloadFile(`/api/equivalences/${id}/report`, `equivalence-${id}.pdf`),
  downloadEquivalenceTranscript: (id, filename) => downloadFile(`/api/equivalences/${id}/transcript`, filename),
  adminEquivalences: (status) => request(`/api/admin/equivalences${status ? `?status=${encodeURIComponent(status)}` : ''}`),
  adminEquivalence: (id) => request(`/api/admin/equivalences/${id}`),
  reviewEquivalenceMatch: (id, matchId, payload) => request(`/api/admin/equivalences/${id}/matches/${matchId}`, { method: 'PUT', body: JSON.stringify(payload) }),
  reanalyzeEquivalence: (id) => request(`/api/admin/equivalences/${id}/reanalyze`, { method: 'POST' }),
  decideEquivalence: (id, payload) => request(`/api/admin/equivalences/${id}/decision`, { method: 'POST', body: JSON.stringify(payload) }),
  downloadAdminEquivalenceReport: (id) => downloadFile(`/api/admin/equivalences/${id}/report`, `equivalence-${id}.pdf`),
  downloadAdminEquivalenceTranscript: (id, filename) => downloadFile(`/api/admin/equivalences/${id}/transcript`, filename),
  curriculum: (programId) => request(`/api/admin/programs/${programId}/curriculum`),
  createCurriculumSubject: (programId, payload) => request(`/api/admin/programs/${programId}/curriculum`, { method: 'POST', body: JSON.stringify(payload) }),
  updateCurriculumSubject: (id, payload) => request(`/api/admin/curriculum/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
  deleteCurriculumSubject: (id) => fetch(`${API_URL}/api/admin/curriculum/${id}`, { method: 'DELETE', headers: authHeaders() }).then(async response => {
    if (!response.ok) {
      const body = await response.json().catch(() => ({}))
      throw new Error(typeof body.detail === 'string' ? body.detail : 'Suppression impossible.')
    }
  }),
}

function authHeaders() {
  const token = localStorage.getItem('smartcampus_token')
  return token ? { Authorization: `Bearer ${token}` } : {}
}

async function uploadFile(path, file) {
  const formData = new FormData()
  formData.append('file', file)
  const response = await fetch(`${API_URL}${path}`, { method: 'POST', headers: authHeaders(), body: formData })
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : "Erreur lors de l'envoi du fichier.")
  return body
}

async function downloadFile(path, filename) {
  const response = await fetch(`${API_URL}${path}`, { headers: authHeaders() })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(typeof body.detail === 'string' ? body.detail : 'Téléchargement impossible.')
  }
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = filename || 'document.pdf'
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

export function saveSession(session) {
  localStorage.setItem('smartcampus_token', session.access_token)
  localStorage.setItem('smartcampus_user', JSON.stringify(session.user))
}
export function clearSession() { localStorage.removeItem('smartcampus_token'); localStorage.removeItem('smartcampus_user') }
export function storedUser() { try { return JSON.parse(localStorage.getItem('smartcampus_user')) } catch { return null } }
