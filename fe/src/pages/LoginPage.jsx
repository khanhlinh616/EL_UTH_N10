import { AlertCircle, LogIn } from "lucide-react";
import { useState } from "react";
import { login } from "../api";

export default function LoginPage({ onLogin }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [err, setErr] = useState(null);

  async function handleSubmit(e) {
    e.preventDefault();
    setErr(null);
    if (!username.trim() || !password) {
      setErr({
        message: "Vui lòng nhập tên đăng nhập và mật khẩu.",
        fix: "",
      });
      return;
    }
    setSubmitting(true);
    try {
      const data = await login(username.trim(), password);
      setPassword("");
      onLogin(data);
    } catch (error) {
      setErr({ message: error.message, fix: error.fix || "" });
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div style={{ maxWidth: "420px", margin: "3rem auto" }}>
      <div className="card">
        <h2 style={{ marginTop: 0, marginBottom: "0.35rem", fontSize: "1.15rem" }}>
          Đăng nhập CargoLens
        </h2>
        <p style={{ marginTop: 0, marginBottom: "1.1rem", color: "var(--c-muted)", fontSize: "0.875rem" }}>
          Sử dụng tài khoản nội bộ để truy cập bộ chứng từ.
        </p>

        {err && (
          <div className="alert-error">
            <AlertCircle size={16} style={{ flexShrink: 0, marginTop: "2px" }} />
            <div>
              <div>{err.message}</div>
              {err.fix && <div style={{ color: "var(--c-muted)", marginTop: "0.2rem" }}>{err.fix}</div>}
            </div>
          </div>
        )}

        <form onSubmit={handleSubmit} autoComplete="off" style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
          <label style={{ display: "flex", flexDirection: "column", gap: "0.3rem", fontSize: "0.85rem" }}>
            <span>Tên đăng nhập</span>
            <input
              type="text"
              autoComplete="off"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              disabled={submitting}
              placeholder="Ví dụ: operator"
            />
          </label>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.3rem", fontSize: "0.85rem" }}>
            <span>Mật khẩu</span>
            <input
              type="password"
              autoComplete="off"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              disabled={submitting}
              placeholder="8–64 ký tự"
            />
          </label>

          <button type="submit" className="btn btn-primary" disabled={submitting} style={{ justifyContent: "center" }}>
            <LogIn size={15} />
            {submitting ? "Đang đăng nhập..." : "Đăng nhập"}
          </button>
        </form>
      </div>
    </div>
  );
}
