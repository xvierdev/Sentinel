import hashlib
import hmac
import json
import os

import aiofiles
import httpx2
from fastapi import Depends, FastAPI, Header, HTTPException, Request

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

WEBHOOK_SECRET = os.getenv("GITHUB_WEBHOOK_SECRET", "").encode("utf-8")
SEND_URL = os.getenv("SEND_URL")
CHAT_ID = os.getenv("CHAT_ID")


async def verify_github_signature(
    request: Request,
    x_hub_signature_256: str | None = Header(default=None),
):
    if not x_hub_signature_256:
        raise HTTPException(
            status_code=401, detail="Missing X-Hub-Signature-256 header"
        )

    raw_body = await request.body()

    mac = hmac.new(WEBHOOK_SECRET, msg=raw_body, digestmod=hashlib.sha256)
    expected_signature = f"sha256={mac.hexdigest()}"

    if not hmac.compare_digest(expected_signature, x_hub_signature_256):
        raise HTTPException(status_code=403, detail="Invalid signature")


def validate_push_payload(payload: dict[str, object]) -> dict[str, object] | None:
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
    if (
        not isinstance(repository, dict)
        or not isinstance(repository.get("name"), str)
    ):
        raise HTTPException(
            status_code=422,
            detail="Invalid GitHub push payload: repository name is missing or invalid",
        )

    commit_payloads: list[dict[str, object]] = []
    for commit in commits:
        if not isinstance(commit, dict):
            raise HTTPException(
                status_code=422,
                detail="Invalid webhook payload: each commit must be an object",
            )

        author = commit.get("author")
        if (
            not isinstance(commit.get("message"), str)
            or not isinstance(commit.get("timestamp"), str)
            or not isinstance(author, dict)
            or not isinstance(author.get("name"), str)
            or any(
                not isinstance(commit.get(field), list)
                for field in ("added", "removed", "modified")
            )
        ):
            raise HTTPException(
                status_code=422,
                detail="Invalid GitHub push payload: required commit fields are missing or invalid",
            )

        commit_payload: dict[str, object] = {}
        if commit["message"]:
            commit_payload["message"] = commit["message"]
        if commit["timestamp"]:
            commit_payload["timestamp"] = commit["timestamp"]
        if author["name"]:
            commit_payload["author"] = author["name"]

        for field in ("added", "removed", "modified"):
            if commit[field]:
                commit_payload[field] = commit[field]

        commit_payloads.append(commit_payload)

    send_payload: dict[str, object] = {"commits": commit_payloads}
    if repository["name"]:
        send_payload["name"] = repository["name"]

    return send_payload


@app.post("/", dependencies=[Depends(verify_github_signature)])
async def get_webhooks(request: Request):
    try:
        payload = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise HTTPException(
            status_code=400, detail="Request body must contain valid JSON"
        ) from error

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=422, detail="Webhook payload must be a JSON object"
        )

    async with aiofiles.open("payload.json", "w", encoding="utf-8") as file:
        await file.write(json.dumps(payload, indent=4, ensure_ascii=False))

    if not SEND_URL:
        return {"status": "Payload only saved locally"}

    commit_info = validate_push_payload(payload)
    if commit_info is None:
        return {"status": "Payload saved; no commits to forward"}

    repository_name = commit_info.get("name", "")
    message = (
        f"repository name: {repository_name}\n"
        f"{json.dumps(commit_info, indent=2, ensure_ascii=False)}"
    )

    try:
        async with httpx2.AsyncClient() as client:
            response = await client.post(
                SEND_URL,
                params={
                    "chat_id": CHAT_ID,
                    "text": message,
                },
            )
            response.raise_for_status()
            return response.json()

    except httpx2.TimeoutException as error:
        raise HTTPException(
            status_code=504, detail="Timed out sending the webhook"
        ) from error

    except httpx2.HTTPStatusError as error:
        raise HTTPException(
            status_code=502,
            detail=f"Destination returned HTTP {error.response.status_code}",
        ) from error

    except httpx2.RequestError as error:
        raise HTTPException(
            status_code=502, detail="Could not reach the webhook destination"
        ) from error
