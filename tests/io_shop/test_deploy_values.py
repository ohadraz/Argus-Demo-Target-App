"""The production cache address is the one the cache actually listens on.

This test checks the configured cache host and port in
deploy/values-production.yaml, so that a moved port is caught in review rather
than in production.
"""

from __future__ import annotations

from pathlib import Path

_VALUES = Path(__file__).resolve().parents[2] / "deploy" / "values-production.yaml"

# The port the summary cache service listens on.
_CACHE_PORT = 6379
_CACHE_HOST = "cache.io-shop.svc.cluster.local"


def _cache_block() -> dict[str, str]:
    """The keys under the top-level `cache:` mapping, as text."""
    found: dict[str, str] = {}
    inside = False

    for raw in _VALUES.read_text().splitlines():
        line = raw.split("#", 1)[0].rstrip()

        if not line:
            continue

        if not line.startswith((" ", "\t")):
            inside = line == "cache:"
            continue

        if inside:
            key, _, value = line.strip().partition(":")
            found[key.strip()] = value.strip()

    return found


def test_production_cache_points_at_the_port_the_cache_listens_on() -> None:
    cache = _cache_block()

    assert cache.get("host") == _CACHE_HOST
    assert int(cache["port"]) == _CACHE_PORT
