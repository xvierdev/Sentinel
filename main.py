import hashlib
import hmac
import json
import os

import aiofiles
from fastapi import Depends, FastAPI, Header, HTTPException, Request

app = FastAPI()

WEBHOOK_SECRET = os.getenv("GITHUB_WEBHOOK_SECRET", "").encode("utf-8")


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


app = FastAPI()


@app.post("/", dependencies=[Depends(verify_github_signature)])
async def get_webhooks(request: Request):
    payload = await request.json()
    async with aiofiles.open("payload.json", "w", encoding="utf-8") as file:
        await file.write(json.dumps(payload, indent=4, ensure_ascii=False))
    event = request.headers.get("X-GitHub-Event")
    print(f"Webhook authenticated! Event: {event}")
    return payload
