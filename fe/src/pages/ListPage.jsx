import { AlertCircle, ChevronRight, FileText, Plus, RefreshCw, Upload } from "lucide-react";
import { useEffect, useState } from "react";
import { createSet, listSets, uploadDoc } from "../api";
import StatusBadge from "../comps/StatusBadge";

const DOC_TYPES = [
  { value: "invoice", label: "Hóa đơn (Invoice)" },
  { value: "packing_list", label: "Packing List" },
  { value: "bill_of_lading", label: "Vận đơn (B/L)" },
];

export default function ListPage({ onSelectSet }) {
  const [sets, setSets] = useState([]);
  const [filter, setFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showUpload, setShowUpload] = useState(false);

  const [newName, setNewName] = useState("");
  const [uploads, setUploads] = useState([{ docType: "invoice", file: null }]);
  const [creating, setCreating] = useState(false);
  const [createErr, setCreateErr] = useState(null);

  async function fetchSets(statusVal = filter) {
    setLoading(true);
    setError("");
    try {
      const data = await listSets(statusVal);
      setSets(data.items || []);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchSets(filter);
  }, [filter]);

  function addUploadRow() {
    if (uploads.length >= 3) return;
    const used = new Set(uploads.map((u) => u.docType));
    const nextType = DOC_TYPES.find((d) => !used.has(d.value))?.value || "packing_list";
    setUploads([...uploads, { docType: nextType, file: null }]);
  }

  async function handleCreate(e) {
    e.preventDefault();
    setCreateErr(null);
    const chosen = uploads.filter((u) => u.file);
    if (chosen.length === 0) {
      setCreateErr({
        message: "Chưa chọn tệp chứng từ.",
        fix: "Chọn ít nhất 1 file PDF, PNG hoặc JPG.",
      });
      return;
    }
    setCreating(true);
    try {
      const created = await createSet(newName);
      for (const item of chosen) {
        await uploadDoc(created.id, item.docType, item.file);
      }
      setNewName("");
      setUploads([{ docType: "invoice", file: null }]);
      setShowUpload(false);
      await fetchSets(filter);
      onSelectSet(created.id);
    } catch (err) {
      setCreateErr({ message: err.message, fix: err.fix || "" });
    } finally {
      setCreating(false);
    }
  }

  return (
    <div>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: "1.25rem",
          flexWrap: "wrap",
          gap: "0.75rem",
        }}
      >
        <div>
          <h2 style={{ margin: 0, fontSize: "1.35rem", fontWeight: 600 }}>Bộ chứng từ</h2>
          <p style={{ margin: "0.2rem 0 0", color: "var(--c-muted)", fontSize: "0.875rem" }}>
            Trích xuất và đối chiếu hóa đơn, packing list, vận đơn
          </p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          onClick={() => setShowUpload((v) => !v)}
        >
          <Upload size={16} />
          Tải bộ chứng từ
        </button>
      </div>

      {showUpload && (
        <div className="card">
          <h3 style={{ marginTop: 0, fontSize: "1rem" }}>Tạo bộ chứng từ mới</h3>
          {createErr && (
            <div className="alert-error">
              <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
              <div>
                <div><strong>{createErr.message}</strong></div>
                {createErr.fix && <div>Cách xử lý: {createErr.fix}</div>}
              </div>
            </div>
          )}
          <form onSubmit={handleCreate}>
            <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap", marginBottom: "0.75rem" }}>
              <input
                type="text"
                placeholder="Tên hoặc mã lô hàng (tùy chọn)"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                style={{ minWidth: "260px" }}
              />
              {uploads.length < 3 && (
                <button type="button" className="btn" onClick={addUploadRow}>
                  <Plus size={15} />
                  Thêm chứng từ
                </button>
              )}
            </div>
            {uploads.map((u, idx) => (
              <div
                key={idx}
                style={{ display: "flex", gap: "0.5rem", marginBottom: "0.5rem", flexWrap: "wrap" }}
              >
                <select
                  value={u.docType}
                  onChange={(e) => {
                    const next = [...uploads];
                    next[idx].docType = e.target.value;
                    setUploads(next);
                  }}
                >
                  {DOC_TYPES.map((dt) => (
                    <option key={dt.value} value={dt.value}>
                      {dt.label}
                    </option>
                  ))}
                </select>
                <input
                  type="file"
                  accept=".pdf,.png,.jpg,.jpeg"
                  onChange={(e) => {
                    const next = [...uploads];
                    next[idx].file = e.target.files?.[0] || null;
                    setUploads(next);
                  }}
                />
              </div>
            ))}
            <button type="submit" className="btn btn-primary" disabled={creating} style={{ marginTop: "0.5rem" }}>
              <Upload size={15} />
              {creating ? "Đang tải lên..." : "Tạo bộ & Tải lên"}
            </button>
          </form>
        </div>
      )}

      <div className="card" style={{ padding: 0 }}>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            padding: "0.9rem 1rem",
            borderBottom: "1px solid var(--c-line)",
            flexWrap: "wrap",
            gap: "0.5rem",
          }}
        >
          <span style={{ fontWeight: 500, fontSize: "0.9rem" }}>Danh sách</span>
          <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
            <select value={filter} onChange={(e) => setFilter(e.target.value)}>
              <option value="">Tất cả trạng thái</option>
              <option value="new">Mới tạo</option>
              <option value="running">Đang xử lý</option>
              <option value="review">Chờ xác nhận</option>
              <option value="confirmed">Đã xác nhận</option>
              <option value="rejected">Bị từ chối</option>
              <option value="error">Lỗi xử lý</option>
            </select>
            <button type="button" className="btn" onClick={() => fetchSets(filter)}>
              <RefreshCw size={14} />
              Làm mới
            </button>
          </div>
        </div>

        {loading && <p style={{ padding: "1rem", color: "var(--c-muted)" }}>Đang tải danh sách...</p>}
        {error && (
          <div className="alert-error" style={{ margin: "1rem" }}>
            <AlertCircle size={16} />
            <span>{error}</span>
          </div>
        )}
        {!loading && !error && sets.length === 0 && (
          <p style={{ padding: "1.25rem", color: "var(--c-muted)", margin: 0 }}>
            Chưa có bộ chứng từ nào. Bấm &ldquo;Tải bộ chứng từ&rdquo; để bắt đầu.
          </p>
        )}
        {!loading &&
          !error &&
          sets.map((s) => (
            <div key={s.id} className="set-row" onClick={() => onSelectSet(s.id)}>
              <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                <FileText size={18} color="var(--c-muted)" />
                <div>
                  <div style={{ fontWeight: 500 }}>{s.name || `Bộ chứng từ #${s.id}`}</div>
                  <div style={{ fontSize: "0.8rem", color: "var(--c-muted)" }}>
                    {s.doc_count} chứng từ · {s.open_issues} lỗi mở ·{" "}
                    {new Date(s.created_at).toLocaleString("vi-VN")}
                  </div>
                </div>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
                <StatusBadge status={s.status} />
                <ChevronRight size={16} color="var(--c-muted)" />
              </div>
            </div>
          ))}
      </div>
    </div>
  );
}
