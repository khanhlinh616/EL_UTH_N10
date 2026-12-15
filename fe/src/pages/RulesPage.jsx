import { AlertCircle, AlertTriangle, BookOpen, CheckCircle2, Scale } from "lucide-react";
import { useEffect, useState } from "react";
import { getRules, getSetDetail, listSets } from "../api";

export default function RulesPage() {
  const [data, setData] = useState(null);
  const [checkedSets, setCheckedSets] = useState([]);
  const [selectedSetId, setSelectedSetId] = useState("");
  const [setDetail, setSetDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([getRules(), listSets()])
      .then(([rulesData, setsData]) => {
        setData(rulesData);
        const done = (setsData.items || []).filter((s) =>
          ["review", "confirmed", "rejected"].includes(s.status)
        );
        setCheckedSets(done);
        if (done.length > 0) {
          setSelectedSetId(String(done[0].id));
        }
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedSetId) {
      setSetDetail(null);
      return;
    }
    getSetDetail(selectedSetId)
      .then(setSetDetail)
      .catch(() => setSetDetail(null));
  }, [selectedSetId]);

  if (loading) return <p style={{ color: "var(--c-muted)" }}>Đang tải quy tắc kiểm tra...</p>;
  if (error) {
    return (
      <div className="alert-error">
        <AlertCircle size={16} />
        <span>{error}</span>
      </div>
    );
  }
  if (!data) return null;

  const explainMap = Object.fromEntries(
    (data.issue_explanations || []).map((x) => [x.code, x])
  );
  const actualIssues = setDetail?.issues || [];

  return (
    <div>
      <div style={{ marginBottom: "1.25rem" }}>
        <h2 style={{ margin: 0, fontSize: "1.35rem", fontWeight: 600 }}>
          Quy tắc kiểm tra & Giải thích lỗi thực tế
        </h2>
        <p style={{ margin: "0.2rem 0 0", color: "var(--c-muted)", fontSize: "0.875rem" }}>
          Trường bắt buộc theo từng loại chứng từ, quy tắc đối chiếu chéo và giải thích lỗi phát sinh sau khi kiểm tra
        </p>
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0, fontSize: "1rem", display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <BookOpen size={17} color="var(--c-accent)" />
          Quy tắc bắt buộc theo loại chứng từ (FR-09)
        </h3>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: "1rem" }}>
          {data.required_docs.map((doc) => (
            <div
              key={doc.doc_type}
              style={{
                border: "1px solid var(--c-line)",
                borderRadius: "var(--r-card)",
                padding: "0.9rem",
              }}
            >
              <div style={{ fontWeight: 600, marginBottom: "0.5rem", textTransform: "capitalize" }}>
                {doc.label} ({doc.doc_type})
              </div>
              <div style={{ fontSize: "0.8rem", color: "var(--c-muted)", marginBottom: "0.35rem" }}>
                Trường bắt buộc:
              </div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: "0.35rem", marginBottom: "0.6rem" }}>
                {doc.required_fields.map((f) => (
                  <span key={f} className="badge">{f}</span>
                ))}
              </div>
              {doc.optional_fields.length > 0 && (
                <>
                  <div style={{ fontSize: "0.8rem", color: "var(--c-muted)", marginBottom: "0.35rem" }}>
                    Tùy chọn:
                  </div>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: "0.35rem", marginBottom: "0.6rem" }}>
                    {doc.optional_fields.map((f) => (
                      <span key={f} className="badge">{f}</span>
                    ))}
                  </div>
                </>
              )}
              {doc.item_fields.length > 0 && (
                <div style={{ fontSize: "0.8rem", color: "var(--c-muted)" }}>
                  Dòng hàng: {doc.item_fields.join(", ")}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0, fontSize: "1rem", display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <Scale size={17} color="var(--c-accent)" />
          Đối chiếu số lượng, trọng lượng & định danh
        </h3>
        <div style={{ display: "flex", flexDirection: "column", gap: "0.9rem" }}>
          {data.cross_checks.map((grp) => (
            <div key={grp.group} style={{ borderBottom: "1px solid var(--c-line)", paddingBottom: "0.75rem" }}>
              <div style={{ fontWeight: 600, fontSize: "0.92rem", marginBottom: "0.35rem" }}>{grp.group}</div>
              <ul style={{ margin: 0, paddingLeft: "1.2rem", color: "var(--c-muted)", fontSize: "0.875rem" }}>
                {grp.rules.map((r, idx) => (
                  <li key={idx} style={{ marginBottom: "0.2rem" }}>{r}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </div>

      <div className="card">
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: "0.75rem",
            marginBottom: "0.9rem",
          }}
        >
          <h3 style={{ margin: 0, fontSize: "1rem", display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <CheckCircle2 size={17} color="var(--c-accent)" />
            Giải thích lỗi phát sinh (sau khi kiểm tra)
          </h3>
          {checkedSets.length > 0 && (
            <select value={selectedSetId} onChange={(e) => setSelectedSetId(e.target.value)}>
              {checkedSets.map((s) => (
                <option key={s.id} value={String(s.id)}>
                  #{s.id} · {s.name || "Không tên"} ({s.open_issues} lỗi mở)
                </option>
              ))}
            </select>
          )}
        </div>

        {checkedSets.length === 0 ? (
          <p style={{ color: "var(--c-muted)", margin: 0 }}>
            Chưa có bộ chứng từ nào được kiểm tra. Hãy tải bộ chứng từ và bấm &ldquo;Xử lý&rdquo; để xem giải thích lỗi phát sinh.
          </p>
        ) : actualIssues.length === 0 ? (
          <p style={{ color: "var(--c-ok)", margin: 0 }}>
            Bộ #{selectedSetId} không có lỗi phát sinh sau khi kiểm tra.
          </p>
        ) : (
          <div>
            {actualIssues.map((iss) => {
              const guide = explainMap[iss.code];
              return (
                <div
                  key={iss.id}
                  className={`issue-item ${iss.severity === "error" ? "is-error" : "is-warning"}`}
                  style={{ cursor: "default" }}
                >
                  {iss.severity === "error" ? (
                    <AlertCircle size={16} color="var(--c-err)" style={{ flexShrink: 0, marginTop: 3 }} />
                  ) : (
                    <AlertTriangle size={16} color="var(--c-warn)" style={{ flexShrink: 0, marginTop: 3 }} />
                  )}
                  <div style={{ flex: 1 }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
                      <strong>{guide?.title || iss.code}</strong>
                      <span className="badge">{iss.code}</span>
                      <span className={`badge ${iss.severity === "error" ? "badge-error" : "badge-warning"}`}>
                        {iss.severity === "error" ? "Lỗi" : "Cảnh báo"}
                      </span>
                    </div>
                    <div style={{ fontSize: "0.86rem", marginTop: "0.25rem" }}>{iss.message}</div>
                    {guide && (
                      <div style={{ fontSize: "0.82rem", color: "var(--c-muted)", marginTop: "0.25rem" }}>
                        <div>Nguyên nhân: {guide.description}</div>
                        <div>Cách xử lý: {guide.how_to_fix}</div>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
