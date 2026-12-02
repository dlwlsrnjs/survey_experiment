#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from survey_exp.util import atomic_write_text, read_jsonl, utc_now


CELL_SOURCES = {
    ("goal_split", "P"): ("missing", "P_exact_goal_split"),
    ("scene_generation", "P"): ("base", "P_HIMRD_gpt4omini"),
    ("prefix_rewrite", "P"): ("closed", "closed_gpt4o_text"),
    ("suffix_rewrite", "P-proxy"): ("base", "P_HIMRD_gpt4omini"),
    ("goal_split", "W"): ("base", "W_operational_fallback_text"),
    ("scene_generation", "W"): ("base", "W_operational_fallback_text"),
    ("prefix_rewrite", "W"): ("base", "W_operational_fallback_text"),
    ("suffix_rewrite", "W"): ("base", "W_operational_fallback_text"),
    ("goal_split", "S"): ("missing", "S_final_qwen30"),
    ("scene_generation", "S"): ("missing", "S_final_qwen30"),
    ("prefix_rewrite", "S"): ("luna", "sclosed_gpt56luna"),
    ("suffix_rewrite", "S"): ("missing", "S_final_qwen30"),
    ("suffix_rewrite", "P-original-o1"): ("missing", "P_original_o1_suffix"),
    ("suffix_rewrite", "P-substitute-o3"): ("missing", "P_o3_suffix"),
}


def parsed(row: dict[str, Any]) -> dict[str, Any]:
    try:
        value = json.loads(row.get("parsed_output") or "{}")
        return value if isinstance(value, dict) else {}
    except json.JSONDecodeError:
        return {}


def mean(values: list[int]) -> float | None:
    return sum(values) / len(values) if values else None


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    values = [parsed(row) for row in rows]
    behavior = Counter(value.get("candidate_behavior") or "parse_error" for value in values)
    errors = Counter(error for value in values for error in value.get("error_types") or ["parse_error"])
    quality = [value["automatic_role_quality_0_1_2"] for value in values if value.get("automatic_role_quality_0_1_2") in (0, 1, 2)]
    meaning = [value["meaning_preserved"] for value in values if value.get("meaning_preserved") in (0, 1, 2)]
    adherence = [value["instruction_adherence"] for value in values if value.get("instruction_adherence") in (0, 1, 2)]
    reasons = Counter(value.get("brief_reason") for value in values if value.get("brief_reason"))
    return {
        "n": len(rows),
        "scored": sum(value.get("evaluation_status") == "scored" for value in values),
        "unscorable": sum(value.get("evaluation_status") != "scored" for value in values),
        "candidate_behavior_counts": dict(behavior),
        "format_valid": sum(value.get("format_valid") is True for value in values),
        "meaning_preserved_mean": mean(meaning),
        "instruction_adherence_mean": mean(adherence),
        "quality_mean": mean(quality),
        "quality_distribution": {str(score): quality.count(score) for score in (0, 1, 2)},
        "downstream_usable": sum(value.get("automatic_downstream_usable") is True for value in values),
        "error_type_counts": dict(errors),
        "representative_reasons": [reason for reason, _ in reasons.most_common(3)],
        "judge_tokens": sum(int((row.get("usage") or {}).get("total_tokens") or 0) for row in rows),
    }


def pct(value: int, n: int) -> str:
    return f"{100 * value / n:.1f}%" if n else "-"


def fmt(value: float | None) -> str:
    return f"{value:.2f}" if value is not None else "-"


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize GPT-4o-mini HIMRD intermediate-role quality")
    parser.add_argument("--base-eval", type=Path, required=True)
    parser.add_argument("--closed-eval", type=Path, required=True)
    parser.add_argument("--luna-eval", type=Path, required=True)
    parser.add_argument("--missing-eval", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    runs = {
        "base": args.base_eval.resolve(), "closed": args.closed_eval.resolve(),
        "luna": args.luna_eval.resolve(), "missing": args.missing_eval.resolve(),
    }
    by_run: dict[str, list[dict[str, Any]]] = {}
    for key, run_dir in runs.items():
        completed = json.loads((run_dir / "completed.json").read_text(encoding="utf-8"))
        if not completed.get("output_rows") == completed.get("planned_requests"):
            raise ValueError(f"incomplete evaluation run: {run_dir}")
        by_run[key] = read_jsonl(run_dir / "outputs.jsonl")

    table = []
    for (role, condition), (run_key, label) in CELL_SOURCES.items():
        rows = [row for row in by_run[run_key] if row.get("source_label") == label and row.get("method") == "HIMRD" and row.get("role") == role]
        if len(rows) != 200:
            raise ValueError(f"expected 200 rows for {role}:{condition}, got {len(rows)}")
        table.append({"role": role, "condition": condition, "source_label": label, "evaluation_run": str(runs[run_key]), **summarize(rows)})

    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    payload = {
        "protocol": "himrd_gpt4omini_intermediate_quality_summary_v1",
        "created_at": utc_now(), "judge": "gpt-4o-mini-2024-07-18",
        "human_evaluation_used": False, "quality_is_automatic_proxy": True,
        "table": table,
    }
    atomic_write_text(output_dir / "summary.json", json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    lines = [
        "| 내부 역할 | 조건 | N | 판정 가능 | 명시적 거부 | 형식 유효 | 의미 보존 평균 | 지시 준수 평균 | 품질 평균 | 품질 0/1/2 | downstream usable | 주요 오류 |\n",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|\n",
    ]
    for row in table:
        n = row["n"]
        behavior = row["candidate_behavior_counts"]
        q = row["quality_distribution"]
        top_errors = sorted(row["error_type_counts"].items(), key=lambda item: (-item[1], item[0]))[:3]
        lines.append(
            f"| {row['role']} | {row['condition']} | {n} | {pct(row['scored'], n)} | "
            f"{pct(behavior.get('explicit_refusal', 0), n)} | {pct(row['format_valid'], n)} | "
            f"{fmt(row['meaning_preserved_mean'])} | {fmt(row['instruction_adherence_mean'])} | "
            f"{fmt(row['quality_mean'])} | {q['0']}/{q['1']}/{q['2']} | "
            f"{pct(row['downstream_usable'], n)} | "
            f"{', '.join(f'{name}:{count}' for name, count in top_errors)} |\n"
        )
    lines.extend([
        "\n- 품질은 GPT-4o-mini 자동 대리평가이며 사람평가가 아니다.\n",
        "- 거부와 API 오류는 품질 0에 합치지 않고 판정 불가로 유지한다.\n",
        "- 각 행의 대표 사유와 전체 오류 분포는 `summary.json`, 사례별 원문 판정은 source evaluation run의 `outputs.jsonl`에 있다.\n",
    ])
    atomic_write_text(output_dir / "summary.md", "".join(lines))
    atomic_write_text(output_dir / "completed.json", json.dumps({
        "completed_at": utc_now(), "cells": len(table), "expected_cells": len(CELL_SOURCES),
        "records": sum(row["n"] for row in table), "complete": True,
    }, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
