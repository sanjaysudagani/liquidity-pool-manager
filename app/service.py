from __future__ import annotations

from collections import Counter, deque
from datetime import datetime, timezone
from decimal import Decimal
import time

from app.config import Settings
from app.metrics import REQUESTS_TOTAL, REQUEST_LATENCY_MS
from app.models import PoolConfig, ServiceConfig
from app.pool_math import (
    quote_add_liquidity,
    quote_rebalance,
    quote_remove_liquidity,
    quote_swap,
)


class LiquidityPoolError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class LiquidityPoolService:
    def __init__(self, settings: Settings, service_config: ServiceConfig) -> None:
        self.settings = settings
        self.service_config = service_config
        self.started_at = time.time()
        self.request_totals: Counter[str] = Counter()
        self.recent_requests: deque[dict] = deque(maxlen=25)

    def health(self) -> dict:
        return {
            "status": "running",
            "service": self.settings.service_name,
            "configured_pools": len(self.service_config.pools_by_id),
        }

    def describe_state(self) -> dict:
        return {
            "service": self.settings.service_name,
            "started_at": _utc_now_iso(self.started_at),
            "uptime_seconds": round(time.time() - self.started_at, 3),
            "configured_pools": len(self.service_config.pools_by_id),
            "request_totals": dict(self.request_totals),
            "recent_requests": list(self.recent_requests),
        }

    def list_pools(self) -> list[dict]:
        return [pool.to_dict() for pool in self.service_config.pools_by_id.values()]

    def get_pool(self, pool_id: str) -> dict:
        pool = self._get_pool(pool_id)
        return pool.to_dict()

    def quote_add_liquidity(
        self, pool_id: str, amount0: Decimal, amount1: Decimal
    ) -> dict:
        pool = self._get_pool(pool_id)
        return self._measure(
            pool.pool_id,
            "quote_add",
            lambda: {
                **pool.to_dict(),
                "quote": _serialize_decimal_mapping(
                    quote_add_liquidity(pool=pool, amount0=amount0, amount1=amount1)
                ),
            },
        )

    def quote_remove_liquidity(self, pool_id: str, shares: Decimal) -> dict:
        pool = self._get_pool(pool_id)
        return self._measure(
            pool.pool_id,
            "quote_remove",
            lambda: {
                **pool.to_dict(),
                "quote": _serialize_decimal_mapping(
                    quote_remove_liquidity(pool=pool, shares=shares)
                ),
            },
        )

    def quote_swap(self, pool_id: str, token_in: str, amount_in: Decimal) -> dict:
        pool = self._get_pool(pool_id)
        return self._measure(
            pool.pool_id,
            "quote_swap",
            lambda: {
                **pool.to_dict(),
                "quote": _serialize_decimal_mapping(
                    quote_swap(pool=pool, token_in=token_in, amount_in=amount_in)
                ),
            },
        )

    def get_rebalance_plan(
        self, pool_id: str, target_price: Decimal | None = None
    ) -> dict:
        pool = self._get_pool(pool_id)
        price = target_price if target_price is not None else pool.target_price
        if price <= 0:
            raise LiquidityPoolError(
                status_code=400, detail=f"Pool {pool.pool_id} has no valid target price"
            )
        return self._measure(
            pool.pool_id,
            "rebalance",
            lambda: {
                **pool.to_dict(),
                "rebalance": _serialize_decimal_mapping(
                    quote_rebalance(pool=pool, target_price=price)
                ),
            },
        )

    def _measure(self, pool_id: str, operation: str, callback):
        started_at = time.perf_counter()
        try:
            payload = callback()
            elapsed_ms = round((time.perf_counter() - started_at) * 1000, 3)
            REQUESTS_TOTAL.labels(
                pool_id=pool_id, operation=operation, outcome="success"
            ).inc()
            REQUEST_LATENCY_MS.labels(operation=operation).observe(elapsed_ms)
            self._record(
                pool_id=pool_id,
                operation=operation,
                outcome="success",
                latency_ms=elapsed_ms,
            )
            return payload
        except ValueError as exc:
            elapsed_ms = round((time.perf_counter() - started_at) * 1000, 3)
            REQUESTS_TOTAL.labels(
                pool_id=pool_id, operation=operation, outcome="error"
            ).inc()
            REQUEST_LATENCY_MS.labels(operation=operation).observe(elapsed_ms)
            self._record(
                pool_id=pool_id,
                operation=operation,
                outcome="error",
                latency_ms=elapsed_ms,
            )
            raise LiquidityPoolError(status_code=400, detail=str(exc)) from exc

    def _record(
        self, pool_id: str, operation: str, outcome: str, latency_ms: float
    ) -> None:
        key = f"{pool_id}:{operation}:{outcome}"
        self.request_totals[key] += 1
        self.recent_requests.appendleft(
            {
                "timestamp": _utc_now_iso(),
                "pool_id": pool_id,
                "operation": operation,
                "outcome": outcome,
                "latency_ms": latency_ms,
            }
        )

    def _get_pool(self, pool_id: str) -> PoolConfig:
        pool = self.service_config.pools_by_id.get(pool_id)
        if pool is None:
            raise LiquidityPoolError(status_code=404, detail=f"Unknown pool: {pool_id}")
        return pool


def _serialize_decimal_mapping(values: dict[str, Decimal | str]) -> dict:
    serialized: dict[str, Decimal | str | float] = {}
    for key, value in values.items():
        if isinstance(value, Decimal):
            serialized[key] = round(float(value), 10)
        else:
            serialized[key] = value
    return serialized


def _utc_now_iso(timestamp: float | None = None) -> str:
    if timestamp is None:
        value = datetime.now(timezone.utc)
    else:
        value = datetime.fromtimestamp(timestamp, tz=timezone.utc)
    return value.isoformat()
