import { BarChart3, BookOpen, FolderOpen } from "lucide-react";
import { useState } from "react";
import DetailPage from "./pages/DetailPage";
import ListPage from "./pages/ListPage";
import MetricsPage from "./pages/MetricsPage";
import RulesPage from "./pages/RulesPage";

export default function App() {
  const [selectedSetId, setSelectedSetId] = useState(null);
  const [tab, setTab] = useState("sets");

  return (
    <div>
      <header className="topbar">
        <div
          className="brand"
          onClick={() => {
            setTab("sets");
            setSelectedSetId(null);
          }}
        >
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <rect x="3" y="3" width="18" height="18" rx="5" stroke="#4f46e5" strokeWidth="1.8" />
            <path d="M8 9h8M8 13h5" stroke="#0f172a" strokeWidth="1.8" strokeLinecap="round" />
            <circle cx="16.5" cy="15.5" r="2.5" fill="#4f46e5" />
          </svg>
          <span>CargoLens</span>
        </div>

        <nav style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
          <button
            type="button"
            className={`btn ${tab === "sets" ? "btn-primary" : ""}`}
            onClick={() => {
              setTab("sets");
              setSelectedSetId(null);
            }}
          >
            <FolderOpen size={15} />
            Bộ chứng từ
          </button>
          <button
            type="button"
            className={`btn ${tab === "rules" ? "btn-primary" : ""}`}
            onClick={() => {
              setTab("rules");
              setSelectedSetId(null);
            }}
          >
            <BookOpen size={15} />
            Quy tắc & Lỗi
          </button>
          <button
            type="button"
            className={`btn ${tab === "metrics" ? "btn-primary" : ""}`}
            onClick={() => {
              setTab("metrics");
              setSelectedSetId(null);
            }}
          >
            <BarChart3 size={15} />
            Biểu đồ đánh giá
          </button>
        </nav>
      </header>

      <main className="container">
        {tab === "rules" ? (
          <RulesPage />
        ) : tab === "metrics" ? (
          <MetricsPage />
        ) : selectedSetId ? (
          <DetailPage setId={selectedSetId} onBack={() => setSelectedSetId(null)} />
        ) : (
          <ListPage onSelectSet={setSelectedSetId} />
        )}
      </main>
    </div>
  );
}
