import { useEffect, useState } from "react";
import {
  decideSet,
  editField,
  getCapabilities,
  getDocFileUrl,
  getSetDetail,
  reopenSet,
  restoreField,
  startRun,
  updateItem,
} from "../api";
import StatusBadge from "../comps/StatusBadge";

const DOC_LABELS = {
  invoice: "Hóa đơn",
  packing_list: "Packing List",
  bill_of_lading: "Vận đơn",
};

export default function DetailPage({ setId, onBack }) {
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionErr, setActionErr] = useState(null);
  const [caps, setCaps] = useState(null);

  const [activeDocId, setActiveDocId] = useState(null);
  const [selectedFieldId, setSelectedFieldId] = useState(null);
  const [zoom, setZoom] = useState(1);

  const [method, setMethod] = useState("A");
  const [ocrEngine, setOcrEngine] = useState("tesseract");
  const [running, setRunning] = useState(false);

  const [editingFieldId, setEditingFieldId] = useState(null);
  const [editVal, setEditVal] = useState("");
  const [decisionNote, setDecisionNote] = useState("");

  async function loadDetail() {
    try {
      const data = await getSetDetail(setId);
      setDetail(data);
      if (data.docs?.length && !activeDocId) {
        setActiveDocId(data.docs[0].id);
      }
      setError("");
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadDetail();
    getCapabilities().then(setCaps).catch(() => {});
  }, [setId]);

  useEffect(() => {
    if (detail?.status !== "running") return;
    const timer = setInterval(loadDetail, 1500);
    return () => clearInterval(timer);
  }, [detail?.status]);

  async function handleRun(overwriteManual = false) {
    setActionErr(null);
    setRunning(true);
    try {
      await startRun(setId, { method, ocrEngine, overwriteManual });
      await loadDetail();
    } catch (e) {
      if (e.code === "MANUAL_EDITS_EXIST" && window.confirm("Đã có chỉnh sửa thủ công. Chạy lại sẽ ghi đè. Tiếp tục?")) {
        await handleRun(true);
        return;
      }
      setActionErr({ message: e.message, fix: e.fix || "" });
    } finally {
      setRunning(false);
    }
  }

  async function handleSaveField(fieldId) {
    setActionErr(null);
    try {
      await editField(setId, fieldId, editVal);
      setEditingFieldId(null);
      await loadDetail();
    } catch (e) {
      setActionErr({ message: e.message, fix: e.fix || "" });
    }
  }

  async function handleRestore(fieldId) {
    setActionErr(null);
    try {
      await restoreField(setId, fieldId);
      await loadDetail();
    } catch (e) {
      setActionErr({ message: e.message, fix: e.fix || "" });
    }
  }

  async function handleItemQtyChange(item, key, val) {
    setActionErr(null);
    try {
      const nextData = { ...item.data_cur, [key]: val === "" ? null : Number(val) };
      await updateItem(setId, item.id, nextData);
      await loadDetail();
    } catch (e) {
      setActionErr({ message: e.message, fix: e.fix || "" });
    }
  }

  async function handleDecision(decision) {
    setActionErr(null);
    try {
      await decideSet(setId, decision, decisionNote);
      setDecisionNote("");
      await loadDetail();
    } catch (e) {
      setActionErr({ message: e.message, fix: e.fix || "" });
    }
  }

  async function handleReopen() {
    setActionErr(null);
    try {
      await reopenSet(setId);
      await loadDetail();
    } catch (e) {
      setActionErr({ message: e.message, fix: e.fix || "" });
    }
  }

  function handleSelectIssue(iss) {
    if (iss.doc_id) setActiveDocId(iss.doc_id);
    if (iss.doc_id && iss.field_key && detail?.fields) {
      const f = detail.fields.find(
        (x) => x.doc_id === iss.doc_id && x.key === iss.field_key
      );
      if (f) setSelectedFieldId(f.id);
    }
  }

  if (loading) return <p>Đang tải chi tiết bộ chứng từ...</p>;
  if (error) return <div className="alert-error">Lỗi: {error}</div>;
  if (!detail) return null;

  const isEditable = detail.status === "review" || detail.status === "rejected";
  const activeDoc = detail.docs.find((d) => d.id === activeDocId) || detail.docs[0];
  const docFields = activeDoc ? detail.fields.filter((f) => f.doc_id === activeDoc.id) : [];
  const docItems = activeDoc ? detail.items.filter((it) => it.doc_id === activeDoc.id) : [];
  const selectedField = docFields.find((f) => f.id === selectedFieldId);
  const openIssues = detail.issues.filter((i) => i.status === "open");

  const docSize = activeDoc?.page_sizes?.[0] || { w: 800, h: 1000 };
  const bbox = selectedField?.bbox;
  const methodCap = caps?.methods?.[method];
  const ocrCap = caps?.ocr?.[ocrEngine];
  const runBlockedReason =
    methodCap && !methodCap.available
      ? methodCap
      : ocrCap && !ocrCap.available
        ? ocrCap
        : null;

  return (
    <div>
      <div className="card" style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.75rem", alignItems: "center" }}>
        <div>
          <button type="button" className="btn" onClick={onBack} style={{ marginRight: "0.75rem" }}>
            ← Danh sách
          </button>
          <strong>#{detail.id} — {detail.name || "Không tên"}</strong>{" "}
          <StatusBadge status={detail.status} />
        </div>
        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center" }}>
          <select
            value={method}
            onChange={(e) => {
              const m = e.target.value;
              setMethod(m);
              setOcrEngine(m === "A" ? "tesseract" : "paddle");
            }}
          >
            <option value="A">Phương pháp A (Regex/Rule)</option>
            <option value="B">Phương pháp B (LayoutLMv3)</option>
            <option value="C">Phương pháp C (LLM)</option>
          </select>
          <select value={ocrEngine} onChange={(e) => setOcrEngine(e.target.value)}>
            <option value="tesseract">Tesseract</option>
            <option value="paddle">PaddleOCR</option>
          </select>
          <button
            type="button"
            className="btn btn-primary"
            disabled={
              running ||
              detail.status === "running" ||
              detail.status === "confirmed" ||
              Boolean(runBlockedReason)
            }
            onClick={() => handleRun(false)}
          >
            {detail.status === "running" ? "Đang xử lý..." : "Xử lý"}
          </button>
        </div>
      </div>

      {runBlockedReason && (
        <div className="alert-error">
          <div><strong>{runBlockedReason.message}</strong></div>
          {runBlockedReason.fix && (
            <div style={{ fontSize: "0.86rem" }}>Cách xử lý: {runBlockedReason.fix}</div>
          )}
        </div>
      )}

      {actionErr && (
        <div className="alert-error">
          <div><strong>{actionErr.message}</strong></div>
          {actionErr.fix && (
            <div style={{ fontSize: "0.86rem" }}>Cách xử lý: {actionErr.fix}</div>
          )}
        </div>
      )}

      {detail.latest_run && (
        <div className="card" style={{ fontSize: "0.88rem", color: "var(--c-muted)" }}>
          Lần chạy mới nhất: <strong>{detail.latest_run.method}</strong> ({detail.latest_run.ocr_engine}) |
          OCR: {detail.latest_run.ocr_ms?.toFixed(1) ?? "-"} ms |
          Trích xuất: {detail.latest_run.ext_ms?.toFixed(1) ?? "-"} ms |
          Kiểm tra: {detail.latest_run.val_ms?.toFixed(1) ?? "-"} ms |
          Tổng: {detail.latest_run.total_ms?.toFixed(1) ?? "-"} ms
        </div>
      )}

      <div style={{ display: "flex", gap: "0.5rem", marginBottom: "0.75rem", flexWrap: "wrap" }}>
        {detail.docs.map((d) => (
          <button
            key={d.id}
            type="button"
            className={`btn ${activeDoc?.id === d.id ? "btn-primary" : ""}`}
            onClick={() => {
              setActiveDocId(d.id);
              setSelectedFieldId(null);
            }}
          >
            {DOC_LABELS[d.doc_type] || d.doc_type} ({d.orig_name})
          </button>
        ))}
      </div>

      <div className="split-grid">
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "0.5rem" }}>
            <strong>Chứng từ gốc</strong>
            <div style={{ display: "flex", gap: "0.4rem" }}>
              <button type="button" className="btn" onClick={() => setZoom((z) => Math.max(0.5, z - 0.25))}>-</button>
              <span>{Math.round(zoom * 100)}%</span>
              <button type="button" className="btn" onClick={() => setZoom((z) => Math.min(2, z + 0.25))}>+</button>
            </div>
          </div>
          {activeDoc ? (
            activeDoc.mime_type === "application/pdf" ? (
              <iframe
                title={activeDoc.orig_name}
                src={getDocFileUrl(detail.id, activeDoc.id)}
                style={{ width: "100%", height: "600px", border: "none" }}
              />
            ) : (
              <div className="viewer-box">
                <img
                  src={getDocFileUrl(detail.id, activeDoc.id)}
                  alt={activeDoc.orig_name}
                  style={{ width: `${100 * zoom}%`, maxWidth: "none", display: "block" }}
                />
                {bbox && bbox.length === 4 && (
                  <div
                    className="bbox-overlay"
                    style={{
                      left: `${(bbox[0] / docSize.w) * 100}%`,
                      top: `${(bbox[1] / docSize.h) * 100}%`,
                      width: `${((bbox[2] - bbox[0]) / docSize.w) * 100}%`,
                      height: `${((bbox[3] - bbox[1]) / docSize.h) * 100}%`,
                    }}
                  />
                )}
              </div>
            )
          ) : (
            <p>Chưa có chứng từ.</p>
          )}
          {selectedField && !selectedField.bbox && (
            <p style={{ fontSize: "0.82rem", color: "var(--c-muted)" }}>
              Trường đang chọn không có bounding box.
            </p>
          )}
        </div>

        <div>
          <div className="card">
            <h3>Trường trích xuất</h3>
            {docFields.length === 0 ? (
              <p>Chưa có kết quả trích xuất. Hãy bấm &ldquo;Xử lý&rdquo;.</p>
            ) : (
              <table>
                <thead>
                  <tr>
                    <th>Trường</th>
                    <th>Giá trị</th>
                    <th>Độ tin cậy</th>
                    <th>Nguồn</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {docFields.map((f) => (
                    <tr
                      key={f.id}
                      className={selectedFieldId === f.id ? "row-selected" : ""}
                      onClick={() => setSelectedFieldId(f.id)}
                    >
                      <td>{f.key}</td>
                      <td>
                        {editingFieldId === f.id ? (
                          <div style={{ display: "flex", gap: "0.3rem" }}>
                            <input
                              value={editVal}
                              onChange={(e) => setEditVal(e.target.value)}
                              onClick={(e) => e.stopPropagation()}
                            />
                            <button
                              type="button"
                              className="btn btn-primary"
                              onClick={(e) => {
                                e.stopPropagation();
                                handleSaveField(f.id);
                              }}
                            >
                              Lưu
                            </button>
                          </div>
                        ) : f.val_cur === null ? (
                          <span className="null-val">(trống)</span>
                        ) : (
                          <span>
                            {f.val_cur}
                            {f.unit ? ` ${f.unit}` : ""}
                            {f.raw_text && f.raw_text !== f.val_cur && (
                              <div style={{ fontSize: "0.78rem", color: "var(--c-muted)" }}>
                                Gốc: {f.raw_text}
                              </div>
                            )}
                          </span>
                        )}
                      </td>
                      <td>{f.conf != null ? `${Math.round(f.conf * 100)}%` : "-"}</td>
                      <td>{f.source === "manual" ? "Thủ công" : "Mô hình"}</td>
                      <td>
                        {isEditable && (
                          <div style={{ display: "flex", gap: "0.3rem" }}>
                            <button
                              type="button"
                              className="btn"
                              onClick={(e) => {
                                e.stopPropagation();
                                setEditingFieldId(f.id);
                                setEditVal(f.val_cur ?? "");
                              }}
                            >
                              Sửa
                            </button>
                            {f.source === "manual" && (
                              <button
                                type="button"
                                className="btn"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleRestore(f.id);
                                }}
                              >
                                Khôi phục
                              </button>
                            )}
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}

            {docItems.length > 0 && (
              <>
                <h4 style={{ marginTop: "1rem" }}>Dòng hàng</h4>
                <table>
                  <thead>
                    <tr>
                      <th>#</th>
                      {Object.keys(docItems[0].data_cur || {}).map((k) => (
                        <th key={k}>{k}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {docItems.map((it) => (
                      <tr key={it.id}>
                        <td>{it.row_idx + 1}</td>
                        {Object.entries(it.data_cur || {}).map(([k, v]) => (
                          <td key={k}>
                            {isEditable && typeof v === "number" ? (
                              <input
                                type="number"
                                style={{ width: "80px" }}
                                defaultValue={v}
                                onBlur={(e) => handleItemQtyChange(it, k, e.target.value)}
                              />
                            ) : (
                              String(v ?? "(trống)")
                            )}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </>
            )}
          </div>

          <div className="card">
            <h3>Lỗi kiểm tra ({openIssues.length} đang mở)</h3>
            {!detail.latest_run || detail.status === "new" || detail.status === "running" || detail.status === "error" ? (
              <p>Chưa kiểm tra — Hãy bấm &ldquo;Xử lý&rdquo; để trích xuất và kiểm tra.</p>
            ) : detail.issues.length === 0 && detail.fields.length > 0 ? (
              <p>0 lỗi — Đã kiểm tra xong, các trường và đối chiếu đều khớp.</p>
            ) : detail.issues.length === 0 ? (
              <p>Chưa kiểm tra — Chưa có dữ liệu trường để đối chiếu.</p>
            ) : (
              <table>
                <thead>
                  <tr>
                    <th>Mã</th>
                    <th>Mức độ</th>
                    <th>Chi tiết</th>
                    <th>Trạng thái</th>
                  </tr>
                </thead>
                <tbody>
                  {detail.issues.map((iss) => (
                    <tr key={iss.id} onClick={() => handleSelectIssue(iss)} style={{ cursor: "pointer" }}>
                      <td><code>{iss.code}</code></td>
                      <td>
                        <span className={`badge ${iss.severity === "error" ? "badge-error" : "badge-warning"}`}>
                          {iss.severity === "error" ? "Lỗi" : "Cảnh báo"}
                        </span>
                      </td>
                      <td>
                        {iss.message}
                        {(iss.val_left || iss.val_right) && (
                          <div style={{ fontSize: "0.78rem", color: "var(--c-muted)" }}>
                            {iss.val_left} vs {iss.val_right}
                          </div>
                        )}
                      </td>
                      <td>{iss.status === "open" ? "Mở" : "Đã hết"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          <div className="card">
            <h3>Xác nhận / Từ chối</h3>
            {detail.status === "confirmed" ? (
              <div>
                <p>Bộ chứng từ đã được xác nhận (chỉ xem). Ghi chú: {detail.note || "(không)"}</p>
                <button type="button" className="btn" onClick={handleReopen}>Mở lại</button>
              </div>
            ) : detail.status === "rejected" ? (
              <div>
                <p>Bộ chứng từ đã bị từ chối. Lý do: {detail.note}</p>
                <button type="button" className="btn" onClick={handleReopen}>Mở lại</button>
              </div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
                <textarea
                  rows={2}
                  placeholder="Ghi chú / lý do (bắt buộc khi từ chối hoặc xác nhận khi còn lỗi)"
                  value={decisionNote}
                  onChange={(e) => setDecisionNote(e.target.value)}
                />
                <div style={{ display: "flex", gap: "0.5rem" }}>
                  <button
                    type="button"
                    className="btn btn-primary"
                    disabled={detail.status !== "review"}
                    onClick={() => handleDecision("confirmed")}
                  >
                    Xác nhận
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger"
                    disabled={detail.status !== "review"}
                    onClick={() => handleDecision("rejected")}
                  >
                    Từ chối
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
