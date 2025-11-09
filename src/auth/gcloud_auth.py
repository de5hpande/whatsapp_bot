import os
import json
import tempfile
from typing import Optional
from dotenv import load_dotenv
load_dotenv()

class GCloudAuth:
    def __init__(self):
        pass

    def get_service_account_key(self):
        json_keys={
        "type": os.getenv("TYPE"),
        "project_id": os.getenv("PROJECT_ID"),
        "private_key_id": os.getenv("PRIVATE_KEY_ID"),
        "private_key": os.getenv("PRIVATE_KEY"),
        "client_email": os.getenv("CLIENT_EMAIL"),
        "client_id": os.getenv("CLIENT_ID"),
        "auth_uri": os.getenv("AUTH_URI"),
        "token_uri": os.getenv("TOKEN_URI"),
        "auth_provider_x509_cert_url": os.getenv("AUTH_PROVIDER_X509_CERT_URL"),
        "client_x509_cert_url": os.getenv("CLINET_X509_CERT_URL"),
        "universe_domain": os.getenv("UVIVERSE_DOMAIN")
                                    }
        return json_keys


def setup_gcloud_auth(tmp_dir: Optional[str] = None) -> str:
    """Creates a temporary service account JSON from environment variables and
    points GOOGLE_APPLICATION_CREDENTIALS to it.

    Returns the path to the temporary credentials file.
    """
    creds = GCloudAuth().get_service_account_key()

    # Ensure correct type and normalize private key newlines
    if creds.get("private_key"):
        creds["private_key"] = creds["private_key"].replace("\\n", "\n")

    fd, path = tempfile.mkstemp(suffix=".json", dir=tmp_dir)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(creds, f)
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = path
        return path
    except Exception:
        # Best effort cleanup on failure
        try:
            os.remove(path)
        except Exception:
            pass
        raise


# if __name__ == "__main__":
#     gcloud_auth = GCloudAuth()
#     print(gcloud_auth.get_service_account_key())