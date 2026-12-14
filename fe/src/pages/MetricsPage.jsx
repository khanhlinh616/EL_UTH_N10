import { AlertCircle, BarChart3, Clock, ShieldAlert } from "lucide-react";
import { useEffect, useState } from "react";
import { getMetrics } from "../api";

function BarRow({ label, value, maxValue, displayValue, color = "var(--c-accent)" }) {
  const pct = maxValue > 0 && value != null ? Math.min(100, Math.max(2, (value / maxValue) * 100)) : 0;
  return (
    <div style={{ marginBottom: "0.65rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.84rem", marginBottom: "0.25rem" }}>
        <span>{label}</span>
        <strong>{displayValue}</strong>
      </div>
      <div
        style={{
          height: "10px",
          background: "var(--c-soft)",
          borderRadius: "9999px",
          border: "1px solid var(--c-line)",
          overflow: "hidden",
        }}
      >
        {value != null && (
          <div
            style={{
              width: `${pct}%`,
              height: "100%",
              background: color,
              borderRadius: "9999px",
            }}
          />
        )}
      </div>
    </div>
  );
}

export default function MetricsPage() {
  const [items, setItems] = useState([]);
  const [split, setSplit] = useState("test");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    setLoading(true);
    getMetrics(split)
      .then((d) => setItems(d.items || []))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [split]);

  const doneItems = items.filter((r) => r.status === "done");
  const notRunItems = items.filter((r) => r.status !== "done");
  const maxMs = Math.max(1, ...doneItems.map((r) => r.details?.timing?.p95_ms || r.avg_ms || 0));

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
          <h2 style={{ margin: 0, fontSize: "1.35rem", fontWeight: 600 }}>Biểu đồ đánh giá</h2>
          <p style={{ margin: "0.2rem 0 0", color: "var(--c-muted)", fontSize: "0.875rem" }}>
            Số liệu thực nghiệm từ bảng evals: chất lượng trích xuất, phát hiện lỗi và thời gian xử lý
          </p>
        </div>
        <select value={split} onChange={(e) => setSplit(e.target.value)}>
          <option value="test">Tập test (tổng hợp)</option>
          <option value="test_seen">test_seen (template đã thấy)</option>
          <option value="test_unseen">test_unseen (template chưa thấy)</option>
          <option value="val">Tập validation</option>
          <option value="">Tất cả tập</option>
        </select>
      </div>

      {loading && <p style={{ color: "var(--c-muted)" }}>Đang tải biểu đồ...</p>}
      {error && (
        <div className="alert-error">
          <AlertCircle size={16} />
          <span>{error}</span>
        </div>
      )}

      {!loading && !error && items.length === 0 && (
        <div className="card">
          <p style={{ color: "var(--c-muted)", margin: 0 }}>
            Chưa có bản ghi đánh giá cho tập đã chọn. Chạy <code>scripts/compare.py</code> để ghi số liệu.
          </p>
        </div>
      )}

      {!loading && !error && doneItems.length > 0 && (
        <div className="split-grid">
          <div className="card">
            <h3 style={{ marginTop: 0, fontSize: "1rem", display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <BarChart3 size={17} color="var(--c-accent)" />
              Chất lượng trích xuất (F1 / Precision / Recall / Macro-F1)
            </h3>
            {doneItems.map((r) => {
              const macro = r.details?.f1?.macro_f1;
              return (
                <div key={r.id} style={{ marginBottom: "1rem", paddingBottom: "0.75rem", borderBottom: "1px solid var(--c-line)" }}>
                  <div style={{ fontWeight: 600, fontSize: "0.9rem", marginBottom: "0.45rem" }}>
                    Phương pháp {r.method} · {r.ocr_engine} ({r.split})
                  </div>
                  <BarRow label="Micro-F1" value={r.f1} maxValue={1} displayValue={r.f1?.toFixed(3) ?? "-"} />
                  <BarRow label="Macro-F1" value={macro} maxValue={1} displayValue={macro != null ? macro.toFixed(3) : "-"} color="#6366f1" />
                  <BarRow label="Precision" value={r.precision} maxValue={1} displayValue={r.precision?.toFixed(3) ?? "-"} color="var(--c-ok)" />
                  <BarRow label="Recall" value={r.recall} maxValue={1} displayValue={r.recall?.toFixed(3) ?? "-"} color="#0ea5e9" />
                </div>
              );
            })}
          </div>

          <div>
            <div className="card">
              <h3 style={{ marginTop: 0, fontSize: "1rem", display: "flex", alignItems: "center", gap: "0.5rem" }}>
                <ShieldAlert size={17} color="var(--c-accent)" />
                Tỷ lệ phát hiện lỗi & báo nhầm
              </h3>
              {doneItems.map((r) => (
                <div key={r.id} style={{ marginBottom: "0.9rem" }}>
                  <div style={{ fontWeight: 600, fontSize: "0.88rem", marginBottom: "0.35rem" }}>
                    Phương pháp {r.method} · {r.ocr_engine} ({r.split})
                  </div>
                  <BarRow
                    label="Tỷ lệ phát hiện lỗi"
                    value={r.err_det_rate}
                    maxValue={1}
                    displayValue={r.err_det_rate != null ? `${(r.err_det_rate * 100).toFixed(1)}%` : "-"}
                    color="var(--c-ok)"
                  />
                  <BarRow
                    label="Tỷ lệ báo nhầm (False Alarm)"
                    value={r.false_alarm_rate}
                    maxValue={1}
                    displayValue={r.false_alarm_rate != null ? `${(r.false_alarm_rate * 100).toFixed(1)}%` : "-"}
                    color="var(--c-warn)"
                  />
                </div>
              ))}
            </div>

            <div className="card">
              <h3 style={{ marginTop: 0, fontSize: "1rem", display: "flex", alignItems: "center", gap: "0.5rem" }}>
                <Clock size={17} color="var(--c-accent)" />
                Thời gian xử lý trung bình & P95 (ms / chứng từ)
              </h3>
              {doneItems.map((r) => {
                const p95 = r.details?.timing?.p95_ms;
                return (
                  <div key={r.id} style={{ marginBottom: "0.9rem" }}>
                    <div style={{ fontWeight: 600, fontSize: "0.88rem", marginBottom: "0.35rem" }}>
                      Phương pháp {r.method} · {r.ocr_engine} ({r.split})
                    </div>
                    <BarRow
                      label="Trung bình (avg)"
                      value={r.avg_ms}
                      maxValue={maxMs}
                      displayValue={r.avg_ms != null ? `${r.avg_ms.toFixed(1)} ms` : "-"}
                    />
                    <BarRow
                      label="Trung vị (med)"
                      value={r.med_ms}
                      maxValue={maxMs}
                      displayValue={r.med_ms != null ? `${r.med_ms.toFixed(1)} ms` : "-"}
                      color="#6366f1"
                    />
                    {p95 != null && (
                      <BarRow
                        label="P95"
                        value={p95}
                        maxValue={maxMs}
                        displayValue={`${p95.toFixed(1)} ms`}
                        color="var(--c-muted)"
                      />
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}

      {notRunItems.length > 0 && (
        <div className="card">
          <h3 style={{ marginTop: 0, fontSize: "0.95rem" }}>Phương pháp chưa chạy trên tập này</h3>
          {notRunItems.map((r) => (
            <div key={r.id} className="issue-item is-warning" style={{ cursor: "default" }}>
              <AlertCircle size={15} color="var(--c-warn)" style={{ flexShrink: 0, marginTop: 2 }} />
              <div style={{ fontSize: "0.86rem" }}>
                <strong>Phương pháp {r.method} ({r.ocr_engine})</strong>: {r.note || "Chưa chạy"}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
