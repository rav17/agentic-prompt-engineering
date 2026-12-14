from examples.m03_shot_count.shot_count import (
    VARIANTS,
    VariantScore,
    build_prompt,
    compare,
    extra_tokens_per_extra_pass,
    score,
)
from tools.tokens import approx_tokens


def test_zero_shot_has_no_examples_and_few_shot_has_four():
    assert "Examples:" not in build_prompt(0)
    assert build_prompt(4).count("Message:") == 4


def test_each_example_adds_prompt_tokens():
    sizes = [approx_tokens(build_prompt(n)) for n in (0, 1, 4)]
    assert sizes == sorted(sizes) and len(set(sizes)) == 3


def test_scores_use_the_rule_based_judge():
    assert score("zero-shot").passed == 3
    assert score("few-shot").passed == 6
    assert score("few-shot", ["out_of_scope"] * 6).passed == 1  # only the weather case is right


def test_no_accuracy_gain_means_extra_tokens_buy_nothing():
    cheap = VariantScore("a", 50, 4, 6)
    rich = VariantScore("b", 120, 4, 6)
    assert extra_tokens_per_extra_pass(cheap, rich) is None


def test_tokens_per_extra_pass_is_the_token_delta_over_the_gain():
    assert extra_tokens_per_extra_pass(VariantScore("a", 50, 3, 6), VariantScore("b", 110, 5, 6)) == 30.0


def test_compare_reports_every_variant():
    result = compare()
    assert set(result["scores"]) == set(VARIANTS)
    assert result["few_vs_one_tokens_per_extra_pass"] is not None
