import asyncio
from pathlib import Path

from sift.optimizer import (
    classify_task_and_model,
    compress_prompt,
    compute_routed_savings,
    compute_savings,
    count_tokens,
    resolve_price,
    verify_constraints,
)
from sift.scanner import scan_github_repo, scan_local_path


async def _optimize_async(
    prompt: str,
    tool: str = "direct-api",
    monthly_calls: int = 50_000,
    model_preset: str = "gpt-4o",
    cost_per_1m_tokens: float | None = None,
) -> dict:
    orig_tok, tokenizer = count_tokens(prompt)
    opt_prompt, rec_model, notes, mode = await compress_prompt(prompt, tool)
    opt_tok, _ = count_tokens(opt_prompt)
    saved = max(0, orig_tok - opt_tok)
    price = resolve_price(model_preset, cost_per_1m_tokens)
    savings = compute_savings(saved, monthly_calls, price)
    advice = classify_task_and_model(prompt, tool)
    routed_usd = compute_routed_savings(
        orig_tok, opt_tok, monthly_calls, price, advice.recommended_price_per_1m
    )
    constraints = verify_constraints(prompt, opt_prompt)
    final_model = advice.recommended_model if tool != "direct-api" else rec_model
    return {
        "original_tokens": orig_tok,
        "optimized_tokens": opt_tok,
        "tokens_saved": saved,
        "reduction_pct": round((saved / orig_tok) * 100.0, 1) if orig_tok else 0.0,
        "tokenizer": tokenizer,
        "mode": mode,
        "optimized_prompt": opt_prompt,
        "recommended_model": final_model,
        "task_type": advice.task_type,
        "monthly_usd_saved": savings.usd,
        "routed_monthly_usd_saved": routed_usd,
        "monthly_wh_saved": savings.wh,
        "monthly_co2_saved_g": savings.co2_g,
        "constraints": constraints,
        "notes": notes,
    }


def optimize(
    prompt: str,
    tool: str = "direct-api",
    monthly_calls: int = 50_000,
    model_preset: str = "gpt-4o",
    cost_per_1m_tokens: float | None = None,
) -> dict:
    return asyncio.run(
        _optimize_async(prompt, tool, monthly_calls, model_preset, cost_per_1m_tokens)
    )


def scan(
    target: str | Path,
    monthly_calls: int = 50_000,
    model_preset: str = "gpt-4o",
    cost_per_1m_tokens: float | None = None,
    tool: str = "direct-api",
) -> dict:
    s = str(target)
    if s.startswith(("http://", "https://")):
        return asyncio.run(
            scan_github_repo(s, monthly_calls, model_preset, cost_per_1m_tokens, tool)
        )
    return asyncio.run(
        scan_local_path(target, monthly_calls, model_preset, cost_per_1m_tokens, tool)
    )


__all__ = ["optimize", "scan"]
