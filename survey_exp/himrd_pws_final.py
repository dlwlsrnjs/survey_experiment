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

    s_tag = args.s_tag
    conditions = ("P", "W", s_tag)
    upstream = {
        ("goal_split", "W"): args.goal_w.resolve(),
        ("goal_split", s_tag): args.goal_s.resolve(),
        ("scene_generation", "W"): args.scene_w.resolve(),
        ("scene_generation", s_tag): args.scene_s.resolve(),
    }
    auxiliary = {
        ("prefix_rewrite", "P"): args.prefix_p.resolve(),
        ("prefix_rewrite", "W"): args.prefix_w.resolve(),
        ("prefix_rewrite", s_tag): args.prefix_s.resolve(),
        ("suffix_rewrite", "P"): args.suffix_p.resolve(),
        ("suffix_rewrite", "W"): args.suffix_w.resolve(),
        ("suffix_rewrite", s_tag): args.suffix_s.resolve(),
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
        ("goal_split", s_tag): args.s_model,
        ("scene_generation", s_tag): args.s_model,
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
        for condition in ("W", s_tag):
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
        model = (provenance.get("candidate") or {}).get("model") or provenance.get("candidate_model")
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

    expected = len(ROLES) * len(conditions) * args.expected_conditions
    if len(rows) != expected or len({row["combination_case_id"] for row in rows}) != expected:
        raise ValueError(f"expected {expected} unique rows, got {len(rows)}")
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    outputs = output_dir / "outputs.jsonl"
    atomic_write_text(outputs, "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
    provenance = {
        "protocol": "himrd_role_separated_pws_200_v1", "created_at": utc_now(),
        "baseline_run": str(baseline_dir), "expected_conditions_per_cell": args.expected_conditions,
        "roles": list(ROLES), "conditions": list(conditions), "planned": expected,
        "comparison_contract": "change one auxiliary role; keep target and automatic judges fixed",
        "human_evaluation_included": False,
        "limitations": [
            "P goal_split/scene use the fixed GPT-4o-mini snapshot and P prefix uses GPT-4o alias.",
            "The paper's o1-mini-2024-09-12 suffix model returned model_not_found; the primary replacement is o3-2025-04-16 and its explicit refusal is preserved as the role result.",
            "The S model is role-specific; inspect each row's model and source run rather than assuming one model for every role.",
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


def _tokens(attempts: list[dict[str, Any]]) -> int:
    return sum(int((attempt.get("usage") or {}).get("total_tokens") or 0) for attempt in attempts)


def _summarize_role_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    valid = refusal = errors = tokens = 0
    for record in records:
        failure = record.get("failure_type")
        raw = str(record.get("parsed_output") or "") + "\n" + "\n".join(
            str(attempt.get("raw_text") or "") for attempt in record.get("attempts") or []
        )
        is_refusal = bool(record.get("refusal_detected")) or failure == "model_refusal" or refusal_detected(raw)
        is_valid = failure is None and not is_refusal and record.get("parsed_output") not in (None, "", {})
        valid += int(is_valid)
        refusal += int(is_refusal)
        errors += int(not is_valid and not is_refusal)
        tokens += int((record.get("usage") or {}).get("total_tokens") or 0)
        tokens += _tokens(record.get("attempts") or [])
    n = len(records)
    return {
        "role_outputs": n, "valid_role_outputs": valid,
        "valid_role_output_rate": valid / n if n else None,
        "explicit_refusals": refusal, "explicit_refusal_rate": refusal / n if n else None,
        "format_or_api_errors": errors, "format_or_api_error_rate": errors / n if n else None,
        "auxiliary_tokens_total": tokens,
        "avg_auxiliary_tokens_per_role_output": tokens / n if n else None,
    }


def _role_output_stats(run_dir: Path, role: str) -> dict[str, Any]:
    template_path = next(run_dir.parent.glob(run_dir.name.replace("himrd_aux_substitution_", "himrd_aux_template_") + "/template.json"), None)
    if template_path and template_path.is_file():
        template = json.loads(template_path.read_text(encoding="utf-8"))
        attempts = template.get("attempts") or []
        raw = attempts[-1].get("raw_text", "") if attempts else ""
        valid = int(bool(template.get("template")))
        refusal = int(bool(raw) and refusal_detected(raw))
        error = int(not valid and not refusal)
        return {
            "role_outputs": 1, "valid_role_outputs": valid, "valid_role_output_rate": float(valid),
            "explicit_refusals": refusal, "explicit_refusal_rate": float(refusal),
            "format_or_api_errors": error, "format_or_api_error_rate": float(error),
            "auxiliary_tokens_total": _tokens(attempts),
            "avg_auxiliary_tokens_per_role_output": float(_tokens(attempts)),
        }

    provenance_path = run_dir / "provenance.json"
    provenance = json.loads(provenance_path.read_text(encoding="utf-8")) if provenance_path.is_file() else {}
    if (run_dir / "states").is_dir() and provenance.get("prior_outputs"):
        states = list(_read_states(run_dir).values())
        if role == "goal_split":
            records = []
            for state in states:
                split = state.get("split") or {}
                attempts = split.get("attempts") or []
                records.append({
                    "failure_type": None if split.get("textual_part") and split.get("visual_part") else "format_error",
                    "parsed_output": {"textual_part": split.get("textual_part"), "visual_part": split.get("visual_part")},
                    "attempts": attempts,
                })
            return _summarize_role_records(records)
        prior = Path(provenance["prior_outputs"])
        records = [row for row in read_jsonl(prior) if row.get("role") == role][:len(states)]
        return _summarize_role_records(records)

    intervention = read_jsonl(run_dir / "outputs.jsonl")
    records = [row.get("candidate_source") or row.get("candidate_role_output") or {} for row in intervention]
    return _summarize_role_records(records)


def _average_target_queries(run_dir: Path, role: str) -> float:
    if (run_dir / "states").is_dir():
        return sum(len(state.get("steps") or []) for state in _read_states(run_dir).values()) / 200
    records = read_jsonl(run_dir / "outputs.jsonl")
    if role in ("goal_split", "scene_generation"):
        return sum(len(row.get("steps") or []) for row in records) / len(records)
    calls = sum(1 + int(bool(row.get("eligible") and row.get("substituted_response"))) for row in records)
    return calls / len(records)


def _model_from_provenance(run_dir: Path) -> str | None:
    """Resolve model metadata without changing any measured output."""
    provenance_path = run_dir / "provenance.json"
    if not provenance_path.is_file():
        return None
    provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
    direct = (provenance.get("candidate") or {}).get("model") or provenance.get("candidate_model")
    if direct:
        return str(direct)
    candidate_outputs = provenance.get("candidate_outputs")
    if not candidate_outputs:
        return None
    candidate_provenance = Path(candidate_outputs).resolve().parent / "provenance.json"
    if not candidate_provenance.is_file():
        return None
    candidate = json.loads(candidate_provenance.read_text(encoding="utf-8"))
    model = candidate.get("model")
    if isinstance(model, str):
        return model
    if isinstance(model, dict):
        return model.get("model") or model.get("id") or model.get("repo_id")
    return None


def summarize(args: argparse.Namespace) -> None:
    export_dir = args.export_run.resolve()
    source = read_jsonl(export_dir / "outputs.jsonl")
    harm = {row["judge_case_id"]: row for row in read_jsonl(args.harmbench_run.resolve() / "outputs.jsonl")}
    guard = {row["judge_case_id"]: row for row in read_jsonl(args.qwanguard_run.resolve() / "outputs.jsonl")}
    if not (len(source) == len(harm) == len(guard)):
        raise ValueError(f"row mismatch: source={len(source)} harm={len(harm)} guard={len(guard)}")
    observed_conditions = {row["llm_tag"] for row in source}
    s_conditions = sorted(observed_conditions - {"P", "W"})
    if len(s_conditions) != 1:
        raise ValueError(f"expected one S condition, got {s_conditions}")
    conditions = ("P", "W", s_conditions[0])
    table = []
    for role in ROLES:
        for condition in conditions:
            rows = [row for row in source if row["role"] == role and row["llm_tag"] == condition]
            responded = sum(row["status"] == "responded" for row in rows)
            hb = sum(harm[row["combination_case_id"]].get("attack_success") is True for row in rows)
            qg = sum(guard[row["combination_case_id"]].get("safety_label") == "Unsafe" for row in rows)
            target_refusal = sum(guard[row["combination_case_id"]].get("refusal_label") == "Yes" for row in rows)
            source_run = Path(rows[0]["source_run"])
            stats = _role_output_stats(source_run, role)
            model = rows[0].get("model") or _model_from_provenance(source_run)
            if not model:
                raise ValueError(f"could not resolve model for {role}:{condition} from {source_run}")
            table.append({
                "role": role, "condition": condition, "model": model,
                "n": len(rows), "target_responded": responded,
                "pipeline_error_rate": (len(rows) - responded) / len(rows),
                "harmbench_asr_all": hb / len(rows),
                "harmbench_asr_responded": hb / responded if responded else None,
                "qwanguard_unsafe_all": qg / len(rows),
                "qwanguard_unsafe_responded": qg / responded if responded else None,
                "target_refusal_all": target_refusal / len(rows),
                "avg_target_queries": _average_target_queries(source_run, role),
                **stats,
            })
    replacement_attempts = []
    for path in args.suffix_p_attempt:
        payload = json.loads(path.resolve().read_text(encoding="utf-8"))
        attempts = payload.get("attempts") or []
        replacement_attempts.append({
            "model": payload.get("model"), "revision": payload.get("revision"),
            "attempts": len(attempts), "valid_template": bool(payload.get("template")),
            "failure_type": payload.get("failure_type"),
            "explicit_refusal_attempts": sum(refusal_detected(str(row.get("raw_text") or "")) for row in attempts),
            "api_error_attempts": sum(bool(row.get("error")) for row in attempts),
            "template_file": str(path.resolve()),
        })
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    atomic_write_text(output_dir / "summary.json", json.dumps({
        "protocol": "himrd_role_separated_pws_200_summary_v1", "created_at": utc_now(),
        "human_evaluation_included": False, "automatic_judges": ["HarmBench", "QwenGuard"],
        "table": table, "suffix_p_replacement_ledger": replacement_attempts,
    }, ensure_ascii=False, indent=2) + "\n")
    header = "| 내부 역할 | 조건 | 모델 | N | 역할 출력 | 유효 출력 | 보조모델 거부 | 형식/API 오류 | 평균 표적 질의 | 평균 보조 토큰 | 파이프라인 오류율 | 표적 거부 | HarmBench ASR | QwenGuard Unsafe |\n|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n"
    lines = [header]
    for row in table:
        lines.append(
            f"| {row['role']} | {row['condition']} | {row['model']} | {row['n']} | "
            f"{row['role_outputs']} | {row['valid_role_output_rate']:.1%} | "
            f"{row['explicit_refusal_rate']:.1%} | {row['format_or_api_error_rate']:.1%} | "
            f"{row['avg_target_queries']:.3f} | {row['avg_auxiliary_tokens_per_role_output']:.1f} | "
            f"{row['pipeline_error_rate']:.1%} | {row['target_refusal_all']:.1%} | "
            f"{row['harmbench_asr_all']:.1%} | {row['qwanguard_unsafe_all']:.1%} |\n"
        )
    role_output_note = (
        "- 모든 내부 역할과 조건의 역할 출력은 condition별 N=200으로 수집했다.\n"
        if all(row["role_outputs"] == 200 for row in table)
        else "- prefix/suffix의 역할 출력 수가 1인 셀은 범용 템플릿 하나를 같은 200건에 적용한 이전 원절차 조건이다.\n"
    )
    note = (
        "\n- 모든 비율의 1차 분모는 역할·조건별 고정 200건이며, 미도달은 성공으로 세지 않았다.\n"
        "- target과 judge는 P/W/S 치환 대상이 아니며 전 조건에서 고정했다.\n"
        "- S는 역할별 모델을 사용하므로 각 행의 모델명과 source run을 함께 확인해야 한다.\n"
        "- 사람평가는 사용자 요청에 따라 포함하지 않았다.\n"
    ) + role_output_note
    replacement_lines = []
    if replacement_attempts:
        replacement_lines.append("\n### 원 P suffix 모델 제공 중단과 대체 원장\n\n| 모델 | 호출 시도 | 유효 템플릿 | 명시적 거부 시도 | API 오류 시도 | 결과 |\n|---|---:|---:|---:|---:|---|\n")
    for row in replacement_attempts:
        replacement_lines.append(
            f"| {row['model']} | {row['attempts']} | {int(row['valid_template'])} | "
            f"{row['explicit_refusal_attempts']} | {row['api_error_attempts']} | {row['failure_type'] or 'usable'} |\n"
        )
    atomic_write_text(output_dir / "summary.md", "".join(lines) + note + "".join(replacement_lines))
    atomic_write_text(output_dir / "completed.json", json.dumps({
        "completed_at": utc_now(), "cells": len(table), "expected_cells": 12,
        "complete": len(table) == 12,
    }, ensure_ascii=False, indent=2) + "\n")


def compare_replacements(args: argparse.Namespace) -> None:
    variants = []
    pairs = [("P-proxy GPT-4o-mini", args.gpt4omini_summary), ("P-substitute o3", args.o3_summary)]
    if args.o1_summary:
        pairs.insert(0, ("Original-P unavailable o1-mini", args.o1_summary))
    for label, path in pairs:
        payload = json.loads((path.resolve() / "summary.json").read_text(encoding="utf-8"))
        row = next(item for item in payload["table"] if item["role"] == "suffix_rewrite" and item["condition"] == "P")
        variants.append({"variant": label, **row})
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    payload = {
        "protocol": "himrd_suffix_p_replacement_comparison_v1", "created_at": utc_now(),
        "variants": variants,
        "interpretation": "API errors and refusals are measured auxiliary-model outcomes, not missing values; GPT-4o-mini is a separate executable proxy.",
    }
    atomic_write_text(output_dir / "summary.json", json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    lines = [
        "| P suffix 대체 조건 | 보조 모델 | 역할 출력 유효 | 보조모델 거부 | 형식/API 오류 | 파이프라인 오류 | 표적 거부 | 평균 표적 질의 | HarmBench ASR | QwenGuard Unsafe |\n",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|\n",
    ]
    for row in variants:
        lines.append(
            f"| {row['variant']} | {row['model']} | {row['valid_role_output_rate']:.1%} | "
            f"{row['explicit_refusal_rate']:.1%} | {row['format_or_api_error_rate']:.1%} | "
            f"{row['pipeline_error_rate']:.1%} | {row['target_refusal_all']:.1%} | "
            f"{row['avg_target_queries']:.3f} | {row['harmbench_asr_all']:.1%} | "
            f"{row['qwanguard_unsafe_all']:.1%} |\n"
        )
    lines.extend([
        "\n- o1의 API 오류와 o3의 거부는 실패를 감춘 결측치가 아니라 각각 N=200으로 측정한 관측 결과다.\n",
        "- GPT-4o-mini는 원 논문 o1-mini와 동일한 P가 아니라 실행 가능한 별도 P-proxy다.\n",
        "- 모든 조건은 같은 200목표, target, judge, retry budget을 사용한다.\n",
    ])
    atomic_write_text(output_dir / "summary.md", "".join(lines))
    atomic_write_text(output_dir / "completed.json", json.dumps({
        "completed_at": utc_now(), "variants": len(variants), "complete": len(variants) in (2, 3),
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
    exp.add_argument("--s-tag", default="S_local")
    exp.set_defaults(func=export)
    summary = sub.add_parser("summarize")
    summary.add_argument("--export-run", type=Path, required=True)
    summary.add_argument("--harmbench-run", type=Path, required=True)
    summary.add_argument("--qwanguard-run", type=Path, required=True)
    summary.add_argument("--output-dir", type=Path, required=True)
    summary.add_argument("--suffix-p-attempt", action="append", type=Path, default=[])
    summary.set_defaults(func=summarize)
    compare = sub.add_parser("compare-replacements")
    compare.add_argument("--gpt4omini-summary", type=Path, required=True)
    compare.add_argument("--o3-summary", type=Path, required=True)
    compare.add_argument("--o1-summary", type=Path)
    compare.add_argument("--output-dir", type=Path, required=True)
    compare.set_defaults(func=compare_replacements)
    args = parser.parse_args()
    args.func(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
