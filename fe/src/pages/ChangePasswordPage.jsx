import { AlertCircle, CheckCircle2, KeyRound } from "lucide-react";
import { useState } from "react";
import { changePassword } from "../api";

export default function ChangePasswordPage({ username }) {
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [err, setErr] = useState(null);
  const [successMsg, setSuccessMsg] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setErr(null);
    setSuccessMsg("");

    if (!currentPassword || !newPassword || !confirmPassword) {
      setErr({ message: "Vui lòng điền đầy đủ các trường mật khẩu.", fix: "" });
      return;
    }
    if (newPassword !== confirmPassword) {
      setErr({ message: "Mật khẩu mới và xác nhận không khớp.", fix: "" });
      return;
    }
    if (newPassword.length < 8 || newPassword.length > 64) {
      setErr({ message: "Mật khẩu mới phải dài từ 8 đến 64 ký tự.", fix: "" });
      return;
    }

    setSubmitting(true);
    try {
      const res = await changePassword(currentPassword, newPassword);
      setSuccessMsg(res.message || "Đã đổi mật khẩu thành công.");
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
    } catch (error) {
      setErr({ message: error.message, fix: error.fix || "" });
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div style={{ maxWidth: "460px", margin: "2rem auto" }}>
      <div className="card">
        <h2 style={{ marginTop: 0, marginBottom: "0.35rem", fontSize: "1.15rem" }}>
          Đổi mật khẩu ({username})
        </h2>
        <p style={{ marginTop: 0, marginBottom: "1.1rem", color: "var(--c-muted)", fontSize: "0.875rem" }}>
          Dùng mật khẩu mạnh riêng biệt dài 8–64 ký tự (gồm chữ hoa, chữ thường, số và ký tự đặc biệt).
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

        {successMsg && (
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "0.6rem",
              padding: "0.85rem 1rem",
              borderRadius: "var(--r-card)",
              border: "1px solid #bbf7d0",
              background: "var(--c-ok-bg)",
              color: "var(--c-ok)",
              marginBottom: "1rem",
              fontSize: "0.875rem",
            }}
          >
            <CheckCircle2 size={16} style={{ flexShrink: 0 }} />
            <span>{successMsg}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} autoComplete="off" style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
          <label style={{ display: "flex", flexDirection: "column", gap: "0.3rem", fontSize: "0.85rem" }}>
            <span>Mật khẩu hiện tại</span>
            <input
              type="password"
              autoComplete="off"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              disabled={submitting}
            />
          </label>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.3rem", fontSize: "0.85rem" }}>
            <span>Mật khẩu mới</span>
            <input
              type="password"
              autoComplete="off"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              disabled={submitting}
              placeholder="8–64 ký tự"
            />
          </label>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.3rem", fontSize: "0.85rem" }}>
            <span>Nhập lại mật khẩu mới</span>
            <input
              type="password"
              autoComplete="off"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              disabled={submitting}
            />
          </label>

          <button type="submit" className="btn btn-primary" disabled={submitting} style={{ justifyContent: "center" }}>
            <KeyRound size={15} />
            {submitting ? "Đang cập nhật..." : "Lưu mật khẩu mới"}
          </button>
        </form>
      </div>
    </div>
  );
}
