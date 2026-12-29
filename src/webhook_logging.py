import logging
import re
from pathlib import Path
from uuid import uuid4

import aiofiles

logger = logging.getLogger("sentinel.webhooks")
logger.setLevel(logging.INFO)

RAW_WEBHOOK_LOG_DIR = Path("logs/webhooks")
COMMIT_HASH_PATTERN = re.compile(r"[0-9a-fA-F]{1,64}\Z")


def get_payload_commit_hash(payload: object) -> str | None:
    if not isinstance(payload, dict):
        return None

    after = payload.get("after")
    if isinstance(after, str) and COMMIT_HASH_PATTERN.fullmatch(after):
        return after

    commits = payload.get("commits")
    if not isinstance(commits, list):
        return None

    for commit in reversed(commits):
        if not isinstance(commit, dict):
            continue
        commit_hash = commit.get("id")
        if isinstance(commit_hash, str) and COMMIT_HASH_PATTERN.fullmatch(commit_hash):
            return commit_hash

    return None


async def save_raw_webhook_payload(
    raw_payload: bytes,
    payload: object,
    log_directory: Path = RAW_WEBHOOK_LOG_DIR,
) -> Path:
    log_directory.mkdir(parents=True, exist_ok=True)
    commit_hash = get_payload_commit_hash(payload)
    filename_hash = commit_hash or "sem-hash"
    log_path = log_directory / f"{filename_hash}-{uuid4().hex}.json"

    async with aiofiles.open(log_path, "wb") as file:
        await file.write(raw_payload)

    return log_path


def log_received_webhook(payload: object) -> None:
    if not isinstance(payload, dict):
        logger.info("Webhook recebido sem objeto JSON")
        return

    commits = payload.get("commits")
    if not isinstance(commits, list) or not commits:
        logger.info("Webhook recebido sem commits")
        return

    for commit in commits:
        if not isinstance(commit, dict):
            logger.warning("Webhook recebido com item de commit inválido")
            continue

        author = commit.get("author")
        author_name = author.get("name") if isinstance(author, dict) else None
        timestamp = commit.get("timestamp")
        commit_hash = commit.get("id")
        message = commit.get("message")
        logger.info(
            "Webhook recebido | timestamp=%s | hash=%s | autor=%s | mensagem=%r",
            timestamp if isinstance(timestamp, str) else "ausente",
            commit_hash if isinstance(commit_hash, str) else "ausente",
            author_name if isinstance(author_name, str) else "ausente",
            message if isinstance(message, str) else "ausente",
        )
