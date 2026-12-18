import pytest

from eval.make_fixtures import make_all
from tests.pdf_factory import scanned_pdf, two_column_pdf


@pytest.fixture(scope="module")
def fixtures(tmp_path_factory):
    return make_all(tmp_path_factory.mktemp("fx"))


def _upload(client, data: bytes, name="x.pdf", **form):
    return client.post("/v1/documents?wait=true", files={"file": (name, data, "application/pdf")}, data=form)


@pytest.mark.parametrize("name,status,code", [
    ("encrypted", 422, "PDF_ENCRYPTED"),
    ("corrupt", 422, "PDF_CORRUPT"),
    ("empty", 422, "PDF_EMPTY"),
    ("not_a_pdf", 415, "UNSUPPORTED_MEDIA_TYPE"),
])
def test_validation_errors(client, fixtures, name, status, code):
    r = _upload(client, fixtures[name].read_bytes())
    assert r.status_code == status, r.text
    assert r.json()["error"]["code"] == code


def test_missing_file(client):
    r = client.post("/v1/documents")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "MISSING_FILE"


def test_encrypted_with_password(client, fixtures):
    r = _upload(client, fixtures["encrypted"].read_bytes(), password="secret")
    assert r.status_code == 200, r.text
    assert r.json()["status"] in ("ready", "ready_with_warnings")
    r = _upload(client, fixtures["encrypted"].read_bytes(), password="wrong")
    assert r.json()["error"]["code"] in ("PDF_PASSWORD_INVALID",) or r.json().get("deduplicated")


def test_two_column_ingestion(client):
    data = two_column_pdf()
    r = _upload(client, data, name="two_col.pdf")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] in ("ready", "ready_with_warnings"), body
    doc_id = body["doc_id"]
    info = client.get(f"/v1/documents/{doc_id}").json()
    assert info["pages"]["digital"] == 2
    assert info["elements"]["chunks"] >= 1
    els = client.get(f"/v1/documents/{doc_id}/elements", params={"page": 1}).json()["elements"]
    types = {e["element_type"] for e in els}
    assert "heading" in types and "sidebar" in types
    assert any(e["element_type"] in ("header", "footer") for e in els)
    paras = [e for e in els if e["element_type"] == "paragraph"]
    # left column must come before right column in reading order
    joined = " ".join(e["text"] for e in paras)
    assert joined.index("modular system that ends") < joined.index("single sorting hall")
    for e in els:
        assert len(e["bbox"]) == 4 and e["bbox"][2] > e["bbox"][0]
    # dedup
    r2 = _upload(client, data, name="again.pdf")
    assert r2.json()["deduplicated"] is True and r2.json()["doc_id"] == doc_id


def test_scanned_page_ocr(client):
    r = _upload(client, scanned_pdf(), name="scan.pdf")
    assert r.status_code == 200, r.text
    doc_id = r.json()["doc_id"]
    info = client.get(f"/v1/documents/{doc_id}").json()
    assert info["pages"]["scanned"] == 1 and info["pages"]["digital"] == 1
    els = client.get(f"/v1/documents/{doc_id}/elements", params={"page": 2}).json()["elements"]
    text = " ".join(e["text"] for e in els)
    assert "4,250" in text or "4250" in text
    assert all(e["source"] == "ocr" for e in els)


def test_blank_pages(client, fixtures):
    r = _upload(client, fixtures["blank_pages"].read_bytes(), name="blank.pdf")
    assert r.status_code == 200, r.text
    info = client.get(f"/v1/documents/{r.json()['doc_id']}").json()
    assert info["pages"]["empty"] == 3
    assert info["status"] == "ready_with_warnings"
    assert any(w["code"] == "NO_EXTRACTABLE_CONTENT" for w in info["warnings"])


def test_unknown_document(client):
    r = client.get("/v1/documents/d_nothere")
    assert r.status_code == 404 and r.json()["error"]["code"] == "DOCUMENT_NOT_FOUND"
