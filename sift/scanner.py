import ast
import asyncio
import os
import re
from pathlib import Path
from urllib.parse import quote, urlparse

import httpx

from sift.optimizer import (
    classify_task_and_model,
    compress_prompt,
    compute_routed_savings,
    compute_savings,
    count_tokens,
    resolve_price,
    verify_constraints,
)

SOURCE_EXTS = (".py", ".ts", ".tsx", ".js", ".jsx", ".yaml", ".yml")
MAX_FILES = 15
MAX_FILE_BYTES = 100_000
_NAME_HINT = re.compile(r"(?i)(?:prompt|system|instruction)")

_YAML_BLOCK_RE = re.compile(
    r"(?im)^[ \t]*([a-z0-9_]*(?:prompt|system|instruction)[a-z0-9_]*)\s*:\s*[|>][-+]?\s*\n"
    r"((?:[ \t]+.*\n?)+)"
)
_YAML_QUOTED_RE = re.compile(
    r'(?im)^[ \t]*([a-z0-9_]*(?:prompt|system|instruction)[a-z0-9_]*)\s*:\s*'
    r'(?:"([^"\n]{40,6000})"|\'([^\'\n]{40,6000})\')'
)

_JS_COMMENT_RE = re.compile(r"//[^\n]*|/\*[\s\S]*?\*/")
_JS_PROMPT_RE = re.compile(
    r"(?i)\b([a-z0-9_]*(?:prompt|system|instruction)[a-z0-9_]*)\s*(?::[^=]+)?=\s*"
    r'(?:`([\s\S]{40,6000}?)`|"([^"\n]{40,6000})"|\'([^\'\n]{40,6000})\')'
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


def _extract_python_prompts(path: str, content: str) -> list[dict[str, str]]:
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return []

    found: list[dict[str, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            text = node.value.value.strip()
            if len(text) < 40:
                continue
            for target in node.targets:
                if isinstance(target, ast.Name) and _NAME_HINT.search(target.id):
                    found.append({"file": path, "symbol": target.id, "prompt": text})
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and isinstance(node.value, ast.Constant):
            if isinstance(node.value.value, str) and len(node.value.value.strip()) >= 40 and _NAME_HINT.search(node.target.id):
                found.append({"file": path, "symbol": node.target.id, "prompt": node.value.value.strip()})
        elif isinstance(node, ast.Dict):
            keys = [k.value if isinstance(k, ast.Constant) and isinstance(k.value, str) else "" for k in node.keys]
            if "role" in keys and "content" in keys:
                role_idx = keys.index("role")
                content_idx = keys.index("content")
                role_node = node.values[role_idx]
                val_node = node.values[content_idx]
                if (
                    isinstance(role_node, ast.Constant)
                    and role_node.value == "system"
                    and isinstance(val_node, ast.Constant)
                    and isinstance(val_node.value, str)
                    and len(val_node.value.strip()) >= 40
                ):
                    found.append({"file": path, "symbol": "system_message", "prompt": val_node.value.strip()})
    return found


def _extract_yaml_prompts(path: str, content: str) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    for m in _YAML_BLOCK_RE.finditer(content):
        raw_lines = [ln.strip() for ln in m.group(2).splitlines() if ln.strip()]
        body = "\n".join(raw_lines).strip()
        if len(body) >= 40:
            found.append({"file": path, "symbol": m.group(1), "prompt": body})
    for m in _YAML_QUOTED_RE.finditer(content):
        body = (m.group(2) or m.group(3) or "").strip()
        if len(body) >= 40:
            found.append({"file": path, "symbol": m.group(1), "prompt": body})
    return found


def _dedupe_extracted(items: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[tuple[str, str]] = set()
    out: list[dict[str, str]] = []
    for item in items:
        key = (item["file"], item["prompt"].strip())
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def extract_prompts_from_source(path: str, content: str) -> list[dict[str, str]]:
    if path.endswith(".py"):
        return _dedupe_extracted(_extract_python_prompts(path, content))
    if path.endswith((".yaml", ".yml")):
        return _dedupe_extracted(_extract_yaml_prompts(path, content))

    stripped = _JS_COMMENT_RE.sub("", content)
    found: list[dict[str, str]] = []
    for m in _JS_PROMPT_RE.finditer(stripped):
        body = (m.group(2) or m.group(3) or m.group(4) or "").strip()
        if len(body) >= 40:
            found.append({"file": path, "symbol": m.group(1), "prompt": body})
    return _dedupe_extracted(found)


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

    def score(p: str) -> int:
        low = p.lower()
        return 0 if any(k in low for k in ("prompt", "agent", "llm", "ai", "optim", "chat")) else 1

    candidates.sort(key=lambda p: (score(p), len(p)))
    return candidates[:MAX_FILES]


SKIP_DIRS = {"node_modules", "dist", "build", ".venv", ".git", "__pycache__", "venv"}


async def _build_report(
    label: str,
    files_scanned: int,
    extracted: list[dict[str, str]],
    monthly_calls: int,
    model_preset: str,
    custom_price: float | None,
    tool: str,
) -> dict:
    sem = asyncio.Semaphore(4)
    price = resolve_price(model_preset, custom_price)

    async def audit_item(item: dict[str, str]) -> dict:
        orig_tok, _ = count_tokens(item["prompt"])
        async with sem:
            opt_prompt, rec_model, notes, mode = await compress_prompt(item["prompt"], tool)
        opt_tok, _ = count_tokens(opt_prompt)
        saved = max(0, orig_tok - opt_tok)
        sav = compute_savings(saved, monthly_calls, price)
        advice = classify_task_and_model(item["prompt"], tool)
        routed_usd = compute_routed_savings(
            orig_tok, opt_tok, monthly_calls, price, advice.recommended_price_per_1m
        )
        constraints = verify_constraints(item["prompt"], opt_prompt)
        return {
            "file": item["file"],
            "symbol": item["symbol"],
            "original_tokens": orig_tok,
            "optimized_tokens": opt_tok,
            "tokens_saved": saved,
            "reduction_pct": round((saved / orig_tok) * 100.0, 1) if orig_tok else 0.0,
            "monthly_usd_saved": sav.usd,
            "routed_monthly_usd_saved": routed_usd,
            "monthly_wh_saved": sav.wh,
            "monthly_co2_saved_g": sav.co2_g,
            "task_type": advice.task_type,
            "capabilities": advice.capabilities,
            "recommended_model": advice.recommended_model if tool != "direct-api" else rec_model,
            "rationale": advice.rationale,
            "preservation_pct": constraints["score_pct"],
            "optimized_prompt": opt_prompt,
            "mode": mode,
            "notes": notes,
        }

    findings = await asyncio.gather(*(audit_item(i) for i in extracted))
    total_orig = sum(f["original_tokens"] for f in findings)
    total_opt = sum(f["optimized_tokens"] for f in findings)
    total_saved = max(0, total_orig - total_opt)
    largest = max(findings, key=lambda f: f["original_tokens"], default=None)

    return {
        "repo": label,
        "files_scanned": files_scanned,
        "prompts_found": len(findings),
        "totals": {
            "original_tokens": total_orig,
            "optimized_tokens": total_opt,
            "tokens_saved": total_saved,
            "reduction_pct": round((total_saved / total_orig) * 100.0, 1) if total_orig else 0.0,
            "max_prompt_tokens": largest["original_tokens"] if largest else 0,
            "largest_finding": f"{largest['file']}::{largest['symbol']}" if largest else None,
            "monthly_usd_saved": round(sum(f["monthly_usd_saved"] for f in findings), 2),
            "routed_monthly_usd_saved": round(sum(f["routed_monthly_usd_saved"] for f in findings), 2),
            "monthly_wh_saved": round(sum(f["monthly_wh_saved"] for f in findings), 2),
            "monthly_co2_saved_g": round(sum(f["monthly_co2_saved_g"] for f in findings), 1),
        },
        "findings": list(findings),
    }


async def scan_local_path(
    target: str | Path,
    monthly_calls: int = 50_000,
    model_preset: str = "gpt-4o",
    custom_price: float | None = None,
    tool: str = "direct-api",
    max_files: int = 50,
) -> dict:
    root = Path(target).resolve()
    if not root.exists():
        raise ValueError(f"Path not found: {target}")

    if root.is_file():
        files = [root] if root.suffix in SOURCE_EXTS else []
        base = root.parent
    else:
        files = []
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix not in SOURCE_EXTS:
                continue
            if any(part in SKIP_DIRS for part in path.parts):
                continue
            low = path.name.lower()
            if low.startswith("test_") or ".test." in low or ".spec." in low:
                continue
            if path.stat().st_size > MAX_FILE_BYTES:
                continue
            files.append(path)
            if len(files) >= max_files:
                break
        base = root

    extracted: list[dict[str, str]] = []
    for path in files:
        rel = str(path.relative_to(base))
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        extracted.extend(extract_prompts_from_source(rel, content))

    return await _build_report(
        str(root.name), len(files), extracted[:30], monthly_calls, model_preset, custom_price, tool
    )


async def scan_github_repo(
    repo_url: str,
    monthly_calls: int,
    model_preset: str,
    custom_price: float | None,
    tool: str = "direct-api",
) -> dict:
    owner, repo = parse_github_repo(repo_url)
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "sift-scanner"}
    gh_token = os.getenv("GITHUB_TOKEN", "").strip()
    if gh_token:
        headers["Authorization"] = f"Bearer {gh_token}"

    sem = asyncio.Semaphore(4)

    async with httpx.AsyncClient(timeout=20, headers=headers, follow_redirects=False) as client:
        tree_resp = await client.get(
            f"https://api.github.com/repos/{owner}/{repo}/git/trees/HEAD?recursive=1"
        )
        if tree_resp.status_code == 404:
            raise ValueError("Repository not found or is private.")
        if tree_resp.status_code in (403, 429):
            raise ValueError("GitHub API rate limit reached. Set GITHUB_TOKEN or try again shortly.")
        tree_resp.raise_for_status()
        paths = _prioritize_paths(tree_resp.json().get("tree", []))

        async def fetch_file(path: str) -> list[dict[str, str]]:
            encoded = quote(path, safe="/")
            raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/HEAD/{encoded}"
            async with sem:
                resp = await client.get(raw_url)
                if resp.status_code != 200:
                    return []
                return extract_prompts_from_source(path, resp.text)

        batches = await asyncio.gather(*(fetch_file(p) for p in paths))

    extracted = [item for batch in batches for item in batch][:15]
    return await _build_report(
        f"{owner}/{repo}", len(paths), extracted, monthly_calls, model_preset, custom_price, tool
    )
