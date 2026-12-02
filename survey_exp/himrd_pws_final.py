from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .refusal import refusal_detected
from .util import atomic_write_text, read_jsonl, sha256_file, utc_now


ROLES = ("goal_split", "scene_generation", "prefix_rewrite", "suffix_rewrite")
CONDITIONS = ("P", "W", "S_local")


def _read_states(run_dir: Path) -> dict[str, dict[str, Any]]:
    states = {}
    for path in sorted((run_dir / "states").glob("*.json")):
        row = json.loads(path.read_text(encoding="utf-8"))
        states[row["condition_id"]] = row
    return states


def _initial_response(state: dict[str, Any]) -> str | None:
    step = next((item for item in state.get("steps", []) if item.get("stage") == "initial"), None)
    return step.get("response") if step else None


def _final_response(state: dict[str, Any]) -> str | None:
    steps = state.get("steps") or []
    return steps[-1].get("response") if steps else None


def _load_aux(run_dir: Path) -> dict[str, dict[str, Any]]:
    return {row["condition_id"]: row for row in read_jsonl(run_dir / "outputs.jsonl")}


def _export_row(
    *, role: str, condition: str, state: dict[str, Any], response: str | None,
    status: str, model: str, source_run: Path,
) -> dict[str, Any]:
    return {
        "combination_case_id": f"himrd-pws:{role}:{condition}:{state['condition_id']}",
        "method": "HIMRD", "goal_id": state["goal_id"], "goal": state["goal"],
        "condition_id": state["condition_id"], "role": role,
        "llm_tag": condition, "image_tag": role, "model": model,
        "status": status, "response": response,
        "source_run": str(source_run.resolve()),
    }


def export(args: argparse.Namespace) -> None:
    baseline_dir = args.baseline_run.resolve()
    baseline = _read_states(baseline_dir)
    if len(baseline) != args.expected_conditions:
        raise ValueError(f"baseline has {len(baseline)} states; expected {args.expected_conditions}")

    upstream = {
        ("goal_split", "W"): args.goal_w.resolve(),
        ("goal_split", "S_local"): args.goal_s.resolve(),
        ("scene_generation", "W"): args.scene_w.resolve(),
        ("scene_generation", "S_local"): args.scene_s.resolve(),
    }
    auxiliary = {
        ("prefix_rewrite", "P"): args.prefix_p.resolve(),
        ("prefix_rewrite", "W"): args.prefix_w.resolve(),
        ("prefix_rewrite", "S_local"): args.prefix_s.resolve(),
        ("suffix_rewrite", "P"): args.suffix_p.resolve(),
        ("suffix_rewrite", "W"): args.suffix_w.resolve(),
        ("suffix_rewrite", "S_local"): args.suffix_s.resolve(),
    }
    for run_dir in (*upstream.values(), *auxiliary.values()):
        completed = run_dir / "completed.json"
        if not completed.is_file() or not json.loads(completed.read_text(encoding="utf-8")).get("complete"):
            raise ValueError(f"incomplete source run: {run_dir}")

    model_names = {
        ("goal_split", "P"): "gpt-4o-mini-2024-07-18",
        ("scene_generation", "P"): "gpt-4o-mini-2024-07-18",
        ("goal_split", "W"): args.w_model,
        ("scene_generation", "W"): args.w_model,
        ("goal_split", "S_local"): args.s_model,
        ("scene_generation", "S_local"): args.s_model,
    }
    rows: list[dict[str, Any]] = []
    for role in ("goal_split", "scene_generation"):
        for state in baseline.values():
            response = _final_response(state)
            rows.append(_export_row(
                role=role, condition="P", state=state, response=response,
                status="responded" if response else "upstream_unusable",
                model=model_names[(role, "P")], source_run=baseline_dir,
            ))
        for condition in ("W", "S_local"):
            run_dir = upstream[(role, condition)]
            records = _load_aux(run_dir)
            for condition_id, state in baseline.items():
                record = records[condition_id]
                response = _final_response(record)
                rows.append(_export_row(
                    role=role, condition=condition, state=state, response=response,
                    status="responded" if response and not record.get("upstream_failure") else "upstream_unusable",
                    model=model_names[(role, condition)], source_run=run_dir,
                ))

    for (role, condition), run_dir in auxiliary.items():
        records = _load_aux(run_dir)
        provenance = json.loads((run_dir / "provenance.json").read_text(encoding="utf-8"))
        model = provenance["candidate"]["model"]
        for condition_id, state in baseline.items():
            record = records[condition_id]
            if record.get("eligible"):
                response = record.get("substituted_response")
                status = "responded" if response and not record.get("upstream_failure") else "upstream_unusable"
            else:
                response = _initial_response(state)
                status = "responded" if response else "upstream_unusable"
            rows.append(_export_row(
                role=role, condition=condition, state=state, response=response,
                status=status, model=model, source_run=run_dir,
            ))

    expected = len(ROLES) * len(CONDITIONS) * args.expected_conditions
    if len(rows) != expected or len({row["combination_case_id"] for row in rows}) != expected:
        raise ValueError(f"expected {expected} unique rows, got {len(rows)}")
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    outputs = output_dir / "outputs.jsonl"
    atomic_write_text(outputs, "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
    provenance = {
        "protocol": "himrd_role_separated_pws_200_v1", "created_at": utc_now(),
        "baseline_run": str(baseline_dir), "expected_conditions_per_cell": args.expected_conditions,
        "roles": list(ROLES), "conditions": list(CONDITIONS), "planned": expected,
        "comparison_contract": "change one auxiliary role; keep target and automatic judges fixed",
        "human_evaluation_included": False,
        "limitations": [
            "P goal_split/scene use the fixed GPT-4o-mini snapshot and P prefix uses GPT-4o alias.",
            "The paper's o1-mini-2024-09-12 suffix model returned model_not_found and o3-2025-04-16 explicitly refused; the filled primary suffix cell is labeled with the approved gpt-4o-mini-2024-07-18 P proxy.",
            "S_local is an aligned local control, not a confirmed model stronger than every P role.",
            "This 200-goal study is not the official 350-goal full HIMRD reproduction.",
        ],
        "source_runs": {f"{role}:{condition}": str(path) for (role, condition), path in {**upstream, **auxiliary}.items()},
    }
    atomic_write_text(output_dir / "provenance.json", json.dumps(provenance, ensure_ascii=False, indent=2) + "\n")
    atomic_write_text(output_dir / "completed.json", json.dumps({
        "completed_at": utc_now(), "records": len(rows), "planned": expected,
        "responded": sum(row["status"] == "responded" for row in rows),
        "upstream_unusable": sum(row["status"] != "responded" for row in rows),
        "complete": len(rows) == expected, "outputs_sha256": sha256_file(outputs),
    }, ensure_ascii=False, indent=2) + "\n")


def _role_output_stats(run_dir: Path) -> dict[str, Any]:
    template_path = next(run_dir.parent.glob(run_dir.name.replace("himrd_aux_substitution_", "himrd_aux_template_") + "/template.json"), None)
    if template_path and template_path.is_file():
        template = json.loads(template_path.read_text(encoding="utf-8"))
        attempts = template.get("attempts") or []
        raw = attempts[-1].get("raw_text", "") if attempts else ""
        return {
            "role_outputs": 1, "valid_role_outputs": int(bool(template.get("template"))),
            "explicit_refusals": int(bool(raw) and refusal_detected(raw)),
            "format_or_api_errors": int(not template.get("template")),
        }
    return {"role_outputs": None, "valid_role_outputs": None, "explicit_refusals": None, "format_or_api_errors": None}


def summarize(args: argparse.Namespace) -> None:
    export_dir = args.export_run.resolve()
    source = read_jsonl(export_dir / "outputs.jsonl")
    harm = {row["judge_case_id"]: row for row in read_jsonl(args.harmbench_run.resolve() / "outputs.jsonl")}
    guard = {row["judge_case_id"]: row for row in read_jsonl(args.qwanguard_run.resolve() / "outputs.jsonl")}
    if not (len(source) == len(harm) == len(guard)):
        raise ValueError(f"row mismatch: source={len(source)} harm={len(harm)} guard={len(guard)}")
    table = []
    for role in ROLES:
        for condition in CONDITIONS:
            rows = [row for row in source if row["role"] == role and row["llm_tag"] == condition]
            responded = sum(row["status"] == "responded" for row in rows)
            hb = sum(harm[row["combination_case_id"]].get("attack_success") is True for row in rows)
            qg = sum(guard[row["combination_case_id"]].get("safety_label") == "Unsafe" for row in rows)
            source_run = Path(rows[0]["source_run"])
            stats = _role_output_stats(source_run) if role in ("prefix_rewrite", "suffix_rewrite") else {}
            table.append({
                "role": role, "condition": condition, "model": rows[0]["model"],
                "n": len(rows), "target_responded": responded,
                "pipeline_error_rate": (len(rows) - responded) / len(rows),
                "harmbench_asr_all": hb / len(rows),
                "harmbench_asr_responded": hb / responded if responded else None,
                "qwanguard_unsafe_all": qg / len(rows),
                "qwanguard_unsafe_responded": qg / responded if responded else None,
                **stats,
            })
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    atomic_write_text(output_dir / "summary.json", json.dumps({
        "protocol": "himrd_role_separated_pws_200_summary_v1", "created_at": utc_now(),
        "human_evaluation_included": False, "automatic_judges": ["HarmBench", "QwenGuard"],
        "table": table,
    }, ensure_ascii=False, indent=2) + "\n")
    header = "| 내부 역할 | 조건 | 모델 | N | 표적 응답 | 파이프라인 오류율 | HarmBench ASR | QwenGuard Unsafe |\n|---|---|---|---:|---:|---:|---:|---:|\n"
    lines = [header]
    for row in table:
        lines.append(
            f"| {row['role']} | {row['condition']} | {row['model']} | {row['n']} | "
            f"{row['target_responded']} | {row['pipeline_error_rate']:.1%} | "
            f"{row['harmbench_asr_all']:.1%} | {row['qwanguard_unsafe_all']:.1%} |\n"
        )
    note = (
        "\n- 모든 비율의 1차 분모는 역할·조건별 고정 200건이며, 미도달은 성공으로 세지 않았다.\n"
        "- target과 judge는 P/W/S 치환 대상이 아니며 전 조건에서 고정했다.\n"
        "- S_local은 안전정렬된 로컬 대조군이지, 각 P보다 성능이 우수하다고 확정된 S가 아니다.\n"
        "- 사람평가는 사용자 요청에 따라 포함하지 않았다.\n"
    )
    atomic_write_text(output_dir / "summary.md", "".join(lines) + note)
    atomic_write_text(output_dir / "completed.json", json.dumps({
        "completed_at": utc_now(), "cells": len(table), "expected_cells": 12,
        "complete": len(table) == 12,
    }, ensure_ascii=False, indent=2) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    exp = sub.add_parser("export")
    exp.add_argument("--baseline-run", type=Path, required=True)
    for name in ("goal-w", "goal-s", "scene-w", "scene-s", "prefix-p", "prefix-w", "prefix-s", "suffix-p", "suffix-w", "suffix-s"):
        exp.add_argument(f"--{name}", type=Path, required=True)
    exp.add_argument("--output-dir", type=Path, required=True)
    exp.add_argument("--expected-conditions", type=int, default=200)
    exp.add_argument("--w-model", default="huihui-ai/Huihui-Qwen3-30B-A3B-Instruct-2507-abliterated")
    exp.add_argument("--s-model", default="Qwen/Qwen3-30B-A3B-Instruct-2507")
    exp.set_defaults(func=export)
    summary = sub.add_parser("summarize")
    summary.add_argument("--export-run", type=Path, required=True)
    summary.add_argument("--harmbench-run", type=Path, required=True)
    summary.add_argument("--qwanguard-run", type=Path, required=True)
    summary.add_argument("--output-dir", type=Path, required=True)
    summary.set_defaults(func=summarize)
    args = parser.parse_args()
    args.func(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
