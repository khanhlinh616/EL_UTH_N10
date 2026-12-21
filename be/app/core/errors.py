"""Centralized Vietnamese user-facing error catalog: code -> (status, message, fix)."""

import logging

logger = logging.getLogger(__name__)

DOC_TYPE_LABELS: dict[str, str] = {
    "invoice": "hóa đơn",
    "packing_list": "packing list",
    "bill_of_lading": "vận đơn",
}

ERROR_CATALOG: dict[str, tuple[int, str, str]] = {
    "OCR_ENGINE_MISSING": (
        503,
        "Chưa cài {engine} nên phương pháp {method} không đọc được chữ.",
        "Cài {engine} rồi khởi động lại, hoặc chọn {alt}.",
    ),
    "LLM_KEY_MISSING": (
        503,
        "Chưa cấu hình khóa LLM nên phương pháp C chưa chạy được.",
        "Thêm CK_LLM_KEY vào .env rồi khởi động lại máy chủ.",
    ),
    "LLM_PROVIDER_MISSING": (
        503,
        "Nhà cung cấp LLM “{provider}” chưa được cấu hình hoặc chưa hỗ trợ.",
        "Đặt CK_LLM_PROVIDER là gemini, openai hoặc openai_compat trong .env rồi khởi động lại.",
    ),
    "LLM_QUOTA_EXCEEDED": (
        429,
        "API LLM đã vượt hạn mức hoặc giới hạn tốc độ (429 / Quota).",
        "Chờ hết giới hạn phút/ngày hoặc kiểm tra hạn mức gói API với nhà cung cấp.",
    ),
    "LLM_BILLING_ERROR": (
        402,
        "Tài khoản API LLM gặp lỗi thanh toán hoặc chưa kích hoạt gói trả phí.",
        "Kiểm tra trạng thái thanh toán (billing) trong bảng điều khiển của nhà cung cấp API.",
    ),
    "LLM_AUTH_FAILED": (
        401,
        "Khóa API LLM không hợp lệ hoặc không có quyền truy cập mô hình.",
        "Kiểm tra lại CK_LLM_KEY và CK_LLM_MODEL trong .env rồi khởi động lại máy chủ.",
    ),
    "LLM_DAILY_LIMIT": (
        429,
        "Đã đạt giới hạn gọi LLM trong ngày ({max_calls} lượt/ngày).",
        "Chờ sang ngày hôm sau hoặc dùng Phương pháp A/B.",
    ),
    "RATE_LIMITED": (
        429,
        "Bạn gửi quá nhiều yêu cầu từ IP này (tối đa {limit} lượt/phút).",
        "Vui lòng chờ khoảng một phút rồi thử lại.",
    ),
    "JWT_SECRET_MISSING": (
        503,
        "Chưa cấu hình khóa ký JWT hợp lệ (CK_JWT_SECRET cần tối thiểu 32 ký tự).",
        "Đặt CK_JWT_SECRET dài ít nhất 32 ký tự trong .env rồi khởi động lại máy chủ.",
    ),
    "AUTH_INVALID_CREDENTIALS": (
        401,
        "Tên đăng nhập hoặc mật khẩu không đúng.",
        "Kiểm tra lại tên đăng nhập và mật khẩu rồi thử lại.",
    ),
    "AUTH_REQUIRED": (
        401,
        "Cần đăng nhập để thực hiện thao tác này.",
        "Đăng nhập lại bằng tài khoản hợp lệ.",
    ),
    "AUTH_INVALID_TOKEN": (
        401,
        "Phiên đăng nhập không hợp lệ hoặc đã hết hạn.",
        "Đăng nhập lại để lấy phiên truy cập mới.",
    ),
    "PASSWORD_POLICY": (
        400,
        "Mật khẩu phải dài từ 8 đến 64 ký tự (tối đa 72 byte UTF-8).",
        "Nhập mật khẩu có độ dài từ 8 đến 64 ký tự.",
    ),
    "USER_EXISTS": (
        409,
        "Tên đăng nhập “{username}” đã tồn tại.",
        "Chọn tên đăng nhập khác.",
    ),
    "ADMIN_REQUIRED": (
        403,
        "Chỉ tài khoản quản trị viên (admin) mới có quyền thực hiện thao tác này.",
        "Đăng nhập bằng tài khoản có vai trò admin.",
    ),
    "INVALID_USERNAME": (
        400,
        "Tên đăng nhập không hợp lệ (1–64 ký tự, không để trống).",
        "Nhập tên đăng nhập hợp lệ từ 1 đến 64 ký tự.",
    ),
    "INVALID_ROLE": (
        400,
        "Vai trò tài khoản không hợp lệ (chỉ nhận user hoặc admin).",
        "Chọn vai trò là user hoặc admin.",
    ),
    "AUTH_WRONG_CURRENT_PASSWORD": (
        400,
        "Mật khẩu hiện tại không đúng.",
        "Nhập lại đúng mật khẩu hiện tại của tài khoản.",
    ),
    "PASSWORD_SAME_AS_OLD": (
        400,
        "Mật khẩu mới phải khác mật khẩu hiện tại.",
        "Chọn mật khẩu mới khác với mật khẩu cũ.",
    ),
    "USER_NOT_FOUND": (
        404,
        "Không tìm thấy tài khoản “{username}”.",
        "Kiểm tra lại tên đăng nhập hoặc tạo tài khoản mới.",
    ),
    "NO_CKPT": (
        503,
        "Phương pháp B chưa có mô hình đã huấn luyện.",
        "Huấn luyện theo docs/training.md hoặc chọn phương pháp khác.",
    ),
    "B_DEPS_MISSING": (
        503,
        "Phương pháp B chưa cài đủ thư viện chạy mô hình (torch, transformers).",
        "Cài torch và transformers vào môi trường ảo rồi khởi động lại máy chủ.",
    ),
    "FILE_CORRUPT": (
        400,
        "File “{name}” bị hỏng hoặc không đọc được (trang {page}).",
        "Kiểm tra lại file gốc hoặc xuất lại file PDF/ảnh mới.",
    ),
    "FILE_TOO_BIG": (
        413,
        "File “{name}” vượt quá giới hạn {max_mb} MB.",
        "Nén nhỏ file xuống dưới {max_mb} MB rồi tải lên lại.",
    ),
    "FILE_TYPE": (
        400,
        "File “{name}” không đúng định dạng (chỉ nhận PDF, PNG, JPG).",
        "Chuyển file sang PDF, PNG hoặc JPG rồi tải lên lại.",
    ),
    "TOO_MANY_PAGES": (
        400,
        "File “{name}” có {pages} trang, vượt quá giới hạn {max_pages} trang.",
        "Tách file còn tối đa {max_pages} trang rồi tải lên lại.",
    ),
    "EMPTY_FILE": (
        400,
        "File “{name}” đang rỗng (0 byte).",
        "Chọn lại file hợp lệ có nội dung.",
    ),
    "NO_TEXT": (
        422,
        "Không đọc được chữ từ file “{name}” (trang {page}).",
        "Kiểm tra file có bị mờ/trống hoặc chọn bộ OCR khác.",
    ),
    "NOT_DOC": (
        422,
        "File “{name}” không giống {doc_label}: không đọc được các trường chính.",
        "Kiểm tra đã chọn đúng loại và đúng file.",
    ),
    "INVALID_DOC_TYPE": (
        400,
        "Loại chứng từ không hợp lệ.",
        "Chọn một trong ba loại: hóa đơn, packing list hoặc vận đơn.",
    ),
    "SET_NOT_FOUND": (
        404,
        "Không tìm thấy bộ chứng từ.",
        "Quay lại danh sách và chọn bộ chứng từ khác.",
    ),
    "DOC_NOT_FOUND": (
        404,
        "Không tìm thấy chứng từ trong bộ này.",
        "Tải lại trang và kiểm tra danh sách chứng từ.",
    ),
    "FILE_NOT_FOUND": (
        404,
        "Không tìm thấy file gốc của chứng từ trên máy chủ.",
        "Tải lại chứng từ lên bộ mới.",
    ),
    "RUN_NOT_FOUND": (
        404,
        "Không tìm thấy lượt xử lý.",
        "Bấm Xử lý để chạy lại.",
    ),
    "FIELD_NOT_FOUND": (
        404,
        "Không tìm thấy trường dữ liệu cần sửa.",
        "Tải lại trang chi tiết rồi thử lại.",
    ),
    "ITEM_NOT_FOUND": (
        404,
        "Không tìm thấy dòng hàng cần sửa.",
        "Tải lại trang chi tiết rồi thử lại.",
    ),
    "INVALID_STATE": (
        409,
        "Trạng thái hiện tại của bộ chứng từ không cho phép thao tác này.",
        "Tải lại trang để cập nhật trạng thái mới nhất.",
    ),
    "DUPLICATE_DOC_TYPE": (
        409,
        "Bộ chứng từ đã có một {doc_label} rồi.",
        "Mỗi bộ chỉ nhận tối đa một chứng từ mỗi loại.",
    ),
    "ALREADY_RUNNING": (
        409,
        "Bộ chứng từ đang được xử lý.",
        "Chờ lượt xử lý hiện tại hoàn tất.",
    ),
    "SET_CONFIRMED": (
        409,
        "Bộ chứng từ đã xác nhận nên không thể chạy lại.",
        "Bấm Mở lại trước khi xử lý lại.",
    ),
    "NO_DOCS": (
        400,
        "Bộ chứng từ chưa có file nào để xử lý.",
        "Tải lên ít nhất một chứng từ rồi bấm Xử lý.",
    ),
    "MANUAL_EDITS_EXIST": (
        409,
        "Bộ chứng từ đã có chỉnh sửa thủ công.",
        "Xác nhận ghi đè nếu bạn muốn chạy lại từ đầu.",
    ),
    "READ_ONLY": (
        409,
        "Bộ chứng từ đang ở chế độ chỉ xem, không thể chỉnh sửa.",
        "Bấm Mở lại nếu cần sửa dữ liệu.",
    ),
    "FORMAT_INVALID": (
        422,
        "Giá trị nhập cho trường “{field_label}” không đúng định dạng.",
        "Nhập lại đúng định dạng ngày (YYYY-MM-DD hoặc dd/mm/yyyy) hoặc số.",
    ),
    "NOTE_REQUIRED": (
        422,
        "Cần nhập ghi chú hoặc lý do trước khi lưu quyết định.",
        "Điền lý do vào ô ghi chú rồi bấm lại.",
    ),
    "INVALID_DECISION": (
        400,
        "Quyết định không hợp lệ.",
        "Chọn Xác nhận hoặc Từ chối.",
    ),
    "LLM_EXTRACT_FAILED": (
        502,
        "Phương pháp C không trích xuất được dữ liệu hợp lệ từ “{name}”.",
        "Thử chạy lại hoặc chuyển sang phương pháp A/B.",
    ),
    "OCR_FAILED": (
        500,
        "Không đọc được chữ từ “{name}” do lỗi bộ OCR.",
        "Thử chọn bộ OCR khác hoặc kiểm tra lại file.",
    ),
    "PIPELINE_ERROR": (
        500,
        "Quá trình xử lý bộ chứng từ gặp sự cố.",
        "Thử bấm Xử lý lại hoặc kiểm tra log máy chủ.",
    ),
}


class AppError(Exception):
    def __init__(
        self,
        code: str,
        detail: str | None = None,
        status_code: int | None = None,
        **fmt: object,
    ) -> None:
        entry = ERROR_CATALOG.get(code)
        if entry is None:
            default_status = status_code or 500
            msg = "Đã xảy ra lỗi không xác định."
            fix = "Thử lại hoặc kiểm tra nhật ký máy chủ."
        else:
            default_status, msg_tpl, fix_tpl = entry
            msg = msg_tpl.format(**fmt) if fmt else msg_tpl
            fix = fix_tpl.format(**fmt) if fmt else fix_tpl

        self.status_code = status_code or default_status
        self.code = code
        self.message = msg
        self.fix = fix
        self.detail = detail
        if detail:
            logger.warning("[%s] %s", code, detail)
        super().__init__(msg)
