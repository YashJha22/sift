import re
from urllib.parse import urlparse

import httpx

from sift.optimizer import (
    classify_task_and_model,
    compress_prompt,
    compute_savings,
    count_tokens,
    resolve_price,
    verify_constraints,
)

SOURCE_EXTS = (".py", ".ts", ".tsx", ".js", ".jsx")
MAX_FILES = 15
MAX_FILE_BYTES = 100_000

# Match variable assignments like SYSTEM_PROMPT = """...""" or prompt = `...`
_PROMPT_ASSIGN_RE = re.compile(
    r"(?i)\b([a-z0-9_]*(?:prompt|system|instruction)[a-z0-9_]*)\s*(?::[^=]+)?=\s*"
    r'(?:"""([\s\S]{40,6000}?)"""|\'\'\'([\s\S]{40,6000}?)\'\'\'|`([\s\S]{40,6000}?)`)',
)


def parse_github_repo(url: str) -> tuple[str, str]:
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or parsed.netloc.lower() not in (
        "github.com",
        "www.github.com",
    ):
        raise ValueError("Only public github.com repository URLs are supported.")

    parts = [p for p in parsed.path.strip("/").split("/") if p]
    if len(parts) < 2:
        raise ValueError("Expected URL format: https://github.com/owner/repo")

    owner = parts[0]
    repo = parts[1].removesuffix(".git")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", owner) or not re.fullmatch(r"[A-Za-z0-9_.-]+", repo):
        raise ValueError("Invalid GitHub owner or repository name.")
    return owner, repo


def extract_prompts_from_source(path: str, content: str) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    for m in _PROMPT_ASSIGN_RE.finditer(content):
        var_name = m.group(1)
        body = (m.group(2) or m.group(3) or m.group(4) or "").strip()
        if len(body) >= 40:
            found.append({"file": path, "symbol": var_name, "prompt": body})
    return found


def _prioritize_paths(tree_items: list[dict]) -> list[str]:
    candidates = [
        item["path"]
        for item in tree_items
        if item.get("type") == "blob"
        and item.get("size", 0) <= MAX_FILE_BYTES
        and item["path"].endswith(SOURCE_EXTS)
        and not any(
            skip in item["path"].lower()
            for skip in ("node_modules/", "dist/", "build/", ".venv/", "test_", ".test.", ".spec.")
        )
    ]
    # Scan files with prompt/agent/llm/ai in the path first so we hit real prompts within MAX_FILES.
    def score(p: str) -> int:
        low = p.lower()
        return 0 if any(k in low for k in ("prompt", "agent", "llm", "ai", "optim", "chat")) else 1

    candidates.sort(key=lambda p: (score(p), len(p)))
    return candidates[:MAX_FILES]


