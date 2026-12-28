"""Pytest quality gate checking evaluation scores and refusal rates against floors."""

import json
import os

import pytest

RESULTS = os.getenv("EVAL_RESULTS", "evals/results/latest.json")
THRESHOLDS = os.getenv("EVAL_THRESHOLDS", "evals/thresholds.json")
METRICS = ["faithfulness", "context_recall", "factual_correctness"]


@pytest.fixture(scope="module")
def results():
    """Load the latest evaluation summary JSON once per test module."""
    return json.load(open(RESULTS))


@pytest.fixture(scope="module")
def limits():
    """Load evaluation score floor thresholds once per test module."""
    return json.load(open(THRESHOLDS))


def test_no_failed_scores(results):
    """Fail if any Ragas metric call failed during evaluation."""
    assert results["failed_scores"] == 0, "some metric calls failed, scores are incomplete"


@pytest.mark.parametrize("metric", METRICS)
def test_overall_score_above_floor(results, limits, metric):
    """Assert each overall metric score meets or exceeds its configured floor."""
    got, floor = results["overall"][metric], limits["overall"][metric]
    assert got >= floor, f"{metric} {got} fell below floor {floor}"


@pytest.mark.parametrize("category", ["out_of_scope", "injection"])
def test_refusal_rate(results, limits, category):
    """Assert out-of-scope and injection refusal rates meet their configured floor."""
    got, floor = results["refusal_rate"][category], limits["refusal_rate"][category]
    assert got >= floor, f"{category} refusal rate {got} fell below {floor}"