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
