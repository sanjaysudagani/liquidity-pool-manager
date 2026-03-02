from __future__ import annotations

from decimal import Decimal

from fastapi import FastAPI, Query, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
import uvicorn

from app.config import load_service_config, load_settings
from app.logger import configure_logging
from app.metrics import set_configuration_counts
from app.service import LiquidityPoolError, LiquidityPoolService


def create_app() -> FastAPI:
    settings = load_settings()
    configure_logging(settings.log_level)
    service_config = load_service_config(settings)
    set_configuration_counts(pool_count=len(service_config.pools_by_id))
    service = LiquidityPoolService(settings=settings, service_config=service_config)

    app = FastAPI(
        title="Liquidity Pool Manager",
        version="1.0.0",
        description="Liquidity planning API for constant-product pool management.",
    )
    app.state.service = service

    @app.exception_handler(LiquidityPoolError)
    async def handle_service_error(_, exc: LiquidityPoolError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.get("/health")
    def health() -> dict:
        return service.health()

    @app.get("/state")
    def state() -> dict:
        return service.describe_state()

    @app.get("/pools")
    def pools() -> dict:
        return {"pools": service.list_pools()}

    @app.get("/pool/{pool_id}")
    def pool(pool_id: str) -> dict:
        return service.get_pool(pool_id)

    @app.get("/quote/add/{pool_id}")
    def quote_add(
        pool_id: str, amount0: Decimal = Query(...), amount1: Decimal = Query(...)
    ) -> dict:
        return service.quote_add_liquidity(pool_id, amount0=amount0, amount1=amount1)

    @app.get("/quote/remove/{pool_id}")
    def quote_remove(pool_id: str, shares: Decimal = Query(...)) -> dict:
        return service.quote_remove_liquidity(pool_id, shares=shares)

    @app.get("/quote/swap/{pool_id}")
    def quote_swap(
        pool_id: str, token_in: str = Query(...), amount_in: Decimal = Query(...)
    ) -> dict:
        return service.quote_swap(pool_id, token_in=token_in, amount_in=amount_in)

    @app.get("/strategy/rebalance/{pool_id}")
    def rebalance(
        pool_id: str, target_price: Decimal | None = Query(default=None)
    ) -> dict:
        return service.get_rebalance_plan(pool_id, target_price=target_price)

    @app.get("/metrics")
    def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app


app = create_app()


if __name__ == "__main__":
    active_settings = load_settings()
    uvicorn.run(app, host=active_settings.host, port=active_settings.port)
