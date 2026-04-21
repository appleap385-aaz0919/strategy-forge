# StrategyForge API

FastAPI backend for StrategyForge.

## Setup (local, no Docker)

```bash
# From apps/api directory
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -e ".[dev]"
cp ../../.env.example ../../.env
# edit ../../.env

uvicorn strategy_forge.main:app --reload --host 127.0.0.1 --port 8000
```

Health check: http://localhost:8000/health
