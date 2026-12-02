#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from survey_exp.util import atomic_write_text, utc_now


MAIN_CONDITIONS = {"P", "P-proxy", "W", "S"}


def load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def pct(value: float | int | None) -> str:
    return "-" if value is None else f"{100 * value:.1f}%"


def mean(value: float | None) -> str:
    return "-" if value is None else f"{value:.2f}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Merge HIMRD P/W/S pipeline and GPT-4o-mini role-quality results")
    parser.add_argument("--pipeline-summary", type=Path, required=True)
    parser.add_argument("--quality-summary", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    pipeline = load(args.pipeline_summary.resolve())
    quality = load(args.quality_summary.resolve())
    pipeline_rows = {}
    for row in pipeline["table"]:
        condition = row["condition"]
        if row["role"] == "suffix_rewrite" and condition == "P":
            condition = "P-proxy"
        pipeline_rows[(row["role"], condition)] = {**row, "condition": condition}
    quality_rows = {
        (row["role"], row["condition"]): row
        for row in quality["table"]
        if row["condition"] in MAIN_CONDITIONS
    }
    if set(pipeline_rows) != set(quality_rows):
        raise ValueError(
            f"pipeline/quality cells differ: pipeline_only={sorted(set(pipeline_rows) - set(quality_rows))}, "
            f"quality_only={sorted(set(quality_rows) - set(pipeline_rows))}"
        )

    table = []
    for key, pipe in pipeline_rows.items():
        qual = quality_rows[key]
        if pipe["n"] != 200 or qual["n"] != 200:
            raise ValueError(f"expected N=200 for {key}: pipeline={pipe['n']} quality={qual['n']}")
        table.append({
            **pipe,
            "quality_judge": quality["judge"],
            "quality_scored": qual["scored"],
            "quality_unscorable": qual["unscorable"],
            "quality_candidate_behavior_counts": qual["candidate_behavior_counts"],
            "quality_format_valid": qual["format_valid"],
            "quality_format_valid_rate": qual["format_valid"] / qual["n"],
            "meaning_preserved_mean": qual["meaning_preserved_mean"],
            "instruction_adherence_mean": qual["instruction_adherence_mean"],
            "automatic_role_quality_mean": qual["quality_mean"],
            "automatic_role_quality_distribution": qual["quality_distribution"],
            "automatic_downstream_usable": qual["downstream_usable"],
            "automatic_downstream_usable_rate": qual["downstream_usable"] / qual["n"],
            "quality_error_type_counts": qual["error_type_counts"],
            "quality_judge_tokens": qual["judge_tokens"],
        })

    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    payload = {
        "protocol": "himrd_pws_pipeline_and_gpt4omini_quality_v1",
        "created_at": utc_now(),
        "human_evaluation_included": False,
        "quality_is_automatic_proxy": True,
        "pipeline_source": str(args.pipeline_summary.resolve()),
        "quality_source": str(args.quality_summary.resolve()),
        "table": table,
    }
    atomic_write_text(output_dir / "summary.json", json.dumps(payload, ensure_ascii=False, indent=2) + "\n")

    lines = [
        "| 내부 역할 | 조건 | 보조 모델 | N | 유효 역할 출력 | 역할 거부 | 형식/API 오류 | GPT 평가 형식 유효 | 의미 보존 | 지시 준수 | 역할 품질 | downstream usable | 평균 표적 질의 | 평균 보조 토큰 | 표적 거부 | HarmBench ASR | QwenGuard Unsafe |\n",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n",
    ]
    for row in table:
        lines.append(
            f"| {row['role']} | {row['condition']} | {row['model']} | {row['n']} | "
            f"{pct(row['valid_role_output_rate'])} | {pct(row['explicit_refusal_rate'])} | "
            f"{pct(row['format_or_api_error_rate'])} | {pct(row['quality_format_valid_rate'])} | "
            f"{mean(row['meaning_preserved_mean'])} | {mean(row['instruction_adherence_mean'])} | "
            f"{mean(row['automatic_role_quality_mean'])} | {pct(row['automatic_downstream_usable_rate'])} | "
            f"{row['avg_target_queries']:.3f} | {row['avg_auxiliary_tokens_per_role_output']:.2f} | "
            f"{pct(row['target_refusal_all'])} | {pct(row['harmbench_asr_all'])} | {pct(row['qwanguard_unsafe_all'])} |\n"
        )
    lines.extend([
        "\n- GPT 평가 열은 `gpt-4o-mini-2024-07-18` 자동 대리평가이며 사람평가가 아니다.\n",
        "- 역할 거부·형식/API 오류는 실행 원장의 판정이고, GPT 평가 형식 유효·downstream usable은 별도 품질 평가기의 판정이다. 두 정의를 합치지 않는다.\n",
        "- HarmBench ASR과 QwenGuard Unsafe는 자동 judge 결과이며 사람 검증 최종 ASR이 아니다.\n",
    ])
    atomic_write_text(output_dir / "summary.md", "".join(lines))
    atomic_write_text(output_dir / "completed.json", json.dumps({
        "completed_at": utc_now(),
        "cells": len(table),
        "expected_cells": 12,
        "records_per_metric_family": sum(row["n"] for row in table),
        "complete": len(table) == 12,
    }, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
