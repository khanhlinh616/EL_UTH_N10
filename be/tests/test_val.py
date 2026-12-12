from app.val.issue import validate_set


def _clean_set() -> dict[str, dict]:
    return {
        "invoice": {
            "doc_id": 1,
            "status": "done",
            "fields": {
                "invoice_no": "INV-001",
                "issue_date": "2026-01-10",
                "seller": "ABC Export Co.",
                "buyer": "XYZ Import Ltd.",
                "po_no": "PO-99",
                "currency": "USD",
                "total_amount": 500.0,
            },
            "items": [
                {
                    "row_idx": 0,
                    "description": "Steel Bolt",
                    "qty": 100.0,
                    "unit": "pcs",
                    "unit_price": 5.0,
                    "amount": 500.0,
                }
            ],
            "norm_ok": {},
        },
        "packing_list": {
            "doc_id": 2,
            "status": "done",
            "fields": {
                "packing_list_no": "PL-001",
                "issue_date": "2026-01-10",
                "invoice_no": "INV-001",
                "po_no": "PO-99",
                "shipper": "ABC Export Co.",
                "consignee": "XYZ Import Ltd.",
                "total_packages": 10.0,
                "total_qty": 100.0,
                "total_net_wt": 200.0,
                "total_gross_wt": 210.0,
            },
            "items": [
                {
                    "row_idx": 0,
                    "description": "Steel Bolt",
                    "qty": 100.0,
                    "unit": "pcs",
                    "packages": 10.0,
                    "net_wt": 200.0,
                    "gross_wt": 210.0,
                }
            ],
            "norm_ok": {},
        },
        "bill_of_lading": {
            "doc_id": 3,
            "status": "done",
            "fields": {
                "bl_no": "BL-001",
                "issue_date": "2026-01-11",
                "shipper": "  abc export co ",
                "consignee": "XYZ Import Ltd",
                "port_loading": "Ho Chi Minh",
                "port_discharge": "Rotterdam",
                "total_packages": 10.0,
                "total_gross_wt": 210.2,
            },
            "items": [],
            "norm_ok": {},
        },
    }


def test_clean_set_has_zero_issues():
    assert validate_set(_clean_set()) == []


def test_fr09_missing_doc_and_req_and_zero_allowed():
    data = _clean_set()
    del data["bill_of_lading"]
    data["invoice"]["fields"]["invoice_no"] = None
    issues = validate_set(data)
    codes = [i["code"] for i in issues]
    assert "DOC_MISSING" in codes
    assert "REQ_MISSING" in codes

    data2 = _clean_set()
    data2["invoice"]["items"][0]["qty"] = 0.0
    data2["packing_list"]["items"][0]["qty"] = 0.0
    assert not any(i["code"] == "REQ_MISSING" for i in validate_set(data2))


def test_fr10_qty_and_unit_mismatch():
    data = _clean_set()
    data["packing_list"]["items"][0]["qty"] = 99.0
    issues = validate_set(data)
    assert any(i["code"] == "QTY_MISMATCH" and i["row_idx"] == 0 for i in issues)

    data2 = _clean_set()
    data2["packing_list"]["items"][0]["unit"] = "box"
    issues2 = validate_set(data2)
    assert any(i["code"] == "UNIT_MISMATCH" for i in issues2)
    assert not any(i["code"] == "QTY_MISMATCH" for i in issues2)


def test_fr11_weight_mismatch_and_net_gt_gross():
    data = _clean_set()
    data["bill_of_lading"]["fields"]["total_gross_wt"] = 220.0
    issues = validate_set(data)
    assert any(i["code"] == "WT_MISMATCH" for i in issues)

    data2 = _clean_set()
    data2["packing_list"]["items"][0]["net_wt"] = 250.0
    issues2 = validate_set(data2)
    assert any(i["code"] == "WT_MISMATCH" and i["row_idx"] == 0 for i in issues2)


def test_fr12_amt_total_format_and_id_mismatch():
    data = _clean_set()
    data["invoice"]["items"][0]["amount"] = 450.0
    data["packing_list"]["fields"]["invoice_no"] = "INV-999"
    data["invoice"]["norm_ok"] = {"issue_date": False}
    issues = validate_set(data)
    codes = {i["code"] for i in issues}
    assert {"AMT_MISMATCH", "TOTAL_MISMATCH", "ID_MISMATCH", "FORMAT_INVALID"}.issubset(codes)
