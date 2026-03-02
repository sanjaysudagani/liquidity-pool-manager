# Liquidity Pool Manager

Liquidity pool manager built with Solidity, Python, and DevOps tooling. This repo combines an educational constant-product pool contract with a Python planning API that helps users quote liquidity actions, simulate swaps, and generate rebalance reports before touching a live chain.

## Why This Project Is Useful

- learn how a constant-product pool works end to end
- quote add-liquidity, remove-liquidity, and swap actions before execution
- inspect rebalance plans using target price assumptions
- run Solidity tests and Python API tests in one repo
- deploy the planning API with Docker, Compose, Prometheus, Grafana, and Kubernetes

## What Is Included

- `ManagedLiquidityPool.sol`: two-token pool with liquidity shares, swap fees, pause control, and owner fee management
- `MockERC20.sol`: simple test token for local development
- Python FastAPI service that mirrors the pool math for planning and reporting
- strategy report generator for public sample pool configs
- GitHub Actions CI, Docker, Prometheus, Grafana, and Kubernetes examples

## Contract Features

- add liquidity with proportional share minting
- remove liquidity with proportional reserve withdrawal
- quote swaps using the constant-product formula
- execute swaps with a configurable fee in basis points
- pause and unpause the pool
- update the fee with an owner guardrail

## API Endpoints

- `GET /health`
- `GET /state`
- `GET /pools`
- `GET /pool/{pool_id}`
- `GET /quote/add/{pool_id}?amount0=10&amount1=30000`
- `GET /quote/remove/{pool_id}?shares=100`
- `GET /quote/swap/{pool_id}?token_in=ETH&amount_in=1`
- `GET /strategy/rebalance/{pool_id}`
- `GET /strategy/rebalance/{pool_id}?target_price=3050`
- `GET /metrics`

## Pool Configuration

The Python service reads `config/pools.json`.

```json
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
      "paused": false,
      "target_price": "3000"
    }
  ]
}
```

## Environment Variables

Create a local `.env` file from `.env.example`:

```env
SERVICE_NAME=liquidity-pool-manager
APP_HOST=0.0.0.0
APP_PORT=8000
LOG_LEVEL=INFO
POOL_CONFIG_PATH=config/pools.json
HOST_PORT=18024
PROMETHEUS_PORT=19094
GRAFANA_PORT=13004
```

What each value means:

- `SERVICE_NAME`: label returned by the API
- `APP_HOST`: bind address for FastAPI
- `APP_PORT`: application port
- `LOG_LEVEL`: application log level
- `POOL_CONFIG_PATH`: path to the pool config file
- `HOST_PORT`: local Docker Compose API port
- `PROMETHEUS_PORT`: local Prometheus port
- `GRAFANA_PORT`: local Grafana port

## Run Locally

### macOS / Linux

```bash
cp .env.example .env
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.main
```

### Windows (PowerShell)

```powershell
Copy-Item .env.example .env
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements-dev.txt
py -m app.main
```

The API is available at `http://127.0.0.1:8000`.

## Example Requests

### Check service health

```bash
curl http://127.0.0.1:8000/health
```

### Quote an add-liquidity action

```bash
curl "http://127.0.0.1:8000/quote/add/eth-usdc-core?amount0=5&amount1=15000"
```

### Quote a swap

```bash
curl "http://127.0.0.1:8000/quote/swap/eth-usdc-core?token_in=ETH&amount_in=1"
```

### Generate a rebalance plan

```bash
curl "http://127.0.0.1:8000/strategy/rebalance/eth-usdc-core?target_price=3100"
```

## Generate a Strategy Report

```bash
python -m scripts.generate_strategy_report --output data/sample-strategy-report.json
```

That command reads every pool in `config/pools.json` and writes a JSON report with rebalance plans.

## Run Common Commands

```bash
make install
make format
make lint
make test-python
make test-solidity
make ci-local
make docker-up
make docker-down
```

## Run with Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

Services:

- API: `http://127.0.0.1:18024`
- Prometheus: `http://127.0.0.1:19094`
- Grafana: `http://127.0.0.1:13004` with default login `admin` / `admin`

## Monitoring

Prometheus scrapes `/metrics` and Grafana auto-loads a dashboard with:

- quote requests by operation
- successful vs failed requests
- configured pool count
- quote latency

## Kubernetes

An example manifest is included at `deploy/kubernetes/liquidity-pool-manager.yaml`. It includes:

- ConfigMap for pool definitions
- Deployment
- Service
- readiness and liveness probes

## Project Structure

```text
app/
  config.py
  logger.py
  main.py
  metrics.py
  models.py
  pool_math.py
  service.py
config/
  pools.json
scripts/
  generate_strategy_report.py
src/
  ManagedLiquidityPool.sol
  MockERC20.sol
test/
  ManagedLiquidityPool.t.sol
tests/
  test_api.py
```

## Security Notes

- `.env` is ignored and never committed
- the Python service is read-only and does not hold wallet keys
- the Solidity contract is educational and should still be professionally audited before production use
- the sample config is safe public data for local planning

## License

MIT
