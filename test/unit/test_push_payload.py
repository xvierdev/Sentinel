from typing import Any

import pytest
from fastapi import HTTPException

from push_payload import format_push_message, validate_push_payload


def sample_commit() -> dict[str, Any]:
    return {
        "id": "abc123",
        "message": "feat: adiciona notificações",
        "timestamp": "2026-12-29T18:16:37+00:00",
        "author": {"name": "Wesley Xavier"},
        "added": ["src/new.py"],
        "modified": ["README.md"],
        "removed": ["old.py"],
    }


def sample_payload() -> dict[str, Any]:
    return {
        "repository": {"name": "Sentinel"},
        "commits": [sample_commit()],
    }


def test_format_push_payload_in_portuguese() -> None:
    payload = sample_payload()
    payload["commits"][0]["added"] = ["src/new.py", "src/notifications.py"]
    payload["commits"][0]["modified"] = ["README.md", "pyproject.toml"]
    payload["commits"][0]["removed"] = ["old.py", "legacy.py"]
    push = validate_push_payload(payload)

    assert push is not None
    assert format_push_message(push) == (
        "Repositório: Sentinel\n"
        "Hash: abc123\n"
        "Autor: Wesley Xavier\n"
        "Mensagem: feat: adiciona notificações\n"
        "Data e hora (horário de Brasília): 29/12/2026 15:16:37\n"
        "Adicionados:\n"
        "[\n"
        '  "src/new.py",\n'
        '  "src/notifications.py"\n'
        "]\n"
        "Modificados:\n"
        "[\n"
        '  "README.md",\n'
        '  "pyproject.toml"\n'
        "]\n"
        "Removidos:\n"
        "[\n"
        '  "old.py",\n'
        '  "legacy.py"\n'
        "]"
    )


def test_format_push_payload_keeps_empty_file_lists() -> None:
    commit = sample_commit()
    commit.update(
        {
            "timestamp": "2026-12-29T15:16:37-03:00",
            "added": [],
            "modified": [],
            "removed": [],
        }
    )
    payload: dict[str, object] = {
        "repository": {"name": "Sentinel"},
        "commits": [commit],
    }

    push = validate_push_payload(payload)

    assert push is not None
    message = format_push_message(push)
    assert "Adicionados:\n[]" in message
    assert "Modificados:\n[]" in message
    assert "Removidos:\n[]" in message


def test_format_empty_commit_list() -> None:
    assert format_push_message({"name": "Sentinel", "commits": []}) == ""


@pytest.mark.parametrize(
    "timestamp",
    ["not-a-timestamp", "2026-12-29T15:16:37"],
)
def test_reject_invalid_or_timezone_naive_timestamp(timestamp: str) -> None:
    payload = sample_payload()
    payload["commits"][0]["timestamp"] = timestamp

    with pytest.raises(HTTPException) as error:
        validate_push_payload(payload)

    assert error.value.status_code == 422


def test_missing_commits_returns_none() -> None:
    assert validate_push_payload({}) is None


def test_non_array_commits_is_rejected() -> None:
    with pytest.raises(HTTPException) as error:
        validate_push_payload({"commits": "not-an-array"})

    assert error.value.status_code == 422


def test_empty_commits_returns_none() -> None:
    assert validate_push_payload({"commits": []}) is None


@pytest.mark.parametrize(
    "repository",
    [None, {"name": 123}],
)
def test_invalid_repository_is_rejected(repository: object) -> None:
    with pytest.raises(HTTPException) as error:
        validate_push_payload({"repository": repository, "commits": [sample_commit()]})

    assert error.value.status_code == 422


def test_non_object_commit_is_rejected() -> None:
    with pytest.raises(HTTPException) as error:
        validate_push_payload({"repository": {"name": "Sentinel"}, "commits": [None]})

    assert error.value.status_code == 422


def test_missing_commit_fields_are_rejected() -> None:
    commit = sample_commit()
    del commit["id"]

    with pytest.raises(HTTPException) as error:
        validate_push_payload({"repository": {"name": "Sentinel"}, "commits": [commit]})

    assert error.value.status_code == 422


@pytest.mark.parametrize(
    "file_changes",
    ["not-an-array", [123]],
)
def test_invalid_commit_file_changes_are_rejected(file_changes: object) -> None:
    commit = sample_commit()
    commit["added"] = file_changes

    with pytest.raises(HTTPException) as error:
        validate_push_payload({"repository": {"name": "Sentinel"}, "commits": [commit]})

    assert error.value.status_code == 422
