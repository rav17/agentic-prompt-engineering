"""The cost exercise: each step keeps earlier changes, and no step may lower quality."""

import pytest

from examples.m10_cost_exercise.exercise import STEPS, WORKLOAD, Config, compare, run_all, run_step
from tools.live import is_live

pytestmark = [
    pytest.mark.skipif(is_live(), reason="offline test"),
    pytest.mark.filterwarnings("ignore::DeprecationWarning"),
]


@pytest.fixture(scope="module")
def results():
    return run_all()


def test_one_row_per_configuration(results):
    assert [r.step for r in results] == ["1-2", "3", "4", "5", "6", "7", "8", "9"]
    assert len(results) == len(STEPS)


def test_cost_never_rises_from_one_step_to_the_next(results):
    costs = [r.cost_usd for r in results]
    assert costs == sorted(costs, reverse=True), costs


def test_quality_never_drops_and_ends_complete(results):
    assert compare(results)["quality_never_dropped"] is True
    assert results[-1].passed == len(WORKLOAD)


def test_verbose_baseline_fails_its_own_quality_checks(results):
    # The verbose prompt tells the model to help with anything, so it recommends restaurants.
    assert results[0].passed < len(WORKLOAD)
    assert "restaurant" in results[0].answers["offtopic"].lower()


def test_routing_adds_small_model_calls_and_code_removes_large_ones(results):
    by_step = {r.step: r for r in results}
    assert by_step["5"].small_calls == 0 and by_step["6"].small_calls == len(WORKLOAD)
    assert by_step["7"].large_calls < by_step["6"].large_calls
    assert by_step["7"].small_calls == len(WORKLOAD) - 1  # the status query skips the classifier


def test_caching_reads_the_stable_prefix(results):
    assert results[-2].cache_read > 0 and results[-3].cache_read == 0


def test_output_cap_is_sent_to_the_model():
    run = run_step(Config(prompt="coordinator", max_tokens=200))
    assert run["large"].calls[0].request["inferenceConfig"]["maxTokens"] == 200


def test_less_history_sends_fewer_messages():
    full = run_step(Config(prompt="coordinator"))["large"].calls[0].request["messages"]
    short = run_step(Config(prompt="coordinator", history_keep=2))["large"].calls[0].request["messages"]
    assert len(short) < len(full)


def test_final_saving_is_reported_against_the_baseline(results):
    summary = compare(results)
    assert summary["cost_saving_pct"] > 50
    assert summary["model_calls"]["final"] < summary["model_calls"]["baseline"]
