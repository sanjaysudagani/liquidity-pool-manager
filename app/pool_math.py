from __future__ import annotations

from decimal import Decimal, ROUND_DOWN, getcontext

from app.models import PoolConfig


getcontext().prec = 28

BPS_DENOMINATOR = Decimal("10000")


def quote_add_liquidity(
    pool: PoolConfig, amount0: Decimal, amount1: Decimal
) -> dict[str, Decimal]:
    _require_positive(amount0, "amount0")
    _require_positive(amount1, "amount1")

    if pool.total_shares == 0:
        shares = (amount0 * amount1).sqrt()
        return {
            "shares_minted": shares,
            "actual_amount0": amount0,
            "actual_amount1": amount1,
        }

    shares_from_amount0 = amount0 * pool.total_shares / pool.reserve0
    shares_from_amount1 = amount1 * pool.total_shares / pool.reserve1
    shares_minted = min(shares_from_amount0, shares_from_amount1)
    if shares_minted <= 0:
        raise ValueError("Calculated shares must be positive")
    actual_amount0 = shares_minted * pool.reserve0 / pool.total_shares
    actual_amount1 = shares_minted * pool.reserve1 / pool.total_shares
    return {
        "shares_minted": shares_minted,
        "actual_amount0": actual_amount0,
        "actual_amount1": actual_amount1,
    }


def quote_remove_liquidity(pool: PoolConfig, shares: Decimal) -> dict[str, Decimal]:
    _require_positive(shares, "shares")
    if shares > pool.total_shares:
        raise ValueError("Shares cannot exceed total shares")
    amount0 = shares * pool.reserve0 / pool.total_shares
    amount1 = shares * pool.reserve1 / pool.total_shares
    return {"amount0": amount0, "amount1": amount1}


def quote_swap(
    pool: PoolConfig, token_in: str, amount_in: Decimal
) -> dict[str, Decimal | str]:
    _require_positive(amount_in, "amount_in")
    reserve_in, reserve_out, token_out = _reserves_for_swap(pool, token_in)
    fee_multiplier = BPS_DENOMINATOR - Decimal(pool.fee_bps)
    amount_in_after_fee = amount_in * fee_multiplier / BPS_DENOMINATOR
    numerator = amount_in_after_fee * reserve_out
    denominator = reserve_in + amount_in_after_fee
    amount_out = numerator / denominator
    fee_amount = amount_in - amount_in_after_fee
    next_reserve_in = reserve_in + amount_in
    next_reserve_out = reserve_out - amount_out
    price_impact_bps = ((amount_out / reserve_out) * BPS_DENOMINATOR).quantize(
        Decimal("0.0001"),
        rounding=ROUND_DOWN,
    )
    return {
        "token_out": token_out,
        "amount_out": amount_out,
        "fee_amount": fee_amount,
        "next_reserve_in": next_reserve_in,
        "next_reserve_out": next_reserve_out,
        "price_impact_bps": price_impact_bps,
    }


def quote_rebalance(pool: PoolConfig, target_price: Decimal) -> dict[str, Decimal]:
    _require_positive(target_price, "target_price")
    invariant = pool.reserve0 * pool.reserve1
    target_reserve0 = (invariant / target_price).sqrt()
    target_reserve1 = (invariant * target_price).sqrt()
    delta0 = target_reserve0 - pool.reserve0
    delta1 = target_reserve1 - pool.reserve1
    return {
        "current_price": pool.current_price,
        "target_price": target_price,
        "target_reserve0": target_reserve0,
        "target_reserve1": target_reserve1,
        "delta_reserve0": delta0,
        "delta_reserve1": delta1,
    }


def _reserves_for_swap(pool: PoolConfig, token_in: str) -> tuple[Decimal, Decimal, str]:
    normalized = token_in.upper()
    if normalized == pool.token0.symbol.upper():
        return pool.reserve0, pool.reserve1, pool.token1.symbol
    if normalized == pool.token1.symbol.upper():
        return pool.reserve1, pool.reserve0, pool.token0.symbol
    raise ValueError(f"Token {token_in} is not part of pool {pool.pool_id}")


def _require_positive(value: Decimal, field_name: str) -> None:
    if value <= 0:
        raise ValueError(f"{field_name} must be positive")
