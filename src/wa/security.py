import hashlib
import hmac
import logging


def validate_signature(payload: bytes, signature_header: str, app_secret: str) -> bool:
    """
    Validate X-Hub-Signature-256 header for WhatsApp webhook.

    signature_header format: "sha256=..."
    payload: raw request body (bytes)
    """
    if not signature_header:
        logging.info("Missing X-Hub-Signature-256 header")
        return False

    if not signature_header.startswith("sha256="):
        logging.info("Invalid signature header format")
        return False

    received_sig = signature_header.split("=", 1)[1].strip()
    if not received_sig:
        logging.info("Empty signature value")
        return False

    expected_sig = hmac.new(
        app_secret.encode("latin-1"),
        msg=payload,
        digestmod=hashlib.sha256,
    ).hexdigest()

    is_valid = hmac.compare_digest(expected_sig, received_sig)
    if not is_valid:
        logging.info("Signature verification failed")

    return is_valid
