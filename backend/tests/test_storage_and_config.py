import io
from unittest.mock import MagicMock

import pytest

from app.core.config import Settings
from app.core.crypto import BlockchainAnchorService
from app.services.storage import StorageService


def test_local_storage_roundtrip_and_traversal_guard(tmp_path, monkeypatch):
    monkeypatch.setattr("app.services.storage.settings.STORAGE_BACKEND", "local")
    monkeypatch.setattr("app.services.storage.settings.LOCAL_STORAGE_DIR", str(tmp_path))

    svc = StorageService()
    ref = svc.save_bytes("transcripts/sample.pdf", b"%PDF-1.4 test", content_type="application/pdf")
    assert svc.exists(ref)
    assert svc.read_bytes(ref) == b"%PDF-1.4 test"
    assert svc.presign_download_url(ref) is None

    svc.delete(ref)
    assert not svc.exists(ref)

    with pytest.raises(ValueError):
        svc.save_bytes("../escape.txt", b"bad")


def test_s3_storage_roundtrip_with_mock_client(monkeypatch):
    monkeypatch.setattr("app.services.storage.settings.STORAGE_BACKEND", "s3")
    monkeypatch.setattr("app.services.storage.settings.AWS_S3_BUCKET", "eduvault-test-bucket")

    fake_s3 = MagicMock()
    fake_s3.get_object.return_value = {"Body": io.BytesIO(b"s3-pdf-bytes")}
    fake_s3.generate_presigned_url.return_value = "https://s3.example.com/presigned"

    svc = StorageService()
    monkeypatch.setattr(svc, "_get_s3_client", lambda: fake_s3)

    ref = svc.save_bytes("transcripts/doc1.pdf", b"s3-pdf-bytes", content_type="application/pdf")
    assert ref == "s3://eduvault-test-bucket/transcripts/doc1.pdf"
    fake_s3.put_object.assert_called_once()

    assert svc.exists(ref)
    assert svc.read_bytes(ref) == b"s3-pdf-bytes"
    assert svc.presign_download_url(ref, filename="doc1.pdf") == "https://s3.example.com/presigned"
    svc.delete(ref)
    fake_s3.delete_object.assert_called_once_with(Bucket="eduvault-test-bucket", Key="transcripts/doc1.pdf")


def test_blockchain_anchor_gateway_and_fallback(monkeypatch):
    svc = BlockchainAnchorService()

    monkeypatch.setattr("app.core.crypto.settings.BLOCKCHAIN_ANCHOR_ENABLED", False)
    assert svc.anchor_credential("VERIF-1", "abc") is None

    monkeypatch.setattr("app.core.crypto.settings.BLOCKCHAIN_ANCHOR_ENABLED", True)
    monkeypatch.setattr("app.core.crypto.settings.HYPERLEDGER_GATEWAY_URL", "")
    dev_tx = svc.anchor_credential("VERIF-1", "abc")
    assert dev_tx is not None and dev_tx.startswith("hlf-tx-")

    mock_resp = MagicMock()
    mock_resp.json.return_value = {"tx_id": "hlf-live-999"}
    monkeypatch.setattr("app.core.crypto.settings.HYPERLEDGER_GATEWAY_URL", "https://hlf.example.com")
    monkeypatch.setattr("app.core.crypto.httpx.post", lambda *a, **kw: mock_resp)
    assert svc.anchor_credential("VERIF-1", "abc") == "hlf-live-999"


def test_production_settings_validation():
    s_bad_jwt = Settings(APP_ENV="production", JWT_SECRET_KEY="short", KEY_ENCRYPTION_MASTER_SECRET="custom-master-secret-32chars!!")
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        s_bad_jwt.validate_production_settings()

    s_bad_s3 = Settings(
        APP_ENV="production",
        JWT_SECRET_KEY="a" * 40,
        KEY_ENCRYPTION_MASTER_SECRET="b" * 40,
        STORAGE_BACKEND="s3",
        AWS_S3_BUCKET="",
    )
    with pytest.raises(RuntimeError, match="AWS_S3_BUCKET"):
        s_bad_s3.validate_production_settings()

    s_ok = Settings(
        APP_ENV="production",
        JWT_SECRET_KEY="a" * 40,
        KEY_ENCRYPTION_MASTER_SECRET="b" * 40,
        STORAGE_BACKEND="s3",
        AWS_S3_BUCKET="my-prod-bucket",
    )
    s_ok.validate_production_settings()
