import json
import os

import aiofiles
import httpx2
from fastapi import Depends, FastAPI, HTTPException, Request

from push_payload import format_push_message, validate_push_payload
from webhook_logging import log_received_webhook, save_raw_webhook_payload
from webhook_security import verify_github_signature

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

SEND_URL = os.getenv("SEND_URL")
CHAT_ID = os.getenv("CHAT_ID")


@app.post("/", dependencies=[Depends(verify_github_signature)])
async def get_webhooks(request: Request):
    raw_payload = await request.body()
    try:
        payload = json.loads(raw_payload)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        await save_raw_webhook_payload(raw_payload, None)
        log_received_webhook(None)
        raise HTTPException(
            status_code=400, detail="Request body must contain valid JSON"
        ) from error

    await save_raw_webhook_payload(raw_payload, payload)
    log_received_webhook(payload)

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

    message = format_push_message(commit_info)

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
