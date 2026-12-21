"""API routes for validation rules/explanations and evaluation chart metrics."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db_session
from app.core.errors import DOC_TYPE_LABELS
from app.core.schema import DOC_SCHEMAS, RULE_SEVERITY, DocType, RuleCode
from app.repo.evals import EvalRepo

router = APIRouter(
    prefix="/api",
    tags=["info"],
    dependencies=[Depends(get_current_user)],
)

_ISSUE_GUIDE: dict[RuleCode, tuple[str, str, str]] = {
    RuleCode.DOC_MISSING: (
        "Thiếu chứng từ bắt buộc",
        "Bộ chứng từ chưa đủ cả 3 loại: hóa đơn, packing list và vận đơn.",
        "Tải bổ sung loại chứng từ còn thiếu vào bộ rồi chạy xử lý lại.",
    ),
    RuleCode.REQ_MISSING: (
        "Thiếu trường hoặc dòng hàng bắt buộc",
        "Một trường bắt buộc theo schema hoặc bảng dòng hàng đang bị trống.",
        "Kiểm tra lại file gốc và nhập tay giá trị còn thiếu ở màn Chi tiết.",
    ),
    RuleCode.QTY_MISMATCH: (
        "Lệch số lượng hoặc số kiện",
        "Tổng số lượng dòng hàng giữa hóa đơn và packing list, "
        "hoặc số kiện giữa packing list và vận đơn không khớp.",
        "Đối chiếu lại số lượng/số kiện trên từng chứng từ và sửa đúng thực tế.",
    ),
    RuleCode.UNIT_MISMATCH: (
        "Khác đơn vị tính số lượng",
        "Hóa đơn và packing list dùng đơn vị số lượng khác nhau "
        "nên không đối chiếu trực tiếp được.",
        "Kiểm tra lại đơn vị tính (ví dụ pcs, box, kg) trên hai chứng từ.",
    ),
    RuleCode.WT_MISMATCH: (
        "Lệch trọng lượng hoặc tịnh lớn hơn cả bì",
        "Tổng trọng lượng cả bì giữa packing list và vận đơn lệch vượt dung sai "
        "(0.5 kg hoặc 1%), hoặc trọng lượng tịnh lớn hơn cả bì.",
        "Kiểm tra lại đơn vị (g/kg/lb/tấn) và số liệu net/gross weight trên chứng từ.",
    ),
    RuleCode.AMT_MISMATCH: (
        "Sai thành tiền dòng hàng",
        "Số lượng nhân đơn giá trên dòng hàng hóa đơn khác thành tiền vượt dung sai (0.01).",
        "Kiểm tra lại số lượng, đơn giá hoặc thành tiền trên dòng hàng đó.",
    ),
    RuleCode.TOTAL_MISMATCH: (
        "Sai tổng tiền hóa đơn",
        "Tổng tiền hóa đơn không bằng tổng thành tiền của các dòng hàng.",
        "Kiểm tra lại chiết khấu/thuế hoặc từng dòng hàng trên hóa đơn.",
    ),
    RuleCode.FORMAT_INVALID: (
        "Sai định dạng ngày hoặc số",
        "Giá trị trích xuất không đúng chuẩn ngày (YYYY-MM-DD) hoặc không phải số hợp lệ.",
        "Sửa lại đúng định dạng ngày hoặc số trong màn Chi tiết.",
    ),
    RuleCode.ID_MISMATCH: (
        "Lệch mã định danh hoặc tên đối tác",
        "Số hóa đơn, mã PO, người gửi hoặc người nhận không khớp giữa các chứng từ.",
        "Kiểm tra lại số tham chiếu và tên người gửi/nhận trên các chứng từ.",
    ),
    RuleCode.NOT_IN_OCR: (
        "Giá trị không nằm trong văn bản đọc được",
        "Giá trị do mô hình LLM trả về không tìm thấy nguyên văn trong kết quả OCR.",
        "Đối chiếu trực tiếp với ảnh/PDF gốc trước khi xác nhận.",
    ),
    RuleCode.UNCOMPARED: (
        "Chưa đối chiếu được",
        "Thiếu trường ở một phía nên quy tắc đối chiếu chéo chưa thể kết luận khớp hay lệch.",
        "Bổ sung trường còn thiếu để hệ thống tự động đối chiếu lại.",
    ),
}


@router.get("/rules")
def get_rules():
    docs_schema = []
    for dtype in DocType:
        spec = DOC_SCHEMAS[dtype]
        docs_schema.append(
            {
                "doc_type": dtype.value,
                "label": DOC_TYPE_LABELS.get(dtype.value, dtype.value),
                "required_fields": [f.key for f in spec.fields if f.required],
                "optional_fields": [f.key for f in spec.fields if not f.required],
                "item_fields": [f.key for f in spec.item_fields],
            }
        )

    cross_checks = [
        {
            "group": "Đối chiếu số lượng (FR-10)",
            "rules": [
                "So sánh tổng số lượng và từng dòng hàng (theo mô tả) "
                "giữa Hóa đơn và Packing List (dung sai mặc định: 0).",
                "So sánh tổng số kiện (total_packages) giữa Packing List và Vận đơn.",
                "Nếu khác đơn vị tính giữa hai chứng từ → cảnh báo UNIT_MISMATCH (không quy đổi).",
            ],
        },
        {
            "group": "Đối chiếu trọng lượng (FR-11)",
            "rules": [
                "Quy đổi mọi trọng lượng (g, kg, lb, tấn/MT) về kg trước khi so sánh.",
                "Kiểm tra trọng lượng tịnh ≤ trọng lượng cả bì "
                "(net_wt ≤ gross_wt) ở từng dòng và tổng.",
                "So tổng trọng lượng cả bì giữa Packing List và Vận đơn "
                "(dung sai mặc định: max(0.5 kg, 1%)).",
            ],
        },
        {
            "group": "Kiểm tra nội bộ & định danh (FR-12)",
            "rules": [
                "Hóa đơn: kiểm tra qty × unit_price = amount và tổng các dòng = "
                "total_amount (dung sai 0.01).",
                "So khớp invoice_no, po_no giữa Hóa đơn và Packing List; "
                "shipper, consignee giữa Packing List và Vận đơn.",
            ],
        },
    ]

    issue_explanations = [
        {
            "code": code.value,
            "severity": RULE_SEVERITY[code],
            "title": _ISSUE_GUIDE[code][0],
            "description": _ISSUE_GUIDE[code][1],
            "how_to_fix": _ISSUE_GUIDE[code][2],
        }
        for code in RuleCode
    ]

    return {
        "required_docs": docs_schema,
        "cross_checks": cross_checks,
        "issue_explanations": issue_explanations,
    }


@router.get("/metrics")
def get_metrics(
    split: str | None = Query(default=None),
    db: Session = Depends(get_db_session),
):
    rows = EvalRepo(db).list_all(split=split)
    return {
        "items": [
            {
                "id": r.id,
                "method": r.method,
                "ocr_engine": r.ocr_engine,
                "split": r.split,
                "f1": r.f1,
                "precision": r.precision,
                "recall": r.recall,
                "err_det_rate": r.err_det_rate,
                "false_alarm_rate": r.false_alarm_rate,
                "avg_ms": r.avg_ms,
                "med_ms": r.med_ms,
                "min_ms": r.min_ms,
                "max_ms": r.max_ms,
                "status": r.status,
                "note": r.note,
                "details": r.details_json,
                "hw": r.hw_json,
                "created_at": r.created_at,
            }
            for r in rows
        ]
    }
