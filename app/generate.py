"""Grounded answer generation using a versioned prompt and OpenAI-compatible client."""

import os
import time

from dotenv import load_dotenv
from langfuse import get_client
from langfuse.openai import OpenAI
from openai import (
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
    RateLimitError,
)

from app.log import get_logger
from app.prompts import load_prompt

load_dotenv()

log = get_logger(__name__)

PROMPT_VERSION, PROMPT_TEMPLATE = load_prompt()

client = OpenAI(base_url=os.getenv("LLM_API_BASE") or None,
                api_key=os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY", "ollama"),
                max_retries=0,
                timeout=30.0,
                )

MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")  # default to GPT-4o-mini if not specified
# Paid-tier equivalent USD per 1M tokens (Groq published rates for qwen/qwen3.8-27b)
INPUT_COST_PER_M = float(os.getenv("LLM_INPUT_COST_PER_M", "0.80"))
OUTPUT_COST_PER_M = float(os.getenv("LLM_OUTPUT_COST_PER_M", "4.00"))
MAX_RETRIES = 3
FALLBACK_ANSWER = "Sorry, the language model is temporarily unavailable. Please try again in a moment."
TRANSIENT_ERROR = (RateLimitError, InternalServerError, APITimeoutError, APIConnectionError)

def _retry_delay(exc, attempt: int) -> float:
    """Use the Retry-After header when valid (capped at 60s), else exponential backoff."""
    resp = getattr(exc, 'response', None)
    header = resp.headers.get("retry-after") if resp is not None else None
    if header is not None:
        try:
            return min(max(float(header), 0.0),60.0)
        except ValueError:
            pass
    return float(2 ** (attempt + 1))

def _update_span_safe(metadata: dict) -> None:
    """Attach metadata to the active Langfuse span without ever breaking answering."""
    try:
        get_client().update_current_span(metadata=metadata)
    except Exception as e:  # noqa: BLE001
        log.warning("langfuse span update failed: %s", e)

def generate(query, chunks):
    """Gnerate an answer to a query using the provided context chunks."""
    ctx = "\n---\n".join(c["text"] for c in chunks)
    t0 = time.perf_counter()
    r = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            r = client.chat.completions.create(
                    model=MODEL,
                    temperature=0.0,
                    max_tokens=600,
                    messages=[{"role": "user", "content": PROMPT_TEMPLATE.format(ctx=ctx, q=query)}]
                )
            break
        except TRANSIENT_ERROR as e:
            if attempt >= MAX_RETRIES:
                log.error("LLM failed after %d retries (%s); returning fallback", MAX_RETRIES, type(e).__name__)
                _update_span_safe({"prompt_version": PROMPT_VERSION, "fallback": True, "error":type(e).__name__})
                return FALLBACK_ANSWER
            wait = _retry_delay(e, attempt )
            log.warning("transient LLM error (%s); retrying in %.1fs (attempt %d/%d)",
                        type(e).__name__, wait, attempt + 1, MAX_RETRIES)
            time.sleep(wait)
            
    latency_ms = round((time.perf_counter() - t0) *1000, 1)
    choice = r.choices[0]
    finish_reason = choice.finish_reason
    usage = r.usage
    prompt_tokens = usage.prompt_tokens if usage else 0
    completion_tokens = usage.completion_tokens if usage else 0
    details = getattr(usage, "completion_tokens_details", None)
    reasoning_tokens = getattr(details, "reasoning_tokens", None) or 0
    cost_usd = round(
        (prompt_tokens * INPUT_COST_PER_M + completion_tokens * OUTPUT_COST_PER_M)/1000000,
        6,
    )
    
    _update_span_safe(
        metadata={
            "prompt_version": PROMPT_VERSION,
            "finish_reason": finish_reason,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "reasoning_tokens": reasoning_tokens,
            "latency_ms": latency_ms,
            "cost_usd": cost_usd,
        }
    )
    
    if finish_reason == "length":
        log.warning(
            "answer truncated at max_tokens (model=%s prompt=%s out=%d)", MODEL, PROMPT_VERSION, completion_tokens
        )
    log.info(
        "generated (model=%s prompt=%s chunks=%d in=%d out=%d reason=%d finish=%s latency_ms=%.1f cost_usd=%.6f)",
    MODEL, PROMPT_VERSION, len(chunks), prompt_tokens, completion_tokens,
    reasoning_tokens, finish_reason, latency_ms, cost_usd,
    )
    return choice.message.content