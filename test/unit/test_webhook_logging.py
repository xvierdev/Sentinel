import logging

import pytest

from webhook_logging import get_payload_commit_hash, log_received_webhook


def test_get_payload_commit_hash_prefers_push_head_hash() -> None:
    payload = {
        "after": "a" * 40,
        "commits": [{"id": "b" * 40}],
    }

    assert get_payload_commit_hash(payload) == "a" * 40


def test_get_payload_commit_hash_uses_last_valid_commit_hash() -> None:
    payload = {
        "commits": [
            {"id": "a" * 40},
            None,
            {"id": "b" * 40},
        ]
    }

    assert get_payload_commit_hash(payload) == "b" * 40


def test_get_payload_commit_hash_rejects_unsafe_or_missing_hashes() -> None:
    assert get_payload_commit_hash(None) is None
    assert get_payload_commit_hash({"after": "../unsafe"}) is None
    assert get_payload_commit_hash({"commits": "invalid"}) is None
    assert get_payload_commit_hash({"commits": [None]}) is None


def test_log_received_webhook_reports_missing_commits(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="sentinel.webhooks")

    log_received_webhook({"repository": {"name": "Sentinel"}})

    assert "Webhook recebido sem commits" in caplog.text


def test_log_received_webhook_reports_malformed_payloads(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="sentinel.webhooks")

    log_received_webhook(None)
    log_received_webhook({"commits": [None]})

    assert "Webhook recebido sem objeto JSON" in caplog.text
    assert "Webhook recebido com item de commit inválido" in caplog.text


def test_log_received_webhook_handles_missing_commit_fields(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="sentinel.webhooks")

    log_received_webhook({"commits": [{"id": 123, "author": "unknown"}]})

    assert "timestamp=ausente" in caplog.text
    assert "hash=ausente" in caplog.text
    assert "autor=ausente" in caplog.text
    assert "mensagem='ausente'" in caplog.text
