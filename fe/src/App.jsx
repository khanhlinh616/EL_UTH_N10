import { useState } from "react";
import DetailPage from "./pages/DetailPage";
import ListPage from "./pages/ListPage";

export default function App() {
  const [selectedSetId, setSelectedSetId] = useState(null);

  return (
    <div>
      <header className="topbar">
        <div className="brand" onClick={() => setSelectedSetId(null)}>
          CargoLens — Chứng từ Logistics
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
