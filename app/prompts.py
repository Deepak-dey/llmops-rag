import os
import pathlib

from app.log import get_logger

log = get_logger(__name__)

PROMPT_DIR = pathlib.Path(__file__).resolve().parent.parent/"prompts"

def load_prompt(version=None):
    version = version or os.getenv("PROMPT_VERSION", "v2")
    path = PROMPT_DIR/ f"{version}.txt"
    if not path.exists():
        raise FileNotFoundError(f"Prompt version {version!r} not found at {path}")
    template = path.read_text().rstrip("\n")
    if "{ctx}" not in template or "{q}" not in template:
        raise ValueError(f"Prompt version {version!r} must contain {{ctx}} and {{q}}")
    log.info("loaded prompt version=%s chars=%d", version, len(template))
    return version, template