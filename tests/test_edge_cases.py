"""Unit tests for RAG input validation, missing index, bad files, and tracing outages."""

import pytest

import app.generate as gen
from app.ingest import read_text_file
from app.retrieve import retrieve


def test_retrieve_empty_query_raises():
    """Assert empty or whitespace-only queries fail fast with ValueError."""
    with pytest.raises(ValueError, match="empty"):
        retrieve("   ")


def test_retrieve_missing_index_raises_clear_error(tmp_path, monkeypatch):
    """Assert querying before ingestion raises a clear RuntimeError."""
    monkeypatch.chdir(tmp_path)
    with pytest.raises(RuntimeError, match="app.ingest"):
        retrieve("What is MLflow?")


def test_read_text_file_skips_empty_binary_and_bad_utf8(tmp_path):
    """Assert empty, whitespace, binary, and invalid UTF-8 files return None."""
    empty = tmp_path / "empty.md"
    empty.write_bytes(b"")
    blank = tmp_path / "blank.md"
    blank.write_text("   \n\t  ")
    binary = tmp_path / "bin.txt"
    binary.write_bytes(b"hello\x00world")
    bad_utf8 = tmp_path / "bad.md"
    bad_utf8.write_bytes(b"\xff\xfe\xfa")
    good = tmp_path / "ok.md"
    good.write_text("MLflow Tracking")

    assert read_text_file(empty) is None
    assert read_text_file(blank) is None
    assert read_text_file(binary) is None
    assert read_text_file(bad_utf8) is None
    assert read_text_file(good) == "MLflow Tracking"


def test_update_span_safe_swallows_langfuse_error(monkeypatch):
    """Assert a Langfuse outage never raises out of _update_span_safe."""
    class BrokenClient:
        def update_current_span(self, **kwargs):
            raise RuntimeError("langfuse down")

    monkeypatch.setattr(gen, "get_client", lambda: BrokenClient())
    gen._update_span_safe({"prompt_version": "v2"})