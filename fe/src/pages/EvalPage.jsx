import { useEffect, useState } from "react";
import { listEvals } from "../api";

export default function EvalPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    listEvals()
      .then((d) => setItems(d.items || []))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <p>Đang tải kết quả đánh giá...</p>;
  if (error) return <div className="alert-error">Lỗi: {error}</div>;

  return (
    <div className="card">
      <h3>So sánh phương pháp (chỉ xem)</h3>
      {items.length === 0 ? (
        <p>Chưa có kết quả đánh giá nào trong hệ thống.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Phương pháp</th>
              <th>OCR</th>
              <th>Tập</th>
              <th>F1</th>
              <th>Macro-F1</th>
              <th>Exact Doc</th>
              <th>Similarity</th>
              <th>Null Rate</th>
              <th>Precision</th>
              <th>Recall</th>
              <th>Phát hiện lỗi</th>
              <th>Error F1</th>
              <th>TB (ms)</th>
              <th>P95 (ms)</th>
              <th>Doc/s</th>
              <th>Trạng thái</th>
            </tr>
          </thead>
          <tbody>
            {items.map((r) => {
              const f1d = r.details?.f1;
              const errd = r.details?.errors;
              const td = r.details?.timing;
              return (
              <tr key={r.id}>
                <td><strong>{r.method}</strong></td>
                <td>{r.ocr_engine}</td>
                <td>{r.split}</td>
                <td>{r.f1 != null ? r.f1.toFixed(3) : "-"}</td>
                <td>{f1d?.macro_f1 != null ? f1d.macro_f1.toFixed(3) : "-"}</td>
                <td>{f1d?.doc_exact_match != null ? `${(f1d.doc_exact_match * 100).toFixed(1)}%` : "-"}</td>
                <td>{f1d?.avg_similarity != null ? f1d.avg_similarity.toFixed(3) : "-"}</td>
                <td>{f1d?.null_rate != null ? `${(f1d.null_rate * 100).toFixed(1)}%` : "-"}</td>
                <td>{r.precision != null ? r.precision.toFixed(3) : "-"}</td>
                <td>{r.recall != null ? r.recall.toFixed(3) : "-"}</td>
                <td>{r.err_det_rate != null ? `${(r.err_det_rate * 100).toFixed(1)}%` : "-"}</td>
                <td>{errd?.err_f1 != null ? errd.err_f1.toFixed(3) : "-"}</td>
                <td>{r.avg_ms != null ? r.avg_ms.toFixed(1) : "-"}</td>
                <td>{td?.p95_ms != null ? td.p95_ms.toFixed(1) : "-"}</td>
                <td>{td?.docs_per_sec != null ? td.docs_per_sec.toFixed(2) : "-"}</td>
                <td>
                  {r.status === "done" ? (
                    <span className="badge badge-ok">Đã chạy</span>
                  ) : (
                    <span className="badge badge-error" title={r.note || ""}>
                      Không chạy: {r.note}
                    </span>
                  )}
                </td>
              </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </div>
  );
}
