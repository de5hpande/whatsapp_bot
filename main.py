import logging
import json
import os
from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, Request, Header, HTTPException
from fastapi.responses import JSONResponse, PlainTextResponse
from src.wa.security import validate_signature
from src.wa.whatsapp_core import verify_webhook, handle_incoming_webhook

logging.basicConfig(level=logging.INFO)

app = FastAPI()
ACCESS_TOKEN = os.getenv("ACCESS_TOKEN")
RECIPIENT_WAID = os.getenv("RECIPIENT_WAID")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID")
VERSION = os.getenv("VERSION")

APP_ID = os.getenv("APP_ID")
APP_SECRET = os.getenv("APP_SECRET")



@app.get("/webhook")
async def webhook_get(request: Request):
    """
    Webhook verification endpoint (GET).
    Used once when configuring the webhook in Meta.
    """
    status, body, is_text = verify_webhook(dict(request.query_params), ACCESS_TOKEN)

    if is_text:
        return PlainTextResponse(body, status_code=status)
    return JSONResponse(body, status_code=status)


@app.post("/webhook")
async def webhook_post(
    request: Request,
    x_hub_signature_256: str = Header(None),
):
    """
    Main webhook endpoint (POST).
    Handles:
    - message events
    - status events (sent/delivered/read)

    Flow:
    - Read raw body
    - Validate signature
    - Run core handler
    - Return appropriate JSON to Meta
    """
    raw_body: bytes = await request.body()

    # 1. Signature verification
    if not validate_signature(raw_body, x_hub_signature_256, APP_SECRET):
        raise HTTPException(status_code=403, detail="Invalid signature")

    # 2. Core handling
    try:
        body = json.loads(raw_body.decode("utf-8"))
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    status, resp_body = handle_incoming_webhook(body)
    return JSONResponse(resp_body, status_code=status)
