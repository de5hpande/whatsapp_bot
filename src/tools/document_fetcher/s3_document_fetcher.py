import boto3
import re
import asyncio
from dataclasses import dataclass
from typing import Optional, Iterable, Dict, Any
from urllib.parse import urlparse, unquote_plus
from botocore.exceptions import ClientError
from abc import ABC, abstractmethod

# ========== Config ==========

DEFAULT_BUCKET = "konproz-prod-bucket"
DEFAULT_PREFIX = "p003/Nexedge Knowledge/"

# ========== Abstractions ==========

class StorageClient(ABC):
    @abstractmethod
    def object_exists(self, bucket: str, key: str) -> bool:
        ...

    @abstractmethod
    def generate_presigned_url(self, bucket: str, key: str, expires_in: int = 3600) -> str:
        ...

    @abstractmethod
    def iter_pdfs(self, bucket: str, prefix: str) -> Iterable[Dict[str, Any]]:
        """
        Yield: {"Key": str, "LastModified": datetime}
        Only PDF objects under prefix.
        """
        ...


class S3StorageClient(StorageClient):
    def __init__(self, s3_client=None):
        self.s3 = s3_client or boto3.client("s3")

    def object_exists(self, bucket: str, key: str) -> bool:
        try:
            self.s3.head_object(Bucket=bucket, Key=key)
            return True
        except ClientError as e:
            if e.response["Error"]["Code"] in ("404", "NoSuchKey", "NotFound"):
                return False
            return False

    def generate_presigned_url(self, bucket: str, key: str, expires_in: int = 3600) -> str:
        return self.s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=expires_in,
        )

    def iter_pdfs(self, bucket: str, prefix: str) -> Iterable[Dict[str, Any]]:
        paginator = self.s3.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
            for obj in page.get("Contents", []):
                key = obj["Key"]
                if key.lower().endswith(".pdf"):
                    yield {"Key": key, "LastModified": obj["LastModified"]}

# ========== Model ==========

@dataclass
class PdfResolutionResult:
    bucket: str
    key: str
    url: str
    resolution_type: str
    last_modified: Any = None

    def to_json(self) -> Dict[str, Any]:
        return {
            "bucket": self.bucket,
            "key": self.key,
            "url": self.url,
            "resolutionType": self.resolution_type,
            "lastModified": (
                self.last_modified.isoformat()
                if getattr(self.last_modified, "isoformat", None)
                else None
            ),
        }

# ========== Resolver ==========

class PdfResolver:
    def __init__(self, storage: StorageClient, default_bucket: str, default_prefix: str):
        self.storage = storage
        self.default_bucket = default_bucket
        self.default_prefix = default_prefix.rstrip("/") + "/"

    # ---- Public core (returns model or None) ----

    def resolve(self, user_input: str) -> Optional[PdfResolutionResult]:
        raw = user_input.strip()

        # 1) s3://bucket/key
        if raw.lower().startswith("s3://"):
            r = self._resolve_s3_uri(raw)
            if r:
                return r

        # 2) HTTPS S3 url
        if raw.lower().startswith("http://") or raw.lower().startswith("https://"):
            r = self._resolve_s3_https(raw)
            if r:
                return r

        # 3) exact filename (.pdf)
        if raw.lower().endswith(".pdf"):
            r = self._resolve_exact_filename(raw)
            if r:
                return r
            return None

        # 4) fuzzy keywords
        tokens = self._normalize(raw).split()
        if not tokens:
            return None

        return self._search_latest_matching(tokens)

    async def resolve_async(self, user_input: str) -> Optional[PdfResolutionResult]:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self.resolve, user_input)

    # ---- JSON-facing helpers ----

    def resolve_json(self, user_input: str) -> Dict[str, Any]:
        """
        Always returns JSON-safe dict.
        """
        result = self.resolve(user_input)

        if not result:
            return {
                "success": False,
                "data": None,
                "message": "No matching PDF found for given input.",
            }

        return {
            "success": True,
            "data": result.to_json(),
            "message": "PDF resolved successfully.",
        }

    async def resolve_json_async(self, user_input: str) -> Dict[str, Any]:
        result = await self.resolve_async(user_input)

        if not result:
            return {
                "success": False,
                "data": None,
                "message": "No matching PDF found for given input.",
            }

        return {
            "success": True,
            "data": result.to_json(),
            "message": "PDF resolved successfully.",
        }

    # ---- Internals ----

    @staticmethod
    def _normalize(text: str) -> str:
        text = text.lower()
        text = text.replace(".pdf", " ")
        text = re.sub(r"[^a-z0-9]+", " ", text)
        return text.strip()

    @staticmethod
    def _parse_s3_https_url(url: str):
        parsed = urlparse(url)
        host = parsed.netloc
        path = parsed.path.lstrip("/")
        path = unquote_plus(path)

        # https://bucket.s3.region.amazonaws.com/key
        if ".s3." in host and host.endswith(".amazonaws.com"):
            bucket = host.split(".s3.")[0]
            return bucket, path

        # https://s3.region.amazonaws.com/bucket/key
        if host.startswith("s3.") and host.endswith(".amazonaws.com"):
            parts = path.split("/", 1)
            if len(parts) == 2:
                return parts[0], parts[1]

        return None, None

    def _resolve_s3_uri(self, uri: str) -> Optional[PdfResolutionResult]:
        parsed = urlparse(uri)
        bucket = parsed.netloc
        key = parsed.path.lstrip("/")
        if self.storage.object_exists(bucket, key):
            url = self.storage.generate_presigned_url(bucket, key)
            return PdfResolutionResult(bucket, key, url, "exact_s3_path")
        return None

    def _resolve_s3_https(self, url: str) -> Optional[PdfResolutionResult]:
        bucket, key = self._parse_s3_https_url(url)
        if bucket and key and self.storage.object_exists(bucket, key):
            presigned = self.storage.generate_presigned_url(bucket, key)
            return PdfResolutionResult(bucket, key, presigned, "exact_s3_https_url")
        return None

    def _resolve_exact_filename(self, raw: str) -> Optional[PdfResolutionResult]:
        candidates = [raw]

        if not raw.startswith(self.default_prefix):
            candidates.append(f"{self.default_prefix}{raw.lstrip('/')}")

        for key in candidates:
            if self.storage.object_exists(self.default_bucket, key):
                url = self.storage.generate_presigned_url(self.default_bucket, key)
                return PdfResolutionResult(self.default_bucket, key, url, "exact_filename")

        return None

    def _search_latest_matching(self, tokens) -> Optional[PdfResolutionResult]:
        best = None

        for obj in self.storage.iter_pdfs(self.default_bucket, self.default_prefix):
            key = obj["Key"]
            key_norm = self._normalize(key)

            if all(token in key_norm for token in tokens):
                if best is None or obj["LastModified"] > best["LastModified"]:
                    best = obj

        if not best:
            return None

        url = self.storage.generate_presigned_url(self.default_bucket, best["Key"])
        return PdfResolutionResult(
            bucket=self.default_bucket,
            key=best["Key"],
            url=url,
            last_modified=best["LastModified"],
            resolution_type="fuzzy_latest_match",
        )

# ========== Usage ==========

storage = S3StorageClient()
resolver = PdfResolver(storage, DEFAULT_BUCKET, DEFAULT_PREFIX)

if __name__ == "__main__":
    # Example direct fuzzy query:
    print(resolver.resolve_json("SBI_PMS_Factsheet_SBI_ESG_8th_May_25_t153Q.pdf"))

