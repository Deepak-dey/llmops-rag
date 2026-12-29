"""Grounded answer generation using a versioned prompt and OpenAI-compatible client."""

import os

from dotenv import load_dotenv
from langfuse.openai import OpenAI

from app.log import get_logger
from app.prompts import load_prompt

load_dotenv()

log = get_logger(__name__)

PROMPT_VERSION, PROMPT_TEMPLATE = load_prompt()

client = OpenAI(base_url=os.getenv("LLM_API_BASE") or None,
                api_key=os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY", "ollama"))

MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")  # default to GPT-4o-mini if not specified


def generate(query, chunks):
    """Gnerate an answer to a query using the provided context chunks."""
    ctx = "\n---\n".join(c["text"] for c in chunks)
    r = client.chat.completions.create(
        model=MODEL,
        temperature=0.0,
        max_tokens=400,
        messages=[{"role": "user", "content": PROMPT_TEMPLATE.format(ctx=ctx, q=query)}]
    )
    log.info("generated answer (model=%s, prompt=%s, chunks=%d)", MODEL, PROMPT_VERSION, len(chunks))
    return r.choices[0].message.content