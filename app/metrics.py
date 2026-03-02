from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram


REQUESTS_TOTAL = Counter(
    "liquidity_pool_manager_requests_total",
    "Total planning requests handled by the liquidity pool manager",
    ["pool_id", "operation", "outcome"],
)
REQUEST_LATENCY_MS = Histogram(
    "liquidity_pool_manager_request_latency_ms",
    "Latency for liquidity pool planning operations",
    ["operation"],
    buckets=(1, 5, 10, 25, 50, 100, 250, 500, 1000),
)
CONFIGURED_POOLS = Gauge(
    "liquidity_pool_manager_configured_pools",
    "Number of configured liquidity pools",
)


def set_configuration_counts(pool_count: int) -> None:
    CONFIGURED_POOLS.set(pool_count)
