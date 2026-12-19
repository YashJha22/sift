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
    "claude-3.5-sonnet": 3.00,
    "gemini-2.5-pro": 1.25,
    "gpt-4o-mini": 0.15,
    "gemini-2.5-flash": 0.15,
    "custom": 5.00,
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
    (r"\bi would like you to\s+", ""),
    (r"\bplease\s+kindly\s+", ""),
    (r"\bplease\s+", ""),
    (r"\bkindly\s+", ""),
    (r"\bmake sure that you\s+", ""),
    (r"\bmake sure to\s+", ""),
    (r"\bin order to\s+", "to "),
    (r"\bit is (?:very )?important that you\s+", ""),
    (r"\bdo not forget to\s+", ""),
    (r"\bensure that you\s+", ""),
]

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


def classify_task_and_model(prompt: str) -> ModelAdvice:
    lower = prompt.lower()
    caps: list[str] = []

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
            recommended_model="claude-3.5-sonnet / gemini-2.5-pro",
            recommended_price_per_1m=1.25,
            rationale="Prompt requires multi-step reasoning or complex code; use a mid/high-tier reasoning model.",
        )
    if "coding" in caps or "tool-use" in caps:
        return ModelAdvice(
            task_type="Code or agent tool-use",
            capabilities=caps,
            recommended_model="gemini-2.5-flash / gpt-4o-mini",
            recommended_price_per_1m=0.15,
            rationale="Scoped code/tool prompts run reliably on fast small models with structured outputs.",
        )
    if any(c in caps for c in ("classification", "extraction", "summarization", "structured-output")):
        return ModelAdvice(
            task_type="Classification / extraction / summary",
            capabilities=caps,
            recommended_model="gemini-2.5-flash / gpt-4o-mini",
            recommended_price_per_1m=0.15,
            rationale="Deterministic classification/extraction tasks do not need frontier models; small models cut cost ~90%.",
        )
    return ModelAdvice(
        task_type="General text generation",
        capabilities=caps,
        recommended_model="gemini-2.5-flash",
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
    for m in re.findall(r"\b\d+(?:\.\d+)?%?\b", prompt):
        add(m)
    lower = prompt.lower()
    for kw in _CONSTRAINT_KEYWORDS:
        if re.search(rf"\b{kw}\b", lower):
            add(kw.upper() if kw in ("json", "xml", "csv", "yaml") else kw)
