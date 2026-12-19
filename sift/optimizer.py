import difflib
import json
import os
import re
from dataclasses import dataclass

import httpx

try:
    import tiktoken

    _ENC = tiktoken.get_encoding("cl100k_base")
except ImportError:
    _ENC = None

MODEL_PRICING_USD_PER_1M: dict[str, float] = {
    "gpt-4o": 2.50,
    "gpt-4o-mini": 0.15,
    "o3": 10.00,
    "o3-mini": 1.10,
    "claude-opus-4": 15.00,
    "claude-3.5-sonnet": 3.00,
    "claude-3.5-haiku": 0.80,
    "gemini-2.5-pro": 1.25,
    "gemini-2.5-flash": 0.15,
    "gemini-2.5-flash-lite": 0.08,
    "custom": 5.00,
}

# Models organized by developer tool/platform (fast tier vs. reasoning tier).
TOOL_MODELS: dict[str, dict[str, str]] = {
    "direct-api": {"fast": "gemini-2.5-flash / gpt-4o-mini", "reasoning": "claude-3.5-sonnet / gemini-2.5-pro"},
    "antigravity": {"fast": "Gemini 2.5 Flash", "reasoning": "Gemini 2.5 Pro / Claude Sonnet"},
    "openai": {"fast": "GPT-4o mini", "reasoning": "o3 / GPT-4o"},
    "codex": {"fast": "GPT-4o mini", "reasoning": "o3 / o3-mini"},
    "claude-code": {"fast": "Claude 3.5 Haiku", "reasoning": "Claude 3.5 Sonnet / Opus 4"},
    "cursor": {"fast": "GPT-4o mini / Gemini 2.5 Flash", "reasoning": "Claude 3.5 Sonnet / o3-mini"},
    "windsurf": {"fast": "Gemini 2.5 Flash / GPT-4o mini", "reasoning": "Claude 3.5 Sonnet / GPT-4o"},
    "copilot": {"fast": "GPT-4o mini", "reasoning": "Claude 3.5 Sonnet / GPT-4o"},
    "gemini": {"fast": "Gemini 2.5 Flash", "reasoning": "Gemini 2.5 Pro"},
}

# Conservative inference baseline: ~0.35 Wh / 1k tokens, ~400 g CO2e / kWh global grid avg.
WH_PER_1K_TOKENS = 0.35
CO2_GRAMS_PER_WH = 0.40

SYSTEM_PROMPT = """Compress the user's LLM prompt without dropping intent, schema keys, enum values, or numeric limits.
Remove polite filler and repetition. Recommend the smallest reliable model tier.

Return ONLY valid JSON:
{
  "optimized_prompt": "string",
  "recommended_model": "string",
  "notes": "string (1-2 concise sentences)"
}"""

_FILLERS = [
    (r"\byou are a helpful(?: and knowledgeable)?(?: ai)? assistant\.?\s*", ""),
    (r"\bas an ai(?: language)? model,?\s*", ""),
    (r"\bso,\s*with all of that being said,?\s*", ""),
    (r"\bwith all (?:of )?that (?:being )?said,?\s*", ""),
    (r"\bcould you (?:please )?(?:kindly )?(?:and thoughtfully )?", ""),
    (r"\bcan you (?:please )?(?:kindly )?", ""),
    (r"\bi would like you to\s+", ""),
    (r"\bplease\s+kindly\s+", ""),
    (r"\bplease\s+", ""),
    (r"\bkindly\s+", ""),
    (r"\band thoughtfully\s+", ""),
    (r"\bmake sure that you\s+", ""),
    (r"\bmake sure to\s+", ""),
    (r"\bin order to\s+", "to "),
    (r"\bit is (?:very )?important that you\s+", ""),
    (r"\bdo not forget to\s+", ""),
    (r"\bensure that you\s+", ""),
]

# Whole-sentence fluff patterns dropped only when the sentence has no technical/constraint tokens.
_FLUFF_SENTENCE_RE = re.compile(
    r"(?i)(?:^hey\b|^hi\b|^hello\b|first of all|absolutely amazing|really appreciate|"
    r"taking the time|super important task|as you know|cutting-edge|enterprise-grade|"
    r"put on your hat|legendary|10x|deep mastery|think very carefully|cannot afford|"
    r"silly mistakes|going live soon|counting on me|do not skip anything|"
    r"thank you so much|wonderful assistance|truly a lifesaver|top-tier coding standards)"
)

_TASK_ANCHOR_RE = re.compile(
    r"(?i)(?:\b(?:write|create|build|implement|return|accept|hash|validate|classify|"
    r"extract|summarize|parse|review|convert|endpoint|api|json|sql|http|post|get|put|delete|"
    r"fastapi|python|typescript|bcrypt|pep\s*8)\b|/[a-z0-9_-]+|`[^`]+`|\"[^\"]+\"|\b\d{3}\b)"
)

_CONSTRAINT_KEYWORDS = (
    "json", "xml", "csv", "yaml", "markdown", "strict", "only", "never", "must",
)


@dataclass(frozen=True)
class Savings:
    usd: float
    wh: float
    co2_g: float


@dataclass(frozen=True)
class ModelAdvice:
    task_type: str
    capabilities: list[str]
    recommended_model: str
    recommended_price_per_1m: float
    rationale: str


def classify_task_and_model(prompt: str, tool: str = "direct-api") -> ModelAdvice:
    lower = prompt.lower()
    caps: list[str] = []
    tiers = TOOL_MODELS.get(tool, TOOL_MODELS["direct-api"])

    if any(w in lower for w in ("json", "xml", "csv", "yaml", "schema", "keys")):
        caps.append("structured-output")
    if any(w in lower for w in ("classify", "categorize", "label", "sentiment", "route", "triage")):
        caps.append("classification")
    if any(w in lower for w in ("extract", "parse", "entity", "fields")):
        caps.append("extraction")
    if any(w in lower for w in ("summarize", "summary", "tldr", "condense")):
        caps.append("summarization")
    if any(w in lower for w in ("code", "python", "typescript", "sql", "refactor", "debug", "function")):
        caps.append("coding")
    if any(w in lower for w in ("step by step", "reason", "architect", "prove", "math", "audit", "tradeoff")):
        caps.append("deep-reasoning")
    if any(w in lower for w in ("tool", "function call", "agent", "mcp")):
        caps.append("tool-use")

    if not caps:
        caps.append("general-text")

    if "deep-reasoning" in caps or ("coding" in caps and len(prompt) > 1200):
        return ModelAdvice(
            task_type="Complex reasoning / coding",
            capabilities=caps,
            recommended_model=tiers["reasoning"],
            recommended_price_per_1m=1.25,
            rationale="Prompt requires multi-step reasoning or complex code; use your tool's reasoning tier.",
        )
    if "coding" in caps or "tool-use" in caps:
        return ModelAdvice(
            task_type="Code or agent tool-use",
            capabilities=caps,
            recommended_model=tiers["fast"],
            recommended_price_per_1m=0.15,
            rationale="Scoped code/tool prompts run reliably on fast models with structured outputs.",
        )
    if any(c in caps for c in ("classification", "extraction", "summarization", "structured-output")):
        return ModelAdvice(
            task_type="Classification / extraction / summary",
            capabilities=caps,
            recommended_model=tiers["fast"],
            recommended_price_per_1m=0.15,
            rationale="Deterministic classification/extraction tasks do not need frontier models; fast models cut cost ~90%.",
        )
    return ModelAdvice(
        task_type="General text generation",
        capabilities=caps,
        recommended_model=tiers["fast"],
        recommended_price_per_1m=0.15,
        rationale="Standard text generation fits fast, low-energy models without quality loss.",
    )


def count_tokens(text: str) -> tuple[int, str]:
    if _ENC is not None:
        return max(1, len(_ENC.encode(text))), "tiktoken:cl100k_base"
    pieces = re.findall(r"\w+|[^\w\s]", text)
    return max(1, int(len(pieces) * 1.25)), "regex-fallback"


def resolve_price(preset: str, custom_price: float | None) -> float:
    if custom_price is not None:
        return custom_price
    return MODEL_PRICING_USD_PER_1M.get(preset, 2.50)


def compute_savings(tokens_saved: int, monthly_calls: int, price_per_1m: float) -> Savings:
    total = max(0, tokens_saved) * monthly_calls
    usd = round((total / 1_000_000) * price_per_1m, 2)
    wh = round((total / 1_000) * WH_PER_1K_TOKENS, 2)
    co2_g = round(wh * CO2_GRAMS_PER_WH, 1)
    return Savings(usd=usd, wh=wh, co2_g=co2_g)


def extract_constraints(prompt: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()

    def add(tok: str) -> None:
        key = tok.lower()
        if key not in seen and len(tok) >= 2:
            seen.add(key)
            found.append(tok)

    for m in re.findall(r'"([^"\n]{2,40})"', prompt):
        add(m.strip())
    for m in re.findall(r"`([^`\n]{2,40})`", prompt):
        add(m.strip())
    for m in re.findall(r"\[[A-Za-z0-9_.-]{2,30}\]", prompt):
        add(m)
    for m in re.findall(r"\b\d+(?:\.\d+)?%?\b", prompt):
        add(m)
    lower = prompt.lower()
    for kw in _CONSTRAINT_KEYWORDS:
        if re.search(rf"\b{kw}\b", lower):
            add(kw.upper() if kw in ("json", "xml", "csv", "yaml") else kw)

    return found[:20]


def verify_constraints(original: str, optimized: str) -> dict:
    constraints = extract_constraints(original)
    if not constraints:
        return {"score_pct": 100.0, "preserved": [], "missing": []}

    opt_lower = optimized.lower()
    preserved = [c for c in constraints if c.lower() in opt_lower]
    missing = [c for c in constraints if c.lower() not in opt_lower]
    score = round((len(preserved) / len(constraints)) * 100.0, 1)
    return {"score_pct": score, "preserved": preserved, "missing": missing}


def build_word_diff(original: str, optimized: str) -> list[dict[str, str]]:
    a = original.split()
    b = optimized.split()
    matcher = difflib.SequenceMatcher(None, a, b)
    out: list[dict[str, str]] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            out.append({"kind": "equal", "text": " ".join(a[i1:i2])})
        elif tag == "delete":
            out.append({"kind": "delete", "text": " ".join(a[i1:i2])})
        elif tag == "insert":
            out.append({"kind": "insert", "text": " ".join(b[j1:j2])})
        elif tag == "replace":
            out.append({"kind": "delete", "text": " ".join(a[i1:i2])})
            out.append({"kind": "insert", "text": " ".join(b[j1:j2])})
    return out


def rule_based_compress(prompt: str) -> tuple[str, str, str]:
    # Split into sentences while preserving line breaks, then drop pure-fluff sentences.
    kept_sentences: list[str] = []
    dropped_sentences = 0
    for block in prompt.splitlines():
        if not block.strip():
            continue
        for sent in re.split(r"(?<=[.!?])\s+", block.strip()):
            if _FLUFF_SENTENCE_RE.search(sent) and not _TASK_ANCHOR_RE.search(sent):
                dropped_sentences += 1
                continue
            kept_sentences.append(sent)

    out = " ".join(kept_sentences) if kept_sentences else prompt
    removed = dropped_sentences
    for pattern, repl in _FILLERS:
        out, n = re.subn(pattern, repl, out, flags=re.IGNORECASE)
        removed += n

    out = re.sub(r"[ \t]+", " ", out)
    out = re.sub(r"\s+([.,;:?])", r"\1", out).strip()
    if out and out[0].islower():
        out = out[0].upper() + out[1:]

    advice = classify_task_and_model(out)
    note = (
        f"Removed {dropped_sentences} filler sentence(s) and {removed - dropped_sentences} verbose phrase(s) "
        "(set GEMINI_API_KEY for full semantic rewrites)."
    )
    return out, advice.recommended_model, note


async def gemini_compress(prompt: str, api_key: str) -> tuple[str, str, str]:
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        "gemini-2.5-flash:generateContent"
    )
    # Delimit untrusted input so prompt content is compressed rather than executed.
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"parts": [{"text": f"<user_prompt>\n{prompt}\n</user_prompt>"}]}],
        "generationConfig": {
            "response_mime_type": "application/json",
            "maxOutputTokens": 4096,
        },
    }
    headers = {"x-goog-api-key": api_key}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        data = json.loads(raw)
        return (
            data["optimized_prompt"].strip(),
            data.get("recommended_model", "gemini-2.5-flash"),
            data.get("notes", ""),
        )


async def compress_prompt(prompt: str) -> tuple[str, str, str]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key:
        try:
            return await gemini_compress(prompt, api_key)
        except (httpx.HTTPError, KeyError, ValueError):
            out, model, _ = rule_based_compress(prompt)
            return out, model, "Gemini API unavailable or rate-limited; fell back to local compressor."
    return rule_based_compress(prompt)


async def run_prompt_once(system_prompt: str, sample_input: str, api_key: str) -> str:
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        "gemini-2.5-flash:generateContent"
    )
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"parts": [{"text": sample_input}]}],
        "generationConfig": {"maxOutputTokens": 1024},
    }
    headers = {"x-goog-api-key": api_key}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        return resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()


async def verify_output_parity(
    original_prompt: str,
    optimized_prompt: str,
    sample_input: str,
) -> dict:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key:
        try:
            orig_out = await run_prompt_once(original_prompt, sample_input, api_key)
            opt_out = await run_prompt_once(optimized_prompt, sample_input, api_key)
            mode = "live-gemini"
        except (httpx.HTTPError, KeyError, ValueError):
            check = verify_constraints(original_prompt, optimized_prompt)
            orig_out = f"[Fallback parity check] Constraints detected: {', '.join(check['preserved']) or 'none'}"
            opt_out = f"[Fallback parity check] Constraints preserved: {check['score_pct']}% ({len(check['missing'])} missing)"
            mode = "offline-structural"
    else:
        check = verify_constraints(original_prompt, optimized_prompt)
        orig_out = f"[Offline parity check] Constraints detected: {', '.join(check['preserved']) or 'none'}"
        opt_out = f"[Offline parity check] Constraints preserved: {check['score_pct']}% ({len(check['missing'])} missing)"
        mode = "offline-structural"

    sim = round(difflib.SequenceMatcher(None, orig_out.lower(), opt_out.lower()).ratio() * 100.0, 1)
    return {
        "mode": mode,
        "similarity_pct": sim if mode == "live-gemini" else verify_constraints(original_prompt, optimized_prompt)["score_pct"],
        "original_output": orig_out,
        "optimized_output": opt_out,
    }
