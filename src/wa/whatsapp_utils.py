import logging
import re
import requests
import os
from src.llm_models.llms import LLMLoader
from dotenv import load_dotenv
load_dotenv()

ACCESS_TOKEN = os.getenv("ACCESS_TOKEN")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID")
VERSION = os.getenv("VERSION")



def log_http_response(response: requests.Response):
    logging.info(f"Status: {response.status_code}")
    logging.info(f"Content-type: {response.headers.get('content-type')}")
    logging.info(f"Body: {response.text}")


def get_text_message_input(recipient: str, text: str) -> dict:
    """
    Build WhatsApp text message payload.
    """
    return {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": recipient,
        "type": "text",
        "text": {
            "preview_url": False,
            "body": text,
        },
    }


def generate_response(incoming_text: str) -> str:
    """
    Your bot logic.
    Currently: return uppercase version of incoming message.
    Swap this out with LLM/OpenAI/etc.
    """

    llm_loader=LLMLoader()
    llm=llm_loader.load_llm()
    result=llm.invoke(incoming_text).content
    return result


def process_text_for_whatsapp(text: str) -> str:
    """
    Sanitize / format Markdown-style text for WhatsApp.
    - Remove 【...】 blocks
    - Convert **bold** to *bold*
    """
    text = re.sub(r"【.*?】", "", text).strip()
    text = re.sub(r"\*\*(.*?)\*\*", r"*\1*", text)
    return text


def send_message(data: dict) -> dict:
    """
    Send message via WhatsApp Cloud API.
    Raises HTTPException-style errors upstream if needed.
    """
    if not (ACCESS_TOKEN and PHONE_NUMBER_ID and VERSION):
        logging.error("WhatsApp configuration missing")
        raise RuntimeError("WhatsApp API not configured properly")

    url = f"https://graph.facebook.com/{VERSION}/{PHONE_NUMBER_ID}/messages"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {ACCESS_TOKEN}",
    }

    try:
        response = requests.post(url, json=data, headers=headers, timeout=10)
        response.raise_for_status()
    except requests.Timeout:
        logging.error("Timeout occurred while sending message")
        # Let caller decide HTTP mapping
        raise
    except requests.RequestException as e:
        logging.error(f"Request to WhatsApp API failed: {e}")
        raise

    log_http_response(response)
    return response.json()


def is_valid_whatsapp_message(body: dict) -> bool:
    """
    Check if the incoming webhook event has a valid WhatsApp message structure.
    Only checks that at least one message with "from" exists.
    """
    try:
        entry = body.get("entry", [])[0]
        change = entry.get("changes", [])[0]
        value = change.get("value", {})
        messages = value.get("messages", [])
        return bool(messages and messages[0].get("from"))
    except (IndexError, AttributeError, TypeError):
        return False


def process_whatsapp_message(body: dict):
    """
    Extract message data and send a reply.

    This is called only after:
    - structure is validated
    - signature is validated
    """
    entry = body["entry"][0]
    change = entry["changes"][0]
    value = change["value"]
    message = value["messages"][0]

    wa_id = message["from"]  # sender's WhatsApp ID (phone)
    text = message.get("text", {}).get("body", "")

    if not text:
        logging.info("No text content to respond to.")
        return

    raw_reply = generate_response(text)
    reply = process_text_for_whatsapp(raw_reply)

    payload = get_text_message_input(wa_id, reply)
    send_message(payload)
