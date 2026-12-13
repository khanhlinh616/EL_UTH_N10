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
      setCreateErr({ message: "Chưa chọn tệp chứng từ.", fix: "Chọn ít nhất 1 file PDF, PNG hoặc JPG." });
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
      <div className="card">
        <h3>Tạo bộ chứng từ mới</h3>
        {createErr && (
          <div className="alert-error">
            <div><strong>{createErr.message}</strong></div>
            {createErr.fix && <div style={{ fontSize: "0.86rem" }}>Cách xử lý: {createErr.fix}</div>}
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
                + Thêm chứng từ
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
          <button type="submit" className="btn btn-primary" disabled={creating}>
            {creating ? "Đang tải lên..." : "Tạo bộ & Tải lên"}
          </button>
        </form>
      </div>

      <div className="card">
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: "0.5rem",
            marginBottom: "0.75rem",
          }}
        >
          <h3 style={{ margin: 0 }}>Danh sách bộ chứng từ</h3>
          <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
            <label htmlFor="status-filter">Trạng thái:</label>
            <select
              id="status-filter"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            >
              <option value="">Tất cả</option>
              <option value="new">Mới tạo</option>
              <option value="running">Đang xử lý</option>
              <option value="review">Chờ xác nhận</option>
              <option value="confirmed">Đã xác nhận</option>
              <option value="rejected">Bị từ chối</option>
              <option value="error">Lỗi xử lý</option>
            </select>
            <button type="button" className="btn" onClick={() => fetchSets(filter)}>
              Làm mới
            </button>
          </div>
        </div>

        {loading && <p>Đang tải danh sách...</p>}
        {error && <div className="alert-error">Lỗi: {error}</div>}
        {!loading && !error && sets.length === 0 && (
          <p>Chưa có bộ chứng từ nào. Hãy tạo bộ mới ở trên.</p>
        )}
        {!loading && !error && sets.length > 0 && (
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Tên / Mã lô</th>
                <th>Trạng thái</th>
                <th>Số chứng từ</th>
                <th>Lỗi đang mở</th>
                <th>Thời gian tạo</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {sets.map((s) => (
                <tr key={s.id}>
                  <td>#{s.id}</td>
                  <td>{s.name || `(Bộ #${s.id})`}</td>
                  <td>
                    <StatusBadge status={s.status} />
                    {s.status === "error" && s.err_step && (
                      <div style={{ fontSize: "0.8rem", color: "var(--c-danger)" }}>
                        Bước lỗi: {s.err_step}
                      </div>
                    )}
                  </td>
                  <td>{s.doc_count}</td>
                  <td>{s.open_issues}</td>
                  <td>{new Date(s.created_at).toLocaleString("vi-VN")}</td>
                  <td>
                    <button type="button" className="btn" onClick={() => onSelectSet(s.id)}>
                      Chi tiết
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
