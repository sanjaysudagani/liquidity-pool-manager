from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.main import create_app


@pytest.fixture()
def test_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    config_path = tmp_path / "pools.json"
    config_path.write_text(
        json.dumps(
            {
                "pools": [
                    {
                        "pool_id": "eth-usdc-core",
                        "token0": {"symbol": "ETH", "decimals": 18},
                        "token1": {"symbol": "USDC", "decimals": 6},
                        "reserve0": "120",
                        "reserve1": "360000",
                        "total_shares": "6572.670690061994",
                        "fee_bps": 30,
                        "paused": False,
                        "target_price": "3000",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("POOL_CONFIG_PATH", str(config_path))
    return TestClient(create_app())


def test_health_endpoint(test_client: TestClient) -> None:
    response = test_client.get("/health")
    assert response.status_code == 200
    assert response.json()["configured_pools"] == 1


def test_pools_endpoint_returns_configured_pools(test_client: TestClient) -> None:
    response = test_client.get("/pools")
    assert response.status_code == 200
    assert response.json()["pools"][0]["pool_id"] == "eth-usdc-core"


def test_add_quote_endpoint(test_client: TestClient) -> None:
    response = test_client.get(
        "/quote/add/eth-usdc-core", params={"amount0": "5", "amount1": "15000"}
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["quote"]["shares_minted"] > 0
    assert payload["quote"]["actual_amount0"] == 5.0


def test_remove_quote_endpoint(test_client: TestClient) -> None:
    response = test_client.get("/quote/remove/eth-usdc-core", params={"shares": "100"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["quote"]["amount0"] > 0
    assert payload["quote"]["amount1"] > 0


def test_swap_quote_endpoint(test_client: TestClient) -> None:
    response = test_client.get(
        "/quote/swap/eth-usdc-core", params={"token_in": "ETH", "amount_in": "1"}
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["quote"]["token_out"] == "USDC"
    assert payload["quote"]["amount_out"] > 0


def test_rebalance_endpoint_uses_default_target_price(test_client: TestClient) -> None:
    response = test_client.get("/strategy/rebalance/eth-usdc-core")
    assert response.status_code == 200
    payload = response.json()
    assert payload["rebalance"]["target_price"] == 3000.0


def test_unknown_pool_returns_404(test_client: TestClient) -> None:
    response = test_client.get("/pool/unknown-pool")
    assert response.status_code == 404
    assert "Unknown pool" in response.json()["detail"]


def test_metrics_endpoint_returns_prometheus_output(test_client: TestClient) -> None:
    response = test_client.get("/metrics")
    assert response.status_code == 200
    assert "liquidity_pool_manager_requests_total" in response.text


def test_state_endpoint_includes_recent_requests(test_client: TestClient) -> None:
    test_client.get(
        "/quote/swap/eth-usdc-core", params={"token_in": "ETH", "amount_in": "1"}
    )
    response = test_client.get("/state")
    assert response.status_code == 200
    assert response.json()["recent_requests"]
