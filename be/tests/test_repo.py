import pytest
from app.core.db import make_engine, make_session_factory
from app.models.db import Base
from app.repo.evals import EvalRepo
from app.repo.runs import RunRepo
from app.repo.sets import SetRepo
from sqlalchemy.exc import IntegrityError


@pytest.fixture()
def db_session():
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_factory = make_session_factory(engine)
    session = session_factory()
    try:
        yield session
        session.commit()
    finally:
        session.close()


def test_create_set_and_list_order_and_filter(db_session):
    repo = SetRepo(db_session)
    s1 = repo.create(name="Lot-001")
    s2 = repo.create(name="Lot-002")
    repo.set_status(s2, "review")
    db_session.flush()

    all_sets, total = repo.list_sets()
    assert total == 2
    assert [s.id for s in all_sets] == [s2.id, s1.id]

    review_sets, r_total = repo.list_sets(status="review")
    assert r_total == 1
    assert review_sets[0].id == s2.id


def test_unique_doc_type_per_set(db_session):
    repo = SetRepo(db_session)
    doc_set = repo.create(name="Lot-Unique")
    repo.add_doc(
        set_id=doc_set.id,
        doc_type="invoice",
        orig_name="inv.pdf",
        file_path="data/uploads/1.pdf",
        mime_type="application/pdf",
        file_hash="abc123",
    )
    with pytest.raises(IntegrityError):
        repo.add_doc(
            set_id=doc_set.id,
            doc_type="invoice",
            orig_name="inv2.pdf",
            file_path="data/uploads/2.pdf",
            mime_type="application/pdf",
            file_hash="def456",
        )
    db_session.rollback()


def test_field_val_model_immutable_on_manual_edit_and_restore(db_session):
    set_repo = SetRepo(db_session)
    run_repo = RunRepo(db_session)

    doc_set = set_repo.create(name="Lot-Field")
    doc = set_repo.add_doc(
        set_id=doc_set.id,
        doc_type="invoice",
        orig_name="inv.pdf",
        file_path="data/uploads/1.pdf",
        mime_type="application/pdf",
        file_hash="hash1",
    )
    run = run_repo.create_run(set_id=doc_set.id, method="A", ocr_engine="tesseract")
    field = run_repo.add_field(
        run_id=run.id,
        doc_id=doc.id,
        key="invoice_no",
        val_model="INV-100",
        raw_text="INV-100",
        conf=0.95,
        bbox=[10.0, 20.0, 100.0, 40.0],
        page=1,
    )

    assert field.val_model == "INV-100"
    assert field.val_cur == "INV-100"
    assert field.source == "model"

    run_repo.update_field_manual(field, "INV-101")
    assert field.val_model == "INV-100"
    assert field.val_cur == "INV-101"
    assert field.source == "manual"

    run_repo.restore_field(field)
    assert field.val_model == "INV-100"
    assert field.val_cur == "INV-100"
    assert field.source == "model"


def test_ocr_cache_lookup_and_issues_replace(db_session):
    set_repo = SetRepo(db_session)
    run_repo = RunRepo(db_session)

    doc_set = set_repo.create(name="Lot-Cache")
    doc = set_repo.add_doc(
        set_id=doc_set.id,
        doc_type="packing_list",
        orig_name="pl.png",
        file_path="data/uploads/pl.png",
        mime_type="image/png",
        file_hash="same_hash",
    )
    assert set_repo.find_cached_ocr("same_hash", "paddle") is None

    set_repo.save_ocr(doc, "paddle", {"pages": [], "text": "ok"}, 12.5)
    cached = set_repo.find_cached_ocr("same_hash", "paddle")
    assert cached is not None
    assert cached.id == doc.id

    run = run_repo.create_run(set_id=doc_set.id, method="A", ocr_engine="tesseract")
    issues = run_repo.replace_issues(
        doc_set.id,
        run.id,
        [{"code": "DOC_MISSING", "severity": "error", "message": "Missing bill_of_lading"}],
    )
    assert len(issues) == 1
    assert set_repo.count_open_issues([doc_set.id]) == {doc_set.id: 1}


def test_eval_repo_create_and_list(db_session):
    eval_repo = EvalRepo(db_session)
    rec = eval_repo.create(
        method="A",
        ocr_engine="tesseract",
        split="val",
        config_json={"seed": 42},
        hw_json={"cpu": "i5"},
        f1=0.85,
        precision=0.88,
        recall=0.82,
        status="done",
    )
    rows = eval_repo.list_all(split="val")
    assert len(rows) == 1
    assert rows[0].id == rec.id
    assert rows[0].f1 == 0.85
