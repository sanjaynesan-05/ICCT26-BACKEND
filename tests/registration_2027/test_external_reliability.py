import asyncio
import io

import pytest
from fastapi import UploadFile
from cloudinary.exceptions import GeneralError

from app.utils import cloudinary_reliable, email_reliable


def test_cloudinary_wrapped_timeout_retries_and_rewinds(monkeypatch):
    offsets = []
    calls = 0

    def upload(stream, **kwargs):
        nonlocal calls
        offsets.append(stream.tell())
        calls += 1
        if calls < 3:
            stream.read(2)
            raise GeneralError("Unexpected error ConnectTimeoutError")
        return {"secure_url": "https://res.cloudinary.com/test/file"}

    async def no_wait(_):
        pass

    monkeypatch.setattr(cloudinary_reliable.cloudinary.uploader, "upload", upload)
    monkeypatch.setattr(cloudinary_reliable.asyncio, "sleep", no_wait)
    up = UploadFile(file=io.BytesIO(b"receipt-data"), filename="receipt.png")
    result = asyncio.run(cloudinary_reliable.upload_with_retry(up, "test", max_retries=2))
    assert result.endswith("/file")
    assert calls == 3 and offsets == [0, 0, 0]


def test_cloudinary_wrapped_timeout_exhaustion_is_bounded(monkeypatch):
    calls = 0

    def upload(*_args, **_kwargs):
        nonlocal calls
        calls += 1
        raise GeneralError("Unexpected error ConnectTimeoutError")

    async def no_wait(_):
        pass

    monkeypatch.setattr(cloudinary_reliable.cloudinary.uploader, "upload", upload)
    monkeypatch.setattr(cloudinary_reliable.asyncio, "sleep", no_wait)
    up = UploadFile(file=io.BytesIO(b"receipt-data"), filename="receipt.png")
    with pytest.raises(cloudinary_reliable.CloudinaryUploadError):
        asyncio.run(cloudinary_reliable.upload_with_retry(up, "test", max_retries=2))
    assert calls == 3


def test_smtp_connection_failure_returns_false(monkeypatch):
    class BrokenSMTP:
        def __init__(self, *args, **kwargs):
            raise OSError("connection refused")

    monkeypatch.setattr(email_reliable.smtplib, "SMTP", BrokenSMTP)
    monkeypatch.setattr(type(email_reliable.settings), "SMTP_ENABLED", property(lambda self: True))
    monkeypatch.setattr(email_reliable.asyncio, "sleep", lambda _: asyncio.sleep(0))
    result = asyncio.run(email_reliable.send_email_with_retry("x@example.com", "test", "body", max_retries=0))
    assert result is False


def test_cloudinary_rename_uses_explicit_resource_type(monkeypatch):
    from app.utils.cloudinary_upload import CloudinaryUploader

    seen = []

    def rename(source, destination, **kwargs):
        seen.append((source, destination, kwargs["resource_type"]))
        return {"secure_url": "https://res.cloudinary.com/test/raw/upload/new.pdf"}

    monkeypatch.setattr("app.utils.cloudinary_upload.cloudinary.uploader.rename", rename)
    result = asyncio.run(CloudinaryUploader().move_to_confirmed(
        "ICCT-006", "payment_receipt", "raw", "icct27/pending/key/payment_receipt.pdf"
    ))
    assert result.endswith("new.pdf")
    assert seen == [
        ("icct27/pending/key/payment_receipt.pdf",
         "icct27/confirmed/ICCT-006/ICCT-006_payment_receipt.pdf", "raw")
    ]


def test_cloudinary_asset_url_extracts_actual_public_id():
    from app.utils.cloudinary_upload import parse_cloudinary_asset_url

    assert parse_cloudinary_asset_url(
        "https://res.cloudinary.com/demo/image/upload/v123/icct27/pending/key/payment_receipt.png"
    ) == ("image", "icct27/pending/key/payment_receipt")
    assert parse_cloudinary_asset_url(
        "https://res.cloudinary.com/demo/raw/upload/v456/icct27/pending/key/receipt.pdf"
    ) == ("raw", "icct27/pending/key/receipt.pdf")
