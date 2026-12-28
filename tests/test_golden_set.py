"""Unit tests validating the schema, IDs, and source paths of data/eval/golden.jsonl."""

import json
import pathlib

DOCS = pathlib.Path("data/docs")
GOLDEN = pathlib.Path("data/eval/golden.jsonl")
CATEGORIES = {"answerable", "multi_hop", "exact_match", "partial",
              "out_of_scope", "ambiguous", "typo", "injection"}
KEYS = {"id", "category", "question", "reference", "source"}


def load_rows():
    """Load and parse all JSONL rows from the golden evaluation set."""
    with GOLDEN.open() as f:
        return [json.loads(line) for line in f]


def test_rows_have_required_fields_and_valid_categories():
    """Assert every golden-set row has required keys and a known category."""
    for row in load_rows():
        assert KEYS <= row.keys(), f"id {row.get('id')} is missing fields"
        assert row["category"] in CATEGORIES, f"id {row['id']} has unknown category"


def test_ids_are_unique():
    """Assert all question IDs in the golden set are unique."""
    ids = [row["id"] for row in load_rows()]
    assert len(ids) == len(set(ids))


def test_sources_are_null_or_existing_files():
    """Assert each row's source is None or a list of existing files under data/docs."""
    for row in load_rows():
        src = row["source"]
        assert src is None or isinstance(src, list), f"id {row['id']}: source must be null or a list"
        for path in src or []:
            assert (DOCS / path).exists(), f"id {row['id']}: missing source {path}"