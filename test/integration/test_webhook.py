import hashlib
import hmac
import json
import logging
from collections.abc import Iterator
from pathlib import Path
from types import TracebackType
from typing import Any, Self

import httpx2
import pytest
from fastapi.testclient import TestClient

import main
import webhook_security


@pytest.fixture
def payload() -> dict[str, Any]:
    return {
        "repository": {"name": "Sentinel"},
        "commits": [
            {
                "id": "abc123",
                "message": "feat: adiciona notificações",
                "timestamp": "2026-12-29T18:16:37+00:00",
                "author": {"name": "Wesley Xavier"},
                "added": ["src/new.py"],
                "modified": ["README.md"],
                "removed": [],
            }
        ],
    }


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[TestClient]:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(webhook_security, "WEBHOOK_SECRET", b"test-secret")
    with TestClient(main.app, raise_server_exceptions=False) as test_client:
        yield test_client


def post_signed_payload(client: TestClient, payload: dict[str, Any]) -> httpx2.Response:
    body = json.dumps(payload).encode("utf-8")
    return post_signed_body(client, body)


def post_signed_body(client: TestClient, body: bytes) -> httpx2.Response:
    signature = hmac.new(b"test-secret", body, hashlib.sha256).hexdigest()
    return client.post(
        "/",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": f"sha256={signature}",
        },
    )


def test_receive_and_save_payload_without_forwarding(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    payload: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(main, "SEND_URL", None)
    caplog.set_level(logging.INFO, logger="sentinel.webhooks")
    raw_payload = json.dumps(payload).encode("utf-8")

    response = post_signed_body(client, raw_payload)

    assert response.status_code == 200
    assert response.json() == {"status": "Payload only saved locally"}
    assert json.loads(Path("payload.json").read_text(encoding="utf-8")) == payload
    raw_logs = list(Path("logs/webhooks").glob("*.json"))
    assert len(raw_logs) == 1
    assert raw_logs[0].name.startswith("abc123-")
    assert raw_logs[0].read_bytes() == raw_payload
    assert "timestamp=2026-12-29T18:16:37+00:00" in caplog.text
    assert "hash=abc123" in caplog.text
    assert "autor=Wesley Xavier" in caplog.text
    assert "mensagem='feat: adiciona notificações'" in caplog.text


def test_missing_signature_is_rejected(client: TestClient) -> None:
    response = client.post("/", json={})

    assert response.status_code == 401


def test_invalid_signature_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/",
        json={},
        headers={"X-Hub-Signature-256": "sha256=invalid"},
    )

    assert response.status_code == 403


def test_invalid_json_is_rejected(client: TestClient) -> None:
    response = post_signed_body(client, b"{")

    assert response.status_code == 400
    raw_logs = list(Path("logs/webhooks").glob("*.json"))
    assert len(raw_logs) == 1
    assert raw_logs[0].name.startswith("sem-hash-")
    assert raw_logs[0].read_bytes() == b"{"


def test_non_object_payload_is_rejected(client: TestClient) -> None:
    response = post_signed_body(client, json.dumps(["not", "an", "object"]).encode())

    assert response.status_code == 422


@pytest.mark.parametrize(
    "payload",
    [{}, {"commits": []}],
)
def test_payload_without_commits_is_saved_without_forwarding(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    payload: dict[str, Any],
) -> None:
    monkeypatch.setattr(main, "SEND_URL", "https://destination.invalid/message")

    response = post_signed_payload(client, payload)

    assert response.status_code == 200
    assert response.json() == {"status": "Payload saved; no commits to forward"}


def configure_failing_destination(
    monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    monkeypatch.setattr(main, "SEND_URL", "https://destination.invalid/message")
    monkeypatch.setattr(main, "CHAT_IDS", ["test-chat"])

    class FailingAsyncClient:
        async def __aenter__(self) -> Self:
            return self

        async def __aexit__(
            self,
            exc_type: type[BaseException] | None,
            exc_value: BaseException | None,
            traceback: TracebackType | None,
        ) -> None:
            return None

        async def post(
            self, url: str, params: dict[str, str | None]
        ) -> httpx2.Response:
            raise error

    monkeypatch.setattr(main.httpx2, "AsyncClient", FailingAsyncClient)


def test_destination_timeout_returns_gateway_timeout(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    payload: dict[str, Any],
) -> None:
    configure_failing_destination(
        monkeypatch, httpx2.TimeoutException("destination timed out")
    )

    response = post_signed_payload(client, payload)

    assert response.status_code == 504
    assert response.json()["detail"] == "Timed out sending the webhook"


@pytest.mark.parametrize("status_code", [400, 429, 500])
def test_telegram_api_error_returns_bad_gateway(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    payload: dict[str, Any],
    status_code: int,
) -> None:
    monkeypatch.setattr(
        main, "SEND_URL", "https://api.telegram.org/bot/test/sendMessage"
    )
    monkeypatch.setattr(main, "CHAT_IDS", ["test-chat"])

    class MockAsyncClient:
        async def __aenter__(self) -> Self:
            return self

        async def __aexit__(
            self,
            exc_type: type[BaseException] | None,
            exc_value: BaseException | None,
            traceback: TracebackType | None,
        ) -> None:
            return None

        async def post(
            self, url: str, params: dict[str, str | None]
        ) -> httpx2.Response:
            request = httpx2.Request("POST", url)
            return httpx2.Response(status_code, request=request)

    monkeypatch.setattr(main.httpx2, "AsyncClient", MockAsyncClient)

    response = post_signed_payload(client, payload)

    assert response.status_code == 502
    assert response.json()["detail"] == f"Destination returned HTTP {status_code}"


def test_destination_connection_error_returns_bad_gateway(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    payload: dict[str, Any],
) -> None:
    request = httpx2.Request("POST", "https://destination.invalid/message")
    configure_failing_destination(
        monkeypatch, httpx2.RequestError("connection failed", request=request)
    )

    response = post_signed_payload(client, payload)

    assert response.status_code == 502
    assert response.json()["detail"] == "Could not reach the webhook destination"


def test_unexpected_destination_failure_returns_internal_server_error(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    payload: dict[str, Any],
) -> None:
    configure_failing_destination(
        monkeypatch, RuntimeError("unexpected destination failure")
    )

    response = post_signed_payload(client, payload)

    assert response.status_code == 500
    assert response.text == "Internal Server Error"


def test_receive_and_forward_payload_with_mocked_client(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    payload: dict[str, Any],
) -> None:
    sent_requests: list[tuple[str, dict[str, str | None]]] = []
    monkeypatch.setattr(main, "SEND_URL", "https://destination.invalid/message")
    monkeypatch.setattr(main, "CHAT_IDS", ["test-chat"])

    class MockResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, bool]:
            return {"ok": True}

    class MockAsyncClient:
        async def __aenter__(self) -> Self:
            return self

        async def __aexit__(
            self,
            exc_type: type[BaseException] | None,
            exc_value: BaseException | None,
            traceback: TracebackType | None,
        ) -> None:
            return None

        async def post(self, url: str, params: dict[str, str | None]) -> MockResponse:
            sent_requests.append((url, params))
            return MockResponse()

    monkeypatch.setattr(main.httpx2, "AsyncClient", MockAsyncClient)

    response = post_signed_payload(client, payload)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert len(sent_requests) == 1
    url, params = sent_requests[0]
    assert url == "https://destination.invalid/message"
    assert params["chat_id"] == "test-chat"
    assert params["text"] == (
        "Repositório: Sentinel\n"
        "Hash: abc123\n"
        "Autor: Wesley Xavier\n"
        "Mensagem: feat: adiciona notificações\n"
        "Data e hora (horário de Brasília): 29/12/2026 15:16:37\n"
        'Adicionados:\n[\n  "src/new.py"\n]\n'
        'Modificados:\n[\n  "README.md"\n]\n'
        "Removidos:\n[]"
    )


def test_receive_and_forward_to_multiple_chat_ids_in_order(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    payload: dict[str, Any],
) -> None:
    sent_chat_ids: list[str] = []
    monkeypatch.setattr(main, "SEND_URL", "https://destination.invalid/message")
    monkeypatch.setattr(main, "CHAT_IDS", ["first-chat", "second-chat", "third-chat"])

    class MockResponse:
        def __init__(self, chat_id: str) -> None:
            self.chat_id = chat_id

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, str]:
            return {"chat_id": self.chat_id}

    class MockAsyncClient:
        async def __aenter__(self) -> Self:
            return self

        async def __aexit__(
            self,
            exc_type: type[BaseException] | None,
            exc_value: BaseException | None,
            traceback: TracebackType | None,
        ) -> None:
            return None

        async def post(self, url: str, params: dict[str, str | None]) -> MockResponse:
            chat_id = params["chat_id"]
            assert chat_id is not None
            sent_chat_ids.append(chat_id)
            return MockResponse(chat_id)

    monkeypatch.setattr(main.httpx2, "AsyncClient", MockAsyncClient)

    response = post_signed_payload(client, payload)

    assert response.status_code == 200
    assert sent_chat_ids == ["first-chat", "second-chat", "third-chat"]
    assert response.json() == [
        {"chat_id": "first-chat"},
        {"chat_id": "second-chat"},
        {"chat_id": "third-chat"},
    ]


def test_forwarding_without_chat_ids_returns_server_error(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    payload: dict[str, Any],
) -> None:
    monkeypatch.setattr(main, "SEND_URL", "https://destination.invalid/message")
    monkeypatch.setattr(main, "CHAT_IDS", [])

    response = post_signed_payload(client, payload)

    assert response.status_code == 500
    assert response.json()["detail"] == "No chat IDs configured for webhook forwarding"
