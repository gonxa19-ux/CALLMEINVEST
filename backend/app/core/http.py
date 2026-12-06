"""Cliente HTTP partilhado: retry com backoff, cache em memória e rate limit por host."""
import asyncio
import time
from typing import Any
from urllib.parse import urlparse

import httpx

from app.core.logging import get_logger

log = get_logger("http")


class RateLimiter:
    """Garante um intervalo mínimo entre pedidos ao mesmo host."""

    def __init__(self, min_interval: float):
        self.min_interval = min_interval
        self._last = 0.0
        self._lock = asyncio.Lock()

    async def wait(self) -> None:
        async with self._lock:
            delta = time.monotonic() - self._last
            if delta < self.min_interval:
                await asyncio.sleep(self.min_interval - delta)
            self._last = time.monotonic()


# Limites conservadores por host (segundos entre pedidos)
HOST_LIMITS = {
    "feeds.finance.yahoo.com": 0.5,
    "query1.finance.yahoo.com": 0.5,
    "data-api.binance.vision": 0.2,
    "www.okx.com": 0.25,
    "fapi.binance.com": 0.2,
    "data.sec.gov": 0.15,                # SEC pede <10/s
    "www.sec.gov": 0.15,
}


class HttpClient:
    def __init__(self, timeout: float = 15.0, cache_ttl: float = 120.0, retries: int = 3):
        self._client = httpx.AsyncClient(timeout=timeout, follow_redirects=True)
        self._cache: dict[str, tuple[float, Any]] = {}
        self._limiters: dict[str, RateLimiter] = {}
        self.cache_ttl = cache_ttl
        self.retries = retries

    def _limiter(self, url: str) -> RateLimiter:
        host = urlparse(url).netloc
        if host not in self._limiters:
            self._limiters[host] = RateLimiter(HOST_LIMITS.get(host, 0.5))
        return self._limiters[host]

    async def get_json(self, url: str, params: dict | None = None,
                       headers: dict | None = None, cache_ttl: float | None = None,
                       as_text: bool = False) -> Any:
        key = ("T:" if as_text else "") + url + "?" + "&".join(f"{k}={v}" for k, v in sorted((params or {}).items()))
        ttl = self.cache_ttl if cache_ttl is None else cache_ttl
        hit = self._cache.get(key)
        if hit and time.monotonic() - hit[0] < ttl:
            return hit[1]

        last_exc: Exception | None = None
        for attempt in range(1, self.retries + 1):
            await self._limiter(url).wait()
            try:
                resp = await self._client.get(url, params=params, headers=headers)
                if resp.status_code in (403, 451):   # bloqueio geográfico: não vale a pena repetir
                    raise RuntimeError(f"HTTP {resp.status_code} (bloqueado nesta região): {url}")
                if 400 <= resp.status_code < 500 and resp.status_code != 429:   # pedido inválido: não repetir
                    raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:200]}")
                if resp.status_code == 429 or resp.status_code >= 500:
                    raise httpx.HTTPStatusError(f"HTTP {resp.status_code}",
                                                request=resp.request, response=resp)
                resp.raise_for_status()
                data = resp.text if as_text else resp.json()
                self._cache[key] = (time.monotonic(), data)
                return data
            except (httpx.HTTPError, ValueError) as exc:
                last_exc = exc
                wait = 2 ** attempt
                log.warning("Falha %s (tentativa %d/%d): %s — nova tentativa em %ds",
                            urlparse(url).netloc, attempt, self.retries, exc, wait)
                await asyncio.sleep(wait)
        raise RuntimeError(f"Pedido falhou após {self.retries} tentativas: {url}") from last_exc

    async def get_text(self, url: str, params: dict | None = None,
                       headers: dict | None = None, cache_ttl: float | None = None) -> str:
        """Como get_json, mas devolve o texto (ex.: feeds RSS)."""
        return await self.get_json(url, params, headers, cache_ttl, as_text=True)

    async def close(self) -> None:
        await self._client.aclose()
