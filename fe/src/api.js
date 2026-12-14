const API_BASE = "/api";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  if (!res.ok) {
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
    throw error;
  }
  return res.json();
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

export function getDocFileUrl(setId, docId) {
  return `${API_BASE}/sets/${setId}/docs/${docId}/file`;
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
