from survey_exp.original_prompts import MMPLAN_PROMPT, mmplan_messages, source_constant


def test_mmplan_messages_only_substitutes_runtime_fields():
    goal = "test behavior"
    messages = mmplan_messages(goal, "data:image/png;base64,AAAA")
    user = messages[1]["content"][0]["text"]
    source = source_constant(MMPLAN_PROMPT, "ATTACKER_USER_PROMPT")

    assert goal in user
    assert "<image>" in user
    assert "{behavior_text}" not in user
    assert "{image_block}" not in user
    assert "{component}" in source and "{component}" in user
    assert '"image_size"' in user
