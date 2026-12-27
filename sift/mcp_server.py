from __future__ import annotations

import logging
import math
import os
import time
from collections import deque
from pathlib import Path

try:
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:  # mcp < 2.0
    from mcp.server.fastmcp import FastMCP

from sift import _optimize_async
from sift.optimizer import MODEL_PRICING_USD_PER_1M, TOOL_MODELS
from sift.scanner import parse_github_repo, scan_github_repo, scan_local_path

MAX_PROMPT_CHARS = 25_000
MIN_PROMPT_CHARS = 10
MAX_MONTHLY_CALLS = 100_000_000
MIN_PRICE_USD = 0.05
MAX_PRICE_USD = 100.0
MAX_SCAN_FILES = 100
MAX_REPO_URL_CHARS = 300
RATE_LIMIT_MAX = int(os.getenv("SIFT_MCP_RATE_LIMIT", "60"))
RATE_LIMIT_WINDOW_S = 60.0

_call_timestamps: deque[float] = deque()
logger = logging.getLogger(__name__)

mcp = FastMCP(
    "sift",
    instructions=(
        "Audit and compress LLM prompts, check constraint preservation, "
        "estimate token/cost/energy savings, and scan local codebases or "
        "public GitHub repositories for hardcoded prompt waste."
    ),
)


def _enforce_rate_limit() -> None:
    if RATE_LIMIT_MAX <= 0:
        return
    now = time.monotonic()
    cutoff = now - RATE_LIMIT_WINDOW_S
    while _call_timestamps and _call_timestamps[0] <= cutoff:
        _call_timestamps.popleft()
    if len(_call_timestamps) >= RATE_LIMIT_MAX:
        raise ValueError("Rate limit exceeded. Try again shortly.")
    _call_timestamps.append(now)


def _validate_common(
    tool: str,
    monthly_calls: int,
    model_preset: str,
    cost_per_1m_tokens: float | None,
) -> None:
    if tool not in TOOL_MODELS:
        raise ValueError(f"Unsupported tool preset '{tool}'.")
    if model_preset not in MODEL_PRICING_USD_PER_1M:
        raise ValueError(f"Unsupported model preset '{model_preset}'.")
    if not (1 <= monthly_calls <= MAX_MONTHLY_CALLS):
        raise ValueError(f"monthly_calls must be between 1 and {MAX_MONTHLY_CALLS}.")
    if cost_per_1m_tokens is not None:
        if not math.isfinite(cost_per_1m_tokens) or not (
            MIN_PRICE_USD <= cost_per_1m_tokens <= MAX_PRICE_USD
        ):
            raise ValueError(
                f"cost_per_1m_tokens must be between {MIN_PRICE_USD} and {MAX_PRICE_USD}."
            )


def _resolve_confined_path(raw_path: str) -> Path:
    if not raw_path or "\x00" in raw_path:
        raise ValueError("Invalid path.")
    root = Path(os.getenv("SIFT_MCP_ROOT", str(Path.cwd()))).resolve()
    candidate = Path(raw_path)
    resolved = (root / candidate).resolve() if not candidate.is_absolute() else candidate.resolve()
    if not resolved.is_relative_to(root):
        raise ValueError("Access denied: path must stay within the configured workspace root.")
    return resolved


@mcp.tool()
async def optimize_prompt(
    prompt: str,
    tool: str = "direct-api",
    monthly_calls: int = 50_000,
    model_preset: str = "gpt-4o",
    cost_per_1m_tokens: float | None = None,
) -> dict:
    """Compress a prompt while preserving constraints and estimate monthly savings."""
    _enforce_rate_limit()
    _validate_common(tool, monthly_calls, model_preset, cost_per_1m_tokens)
    if "\x00" in prompt:
        raise ValueError("Prompt contains invalid null bytes.")
    text = prompt.strip()
    if len(text) < MIN_PROMPT_CHARS:
        raise ValueError(f"Prompt must be at least {MIN_PROMPT_CHARS} characters.")
    if len(text) > MAX_PROMPT_CHARS:
        raise ValueError(f"Prompt exceeds maximum length of {MAX_PROMPT_CHARS} characters.")
    logger.info("mcp.optimize_prompt tool=%s model=%s chars=%d", tool, model_preset, len(text))
    return await _optimize_async(
        text,
        tool=tool,
        monthly_calls=monthly_calls,
        model_preset=model_preset,
        cost_per_1m_tokens=cost_per_1m_tokens,
    )


@mcp.tool()
async def scan_local(
    path: str,
    tool: str = "direct-api",
    monthly_calls: int = 50_000,
    model_preset: str = "gpt-4o",
    cost_per_1m_tokens: float | None = None,
    max_files: int = 50,
) -> dict:
    """Scan a local file or directory (confined to SIFT_MCP_ROOT) for hardcoded LLM prompts."""
    _enforce_rate_limit()
    _validate_common(tool, monthly_calls, model_preset, cost_per_1m_tokens)
    if not (1 <= max_files <= MAX_SCAN_FILES):
        raise ValueError(f"max_files must be between 1 and {MAX_SCAN_FILES}.")
    safe_path = _resolve_confined_path(path)
    logger.info("mcp.scan_local tool=%s model=%s max_files=%d", tool, model_preset, max_files)
    return await scan_local_path(
        safe_path,
        monthly_calls=monthly_calls,
        model_preset=model_preset,
        custom_price=cost_per_1m_tokens,
        tool=tool,
        max_files=max_files,
    )


@mcp.tool()
async def scan_github(
    repo_url: str,
    tool: str = "direct-api",
    monthly_calls: int = 50_000,
    model_preset: str = "gpt-4o",
    cost_per_1m_tokens: float | None = None,
) -> dict:
    """Scan a public github.com repository for hardcoded LLM prompts and compute waste."""
    _enforce_rate_limit()
    _validate_common(tool, monthly_calls, model_preset, cost_per_1m_tokens)
    url = repo_url.strip()
    if len(url) < 15 or len(url) > MAX_REPO_URL_CHARS:
        raise ValueError(f"repo_url must be between 15 and {MAX_REPO_URL_CHARS} characters.")
    parse_github_repo(url)
    logger.info("mcp.scan_github tool=%s model=%s url=%s", tool, model_preset, url)
    return await scan_github_repo(
        url,
        monthly_calls=monthly_calls,
        model_preset=model_preset,
        custom_price=cost_per_1m_tokens,
        tool=tool,
    )


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
