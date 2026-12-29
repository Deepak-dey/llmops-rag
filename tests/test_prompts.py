"""Unit tests for loading and validating versioned prompt templates."""

import re

import pytest

from app.prompts import PROMPT_DIR, load_prompt


def test_v2_loads_with_placeholders():
    """Assert prompt v2 loads with the required {ctx} and {q} placeholders."""
    version, template = load_prompt("v2")
    assert version == "v2"
    assert "{ctx}" in template and "{q}" in template


def test_path_traversal_raises():
    """Assert prompt versions escaping prompts/ raise ValueError."""
    with pytest.raises(ValueError):
        load_prompt("../.env")
        
def test_all_prompts_named_and_valid():
    """Assert every prompts/*.txt file follows v<N>.txt naming and has {ctx} and {q}."""
    files = sorted(PROMPT_DIR.glob("*.txt"))
    assert files, "expected at least one prompt template in prompts/"
    for path in files:
        assert re.fullmatch(r"v\d+" , path.stem), f"bad prompt filename:{path.name}"
        version, template = load_prompt(path.stem)
        assert version == path.stem
        assert "{ctx}" in template and "{q}" in template