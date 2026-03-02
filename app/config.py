from __future__ import annotations

import json
import os
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from app.models import PoolConfig, ServiceConfig, TokenConfig


load_dotenv()

REPO_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    service_name: str
    host: str
    port: int
    log_level: str
    pool_config_path: Path


def load_settings() -> Settings:
    return Settings(
        service_name=os.getenv("SERVICE_NAME", "liquidity-pool-manager"),
        host=os.getenv("APP_HOST", "0.0.0.0"),
        port=int(os.getenv("APP_PORT", "8000")),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        pool_config_path=_resolve_path("POOL_CONFIG_PATH", "config/pools.json"),
    )


def load_service_config(settings: Settings) -> ServiceConfig:
    payload = _read_json(settings.pool_config_path)
    items = payload.get("pools", []) if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        raise ValueError(
            "Pool configuration must be a list or an object with a pools key"
        )

    pools_by_id: dict[str, PoolConfig] = {}
    for item in items:
        pool = PoolConfig(
            pool_id=str(item["pool_id"]),
            token0=TokenConfig(
                symbol=str(item["token0"]["symbol"]),
                decimals=int(item["token0"]["decimals"]),
            ),
            token1=TokenConfig(
                symbol=str(item["token1"]["symbol"]),
                decimals=int(item["token1"]["decimals"]),
            ),
            reserve0=Decimal(str(item["reserve0"])),
            reserve1=Decimal(str(item["reserve1"])),
            total_shares=Decimal(str(item["total_shares"])),
            fee_bps=int(item["fee_bps"]),
            paused=bool(item.get("paused", False)),
            target_price=Decimal(str(item.get("target_price", "0"))),
            notes=str(item.get("notes", "")),
        )
        if pool.pool_id in pools_by_id:
            raise ValueError(f"Duplicate pool found: {pool.pool_id}")
        pools_by_id[pool.pool_id] = pool
    return ServiceConfig(pools_by_id=pools_by_id)


def _resolve_path(env_name: str, default_value: str) -> Path:
    raw_value = os.getenv(env_name, default_value)
    path = Path(raw_value)
    if not path.is_absolute():
        path = REPO_ROOT / path
    return path


def _read_json(path: Path) -> Any:
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)
