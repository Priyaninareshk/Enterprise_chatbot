import json
import os
from hashlib import sha256
from typing import Any

import redis


class RedisCacheService:
    def __init__(self):
        self.enabled = os.getenv("REDIS_ENABLED", "true").lower() == "true"
        self.ttl_seconds = int(os.getenv("REDIS_TTL_SECONDS", "300"))
        self._client = None

        if not self.enabled:
            return

        url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        try:
            self._client = redis.Redis.from_url(url, decode_responses=True)
            self._client.ping()
        except Exception:
            self._client = None

    @property
    def available(self) -> bool:
        return self._client is not None

    def build_key(self, role: str, query: str, include_sources: bool) -> str:
        raw = f"{role.strip().lower()}::{query.strip()}::{include_sources}"
        digest = sha256(raw.encode("utf-8")).hexdigest()
        return f"enterprise_chatbot:ask:{digest}"

    def get(self, key: str) -> dict[str, Any] | None:
        if not self.available:
            return None
        payload = self._client.get(key)
        if not payload:
            return None
        return json.loads(payload)

    def set(self, key: str, value: dict[str, Any]):
        if not self.available:
            return
        self._client.setex(key, self.ttl_seconds, json.dumps(value))
