import { useState } from "react";
import DetailPage from "./pages/DetailPage";
import ListPage from "./pages/ListPage";

export default function App() {
  const [selectedSetId, setSelectedSetId] = useState(null);

  return (
    <div>
      <header className="topbar">
        <div className="brand" onClick={() => setSelectedSetId(null)}>
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <rect x="3" y="3" width="18" height="18" rx="5" stroke="#4f46e5" strokeWidth="1.8" />
            <path d="M8 9h8M8 13h5" stroke="#0f172a" strokeWidth="1.8" strokeLinecap="round" />
            <circle cx="16.5" cy="15.5" r="2.5" fill="#4f46e5" />
          </svg>
          <span>CargoLens</span>
        </div>
      </header>
      <main className="container">
        {selectedSetId ? (
          <DetailPage setId={selectedSetId} onBack={() => setSelectedSetId(null)} />
        ) : (
          <ListPage onSelectSet={setSelectedSetId} />
        )}
      </main>
    </div>
  );
}
