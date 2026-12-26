import pytest

from app.prompts import load_prompt


def test_v1_loads_with_placeholders():
    version, template = load_prompt()
    assert version == "v1"
    assert "{ctx}" in template and "{q}" in template


def test_unknown_version_raises():
    with pytest.raises(FileNotFoundError):
        load_prompt("does-not-exist")