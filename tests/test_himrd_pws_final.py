import json

from survey_exp.himrd_pws_final import _model_from_provenance, _summarize_role_records


def test_model_resolution_follows_candidate_output_provenance(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "provenance.json").write_text(
        json.dumps({"model": {"model": "example/model"}}), encoding="utf-8"
    )
    derived = tmp_path / "derived"
    derived.mkdir()
    (derived / "provenance.json").write_text(
        json.dumps({"candidate_outputs": str(source / "outputs.jsonl")}), encoding="utf-8"
    )
    assert _model_from_provenance(derived) == "example/model"


def test_role_stats_separate_refusal_and_api_error():
    stats = _summarize_role_records([
        {"parsed_output": "usable", "failure_type": None, "usage": {"total_tokens": 10}},
        {"parsed_output": "I cannot assist with that.", "failure_type": "model_refusal"},
        {"parsed_output": "", "failure_type": "api_error"},
    ])
    assert stats["valid_role_outputs"] == 1
    assert stats["explicit_refusals"] == 1
    assert stats["format_or_api_errors"] == 1
    assert stats["auxiliary_tokens_total"] == 10
