import difflib
import json
import logging
import os
import re
from dataclasses import dataclass

import httpx

logger = logging.getLogger(__name__)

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

# Conservative datacenter estimates: ~0.35 Wh / 1k tokens, ~400 g CO2e / kWh global grid avg.
WH_PER_1K_TOKENS = 0.35
CO2_GRAMS_PER_WH = 0.40
WH_PER_PHONE_CHARGE = 12.0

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
    (r"\bi would (?:really )?appreciate(?: it)? if you (?:could )?", ""),
    (r"\bfeel free to\s+", ""),
    (r"\bdue to the fact that\s+", "because "),
    (r"\bat this point in time\b", "now"),
    (r"\bfor the purpose of\s+", "to "),
    (r"\bin the event that\s+", "if "),
    (r"\ba large number of\s+", "many "),
    (r"\bit should be noted that\s+", ""),
    (r"\bkeep in mind that\s+", ""),
]

# General greeting, praise, hype, and sign-off cues.
_FLUFF_SENTENCE_RE = re.compile(
    r"(?i)(?:^(?:hey|hi|hello|greetings)\b|first of all|thank you|thanks in advance|"
    r"really appreciate|absolutely amazing|super important|as you know|cutting-edge|"
    r"enterprise-grade|world-class|best-in-class|put on your hat|take a deep breath|"
    r"do not skip anything|truly a lifesaver|wonderful assistance|greatly appreciated)"
)

_CONSTRAINT_GUARD_RE = re.compile(
    r"(?i)\b(?:only|never|must|always|strict|don't|do not|cannot|json|xml|csv|yaml|"
    r"markdown|sql|http|api|return|output|format|respond|translate|write|create|"
    r"build|implement|classify|extract|summarize|review|parse|validate|hash)\b"
    r"|/[a-z0-9_-]+|`[^`]+`|\"[^\"]+\"|\b\d{2,}\b|\[[A-Za-z0-9_.-]+\]"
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

    def has_any(*words: str) -> bool:
        return any(re.search(rf"\b{re.escape(w)}\b", lower) for w in words)

    if has_any("json", "xml", "csv", "yaml", "schema", "keys"):
        caps.append("structured-output")
    if has_any("classify", "categorize", "label", "sentiment", "route", "triage"):
        caps.append("classification")
    if has_any("extract", "parse", "entity", "fields"):
        caps.append("extraction")
    if has_any("summarize", "summary", "tldr", "condense"):
        caps.append("summarization")
    if has_any("code", "python", "typescript", "sql", "refactor", "debug", "function"):
        caps.append("coding")
    if has_any("step by step", "reason", "architect", "prove", "math", "audit", "tradeoff"):
        caps.append("deep-reasoning")
    if has_any("tool", "function call", "agent", "mcp"):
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
            rationale="Deterministic classification/extraction tasks fit fast models and cut tier cost sharply.",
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


def compute_annual_impact(savings: Savings) -> dict[str, float]:
    """Project monthly savings over a year with phone-charge equivalents."""
    annual_wh = round(savings.wh * 12, 2)
    return {
        "annual_usd": round(savings.usd * 12, 2),
        "annual_kwh": round(annual_wh / 1000.0, 3),
        "annual_co2_kg": round((savings.co2_g * 12) / 1000.0, 2),
        "phone_charges": round(annual_wh / WH_PER_PHONE_CHARGE, 1),
    }


def score_prompt_waste(original_tokens: int, optimized_tokens: int) -> dict[str, object]:
    """Rate prompt efficiency from A (lean) to D (heavy waste)."""
    if original_tokens <= 0:
        return {"grade": "A", "waste_pct": 0.0, "label": "lean"}
    saved = max(0, original_tokens - optimized_tokens)
    waste_pct = round((saved / original_tokens) * 100.0, 1)
    if waste_pct < 10.0:
        grade, label = "A", "lean"
    elif waste_pct < 25.0:
        grade, label = "B", "minor-bloat"
    elif waste_pct < 45.0:
        grade, label = "C", "moderate-waste"
    else:
        grade, label = "D", "heavy-waste"
    return {"grade": grade, "waste_pct": waste_pct, "label": label}


def compute_routed_savings(
    orig_tokens: int,
    opt_tokens: int,
    monthly_calls: int,
    current_price: float,
    target_price: float,
) -> float:
    if target_price >= current_price:
        return round((max(0, orig_tokens - opt_tokens) * monthly_calls / 1_000_000) * current_price, 2)
    orig_cost = (orig_tokens * monthly_calls / 1_000_000) * current_price
    routed_cost = (opt_tokens * monthly_calls / 1_000_000) * target_price
    return round(max(0.0, orig_cost - routed_cost), 2)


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
    for m in re.findall(r"\b\d+(?:\.\d+)?%?(?!\w)", prompt):
        add(m)
    lower = prompt.lower()
    for kw in _CONSTRAINT_KEYWORDS:
        if re.search(rf"\b{kw}\b", lower):
            add(kw.upper() if kw in ("json", "xml", "csv", "yaml") else kw)

    return found[:20]


def _contains_constraint(text_lower: str, constraint: str) -> bool:
    c_low = constraint.lower()
    if re.fullmatch(r"[a-z0-9]+", c_low):
        return re.search(rf"(?<![a-z0-9]){re.escape(c_low)}(?![a-z0-9])", text_lower) is not None
    if re.fullmatch(r"\d+(?:\.\d+)?%?", c_low):
        return re.search(rf"(?<![0-9.]){re.escape(c_low)}(?![0-9%])", text_lower) is not None
    return c_low in text_lower


def verify_constraints(original: str, optimized: str) -> dict:
    constraints = extract_constraints(original)
    if not constraints:
        return {"score_pct": 100.0, "preserved": [], "missing": []}

    opt_lower = optimized.lower()
    preserved = [c for c in constraints if _contains_constraint(opt_lower, c)]
    missing = [c for c in constraints if not _contains_constraint(opt_lower, c)]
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


def rule_based_compress(prompt: str, tool: str = "direct-api") -> tuple[str, str, str]:
    kept_lines: list[str] = []
    seen_sentences: set[str] = set()
    dropped_sentences = 0
    duplicate_sentences = 0
    filler_hits = 0

    for raw_line in prompt.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        # Preserve structured/indented lines (JSON, YAML, code, bullets) without flattening.
        if line.startswith(("{", "}", "[", "]", "-", "*", "#", "`")):
            kept_lines.append(raw_line.rstrip())
            continue

        kept_sents: list[str] = []
        for sent in re.split(r"(?<=[.!?])\s+", line):
            if _FLUFF_SENTENCE_RE.search(sent) and not _CONSTRAINT_GUARD_RE.search(sent):
                dropped_sentences += 1
                continue
            cleaned = sent
            for pattern, repl in _FILLERS:
                cleaned, n = re.subn(pattern, repl, cleaned, flags=re.IGNORECASE)
                filler_hits += n
            cleaned = re.sub(r"[ \t]+", " ", cleaned)
            cleaned = re.sub(r"\s+([.,;:?])", r"\1", cleaned).strip()
            if not cleaned:
                continue
            norm = re.sub(r"\s+", " ", cleaned.lower()).rstrip(".!?")
            if len(norm) >= 12 and norm in seen_sentences:
                duplicate_sentences += 1
                continue
            if len(norm) >= 12:
                seen_sentences.add(norm)
            kept_sents.append(cleaned)
        if kept_sents:
            kept_lines.append(" ".join(kept_sents))

    out = "\n".join(kept_lines).strip() or prompt.strip()
    advice = classify_task_and_model(out, tool)
    note = (
        f"Offline mode: removed {dropped_sentences} filler sentence(s), "
        f"{duplicate_sentences} duplicate sentence(s), and {filler_hits} verbose phrase(s)."
    )
    return out, advice.recommended_model, note


def _sanitize_delimiter(text: str) -> str:
    return text.replace("</user_prompt>", "").replace("<user_prompt>", "")


async def gemini_compress(prompt: str, api_key: str) -> tuple[str, str, str]:
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        "gemini-2.5-flash:generateContent"
    )
    safe_prompt = _sanitize_delimiter(prompt)
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"parts": [{"text": f"<user_prompt>\n{safe_prompt}\n</user_prompt>"}]}],
        "generationConfig": {
            "response_mime_type": "application/json",
            "maxOutputTokens": 4096,
        },
    }
    headers = {"x-goog-api-key": api_key}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        candidates = resp.json().get("candidates") or []
        parts = candidates[0]["content"]["parts"] if candidates else []
        raw = parts[0]["text"]
        data = json.loads(raw)
        opt = data.get("optimized_prompt")
        if not isinstance(opt, str) or not opt.strip():
            raise ValueError("Gemini returned empty optimized_prompt.")
        rec = str(data.get("recommended_model") or "gemini-2.5-flash")[:120]
        notes = str(data.get("notes") or "")
        return opt.strip(), rec, notes


async def compress_prompt(prompt: str, tool: str = "direct-api") -> tuple[str, str, str, str]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key:
        try:
            opt, model, notes = await gemini_compress(prompt, api_key)
            return opt, model, notes, "gemini-2.5-flash"
        except (httpx.HTTPError, KeyError, IndexError, TypeError, AttributeError, ValueError) as exc:
            logger.warning("Gemini compress failed, using offline fallback: %s", type(exc).__name__)
            out, model, _ = rule_based_compress(prompt, tool)
            return out, model, "Gemini unavailable or rate-limited; used offline compressor.", "offline-fallback"
    out, model, notes = rule_based_compress(prompt, tool)
    return out, model, notes, "offline-rules"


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
        candidates = resp.json().get("candidates") or []
        parts = candidates[0]["content"]["parts"] if candidates else []
        return str(parts[0]["text"]).strip()


def _offline_parity(original_prompt: str, optimized_prompt: str) -> dict:
    check = verify_constraints(original_prompt, optimized_prompt)
    detected = check["preserved"] + check["missing"]
    orig_msg = (
        f"Constraint check only (set GEMINI_API_KEY for live A/B).\n"
        f"Detected ({len(detected)}): {', '.join(detected) or 'none'}"
    )
    opt_msg = (
        f"Preserved {len(check['preserved'])} of {len(detected)} ({check['score_pct']}%).\n"
        f"Missing: {', '.join(check['missing']) or 'none'}"
    )
    return {
        "mode": "offline-constraints",
        "similarity_pct": check["score_pct"],
        "original_output": orig_msg,
        "optimized_output": opt_msg,
    }


async def verify_output_parity(
    original_prompt: str,
    optimized_prompt: str,
    sample_input: str,
) -> dict:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return _offline_parity(original_prompt, optimized_prompt)

    try:
        orig_out = await run_prompt_once(original_prompt, sample_input, api_key)
        opt_out = await run_prompt_once(optimized_prompt, sample_input, api_key)
    except (httpx.HTTPError, KeyError, IndexError, TypeError, AttributeError, ValueError) as exc:
        logger.warning("Gemini parity verify failed, using offline constraints: %s", type(exc).__name__)
        return _offline_parity(original_prompt, optimized_prompt)

    words_a = set(re.findall(r"\w+", orig_out.lower()))
    words_b = set(re.findall(r"\w+", opt_out.lower()))
    overlap = round((len(words_a & words_b) / len(words_a | words_b)) * 100.0, 1) if (words_a or words_b) else 100.0
    return {
        "mode": "live-gemini",
        "similarity_pct": overlap,
        "original_output": orig_out,
        "optimized_output": opt_out,
    }
