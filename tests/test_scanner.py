import pytest

from sift.scanner import extract_prompts_from_source, parse_github_repo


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
