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
