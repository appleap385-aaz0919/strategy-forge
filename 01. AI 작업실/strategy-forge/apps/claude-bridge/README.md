# @strategy-forge/claude-bridge

Node.js HTTP bridge that lets the StrategyForge Python backend call Claude
through Claude Code's **OAuth token** instead of `ANTHROPIC_API_KEY`.

> **Demo / dev only.** Service-scale use requires an API key.

## Prerequisites

1. **Claude Code CLI** installed and logged in:
   ```bash
   npm install -g @anthropic-ai/claude-code
   claude         # complete OAuth once
   ```
2. **No `ANTHROPIC_API_KEY`** in the shell that runs the bridge
   (Windows: `set ANTHROPIC_API_KEY=` in cmd, `$env:ANTHROPIC_API_KEY=$null` in PowerShell).

## Run

From the repo root:

```bash
pnpm install
pnpm --filter @strategy-forge/claude-bridge dev
# or on Windows:
scripts\dev-bridge.bat
```

## Endpoints

### `GET /health`
```json
{ "status": "ok", "service": "claude-bridge", "default_model": "...", "api_key_set": false }
```

### `POST /invoke`
```json
{
  "system": "You are a helpful assistant.",
  "messages": [{ "role": "user", "content": "Say hi" }],
  "model": "claude-opus-4-6",
  "max_tokens": 256
}
```
→
```json
{
  "text": "Hi!",
  "cost_usd": 0.002345,
  "input_tokens": 42,
  "output_tokens": 7,
  "session_id": "...",
  "model": "claude-opus-4-6",
  "stop_reason": "end_turn",
  "elapsed_sec": 1.23
}
```

## How the Python side uses it

Set in `.env`:
```
LLM_BACKEND=bridge
CLAUDE_BRIDGE_URL=http://127.0.0.1:8001
LLM_MOCK=false
```

Then `strategy_forge.llm.bridge.bridge_invoke` will call `POST /invoke` for
every agent request. No API key needed.
