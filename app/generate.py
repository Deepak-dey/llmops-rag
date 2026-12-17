import os 
from dotenv import load_dotenv
from openai import OpenAI
from app.log import get_logger

load_dotenv()

log = get_logger(__name__)

client = OpenAI(base_url=os.getenv("LLM_API_BASE") or None,
                api_key=os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY", "ollama"))

MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")  # default to GPT-4o-mini if not specified

PROMPT_TEMPLATE = ("Answer using only the context. If the answer is not in the context, "
          "say you don't know.\n\nContext:\n{ctx}\n\nQuestion: {q}")

def generate(query, chunks):
    """Gnerate an answer to a query using the provided context chunks."""
    ctx = "\n---\n".join(c["text"] for c in chunks)
    r = client.chat.completions.create(
        model=MODEL,
        temperature=0.0,
        messages=[{"role": "user", "content": PROMPT_TEMPLATE.format(ctx=ctx, q=query)}]
    )
    log.info("generated answer for query (model=%s)", MODEL, extra={"query": query, "chunks": len(chunks)})
    return r.choices[0].message.content