import hashlib
import hmac
import ipaddress
import math
import secrets
import threading
import time
from collections import deque

LimitKey = tuple[str, str]


def source_key(host: str) -> str:
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return host
    if isinstance(address, ipaddress.IPv6Address):
        if address.ipv4_mapped is not None:
            return str(address.ipv4_mapped)
        return str(ipaddress.ip_network(f"{address}/64", strict=False))
    return str(address)


class LoginLimiter:
    def __init__(
        self, window_seconds: int, per_source: int, per_account: int, per_demo: int
    ) -> None:
        self._window = float(window_seconds)
        self._limits = {"source": per_source, "account": per_account, "demo": per_demo}
        self._secret = secrets.token_bytes(32)
        self._failures: dict[LimitKey, deque[float]] = {}
        self._lock = threading.Lock()

    def keys(self, host: str, username: str) -> list[LimitKey]:
        source = source_key(host)
        account = hmac.new(self._secret, username.encode(), hashlib.sha256).hexdigest()
        return [("source", source), ("account", f"{source}|{account}")]

    def demo_keys(self, host: str) -> list[LimitKey]:
        return [("demo", source_key(host))]

    def blocked(self, keys: list[LimitKey]) -> int | None:
        now = time.monotonic()
        with self._lock:
            waits = [
                stamps[0] + self._window - now
                for key in keys
                if len(stamps := self._recent(key, now)) >= self._limits[key[0]]
            ]
        return math.ceil(max(waits)) if waits else None

    def fail(self, keys: list[LimitKey]) -> None:
        now = time.monotonic()
        with self._lock:
            self._prune(now)
            for key in keys:
                self._failures.setdefault(key, deque()).append(now)

    def clear(self, key: LimitKey) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def _recent(self, key: LimitKey, now: float) -> deque[float]:
        stamps = self._failures.get(key, deque())
        while stamps and stamps[0] <= now - self._window:
            stamps.popleft()
        return stamps

    def _prune(self, now: float) -> None:
        cutoff = now - self._window
        stale = [key for key, times in self._failures.items() if not times or times[-1] <= cutoff]
        for key in stale:
            del self._failures[key]
