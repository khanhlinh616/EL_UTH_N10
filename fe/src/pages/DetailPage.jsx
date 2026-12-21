import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  Check,
  Edit3,
  Lock,
  Minus,
  Play,
  Plus,
  RotateCcw,
  X,
} from "lucide-react";
import { useEffect, useState } from "react";
import {
  decideSet,
  editField,
  fetchDocFileBlobUrl,
  getCapabilities,
  getRules,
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

const METHODS = [
  { id: "A", label: "A · Rule", ocr: "tesseract" },
  { id: "B", label: "B · LayoutLMv3", ocr: "paddle" },
  { id: "C", label: "C · LLM", ocr: "paddle" },
];

export default function DetailPage({ setId, authToken, onBack }) {
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionErr, setActionErr] = useState(null);
  const [caps, setCaps] = useState(null);
  const [issueGuides, setIssueGuides] = useState({});

  const [activeDocId, setActiveDocId] = useState(null);
  const [docObjectUrl, setDocObjectUrl] = useState("");
  const [selectedFieldId, setSelectedFieldId] = useState(null);
  const [zoom, setZoom] = useState(1);

  const [method, setMethod] = useState("A");
  const [ocrEngine, setOcrEngine] = useState("tesseract");
  const [methodSynced, setMethodSynced] = useState(false);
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
    setMethodSynced(false);
    loadDetail();
    getCapabilities().then(setCaps).catch(() => {});
    getRules()
      .then((d) => {
        const map = Object.fromEntries((d.issue_explanations || []).map((x) => [x.code, x]));
        setIssueGuides(map);
      })
      .catch(() => {});
  }, [setId]);

  useEffect(() => {
    if (methodSynced || !detail || !caps) return;
    const latestMethod = detail.latest_run?.method;
    if (latestMethod && METHODS.some((m) => m.id === latestMethod)) {
      const matched = METHODS.find((m) => m.id === latestMethod);
      setMethod(matched.id);
      setOcrEngine(detail.latest_run.ocr_engine || matched.ocr);
      setMethodSynced(true);
      return;
    }
    if (caps.methods && !caps.methods.A?.available) {
      const firstAvail = METHODS.find((m) => caps.methods[m.id]?.available);
      if (firstAvail) {
        setMethod(firstAvail.id);
        setOcrEngine(firstAvail.ocr);
      }
    }
    setMethodSynced(true);
  }, [methodSynced, detail, caps]);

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
      if (
        e.code === "MANUAL_EDITS_EXIST" &&
        window.confirm("Đã có chỉnh sửa thủ công. Chạy lại sẽ ghi đè. Tiếp tục?")
      ) {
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

  const currentDocId =
    detail?.docs?.find((d) => d.id === activeDocId)?.id ?? detail?.docs?.[0]?.id ?? null;

  useEffect(() => {
    if (!detail?.id || !currentDocId || !authToken) {
      setDocObjectUrl("");
      return;
    }
    const controller = new AbortController();
    let createdUrl = "";
    setDocObjectUrl("");
    fetchDocFileBlobUrl(detail.id, currentDocId, controller.signal)
      .then((url) => {
        if (controller.signal.aborted) {
          URL.revokeObjectURL(url);
          return;
        }
        createdUrl = url;
        setDocObjectUrl(url);
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setDocObjectUrl("");
        }
      });
    return () => {
      controller.abort();
      if (createdUrl) {
        URL.revokeObjectURL(createdUrl);
      }
    };
  }, [detail?.id, currentDocId, authToken]);

  if (loading) return <p style={{ color: "var(--c-muted)" }}>Đang tải chi tiết bộ chứng từ...</p>;
  if (error) {
    return (
      <div className="alert-error">
        <AlertCircle size={16} />
        <span>{error}</span>
      </div>
    );
  }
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
  const hasOnlyImages =
    detail.docs.length > 0 && detail.docs.every((d) => d.mime_type !== "application/pdf");
  const runBlockedReason =
    methodCap && !methodCap.available && !(method === "A" && !hasOnlyImages)
      ? methodCap
      : ocrCap && !ocrCap.available && hasOnlyImages
        ? ocrCap
        : null;
  const ocrPartialWarn =
    detail.status !== "confirmed" && !runBlockedReason && ocrCap && !ocrCap.available
      ? ocrCap
      : null;

  return (
    <div>
      <div
        className="card"
        style={{
          display: "flex",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: "0.75rem",
          alignItems: "center",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", flexWrap: "wrap" }}>
          <button type="button" className="btn" onClick={onBack}>
            <ArrowLeft size={15} />
            Danh sách
          </button>
          <strong>#{detail.id} · {detail.name || "Không tên"}</strong>
          <StatusBadge status={detail.status} />
        </div>

        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center" }}>
          <div className="segmented" role="group" aria-label="Chọn phương pháp">
            {METHODS.map((m) => {
              const locked = caps?.methods?.[m.id] && !caps.methods[m.id].available;
              return (
                <button
                  key={m.id}
                  type="button"
                  className={`segmented-btn ${method === m.id ? "active" : ""}`}
                  onClick={() => {
                    setMethod(m.id);
                    setOcrEngine(m.ocr);
                  }}
                >
                  {locked && <Lock size={13} />}
                  {m.label}
                </button>
              );
            })}
          </div>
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
            <Play size={15} />
            {detail.status === "running" ? "Đang xử lý..." : "Xử lý"}
          </button>
        </div>
      </div>

      {runBlockedReason && (
        <div className="alert-error">
          <Lock size={16} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            <div><strong>{runBlockedReason.message}</strong></div>
            {runBlockedReason.fix && <div>Cách xử lý: {runBlockedReason.fix}</div>}
          </div>
        </div>
      )}

      {ocrPartialWarn && (
        <div className="issue-item is-warning" style={{ cursor: "default", marginBottom: "1rem" }}>
          <AlertTriangle size={16} color="var(--c-warn)" style={{ flexShrink: 0, marginTop: 2 }} />
          <div style={{ fontSize: "0.85rem" }}>
            <strong>{ocrPartialWarn.message}</strong> Vẫn đọc trực tiếp được PDF có lớp chữ; nếu là ảnh/PDF scan sẽ báo lỗi.
          </div>
        </div>
      )}

      {actionErr && (
        <div className="alert-error">
          <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            <div><strong>{actionErr.message}</strong></div>
            {actionErr.fix && <div>Cách xử lý: {actionErr.fix}</div>}
          </div>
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
            {DOC_LABELS[d.doc_type] || d.doc_type} · {d.orig_name}
          </button>
        ))}
      </div>

      <div className="split-grid">
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" }}>
            <strong>Chứng từ gốc</strong>
            <div style={{ display: "flex", gap: "0.35rem", alignItems: "center" }}>
              <button type="button" className="btn" onClick={() => setZoom((z) => Math.max(0.5, z - 0.25))}>
                <Minus size={14} />
              </button>
              <span style={{ fontSize: "0.85rem", color: "var(--c-muted)" }}>{Math.round(zoom * 100)}%</span>
              <button type="button" className="btn" onClick={() => setZoom((z) => Math.min(2, z + 0.25))}>
                <Plus size={14} />
              </button>
            </div>
          </div>
          {activeDoc ? (
            !docObjectUrl ? (
              <p style={{ color: "var(--c-muted)" }}>Đang tải chứng từ...</p>
            ) : activeDoc.mime_type === "application/pdf" ? (
              <iframe
                title={activeDoc.orig_name}
                src={docObjectUrl}
                style={{ width: "100%", height: "620px", border: "1px solid var(--c-line)", borderRadius: "8px" }}
              />
            ) : (
              <div className="viewer-box">
                <img
                  src={docObjectUrl}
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
            <p style={{ color: "var(--c-muted)" }}>Chưa có chứng từ.</p>
          )}
        </div>

        <div>
          <div className="card">
            <h3 style={{ marginTop: 0, fontSize: "1rem" }}>Trường trích xuất</h3>
            {docFields.length === 0 ? (
              <p style={{ color: "var(--c-muted)" }}>Chưa có kết quả trích xuất. Bấm &ldquo;Xử lý&rdquo;.</p>
            ) : (
              <div>
                {docFields.map((f) => (
                  <div
                    key={f.id}
                    className={`field-row ${selectedFieldId === f.id ? "row-selected" : ""}`}
                    onClick={() => setSelectedFieldId(f.id)}
                  >
                    <div style={{ minWidth: "120px" }}>
                      <div style={{ fontWeight: 500, fontSize: "0.875rem" }}>{f.key}</div>
                      <div style={{ fontSize: "0.75rem", color: "var(--c-muted)" }}>
                        {f.source === "manual" ? "Thủ công" : "Mô hình"}
                        {f.conf != null ? ` · ${Math.round(f.conf * 100)}%` : ""}
                      </div>
                    </div>
                    <div style={{ flex: 1, textAlign: "right" }}>
                      {editingFieldId === f.id ? (
                        <div style={{ display: "inline-flex", gap: "0.35rem" }}>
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
                        </span>
                      )}
                    </div>
                    {isEditable && editingFieldId !== f.id && (
                      <div style={{ display: "flex", gap: "0.25rem" }}>
                        <button
                          type="button"
                          className="btn"
                          style={{ padding: "0.3rem 0.45rem" }}
                          title="Sửa"
                          onClick={(e) => {
                            e.stopPropagation();
                            setEditingFieldId(f.id);
                            setEditVal(f.val_cur ?? "");
                          }}
                        >
                          <Edit3 size={13} />
                        </button>
                        {f.source === "manual" && (
                          <button
                            type="button"
                            className="btn"
                            style={{ padding: "0.3rem 0.45rem" }}
                            title="Khôi phục"
                            onClick={(e) => {
                              e.stopPropagation();
                              handleRestore(f.id);
                            }}
                          >
                            <RotateCcw size={13} />
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}

            {docItems.length > 0 && (
              <>
                <h4 style={{ marginTop: "1rem", fontSize: "0.95rem" }}>Dòng hàng</h4>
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
            <h3 style={{ marginTop: 0, fontSize: "1rem" }}>Lỗi kiểm tra ({openIssues.length} đang mở)</h3>
            {!detail.latest_run ||
            detail.status === "new" ||
            detail.status === "running" ||
            detail.status === "error" ? (
              <p style={{ color: "var(--c-muted)", margin: 0 }}>
                Chưa kiểm tra — Bấm &ldquo;Xử lý&rdquo; để trích xuất và đối chiếu.
              </p>
            ) : detail.issues.length === 0 && detail.fields.length > 0 ? (
              <p style={{ color: "var(--c-ok)", margin: 0 }}>
                0 lỗi — Đã kiểm tra xong, các trường và đối chiếu đều khớp.
              </p>
            ) : detail.issues.length === 0 ? (
              <p style={{ color: "var(--c-muted)", margin: 0 }}>
                Chưa kiểm tra — Chưa có dữ liệu trường để đối chiếu.
              </p>
            ) : (
              <div>
                {detail.issues.map((iss) => {
                  const guide = issueGuides[iss.code];
                  return (
                    <div
                      key={iss.id}
                      className={`issue-item ${iss.severity === "error" ? "is-error" : "is-warning"}`}
                      onClick={() => handleSelectIssue(iss)}
                    >
                      {iss.severity === "error" ? (
                        <AlertCircle size={16} color="var(--c-err)" style={{ flexShrink: 0, marginTop: 2 }} />
                      ) : (
                        <AlertTriangle size={16} color="var(--c-warn)" style={{ flexShrink: 0, marginTop: 2 }} />
                      )}
                      <div style={{ flex: 1 }}>
                        <div style={{ fontSize: "0.875rem", fontWeight: 500 }}>{iss.message}</div>
                        <div style={{ fontSize: "0.78rem", color: "var(--c-muted)" }}>
                          {iss.code} · {iss.status === "open" ? "Mở" : "Đã hết"}
                          {(iss.val_left || iss.val_right) ? ` · ${iss.val_left} vs ${iss.val_right}` : ""}
                        </div>
                        {guide && (
                          <div style={{ fontSize: "0.78rem", color: "var(--c-muted)", marginTop: "0.2rem" }}>
                            Giải thích: {guide.description} Cách xử lý: {guide.how_to_fix}
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0, fontSize: "1rem" }}>Xác nhận / Từ chối</h3>
            {detail.status === "confirmed" ? (
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
                <span style={{ fontSize: "0.875rem" }}>Đã xác nhận. Ghi chú: {detail.note || "(không)"}</span>
                <button type="button" className="btn" onClick={handleReopen}>Mở lại</button>
              </div>
            ) : detail.status === "rejected" ? (
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
                <span style={{ fontSize: "0.875rem" }}>Đã từ chối. Lý do: {detail.note}</span>
                <button type="button" className="btn" onClick={handleReopen}>Mở lại</button>
              </div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: "0.6rem" }}>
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
                    <Check size={15} />
                    Xác nhận
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger"
                    disabled={detail.status !== "review"}
                    onClick={() => handleDecision("rejected")}
                  >
                    <X size={15} />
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
