---
name: sift
description: Audit and compress verbose LLM prompts, scan local directories or GitHub repos for hardcoded prompt waste, verify rule preservation, and recommend cost-effective models using Sift. Use before shipping prompts, reviewing LLM PRs, or reducing token and compute costs.
---

# Sift Prompt & Compute Auditor

Use Sift to cut redundant tokens from LLM prompts while preserving strict constraints (`JSON`, schemas, HTTP status codes, citation tags, word limits) and routing tasks to the right-sized model.

## Quick Commands

Run from a repo where `sift` is installed or cloned:

```bash
# Audit and compress a single prompt (read from stdin to avoid shell quoting issues)
python -m sift audit --stdin --tool claude-code --calls 100000 < prompt.txt

# Enforce a prompt token budget in CI (exits 1 if over limit)
python -m sift audit --stdin --max-tokens 120 < prompt.txt

# Scan a local codebase for hardcoded prompts
python -m sift scan ./src --max-tokens 120 --json

# Scan a public GitHub repository
python -m sift scan https://github.com/owner/repo --json
```

## Python SDK

```python
from sift import optimize, scan

res = optimize(system_prompt, tool="claude-code", monthly_calls=100_000)
```

## Rules When Applying Cuts

1. Always check `constraints.score_pct` (and `constraints.missing`). Never ship a compressed prompt that drops a required key, status code, schema, or citation rule.
2. Prefer the recommended model tier when `task_type` indicates extraction, classification, or summarization.
3. Re-run with `--json` when summarizing savings across multiple prompts in a PR review.
