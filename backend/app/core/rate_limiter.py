"""Binance API rate-limit protection using request weight tracking."""

import asyncio
import time
from typing import Optional


class BinanceRateLimiter:
    """Tracks Binance 1-minute request weight and enforces safe concurrency."""

    def __init__(self, max_weight_per_min: int = 1000, max_concurrency: int = 8) -> None:
        self.max_weight_per_min = max_weight_per_min
        self._semaphore = asyncio.Semaphore(max_concurrency)
        self._lock = asyncio.Lock()
        self._used_weight_1m: int = 0
        self._window_started_at: float = time.monotonic()
        self._cooldown_until: float = 0.0

    @property
    def used_weight_1m(self) -> int:
        return self._used_weight_1m

    def _reset_if_new_minute(self, now: float) -> None:
        if now - self._window_started_at >= 60.0:
            self._used_weight_1m = 0
            self._window_started_at = now

    async def acquire(self, weight: int = 1) -> None:
        """Wait if approaching the 1-minute weight budget or in backoff cooldown."""
        await self._semaphore.acquire()
        try:
            while True:
                async with self._lock:
                    now = time.monotonic()
                    self._reset_if_new_minute(now)

                    if now < self._cooldown_until:
                        sleep_for = self._cooldown_until - now
                    elif self._used_weight_1m + weight > int(self.max_weight_per_min * 0.92):
                        sleep_for = max(0.5, 60.0 - (now - self._window_started_at))
                    else:
                        self._used_weight_1m += weight
                        return

                await asyncio.sleep(min(sleep_for, 5.0))
        except Exception:
            self._semaphore.release()
            raise

    def release(self) -> None:
        self._semaphore.release()

    async def update_from_headers(self, used_weight_header: Optional[str], retry_after: Optional[str] = None) -> None:
        """Synchronize local weight counter with Binance X-MBX-USED-WEIGHT-1M header."""
        async with self._lock:
            now = time.monotonic()
            self._reset_if_new_minute(now)
            if used_weight_header is not None:
                try:
                    # Trust Binance's authoritative 1-minute weight header so minute rollovers reset cleanly
                    self._used_weight_1m = int(used_weight_header)
                except ValueError:
                    pass
            if retry_after is not None:
                try:
                    # Cap cooldown to 15s so an upstream 418 IP-ban Retry-After never freezes startup
                    delay = min(float(retry_after), 15.0)
                    self._cooldown_until = max(self._cooldown_until, now + delay)
                except ValueError:
                    self._cooldown_until = max(self._cooldown_until, now + 5.0)

    async def trigger_cooldown(self, seconds: float) -> None:
        async with self._lock:
            now = time.monotonic()
            self._cooldown_until = max(self._cooldown_until, now + min(seconds, 15.0))
