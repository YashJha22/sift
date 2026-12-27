from __future__ import annotations

try:
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:  # mcp < 2.0
    from mcp.server.fastmcp import FastMCP

from sift import _optimize_async
from sift.scanner import scan_github_repo, scan_local_path

mcp = FastMCP(
    "sift",
    instructions=(
        "Audit and compress LLM prompts, check constraint preservation, "
        "estimate token/cost/energy savings, and scan local codebases or "
        "public GitHub repositories for hardcoded prompt waste."
    ),
)


@mcp.tool()
async def optimize_prompt(
    prompt: str,
    tool: str = "direct-api",
    monthly_calls: int = 50_000,
    model_preset: str = "gpt-4o",
    cost_per_1m_tokens: float | None = None,
) -> dict:
    """Compress a prompt while preserving constraints and estimate monthly savings."""
    text = prompt.strip()
    if len(text) < 10:
        raise ValueError("Prompt must be at least 10 characters.")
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
    """Scan a local file or directory for hardcoded LLM prompts and compute waste."""
    return await scan_local_path(
        path,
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
    return await scan_github_repo(
        repo_url,
        monthly_calls=monthly_calls,
        model_preset=model_preset,
        custom_price=cost_per_1m_tokens,
        tool=tool,
    )


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
