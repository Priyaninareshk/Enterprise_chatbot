import os

from services.cache_service import RedisCacheService


def test_cache_disabled_no_client(monkeypatch):
    monkeypatch.setenv("REDIS_ENABLED", "false")
    cache = RedisCacheService()
    assert cache.available is False
    assert cache.get("x") is None
    cache.set("x", {"ok": True})


def test_cache_key_stable():
    os.environ["REDIS_ENABLED"] = "false"
    cache = RedisCacheService()
    key1 = cache.build_key("HR", "leave policy", True)
    key2 = cache.build_key("hr", "leave policy", True)
    assert key1 == key2
