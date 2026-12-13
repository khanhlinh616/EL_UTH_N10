import { useState } from "react";
import DetailPage from "./pages/DetailPage";
import EvalPage from "./pages/EvalPage";
import ListPage from "./pages/ListPage";

export default function App() {
  const [selectedSetId, setSelectedSetId] = useState(null);
  const [view, setView] = useState("sets");

  return (
    <div>
      <header className="topbar">
        <div
          className="brand"
          onClick={() => {
            setView("sets");
            setSelectedSetId(null);
          }}
        >
          CargoLens — Chứng từ Logistics
        </div>
        <div style={{ display: "flex", gap: "0.5rem" }}>
          <button
            type="button"
            className={`btn ${view === "sets" ? "btn-primary" : ""}`}
            onClick={() => {
              setView("sets");
              setSelectedSetId(null);
            }}
          >
            Bộ chứng từ
          </button>
          <button
            type="button"
            className={`btn ${view === "evals" ? "btn-primary" : ""}`}
            onClick={() => {
              setView("evals");
              setSelectedSetId(null);
            }}
          >
            Kết quả đánh giá
          </button>
        </div>
      </header>
      <main className="container">
        {view === "evals" ? (
          <EvalPage />
        ) : selectedSetId ? (
          <DetailPage setId={selectedSetId} onBack={() => setSelectedSetId(null)} />
        ) : (
          <ListPage onSelectSet={setSelectedSetId} />
        )}
      </main>
    </div>
  );
}
