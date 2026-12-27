import asyncio
import json

import pytest

import sift.mcp_server as mcp_mod
from sift.mcp_server import mcp, optimize_prompt, scan_github, scan_local

BLOATED = (
    "You are a helpful and knowledgeable AI assistant. Please kindly read the "
    'customer support message below in order to classify it. I would like you to '
    'make sure that you return ONLY valid JSON with keys "category" and "summary".'
)


@pytest.fixture(autouse=True)
def _reset_rate_limit():
    mcp_mod._call_timestamps.clear()
    yield
    mcp_mod._call_timestamps.clear()


def _extract_payload(call_result):
    if hasattr(call_result, "content"):
        if getattr(call_result, "structured_content", None) is not None:
            return call_result.structured_content
        return json.loads(call_result.content[0].text)
    if isinstance(call_result, tuple) and len(call_result) == 2 and isinstance(call_result[1], dict):
        return call_result[1]
    blocks = call_result[0] if isinstance(call_result, tuple) else call_result
    return json.loads(blocks[0].text)


def test_mcp_registers_expected_tools():
    async def _list():
        tools = await mcp.list_tools()
        return {t.name for t in tools}

    names = asyncio.run(_list())
    assert {"optimize_prompt", "scan_local", "scan_github"}.issubset(names)


def test_mcp_optimize_and_scan_local_in_running_loop(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("SIFT_MCP_ROOT", str(tmp_path))
    (tmp_path / "agent.py").write_text(f'SYSTEM_PROMPT = """{BLOATED}"""\n', encoding="utf-8")

    async def _run():
        opt_raw = await mcp.call_tool(
            "optimize_prompt",
            {"prompt": BLOATED, "tool": "claude-code", "monthly_calls": 100_000},
        )
        opt = _extract_payload(opt_raw)
        assert opt["tokens_saved"] > 0
        assert opt["constraints"]["score_pct"] == 100.0
        assert "JSON" in opt["optimized_prompt"]

        scan_raw = await mcp.call_tool(
            "scan_local",
            {"path": str(tmp_path), "tool": "direct-api"},
        )
        report = _extract_payload(scan_raw)
        assert report["files_scanned"] == 1
        assert report["prompts_found"] == 1
        assert report["findings"][0]["symbol"] == "SYSTEM_PROMPT"

    asyncio.run(_run())


def test_mcp_optimize_input_validation():
    with pytest.raises(ValueError, match="at least 10 characters"):
        asyncio.run(optimize_prompt("too short"))
    with pytest.raises(ValueError, match="exceeds maximum length"):
        asyncio.run(optimize_prompt("x" * 25_001))
    with pytest.raises(ValueError, match="Unsupported tool preset"):
        asyncio.run(optimize_prompt(BLOATED, tool="evil-tool"))
    with pytest.raises(ValueError, match="Unsupported model preset"):
        asyncio.run(optimize_prompt(BLOATED, model_preset="nonexistent-model"))
    with pytest.raises(ValueError, match="monthly_calls"):
        asyncio.run(optimize_prompt(BLOATED, monthly_calls=0))
    with pytest.raises(ValueError, match="cost_per_1m_tokens"):
        asyncio.run(optimize_prompt(BLOATED, cost_per_1m_tokens=-1.0))


def test_mcp_scan_local_blocks_path_traversal(tmp_path, monkeypatch):
    monkeypatch.setenv("SIFT_MCP_ROOT", str(tmp_path))
    with pytest.raises(ValueError, match="Access denied"):
        asyncio.run(scan_local("/etc"))
    with pytest.raises(ValueError, match="Access denied"):
        asyncio.run(scan_local("../"))
    with pytest.raises(ValueError, match="max_files"):
        asyncio.run(scan_local(str(tmp_path), max_files=500))


def test_mcp_scan_github_awaits_async_scanner_and_blocks_ssrf(monkeypatch):
    called = {}

    async def _fake_scan_github(repo_url, monthly_calls, model_preset, custom_price, tool="direct-api"):
        called["args"] = (repo_url, monthly_calls, model_preset, custom_price, tool)
        return {"repo": "owner/repo", "files_scanned": 1, "prompts_found": 0, "totals": {}, "findings": []}

    monkeypatch.setattr("sift.mcp_server.scan_github_repo", _fake_scan_github)

    res = asyncio.run(
        scan_github("https://github.com/owner/repo", tool="cursor", monthly_calls=25_000)
    )
    assert res["repo"] == "owner/repo"
    assert called["args"] == ("https://github.com/owner/repo", 25_000, "gpt-4o", None, "cursor")

    with pytest.raises(ValueError, match="github.com"):
        asyncio.run(scan_github("http://169.254.169.254/latest/meta-data"))


def test_mcp_rate_limit(monkeypatch):
    monkeypatch.setattr(mcp_mod, "RATE_LIMIT_MAX", 2)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    asyncio.run(optimize_prompt(BLOATED))
    asyncio.run(optimize_prompt(BLOATED))
    with pytest.raises(ValueError, match="Rate limit exceeded"):
        asyncio.run(optimize_prompt(BLOATED))
