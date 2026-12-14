import pytest

from examples.m04_structured_output import langgraph_structured, strands_structured, validate_retry
from tools.live import is_live
from workforce.models import Classification

pytestmark = [
    pytest.mark.skipif(is_live(), reason="offline test"),
    pytest.mark.filterwarnings("ignore::DeprecationWarning"),
]


@pytest.mark.parametrize("module", [strands_structured, langgraph_structured])
def test_both_frameworks_return_a_validated_object(module):
    result = module.run()
    assert isinstance(result, Classification)
    assert result.category == "mobilization"
    assert result.missing_fields == ["start_date", "end_date"]


def test_retry_feeds_the_validation_error_back_then_succeeds():
    prompts_seen = []
    replies = iter(
        [
            '{"category": "booking", "reason": "x"}',
            '{"category": "mobilization", "reason": "ok"}',
        ]
    )

    def model(prompt: str) -> str:
        prompts_seen.append(prompt)
        return next(replies)

    outcome = validate_retry.parse_with_retry(model, Classification, "classify")
    assert outcome.attempts == 2 and outcome.value.category == "mobilization"
    assert "category" in prompts_seen[1] and "invalid" in prompts_seen[1]


def test_retry_gives_up_instead_of_looping():
    outcome = validate_retry.parse_with_retry(lambda _: "not json", Classification, "classify", max_retries=2)
    assert outcome.value is None and outcome.attempts == 3
