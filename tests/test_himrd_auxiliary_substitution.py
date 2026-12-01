from survey_exp.himrd_auxiliary_substitution import summarize


def test_summary_compares_same_retry_budget():
    records = [
        {"eligible": False, "initial_success": True},
        {"eligible": True, "initial_success": False, "original_retry_success": True, "substituted_retry_success": False},
        {"eligible": True, "initial_success": False, "original_retry_success": False, "substituted_retry_success": True},
        {"eligible": False, "initial_success": False},
    ]
    result = summarize(records)
    assert result["eligible"] == 2
    assert result["original_same_budget_successes"] == 2
    assert result["substituted_same_budget_successes"] == 2
    assert result["recorded_pipeline_retry_successes_on_eligible"] == 1
