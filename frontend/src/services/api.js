const BASE = "/api";

async function handle(res) {
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || JSON.stringify(body);
    } catch {
      /* ignore */
    }
    throw new Error(`${res.status}: ${detail}`);
  }
  return res.json();
}

function get(path, params) {
  const qs = params
    ? "?" + new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== null))
    : "";
  return fetch(`${BASE}${path}${qs}`).then(handle);
}

function post(path, body) {
  return fetch(`${BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  }).then(handle);
}

function put(path, body) {
  return fetch(`${BASE}${path}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  }).then(handle);
}

function del(path) {
  return fetch(`${BASE}${path}`, { method: "DELETE" }).then(handle);
}

export const api = {
  health: () => get("/health"),
  applications: () => get("/applications"),
  demoScenarios: () => get("/demo-scenarios"),

  check: (body) => post("/check", body),
  generateAndCheck: (body) => post("/generate-and-check", body),

  responses: (params) => get("/responses", params),
  responseDetail: (id) => get(`/responses/${id}`),
  risk: (id) => get(`/risk/${id}`),

  policies: () => get("/policies"),
  updatePolicy: (id, body) => put(`/policies/${id}`, body),

  reviews: (params) => get("/reviews", params),
  approveReview: (id, body) => post(`/reviews/${id}/approve`, body),
  rejectReview: (id, body) => post(`/reviews/${id}/reject`, body),
  editReview: (id, body) => post(`/reviews/${id}/edit`, body),

  auditLogs: (params) => get("/audit-logs", params),

  knowledge: () => get("/knowledge"),
  knowledgeDoc: (id) => get(`/knowledge/${id}`),
  deleteKnowledge: (id) => del(`/knowledge/${id}`),
  uploadKnowledge: async (file) => {
    const form = new FormData();
    form.append("file", file);
    const res = await fetch(`${BASE}/knowledge/upload`, { method: "POST", body: form });
    return handle(res);
  },

  feedback: (params) => get("/feedback", params),
  feedbackSuggestions: () => get("/feedback/suggestions"),

  dashboard: (params) => get("/dashboard", params),
  metrics: () => get("/metrics"),
};
