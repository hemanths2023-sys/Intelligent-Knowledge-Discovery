const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data.detail === 'string') {
        message = data.detail;
      } else if (data.detail?.message) {
        message = data.detail.message;
      }
    } catch {
      const text = await res.text();
      if (text) message = text;
    }
    throw new Error(message);
  }
  return res.json();
}

export const api = {
  getDashboardSummary: () => request('/api/dashboard/summary'),

  listDocuments: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.search) qs.set('search', params.search);
    if (params.status && params.status !== 'ALL') qs.set('status', params.status);
    if (params.file_type && params.file_type !== 'ALL') qs.set('file_type', params.file_type);
    const q = qs.toString();
    return request(`/api/documents${q ? `?${q}` : ''}`);
  },

  getDocumentDetail: (docId) => request(`/api/documents/${docId}`),

  uploadDocuments: async (files, autoAnalyze = true) => {
    const form = new FormData();
    files.forEach((f) => form.append('files', f));
    return request(`/api/documents/upload?auto_analyze=${autoAnalyze}`, {
      method: 'POST',
      body: form,
    });
  },

  loadSampleDataset: (autoAnalyze = true) =>
    request(`/api/documents/load-sample?auto_analyze=${autoAnalyze}`, {
      method: 'POST',
    }),

  analyzeDocuments: (payload = {}) =>
    request('/api/documents/analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  deleteDocument: (docId) =>
    request(`/api/documents/${docId}`, {
      method: 'DELETE',
    }),

  listFacts: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.document_id) qs.set('document_id', params.document_id);
    if (params.search) qs.set('search', params.search);
    const q = qs.toString();
    return request(`/api/facts${q ? `?${q}` : ''}`);
  },

  getGraph: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.entity_type && params.entity_type !== 'ALL') qs.set('entity_type', params.entity_type);
    if (params.document_id) qs.set('document_id', params.document_id);
    if (params.search) qs.set('search', params.search);
    if (params.limit) qs.set('limit', String(params.limit));
    const q = qs.toString();
    return request(`/api/graph${q ? `?${q}` : ''}`);
  },

  getEntityDetails: (entityId) => request(`/api/graph/entity/${entityId}`),

  rebuildGraph: () => request('/api/graph/rebuild', { method: 'POST' }),

  listVerifications: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.verdict && params.verdict !== 'ALL') qs.set('verdict', params.verdict);
    if (params.search) qs.set('search', params.search);
    const q = qs.toString();
    return request(`/api/verification${q ? `?${q}` : ''}`);
  },

  runVerification: () => request('/api/verification/run', { method: 'POST' }),

  verifyCustomClaim: (claim) =>
    request('/api/verification/claim', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ claim }),
    }),

  getChatHistory: (sessionId = 'default') =>
    request(`/api/assistant/history?session_id=${encodeURIComponent(sessionId)}`),

  askAssistant: (question, documentIds = null, sessionId = 'default') =>
    request('/api/assistant/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        question,
        session_id: sessionId,
        document_ids: documentIds && documentIds.length ? documentIds : null,
      }),
    }),

  clearChatHistory: (sessionId = 'default') =>
    request(`/api/assistant/history?session_id=${encodeURIComponent(sessionId)}`, {
      method: 'DELETE',
    }),

  listReports: () => request('/api/reports'),

  generateReport: (payload) =>
    request('/api/reports/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  reportDownloadUrl: (reportId) => `${API_BASE}/api/reports/${reportId}/download`,

  deleteReport: (reportId) =>
    request(`/api/reports/${reportId}`, {
      method: 'DELETE',
    }),

  getSettings: () => request('/api/settings'),

  updateSettings: (payload) =>
    request('/api/settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  testGeminiConnection: () =>
    request('/api/settings/test-gemini', {
      method: 'POST',
    }),
};
