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


async def scan_github_repo(
    repo_url: str,
    monthly_calls: int,
    model_preset: str,
    custom_price: float | None,
) -> dict:
    owner, repo = parse_github_repo(repo_url)
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "sift-scanner"}

    async with httpx.AsyncClient(timeout=20, headers=headers) as client:
        tree_resp = await client.get(
            f"https://api.github.com/repos/{owner}/{repo}/git/trees/HEAD?recursive=1"
        )
        if tree_resp.status_code == 404:
            raise ValueError("Repository not found or is private.")
        tree_resp.raise_for_status()
        tree = tree_resp.json().get("tree", [])

        paths = _prioritize_paths(tree)
        extracted: list[dict[str, str]] = []

        for path in paths:
            raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/HEAD/{path}"
            file_resp = await client.get(raw_url)
            if file_resp.status_code != 200:
                continue
            extracted.extend(extract_prompts_from_source(path, file_resp.text))

    price = resolve_price(model_preset, custom_price)
    findings: list[dict] = []
    total_orig = 0
    total_opt = 0
    total_usd = 0.0
    total_wh = 0.0
    total_co2 = 0.0

    for item in extracted[:15]:
        orig_tok, _ = count_tokens(item["prompt"])
        opt_prompt, rec_model, notes = await compress_prompt(item["prompt"])
        opt_tok, _ = count_tokens(opt_prompt)
        saved = max(0, orig_tok - opt_tok)
        sav = compute_savings(saved, monthly_calls, price)
        advice = classify_task_and_model(item["prompt"])
        constraints = verify_constraints(item["prompt"], opt_prompt)

        total_orig += orig_tok
        total_opt += opt_tok
        total_usd += sav.usd
        total_wh += sav.wh
        total_co2 += sav.co2_g

        findings.append({
            "file": item["file"],
            "symbol": item["symbol"],
            "original_tokens": orig_tok,
            "optimized_tokens": opt_tok,
            "tokens_saved": saved,
            "reduction_pct": round((saved / orig_tok) * 100.0, 1) if orig_tok else 0.0,
            "monthly_usd_saved": sav.usd,
            "monthly_co2_saved_g": sav.co2_g,
            "task_type": advice.task_type,
            "capabilities": advice.capabilities,
            "recommended_model": rec_model,
            "rationale": advice.rationale,
            "preservation_pct": constraints["score_pct"],
            "optimized_prompt": opt_prompt,
            "notes": notes,
        })

    total_saved = max(0, total_orig - total_opt)
    return {
        "repo": f"{owner}/{repo}",
        "files_scanned": len(paths),
        "prompts_found": len(findings),
        "totals": {
            "original_tokens": total_orig,
            "optimized_tokens": total_opt,
            "tokens_saved": total_saved,
            "reduction_pct": round((total_saved / total_orig) * 100.0, 1) if total_orig else 0.0,
            "monthly_usd_saved": round(total_usd, 2),
            "monthly_wh_saved": round(total_wh, 2),
            "monthly_co2_saved_g": round(total_co2, 1),
        },
        "findings": findings,
    }
