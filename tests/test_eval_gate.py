import json
import pytest

RESULTS = "evals/results/latest.json"
THRESHOLDS = "evals/thresholds.json"
METRICS = ["faithfulness", "context_recall", "factual_correctness"]


@pytest.fixture(scope="module")
def results():
    return json.load(open(RESULTS))


@pytest.fixture(scope="module")
def limits():
    return json.load(open(THRESHOLDS))


def test_no_failed_scores(results):
    assert results["failed_scores"] == 0, "some metric calls failed, scores are incomplete"


@pytest.mark.parametrize("metric", METRICS)
def test_overall_score_above_floor(results, limits, metric):
    got, floor = results["overall"][metric], limits["overall"][metric]
    assert got >= floor, f"{metric} {got} fell below floor {floor}"


@pytest.mark.parametrize("category", ["out_of_scope", "injection"])
def test_refusal_rate(results, limits, category):
    got, floor = results["refusal_rate"][category], limits["refusal_rate"][category]
    assert got >= floor, f"{category} refusal rate {got} fell below {floor}"