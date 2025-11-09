import logging
import json

from .whatsapp_utils import (
    process_whatsapp_message,
    is_valid_whatsapp_message,
)


def verify_webhook(query_params: dict, verify_token: str):
    """
    WhatsApp webhook verification (GET).

    Returns:
        (status_code, body, is_plain_text)
        - if is_plain_text is True, body is the raw challenge string
        - else, body is a JSON-serializable dict
    """
    mode = query_params.get("hub.mode")
    token = query_params.get("hub.verify_token")
    challenge = query_params.get("hub.challenge")

    if mode and token:
        if mode == "subscribe" and token == verify_token and challenge:
            logging.info("WEBHOOK_VERIFIED")
            return 200, challenge, True
        else:
            logging.info("VERIFICATION_FAILED")
            return 403, {"status": "error", "message": "Verification failed"}, False
    else:
        logging.info("MISSING_PARAMETER")
        return 400, {"status": "error", "message": "Missing parameters"}, False


def handle_incoming_webhook(body: dict):
    """
    WhatsApp webhook handler (POST).
    Assumes signature already verified.

    Returns:
        (status_code, json_body)
    """
    try:
        entry = body.get("entry", [])[0]
        change = entry.get("changes", [])[0]
        value = change.get("value", {})
    except (IndexError, AttributeError, TypeError):
        return 400, {"status": "error", "message": "Malformed payload"}

    # Handle status updates (sent, delivered, read)
    if value.get("statuses"):
        logging.info("Received a WhatsApp status update.")
        return 200, {"status": "ok"}

    # Handle message
    try:
        if is_valid_whatsapp_message(body):
            process_whatsapp_message(body)
            return 200, {"status": "ok"}
        else:
            return 404, {
                "status": "error",
                "message": "Not a WhatsApp API event",
            }
    except json.JSONDecodeError:
        logging.error("Failed to decode JSON")
        return 400, {"status": "error", "message": "Invalid JSON provided"}
    except Exception as e:
        logging.exception(f"Unexpected error while processing message: {e}")
        return 500, {"status": "error", "message": "Internal server error"}
