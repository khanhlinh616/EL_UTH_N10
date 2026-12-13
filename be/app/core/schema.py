"""Single source of truth for document schemas, statuses, and validation rule codes."""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class DocType(StrEnum):
    INVOICE = "invoice"
    PACKING_LIST = "packing_list"
    BILL_OF_LADING = "bill_of_lading"


class SetStatus(StrEnum):
    NEW = "new"
    RUNNING = "running"
    REVIEW = "review"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    ERROR = "error"


class RuleCode(StrEnum):
    DOC_MISSING = "DOC_MISSING"
    REQ_MISSING = "REQ_MISSING"
    QTY_MISMATCH = "QTY_MISMATCH"
    UNIT_MISMATCH = "UNIT_MISMATCH"
    WT_MISMATCH = "WT_MISMATCH"
    AMT_MISMATCH = "AMT_MISMATCH"
    TOTAL_MISMATCH = "TOTAL_MISMATCH"
    FORMAT_INVALID = "FORMAT_INVALID"
    ID_MISMATCH = "ID_MISMATCH"
    NOT_IN_OCR = "NOT_IN_OCR"
    UNCOMPARED = "UNCOMPARED"


RULE_SEVERITY: dict[RuleCode, Literal["error", "warning"]] = {
    RuleCode.DOC_MISSING: "error",
    RuleCode.REQ_MISSING: "error",
    RuleCode.QTY_MISMATCH: "error",
    RuleCode.UNIT_MISMATCH: "warning",
    RuleCode.WT_MISMATCH: "error",
    RuleCode.AMT_MISMATCH: "error",
    RuleCode.TOTAL_MISMATCH: "error",
    RuleCode.FORMAT_INVALID: "error",
    RuleCode.ID_MISMATCH: "error",
    RuleCode.NOT_IN_OCR: "warning",
    RuleCode.UNCOMPARED: "warning",
}


class FieldSpec(BaseModel):
    key: str
    dtype: Literal["str", "date", "number"]
    required: bool = True


class DocSchemaSpec(BaseModel):
    doc_type: DocType
    fields: list[FieldSpec]
    item_fields: list[FieldSpec] = Field(default_factory=list)


DOC_SCHEMAS: dict[DocType, DocSchemaSpec] = {
    DocType.INVOICE: DocSchemaSpec(
        doc_type=DocType.INVOICE,
        fields=[
            FieldSpec(key="invoice_no", dtype="str", required=True),
            FieldSpec(key="issue_date", dtype="date", required=True),
            FieldSpec(key="seller", dtype="str", required=True),
            FieldSpec(key="buyer", dtype="str", required=True),
            FieldSpec(key="po_no", dtype="str", required=False),
            FieldSpec(key="currency", dtype="str", required=True),
            FieldSpec(key="total_amount", dtype="number", required=True),
        ],
        item_fields=[
            FieldSpec(key="description", dtype="str", required=True),
            FieldSpec(key="qty", dtype="number", required=True),
            FieldSpec(key="unit", dtype="str", required=False),
            FieldSpec(key="unit_price", dtype="number", required=True),
            FieldSpec(key="amount", dtype="number", required=True),
        ],
    ),
    DocType.PACKING_LIST: DocSchemaSpec(
        doc_type=DocType.PACKING_LIST,
        fields=[
            FieldSpec(key="packing_list_no", dtype="str", required=True),
            FieldSpec(key="issue_date", dtype="date", required=True),
            FieldSpec(key="invoice_no", dtype="str", required=False),
            FieldSpec(key="po_no", dtype="str", required=False),
            FieldSpec(key="shipper", dtype="str", required=True),
            FieldSpec(key="consignee", dtype="str", required=True),
            FieldSpec(key="total_packages", dtype="number", required=True),
            FieldSpec(key="total_qty", dtype="number", required=True),
            FieldSpec(key="total_net_wt", dtype="number", required=True),
            FieldSpec(key="total_gross_wt", dtype="number", required=True),
        ],
        item_fields=[
            FieldSpec(key="description", dtype="str", required=True),
            FieldSpec(key="qty", dtype="number", required=True),
            FieldSpec(key="packages", dtype="number", required=False),
            FieldSpec(key="net_wt", dtype="number", required=True),
            FieldSpec(key="gross_wt", dtype="number", required=True),
        ],
    ),
    DocType.BILL_OF_LADING: DocSchemaSpec(
        doc_type=DocType.BILL_OF_LADING,
        fields=[
            FieldSpec(key="bl_no", dtype="str", required=True),
            FieldSpec(key="issue_date", dtype="date", required=True),
            FieldSpec(key="shipper", dtype="str", required=True),
            FieldSpec(key="consignee", dtype="str", required=True),
            FieldSpec(key="port_loading", dtype="str", required=True),
            FieldSpec(key="port_discharge", dtype="str", required=True),
            FieldSpec(key="vessel_voyage", dtype="str", required=False),
            FieldSpec(key="goods_desc", dtype="str", required=False),
            FieldSpec(key="total_packages", dtype="number", required=True),
            FieldSpec(key="total_gross_wt", dtype="number", required=True),
        ],
        item_fields=[],
    ),
}


class ExtractedField(BaseModel):
    """Common extraction output contract for a single field (FR-05)."""

    key: str
    val_norm: str | float | None = None
    raw_text: str | None = None
    unit: str | None = None
    conf: float | None = None
    bbox: list[float] | None = None
    page: int | None = None
    method: Literal["A", "B", "C", "mock"] = "A"
    is_norm_ok: bool = True


class ExtractedItem(BaseModel):
    """Common extraction output contract for a single line item."""

    row_idx: int
    values: dict[str, str | float | None]


class ExtractedDoc(BaseModel):
    """Common extraction output contract for a document (FR-05)."""

    doc_type: DocType
    fields: list[ExtractedField] = Field(default_factory=list)
    items: list[ExtractedItem] = Field(default_factory=list)
