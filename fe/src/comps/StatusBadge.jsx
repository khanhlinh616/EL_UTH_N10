const LABELS = {
  new: ["Mới tạo", ""],
  running: ["Đang xử lý", "badge-warning"],
  review: ["Chờ xác nhận", "badge-warning"],
  confirmed: ["Đã xác nhận", "badge-ok"],
  rejected: ["Bị từ chối", "badge-error"],
  error: ["Lỗi xử lý", "badge-error"],
};

export default function StatusBadge({ status }) {
  const [label, cls] = LABELS[status] || [status, ""];
  return <span className={`badge ${cls}`}>{label}</span>;
}
