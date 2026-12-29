import json
from datetime import datetime
from typing import TypedDict
from zoneinfo import ZoneInfo

from fastapi import HTTPException


class CommitPayload(TypedDict):
    hash: str
    message: str
    timestamp: str
    author: str
    added: list[str]
    modified: list[str]
    removed: list[str]


class PushPayload(TypedDict):
    name: str
    commits: list[CommitPayload]


BRAZIL_TIMEZONE = ZoneInfo("America/Sao_Paulo")


def format_brazilian_timestamp(timestamp: str) -> str:
    try:
        parsed_timestamp = datetime.fromisoformat(timestamp)
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail="Invalid GitHub push payload: commit timestamp is invalid",
        ) from error

    if parsed_timestamp.tzinfo is None:
        raise HTTPException(
            status_code=422,
            detail="Invalid GitHub push payload: commit timestamp must include a timezone",
        )

    return parsed_timestamp.astimezone(BRAZIL_TIMEZONE).strftime("%d/%m/%Y %H:%M:%S")


def format_file_list(paths: list[str]) -> str:
    return json.dumps(paths, indent=2, ensure_ascii=False)


def format_push_message(payload: PushPayload) -> str:
    commit_messages = []
    for commit in payload["commits"]:
        commit_messages.append(
            "\n".join(
                (
                    f"Repositório: {payload['name']}",
                    f"Hash: {commit['hash']}",
                    f"Autor: {commit['author']}",
                    f"Mensagem: {commit['message']}",
                    f"Data e hora (horário de Brasília): {commit['timestamp']}",
                    f"Adicionados:\n{format_file_list(commit['added'])}",
                    f"Modificados:\n{format_file_list(commit['modified'])}",
                    f"Removidos:\n{format_file_list(commit['removed'])}",
                )
            )
        )
    return "\n\n".join(commit_messages)


def validate_push_payload(payload: dict[str, object]) -> PushPayload | None:
    commits = payload.get("commits")
    if commits is None:
        return None
    if not isinstance(commits, list):
        raise HTTPException(
            status_code=422,
            detail="Invalid webhook payload: commits must be an array",
        )
    if not commits:
        return None

    repository = payload.get("repository")
    if not isinstance(repository, dict):
        raise HTTPException(
            status_code=422,
            detail="Invalid GitHub push payload: repository name is missing or invalid",
        )
    repository_name = repository.get("name")
    if not isinstance(repository_name, str):
        raise HTTPException(
            status_code=422,
            detail="Invalid GitHub push payload: repository name is missing or invalid",
        )

    commit_payloads: list[CommitPayload] = []
    for commit in commits:
        if not isinstance(commit, dict):
            raise HTTPException(
                status_code=422,
                detail="Invalid webhook payload: each commit must be an object",
            )

        commit_hash = commit.get("id")
        message = commit.get("message")
        timestamp = commit.get("timestamp")
        author = commit.get("author")
        author_name = author.get("name") if isinstance(author, dict) else None
        if (
            not isinstance(commit_hash, str)
            or not isinstance(message, str)
            or not isinstance(timestamp, str)
            or not isinstance(author_name, str)
        ):
            raise HTTPException(
                status_code=422,
                detail="Invalid GitHub push payload: required commit fields are missing or invalid",
            )

        file_changes: dict[str, list[str]] = {}
        for field in ("added", "modified", "removed"):
            paths = commit.get(field)
            if not isinstance(paths, list):
                raise HTTPException(
                    status_code=422,
                    detail="Invalid GitHub push payload: required commit fields are missing or invalid",
                )

            validated_paths = []
            for path in paths:
                if not isinstance(path, str):
                    raise HTTPException(
                        status_code=422,
                        detail="Invalid GitHub push payload: commit file paths must be strings",
                    )
                validated_paths.append(path)
            file_changes[field] = validated_paths

        commit_payloads.append(
            {
                "hash": commit_hash,
                "message": message,
                "timestamp": format_brazilian_timestamp(timestamp),
                "author": author_name,
                "added": file_changes["added"],
                "modified": file_changes["modified"],
                "removed": file_changes["removed"],
            }
        )

    return {"name": repository_name, "commits": commit_payloads}
