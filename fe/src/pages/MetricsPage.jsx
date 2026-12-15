import { AlertCircle, BarChart3, Clock, Cpu, ShieldAlert } from "lucide-react";
import { useEffect, useState } from "react";
import { getMetrics } from "../api";

function BarRow({ label, value, maxValue, displayValue, color = "var(--c-accent)" }) {
  const pct =
    maxValue > 0 && value != null ? Math.min(100, Math.max(2, (value / maxValue) * 100)) : 0;
  return (
    <div style={{ marginBottom: "0.55rem" }}>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          fontSize: "0.82rem",
          marginBottom: "0.2rem",
        }}
      >
        <span style={{ color: "var(--c-muted)" }}>{label}</span>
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
              transition: "width 0.25s ease",
            }}
          />
        )}
      </div>
    </div>
  );
}

function SvgGroupedChart({ title, icon: Icon, series, groups, unit = "" }) {
  if (!groups.length) return null;
  const maxVal = Math.max(
    1,
    ...groups.flatMap((g) => series.map((s) => Number(g.values[s.key] ?? 0)))
  );
  const w = 520;
  const h = 210;
  const padL = 44;
  const padB = 34;
  const padT = 18;
  const chartW = w - padL - 16;
  const chartH = h - padB - padT;
  const groupW = chartW / groups.length;
  const barW = Math.min(28, (groupW - 18) / Math.max(1, series.length));

  return (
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
        <h3
          style={{
            margin: 0,
            fontSize: "1rem",
            display: "flex",
            alignItems: "center",
            gap: "0.45rem",
          }}
        >
          <Icon size={17} color="var(--c-accent)" />
          {title}
        </h3>
        <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap", fontSize: "0.76rem" }}>
          {series.map((s) => (
            <span key={s.key} style={{ display: "inline-flex", alignItems: "center", gap: "0.3rem" }}>
              <span
                style={{
                  width: 10,
                  height: 10,
                  borderRadius: 3,
                  background: s.color,
                  display: "inline-block",
                }}
              />
              {s.label}
            </span>
          ))}
        </div>
      </div>

      <svg viewBox={`0 0 ${w} ${h}`} style={{ width: "100%", height: "auto", display: "block" }}>
        {[0, 0.25, 0.5, 0.75, 1].map((frac) => {
          const y = padT + chartH * (1 - frac);
          const tickVal = maxVal * frac;
          const tickTxt =
            maxVal <= 1.01
              ? `${Math.round(tickVal * 100)}%`
              : `${Math.round(tickVal)}${unit}`;
          return (
            <g key={frac}>
              <line x1={padL} y1={y} x2={w - 12} y2={y} stroke="#e5e7eb" strokeWidth="1" />
              <text x={padL - 6} y={y + 3} textAnchor="end" fontSize="10" fill="#64748b">
                {tickTxt}
              </text>
            </g>
          );
        })}

        {groups.map((g, gi) => {
          const gx = padL + gi * groupW + (groupW - series.length * (barW + 4)) / 2;
          return (
            <g key={g.label}>
              {series.map((s, si) => {
                const raw = g.values[s.key];
                const val = raw != null ? Number(raw) : 0;
                const bh = (val / maxVal) * chartH;
                const bx = gx + si * (barW + 4);
                const by = padT + chartH - bh;
                return (
                  <g key={s.key}>
                    <rect x={bx} y={by} width={barW} height={Math.max(0, bh)} rx="4" fill={s.color} />
                    {raw != null && (
                      <text
                        x={bx + barW / 2}
                        y={Math.max(10, by - 4)}
                        textAnchor="middle"
                        fontSize="9.5"
                        fill="#0f172a"
                        fontWeight="600"
                      >
                        {maxVal <= 1.01 ? `${(val * 100).toFixed(0)}%` : Math.round(val)}
                      </text>
                    )}
                  </g>
                );
              })}
              <text
                x={padL + gi * groupW + groupW / 2}
                y={h - 10}
                textAnchor="middle"
                fontSize="11"
                fill="#0f172a"
                fontWeight="500"
              >
                {g.label}
              </text>
            </g>
          );
        })}
      </svg>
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

  // Filter valid finished runs (avg_ms != null ensures no failed 0.000 placeholders)
  const doneItems = items.filter((r) => r.status === "done" && r.avg_ms != null);
  const notRunItems = items.filter((r) => r.status !== "done");
  const maxMs = Math.max(1, ...doneItems.map((r) => r.details?.timing?.p95_ms || r.avg_ms || 0));

  const f1Groups = doneItems.map((r) => ({
    label: `${r.method} (${r.ocr_engine})`,
    values: {
      f1: r.f1,
      macro_f1: r.details?.f1?.macro_f1,
      precision: r.precision,
      recall: r.recall,
    },
  }));

  const errGroups = doneItems.map((r) => ({
    label: `${r.method} (${r.ocr_engine})`,
    values: {
      err_det: r.err_det_rate,
      false_alarm: r.false_alarm_rate,
    },
  }));

  const tokenGroups = doneItems
    .filter((r) => r.details?.tokens)
    .map((r) => ({
      label: `${r.method} (${r.ocr_engine})`,
      values: {
        ocr_words: r.details.tokens.avg_ocr_words,
        in_tok: r.details.tokens.avg_input_tokens,
        out_tok: r.details.tokens.avg_output_tokens,
      },
    }));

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
            So sánh chất lượng trích xuất, phát hiện lỗi, thời gian xử lý và lượng token giữa các phương pháp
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
          <SvgGroupedChart
            title="Chất lượng trích xuất"
            icon={BarChart3}
            groups={f1Groups}
            series={[
              { key: "f1", label: "Micro-F1", color: "#4f46e5" },
              { key: "macro_f1", label: "Macro-F1", color: "#818cf8" },
              { key: "precision", label: "Precision", color: "#16a34a" },
              { key: "recall", label: "Recall", color: "#0ea5e9" },
            ]}
          />

          <SvgGroupedChart
            title="Phát hiện lỗi & Báo nhầm"
            icon={ShieldAlert}
            groups={errGroups}
            series={[
              { key: "err_det", label: "Phát hiện lỗi", color: "#16a34a" },
              { key: "false_alarm", label: "Báo nhầm", color: "#d97706" },
            ]}
          />

          <SvgGroupedChart
            title="So sánh Token trung bình / chứng từ"
            icon={Cpu}
            groups={tokenGroups}
            series={[
              { key: "ocr_words", label: "Từ OCR", color: "#64748b" },
              { key: "in_tok", label: "Input tokens", color: "#4f46e5" },
              { key: "out_tok", label: "Output tokens", color: "#0ea5e9" },
            ]}
          />

          <div className="card">
            <h3 style={{ marginTop: 0, fontSize: "1rem", display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <Clock size={17} color="var(--c-accent)" />
              Thời gian xử lý (ms / chứng từ)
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
                    color="#818cf8"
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
