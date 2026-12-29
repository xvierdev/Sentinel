import hashlib
import hmac
import os

from fastapi import Header, HTTPException, Request

WEBHOOK_SECRET = os.getenv("GITHUB_WEBHOOK_SECRET", "").encode("utf-8")


async def verify_github_signature(
    request: Request,
    x_hub_signature_256: str | None = Header(default=None),
) -> None:
    if not x_hub_signature_256:
        raise HTTPException(
            status_code=401, detail="Missing X-Hub-Signature-256 header"
        )

    raw_body = await request.body()
    mac = hmac.new(WEBHOOK_SECRET, msg=raw_body, digestmod=hashlib.sha256)
    expected_signature = f"sha256={mac.hexdigest()}"

    if not hmac.compare_digest(expected_signature, x_hub_signature_256):
        raise HTTPException(status_code=403, detail="Invalid signature")
