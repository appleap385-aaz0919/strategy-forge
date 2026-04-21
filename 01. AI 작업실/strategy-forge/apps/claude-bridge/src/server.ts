/**
 * StrategyForge — Claude Code OAuth Bridge
 *
 * A thin Node.js HTTP service that exposes the Claude Agent SDK (which uses
 * Claude Code's OAuth token) over HTTP, so the Python FastAPI backend can
 * call Claude without needing an ANTHROPIC_API_KEY.
 *
 * ⚠️ Demo / personal-dev use only. See the source skill folder (folder 99
 *    in this repo) for licensing and operational caveats.
 *
 * Prerequisites:
 *   1) `npm install -g @anthropic-ai/claude-code`
 *   2) `claude` once to complete OAuth
 *   3) `ANTHROPIC_API_KEY` must be UNSET in this process
 *
 * Endpoints:
 *   GET  /health  → { status: "ok", service, api_key_warning? }
 *   POST /invoke  → { text, cost_usd, input_tokens, output_tokens, session_id, elapsed_sec }
 */
import express, { type Request, type Response } from "express";
import { query } from "@anthropic-ai/claude-agent-sdk";

const PORT = Number(process.env.BRIDGE_PORT ?? 8001);
// Match the Python app default (``config.py``). Override via env if needed.
const DEFAULT_MODEL = process.env.BRIDGE_DEFAULT_MODEL ?? "claude-opus-4-7";
// StrategyForge agents produce long structured outputs (Team 2: 10
// sections + JSON; Team 5: Part 0~9 report). The SDK counts each internal
// reasoning block as a "turn", so `maxTurns: 1` is far too strict — the
// SDK returns `error_max_turns` before the output is complete. We bump
// the default to 30 which comfortably covers all current agents.
const MAX_TURNS = Number(process.env.BRIDGE_MAX_TURNS ?? 30);

// Whitelist of Claude Code SDK tools (file/grep/bash/etc). Server-side
// Anthropic tools like ``web_search`` are NOT available on the OAuth path,
// so Team 2's ``web_search`` hint is silently dropped.
const ALLOWED_SDK_TOOLS = new Set<string>([
  "Read",
  "Write",
  "Edit",
  "Glob",
  "Grep",
  "Bash",
  "WebFetch",
  "NotebookEdit",
  "Task",
]);

if (process.env.ANTHROPIC_API_KEY) {
  // SDK prefers API key when set. We explicitly want OAuth, so warn loudly.
  console.warn(
    "[claude-bridge] ⚠ ANTHROPIC_API_KEY is set — SDK may prefer API key over OAuth.\n" +
      "                Unset it to force OAuth: `set ANTHROPIC_API_KEY=` (cmd) or `$env:ANTHROPIC_API_KEY=$null` (PS).",
  );
}

const app = express();
app.use(express.json({ limit: "10mb" }));

type InvokeMessage = { role: "user" | "assistant"; content: string };

type InvokeRequest = {
  system?: string;
  messages?: InvokeMessage[];
  model?: string;
  max_tokens?: number;
  tools?: string[];
  metadata?: Record<string, unknown>;
};

app.get("/health", (_req: Request, res: Response) => {
  res.json({
    status: "ok",
    service: "claude-bridge",
    default_model: DEFAULT_MODEL,
    max_turns: MAX_TURNS,
    api_key_set: Boolean(process.env.ANTHROPIC_API_KEY),
  });
});

/** Flatten (system + conversation) into the single prompt string the SDK expects. */
function buildPrompt(system: string | undefined, messages: InvokeMessage[]): string {
  const parts: string[] = [];
  if (system) {
    parts.push("[System Instructions]");
    parts.push(system.trim());
    parts.push("");
  }
  for (const m of messages) {
    parts.push(`[${m.role === "user" ? "User" : "Assistant"}]`);
    parts.push(m.content.trim());
    parts.push("");
  }
  return parts.join("\n").trim();
}

app.post("/invoke", async (req: Request, res: Response) => {
  const body = (req.body ?? {}) as InvokeRequest;
  const messages = body.messages ?? [];
  const model = body.model ?? DEFAULT_MODEL;

  if (messages.length === 0) {
    res.status(400).json({ error: "messages[] is required" });
    return;
  }

  // Filter incoming tool hints down to what the Claude Code SDK supports.
  // Unknown ones (e.g. Anthropic-server "web_search") are dropped silently.
  const requestedTools = (body.tools ?? []).filter((t) =>
    ALLOWED_SDK_TOOLS.has(t),
  );
  const droppedTools = (body.tools ?? []).filter(
    (t) => !ALLOWED_SDK_TOOLS.has(t),
  );
  if (droppedTools.length > 0) {
    console.warn(
      "[claude-bridge] dropped unsupported tools:",
      droppedTools.join(", "),
    );
  }

  const prompt = buildPrompt(body.system, messages);
  const started = Date.now();
  const agentName =
    typeof body.metadata?.agent === "string"
      ? (body.metadata.agent as string)
      : "unknown";

  console.log(
    `[claude-bridge] /invoke → agent=${agentName} model=${model} prompt_chars=${prompt.length}`,
  );
  // Heartbeat every 30s so user sees the request is still being processed.
  const heartbeat = setInterval(() => {
    const secs = Math.round((Date.now() - started) / 1000);
    console.log(`[claude-bridge] ... ${agentName} still running (${secs}s)`);
  }, 30_000);

  try {
    const q = query({
      prompt,
      options: {
        maxTurns: MAX_TURNS,
        allowedTools: requestedTools,
        permissionMode: "dontAsk",
        persistSession: false,
        // The SDK accepts a model hint. Claude Code maps it to the underlying
        // subscription tier available to the OAuth account.
        model,
      },
    });

    let text = "";
    let costUsd = 0;
    let sessionId = "";
    let stopReason = "end_turn";

    for await (const msg of q) {
      if (msg.type === "system" && msg.subtype === "init") {
        sessionId = msg.session_id ?? "";
      }
      if (msg.type === "result") {
        if (msg.subtype === "success") {
          text = msg.result;
          costUsd = msg.total_cost_usd ?? 0;
        } else {
          throw new Error(`SDK query failed: ${msg.subtype}`);
        }
      }
    }

    const elapsed = (Date.now() - started) / 1000;
    clearInterval(heartbeat);

    // The SDK does not expose input/output token counts separately, so we
    // estimate from character length (~4 chars/token). Cost is authoritative.
    const inputTokens = Math.ceil(prompt.length / 4);
    const outputTokens = Math.ceil(text.length / 4);

    console.log(
      `[claude-bridge] ✓ ${agentName} done · ${elapsed.toFixed(1)}s · $${costUsd.toFixed(4)} · ${text.length} chars`,
    );

    res.json({
      text,
      cost_usd: Number(costUsd.toFixed(6)),
      input_tokens: inputTokens,
      output_tokens: outputTokens,
      session_id: sessionId,
      model,
      stop_reason: stopReason,
      elapsed_sec: Number(elapsed.toFixed(3)),
    });
  } catch (err) {
    clearInterval(heartbeat);
    const elapsed = (Date.now() - started) / 1000;
    const message = err instanceof Error ? err.message : String(err);
    console.error(
      `[claude-bridge] ✗ ${agentName} FAILED · ${elapsed.toFixed(1)}s · ${message}`,
    );
    res.status(500).json({ error: message });
  }
});

app.listen(PORT, () => {
  console.log(`[claude-bridge] listening on http://127.0.0.1:${PORT}`);
  console.log(`[claude-bridge] default model: ${DEFAULT_MODEL}`);
});
