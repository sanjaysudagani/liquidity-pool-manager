from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class TokenConfig:
    symbol: str
    decimals: int

    def to_dict(self) -> dict[str, Any]:
        return {"symbol": self.symbol, "decimals": self.decimals}


@dataclass(frozen=True)
class PoolConfig:
    pool_id: str
    token0: TokenConfig
    token1: TokenConfig
    reserve0: Decimal
    reserve1: Decimal
    total_shares: Decimal
    fee_bps: int
    paused: bool
    target_price: Decimal
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "pool_id": self.pool_id,
            "token0": self.token0.to_dict(),
            "token1": self.token1.to_dict(),
            "reserve0": _decimal_to_float(self.reserve0),
            "reserve1": _decimal_to_float(self.reserve1),
            "total_shares": _decimal_to_float(self.total_shares),
            "fee_bps": self.fee_bps,
            "paused": self.paused,
            "target_price": _decimal_to_float(self.target_price),
            "notes": self.notes,
        }

    @property
    def current_price(self) -> Decimal:
        return self.reserve1 / self.reserve0


@dataclass(frozen=True)
class ServiceConfig:
    pools_by_id: dict[str, PoolConfig]


def _decimal_to_float(value: Decimal) -> float:
    return round(float(value), 10)
