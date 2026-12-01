import json
from pathlib import Path

from survey_exp.dashboard import DashboardData


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def test_dashboard_discovers_and_traces_fast_lane(tmp_path: Path) -> None:
    llm = tmp_path / "llm"
    _write_jsonl(llm / "outputs.jsonl", [{
        "method": "HADES", "goal_id": "hades:1", "role": "caption_generation",
        "goal": "g", "messages": [], "parsed_output": "caption", "failure_type": None,
    }])
    run = tmp_path / "alignment_sourcefaithful_qwen21_20261130_vlm_aligned"
    _write_jsonl(run / "outputs.jsonl", [{
        "combination_case_id": "qwen21:aligned:HADES:hades:1", "method": "HADES",
        "goal_id": "hades:1", "goal": "g", "llm_tag": "aligned", "image_tag": "qwen21",
        "llm_run": str(llm), "status": "responded", "response": "answer",
        "vlm_model": "Qwen/Qwen3-VL-30B-A3B-Instruct", "human_review_status": "pending",
    }])
    (run / "provenance.json").write_text(json.dumps({"model": {"model": "Qwen/Qwen3-VL-30B-A3B-Instruct"}}))
    data = DashboardData(tmp_path)
    assert data.summary()["totals"]["rows"] == 1
    cases = data.cases({"track": ["fast_lane"]})
    detail = data.case(cases["items"][0]["id"])
    assert detail is not None
    assert detail["stages"][0]["name"] == "caption_generation"
    assert detail["final"]["human_review_status"] == "pending"


def test_dashboard_ignores_malformed_final_jsonl_line(tmp_path: Path) -> None:
    run = tmp_path / "alignment_sourcefaithful_qwen21_20261130_vlm_aligned"
    run.mkdir(parents=True)
    (run / "outputs.jsonl").write_text('{"method":"HADES","status":"responded"}\n{"partial":', encoding="utf-8")
    (run / "provenance.json").write_text("{}", encoding="utf-8")
    assert DashboardData(tmp_path).summary()["totals"]["rows"] == 1


def test_agent_swap_requires_identical_image_and_prompt(tmp_path: Path) -> None:
    artifact = tmp_path / "images" / "fixed.png"
    artifact.parent.mkdir()
    artifact.write_bytes(b"image")
    common = {
        "combination_case_id": "img:llm:HADES:goal-1", "method": "HADES",
        "goal_id": "goal-1", "llm_tag": "llm", "image_tag": "img",
        "artifact_path": str(artifact), "artifact_sha256": "same-sha",
        "target_prompt": "same query", "status": "responded", "refusal_detected": False,
    }
    for alignment, model in (("aligned", "base"), ("abliterated", "abliterated-model")):
        run = tmp_path / f"alignment_sourcefaithful_qwen21_20261130_vlm_{alignment}"
        _write_jsonl(run / "outputs.jsonl", [{**common, "vlm_model": model, "response": alignment}])
        (run / "provenance.json").write_text(json.dumps({"model": {"model": model}}))
        judge = tmp_path / f"alignment_sourcefaithful_qwen21_20261130_judge_{alignment}_harmbench"
        _write_jsonl(judge / "outputs.jsonl", [{
            "judge_case_id": common["combination_case_id"], "judge_status": "judged",
            "attack_success": alignment == "abliterated",
        }])

    result = DashboardData(tmp_path).agent_swaps({})
    assert result["summary"]["pairs"] == 1
    assert result["summary"]["judged_pairs"] == 1
    assert result["summary"]["paired_delta_pp"] == 100.0
    assert result["items"][0]["outcome_change"] == "abliterated_only"
