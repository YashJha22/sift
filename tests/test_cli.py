import asyncio
import json

from sift import optimize
from sift.cli import main
from sift.scanner import scan_local_path

BLOATED = (
    "You are a helpful and knowledgeable AI assistant. Please kindly read the "
    'customer support message below in order to classify it. I would like you to '
    'make sure that you return ONLY valid JSON with keys "category" and "summary".'
)


def test_sdk_optimize_compresses_and_keeps_rules(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    res = optimize(BLOATED, tool="claude-code", monthly_calls=100_000)
    assert res["tokens_saved"] > 0
    assert res["optimized_tokens"] < res["original_tokens"]
    assert res["constraints"]["score_pct"] == 100.0
    assert "JSON" in res["optimized_prompt"]
    assert res["monthly_usd_saved"] > 0


def test_scan_local_path_finds_python_prompt(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    src = tmp_path / "agent.py"
    src.write_text(f'SYSTEM_PROMPT = """{BLOATED}"""\n', encoding="utf-8")

    report = asyncio.run(scan_local_path(tmp_path))
    assert report["files_scanned"] == 1
    assert report["prompts_found"] == 1
    assert report["findings"][0]["symbol"] == "SYSTEM_PROMPT"
    assert report["totals"]["tokens_saved"] > 0


def test_cli_audit_json_and_budget_gate(capsys, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    rc = main(["audit", BLOATED, "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["tokens_saved"] > 0

    rc_fail = main(["audit", BLOATED, "--max-tokens", "10"])
    assert rc_fail == 1


def test_cli_scan_local_budget_gate(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    (tmp_path / "prompts.py").write_text(f'SUPPORT_PROMPT = """{BLOATED}"""\n', encoding="utf-8")

    rc_ok = main(["scan", str(tmp_path), "--max-tokens", "200"])
    assert rc_ok == 0
    assert "SUPPORT_PROMPT" in capsys.readouterr().out

    rc_fail = main(["scan", str(tmp_path), "--max-tokens", "10"])
    assert rc_fail == 1


def test_cli_max_waste_pct_gate(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert main(["audit", BLOATED, "--max-waste-pct", "5"]) == 1
    assert main(["audit", BLOATED, "--max-waste-pct", "99"]) == 0

    (tmp_path / "prompts.py").write_text(f'SUPPORT_PROMPT = """{BLOATED}"""\n', encoding="utf-8")
    assert main(["scan", str(tmp_path), "--max-waste-pct", "5"]) == 1
    assert main(["scan", str(tmp_path), "--max-waste-pct", "99"]) == 0


def test_cli_markdown_output(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert main(["audit", BLOATED, "--markdown"]) == 0
    audit_md = capsys.readouterr().out
    assert "### Sift Prompt Audit" in audit_md
    assert "| Monthly Savings |" in audit_md

    (tmp_path / "prompts.py").write_text(f'SUPPORT_PROMPT = """{BLOATED}"""\n', encoding="utf-8")
    assert main(["scan", str(tmp_path), "--markdown"]) == 0
    scan_md = capsys.readouterr().out
    assert "### Sift Scan:" in scan_md
    assert "| `prompts.py::SUPPORT_PROMPT` |" in scan_md
