const API_BASE = "/api";

let authToken = null;
let onUnauthorizedHandler = null;

export function setAuthToken(token) {
  authToken = token || null;
}

export function setOnUnauthorized(handler) {
  onUnauthorizedHandler = typeof handler === "function" ? handler : null;
}

function buildHeaders(extra = {}) {
  const headers = { ...extra };
  if (authToken) {
    headers.Authorization = `Bearer ${authToken}`;
  }
  return headers;
}

async function parseApiError(res) {
  let msg = `HTTP ${res.status}`;
  let fix = "";
  let code = "";
  try {
    const err = await res.json();
    msg = err.message || err.detail || msg;
    fix = err.fix || "";
    code = err.code || "";
  } catch {
    // ignore non-JSON error
  }
  const error = new Error(msg);
  error.fix = fix;
  error.code = code;
  error.status = res.status;
  return error;
}

async function request(path, options = {}, { skipAuthRedirect = false } = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: buildHeaders(options.headers),
  });
  if (!res.ok) {
    if (res.status === 401 && !skipAuthRedirect && onUnauthorizedHandler) {
      onUnauthorizedHandler();
    }
    throw await parseApiError(res);
  }
  return res.json();
}

export function login(username, password) {
  return request(
    "/auth/login",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    },
    { skipAuthRedirect: true },
  );
}

export function getMe() {
  return request("/auth/me");
}

export function changePassword(currentPassword, newPassword) {
  return request(
    "/auth/change-password",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        current_password: currentPassword,
        new_password: newPassword,
      }),
    },
    { skipAuthRedirect: true },
  );
}

export function getCapabilities() {
  return request("/capabilities");
}

export function getRules() {
  return request("/rules");
}

export function getMetrics(split = "") {
  const qs = split ? `?split=${encodeURIComponent(split)}` : "";
  return request(`/metrics${qs}`);
}

export function listSets(status = "") {
  const qs = status ? `?status=${encodeURIComponent(status)}` : "";
  return request(`/sets${qs}`);
}

export function createSet(name) {
  return request("/sets", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name: name || null }),
  });
}

export function uploadDoc(setId, docType, file) {
  const fd = new FormData();
  fd.append("doc_type", docType);
  fd.append("file", file);
  return request(`/sets/${setId}/docs`, { method: "POST", body: fd });
}

export function getSetDetail(setId) {
  return request(`/sets/${setId}`);
}

export async function fetchDocFileBlobUrl(setId, docId, signal) {
  const res = await fetch(`${API_BASE}/sets/${setId}/docs/${docId}/file`, {
    headers: buildHeaders(),
    signal,
  });
  if (!res.ok) {
    if (res.status === 401 && onUnauthorizedHandler) {
      onUnauthorizedHandler();
    }
    throw await parseApiError(res);
  }
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

export function startRun(setId, { method, ocrEngine, overwriteManual = false, retryFailedOnly = false }) {
  return request(`/sets/${setId}/runs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      method,
      ocr_engine: ocrEngine || null,
      overwrite_manual: overwriteManual,
      retry_failed_only: retryFailedOnly,
    }),
  });
}

export function editField(setId, fieldId, value) {
  return request(`/sets/${setId}/fields/${fieldId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ value }),
  });
}

export function restoreField(setId, fieldId) {
  return request(`/sets/${setId}/fields/${fieldId}/restore`, { method: "POST" });
}

export function updateItem(setId, itemId, data) {
  return request(`/sets/${setId}/items/${itemId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ data }),
  });
}

export function decideSet(setId, decision, note = "") {
  return request(`/sets/${setId}/decision`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ decision, note: note || null }),
  });
}

export function reopenSet(setId) {
  return request(`/sets/${setId}/reopen`, { method: "POST" });
}
