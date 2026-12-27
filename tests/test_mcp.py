import asyncio
import json

import pytest

from sift.mcp_server import mcp, optimize_prompt, scan_github, scan_local

BLOATED = (
    "You are a helpful and knowledgeable AI assistant. Please kindly read the "
    'customer support message below in order to classify it. I would like you to '
    'make sure that you return ONLY valid JSON with keys "category" and "summary".'
)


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


def test_mcp_optimize_rejects_short_prompt():
    with pytest.raises(ValueError, match="at least 10 characters"):
        asyncio.run(optimize_prompt("too short"))


def test_mcp_scan_github_awaits_async_scanner(monkeypatch):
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


def test_mcp_scan_local_direct_await(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    (tmp_path / "prompts.py").write_text(f'PROMPT = """{BLOATED}"""\n', encoding="utf-8")
    res = asyncio.run(scan_local(str(tmp_path)))
    assert res["prompts_found"] == 1
