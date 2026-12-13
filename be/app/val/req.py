"""FR-09: Required document types and required fields validation."""

from app.core.schema import DOC_SCHEMAS, RULE_SEVERITY, DocType, RuleCode


def is_missing(val: object) -> bool:
    if val is None:
        return True
    if isinstance(val, str) and not val.strip():
        return True
    return False


def check_required(docs_data: dict[str, dict]) -> list[dict]:
    issues: list[dict] = []

    for doc_type in DocType:
        if doc_type.value not in docs_data:
            issues.append(
                {
                    "code": RuleCode.DOC_MISSING.value,
                    "severity": RULE_SEVERITY[RuleCode.DOC_MISSING],
                    "doc_id": None,
                    "doc2_id": None,
                    "field_key": doc_type.value,
                    "row_idx": None,
                    "val_left": None,
                    "val_right": None,
                    "message": f"Missing required document: {doc_type.value}",
                }
            )
            continue

        doc = docs_data[doc_type.value]
        if doc.get("status") == "error":
            continue

        doc_id = doc.get("doc_id")
        fields = doc.get("fields", {})
        schema = DOC_SCHEMAS[doc_type]

        for fspec in schema.fields:
            if fspec.required and is_missing(fields.get(fspec.key)):
                issues.append(
                    {
                        "code": RuleCode.REQ_MISSING.value,
                        "severity": RULE_SEVERITY[RuleCode.REQ_MISSING],
                        "doc_id": doc_id,
                        "doc2_id": None,
                        "field_key": fspec.key,
                        "row_idx": None,
                        "val_left": None,
                        "val_right": None,
                        "message": f"{doc_type.value}: missing required field '{fspec.key}'",
                    }
                )

        if schema.item_fields:
            doc_items = doc.get("items", [])
            if not doc_items:
                issues.append(
                    {
                        "code": RuleCode.REQ_MISSING.value,
                        "severity": RULE_SEVERITY[RuleCode.REQ_MISSING],
                        "doc_id": doc_id,
                        "doc2_id": None,
                        "field_key": "items",
                        "row_idx": None,
                        "val_left": None,
                        "val_right": None,
                        "message": f"{doc_type.value}: thiếu bảng dòng hàng",
                    }
                )
            for row_i, row in enumerate(doc_items):
                r_idx = row.get("row_idx", row_i)
                for fspec in schema.item_fields:
                    if fspec.required and is_missing(row.get(fspec.key)):
                        issues.append(
                            {
                                "code": RuleCode.REQ_MISSING.value,
                                "severity": RULE_SEVERITY[RuleCode.REQ_MISSING],
                                "doc_id": doc_id,
                                "doc2_id": None,
                                "field_key": fspec.key,
                                "row_idx": r_idx,
                                "val_left": None,
                                "val_right": None,
                                "message": (
                                    f"{doc_type.value} row {r_idx + 1}: "
                                    f"missing required field '{fspec.key}'"
                                ),
                            }
                        )

    return issues
