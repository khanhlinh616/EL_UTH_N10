import { BarChart3, BookOpen, FolderOpen, KeyRound, LogOut } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { setAuthToken, setOnUnauthorized } from "./api";
import ChangePasswordPage from "./pages/ChangePasswordPage";
import DetailPage from "./pages/DetailPage";
import ListPage from "./pages/ListPage";
import LoginPage from "./pages/LoginPage";
import MetricsPage from "./pages/MetricsPage";
import RulesPage from "./pages/RulesPage";

export default function App() {
  const [auth, setAuth] = useState(null);
  const [selectedSetId, setSelectedSetId] = useState(null);
  const [tab, setTab] = useState("sets");

  const handleLogout = useCallback(() => {
    setAuthToken(null);
    setAuth(null);
    setSelectedSetId(null);
    setTab("sets");
  }, []);

  function handleLogin(data) {
    setAuthToken(data.access_token);
    setAuth({ token: data.access_token, user: data.user });
    setSelectedSetId(null);
    setTab("sets");
  }

  useEffect(() => {
    setOnUnauthorized(handleLogout);
    return () => setOnUnauthorized(null);
  }, [handleLogout]);

  return (
    <div>
      <header className="topbar">
        <div
          className="brand"
          onClick={() => {
            if (!auth) return;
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

        {auth && (
          <nav style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center" }}>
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
            <span style={{ fontSize: "0.85rem", color: "var(--c-muted)", marginLeft: "0.4rem" }}>
              {auth.user?.username}
            </span>
            <button
              type="button"
              className={`btn ${tab === "password" ? "btn-primary" : ""}`}
              onClick={() => {
                setTab("password");
                setSelectedSetId(null);
              }}
            >
              <KeyRound size={15} />
              Đổi mật khẩu
            </button>
            <button type="button" className="btn" onClick={handleLogout}>
              <LogOut size={15} />
              Đăng xuất
            </button>
          </nav>
        )}
      </header>

      <main className="container">
        {!auth ? (
          <LoginPage onLogin={handleLogin} />
        ) : tab === "rules" ? (
          <RulesPage />
        ) : tab === "metrics" ? (
          <MetricsPage />
        ) : tab === "password" ? (
          <ChangePasswordPage username={auth.user?.username} />
        ) : selectedSetId ? (
          <DetailPage setId={selectedSetId} authToken={auth.token} onBack={() => setSelectedSetId(null)} />
        ) : (
          <ListPage onSelectSet={setSelectedSetId} />
        )}
      </main>
    </div>
  );
}
