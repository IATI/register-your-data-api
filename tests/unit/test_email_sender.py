import asyncio
from typing import Any

import pytest
from azure.communication.email import EmailClient

from register_your_data_api.background_tasks import send_email_async
from register_your_data_api.email_generator import Email
from register_your_data_api.email_sender import AzureEmailSender, EmailSender


class FakeAzureClient:
    """Stands in for Azure's EmailClient: keeps the message instead of sending it."""

    def __init__(self) -> None:
        self.sent: dict[str, Any] | None = None

    def begin_send(self, message: dict[str, Any]) -> None:
        self.sent = message


class FakeSender(EmailSender):
    """Stands in for AzureEmailSender: keeps the Email instead of sending it."""

    def __init__(self) -> None:
        self.sent: Email | None = None

    def send(self, email: Email) -> None:
        self.sent = email


def _make_email(reply_to_email: str | None = None) -> Email:
    return Email(
        from_name="IATI Register Your Data",
        from_email="donotreply@iatistandard.org",
        to_name="IATI Support",
        to_email="support@iatistandard.org",
        subject="Test subject",
        content_text="Test text",
        content_html="<p>Test html</p>",
        reply_to_email=reply_to_email,
    )


def _make_azure_sender(monkeypatch: pytest.MonkeyPatch, fake_client: FakeAzureClient) -> AzureEmailSender:
    monkeypatch.setattr(EmailClient, "from_connection_string", lambda cs: fake_client)
    return AzureEmailSender("fake-connection-string")


def test_send_without_reply_to_uses_sender_address(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_client = FakeAzureClient()
    sender = _make_azure_sender(monkeypatch, fake_client)
    sender.send(_make_email())
    assert fake_client.sent is not None
    assert fake_client.sent["replyTo"] == [
        {"address": "donotreply@iatistandard.org", "displayName": "IATI Register Your Data"}
    ]


def test_send_with_reply_to_uses_reply_to_address(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_client = FakeAzureClient()
    sender = _make_azure_sender(monkeypatch, fake_client)
    sender.send(_make_email(reply_to_email="alex.admin@example.org"))
    assert fake_client.sent is not None
    assert fake_client.sent["replyTo"] == [{"address": "alex.admin@example.org"}]


def test_invalid_reply_to_is_dropped_but_email_still_sent() -> None:
    fake_sender = FakeSender()
    asyncio.run(send_email_async(fake_sender, "trace-123", _make_email("not-an-email")))  # type: ignore[arg-type]
    assert fake_sender.sent is not None
    assert fake_sender.sent.reply_to_email is None


def test_valid_reply_to_is_kept_when_email_sent() -> None:
    fake_sender = FakeSender()
    email = _make_email("alex.admin@example.org")
    asyncio.run(send_email_async(fake_sender, "trace-123", email))  # type: ignore[arg-type]
    assert fake_sender.sent is not None
    assert fake_sender.sent.reply_to_email == "alex.admin@example.org"
