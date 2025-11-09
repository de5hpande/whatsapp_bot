import os

# WhatsApp Cloud API config
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "YOUR_WA_ACCESS_TOKEN")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID", "YOUR_PHONE_NUMBER_ID")
API_VERSION = os.getenv("WHATSAPP_API_VERSION", "v20.0")

# Webhook + signature config
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "YOUR_VERIFY_TOKEN")
APP_SECRET = os.getenv("APP_SECRET", "YOUR_APP_SECRET")
