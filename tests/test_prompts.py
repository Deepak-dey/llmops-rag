"""Unit tests for loading and validating versioned prompt templates."""

import pytest

from app.prompts import load_prompt


def test_v2_loads_with_placeholders():
    """Assert prompt v2 loads with the required {ctx} and {q} placeholders."""
    version, template = load_prompt("v2")
    assert version == "v2"
    assert "{ctx}" in template and "{q}" in template


def test_path_traversal_raises():
    """Assert prompt versions escaping prompts/ raise ValueError."""
    with pytest.raises(ValueError):
        load_prompt("../.env")