import asyncio

import pytest

from sift.scanner import extract_prompts_from_source, parse_github_repo, scan_local_path


def test_parse_github_repo_valid():
    assert parse_github_repo("https://github.com/YashJha22/sift") == ("YashJha22", "sift")
    assert parse_github_repo("https://github.com/YashJha22/sift.git") == ("YashJha22", "sift")


def test_parse_github_repo_rejects_non_github():
    with pytest.raises(ValueError):
        parse_github_repo("http://127.0.0.1:8000/admin")
    with pytest.raises(ValueError):
        parse_github_repo("https://evil.example.com/a/b")


def test_extract_prompts_from_source():
    src = '''
# SYSTEM_PROMPT = """This comment should never be extracted as a prompt."""
SYSTEM_PROMPT = """You are a helpful assistant. Please classify this ticket into JSON."""
OTHER = "short"
'''
    found = extract_prompts_from_source("agent.py", src)
    assert len(found) == 1
    assert found[0]["symbol"] == "SYSTEM_PROMPT"
    assert "classify" in found[0]["prompt"]


def test_extract_prompts_from_yaml():
    src = """
system_prompt: |
  You are a helpful AI assistant. Please kindly classify this support ticket
  and return ONLY valid JSON with category and urgency.
short_prompt: "Too short"
"""
    found = extract_prompts_from_source("prompts/triage.yaml", src)
    assert len(found) == 1
    assert found[0]["symbol"] == "system_prompt"
    assert "support ticket" in found[0]["prompt"]


def test_extract_prompts_deduplicates_identical_bodies():
    src = '''
SYSTEM_PROMPT = """You are a helpful assistant. Please classify this ticket into JSON."""
ALT_SYSTEM_PROMPT = """You are a helpful assistant. Please classify this ticket into JSON."""
'''
    found = extract_prompts_from_source("agent.py", src)
    assert len(found) == 1
    assert found[0]["symbol"] == "SYSTEM_PROMPT"


def test_scan_report_includes_largest_finding_summary(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    (tmp_path / "a.py").write_text(
        'SMALL_PROMPT = """Return valid JSON with keys id and status for this item."""\n'
        'BIG_PROMPT = """You are a helpful AI assistant. Please kindly classify the incoming customer '
        'support message carefully and return ONLY valid JSON with keys category, urgency, and summary."""\n',
        encoding="utf-8",
    )
    report = asyncio.run(scan_local_path(tmp_path))
    assert report["totals"]["max_prompt_tokens"] > 0
    assert report["totals"]["largest_finding"] == "a.py::BIG_PROMPT"
