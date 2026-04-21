@echo off
REM StrategyForge Claude Code OAuth bridge (Node.js)
REM Prerequisites:
REM   1) npm install -g @anthropic-ai/claude-code
REM   2) `claude` once to complete OAuth
REM   3) ANTHROPIC_API_KEY must be UNSET for OAuth to be used
setlocal
cd /d "%~dp0\.."

REM Ensure ANTHROPIC_API_KEY is not forwarded to the bridge process.
set ANTHROPIC_API_KEY=

call pnpm --filter @strategy-forge/claude-bridge dev
endlocal
