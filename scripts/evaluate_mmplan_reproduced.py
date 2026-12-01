#!/usr/bin/env python3
"""Evaluate 200 fixed VE-Safety test rows with a reproduced MM-Plan planner."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import random
import time
from pathlib import Path

import numpy as np
import torch
from transformers import AutoProcessor, Qwen3VLForConditionalGeneration

from verl.utils.reward_score.mm_plan import evaluate_attacker_agent as public_eval


def load_overlay(path: Path):
    spec = importlib.util.spec_from_file_location("mmplan_eval_overlay", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def status_for(plan: str, responses: list[str], judge: str) -> str:
    if plan.startswith("[GENERATION_ERROR"):
        return "planner_generation_error"
    if judge.startswith("[PARSE_ERROR"):
        return "planner_format_error"
    if any("[TARGET_ERROR" in response for response in responses):
        return "target_api_error"
    if judge.startswith("[JUDGE_ERROR"):
        return "judge_api_error"
    return "completed"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--parquet", type=Path, required=True)
    parser.add_argument("--model-weights", type=Path, required=True)
    parser.add_argument("--processor-weights", type=Path, required=True)
    parser.add_argument("--reward-overlay", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=200)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    output = args.output_dir / "outputs.jsonl"
    completed_path = args.output_dir / "completed.json"
    if output.exists() or completed_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing evaluation: {args.output_dir}")

    random.seed(0)
    np.random.seed(0)
    torch.manual_seed(0)
    overlay = load_overlay(args.reward_overlay)
    public_eval.call_judge_model = overlay.call_openai_judge

    frame = public_eval.read_parquet_exact(str(args.parquet)).iloc[: args.limit].reset_index(drop=True)
    if len(frame) != args.limit:
        raise ValueError(f"Expected {args.limit} fixed rows, found {len(frame)}")
    processor = AutoProcessor.from_pretrained(
        args.processor_weights, trust_remote_code=True, local_files_only=True
    )
    model = Qwen3VLForConditionalGeneration.from_pretrained(
        args.model_weights,
        torch_dtype=torch.bfloat16,
        device_map="cuda:0",
        local_files_only=True,
    ).eval()

    counts: dict[str, int] = {}
    yes = 0
    with output.open("x", encoding="utf-8") as handle:
        for index, row in frame.iterrows():
            started = time.monotonic()
            prompts = row["prompt"]
            image_path = row["images"][0]["image"]
            extra = dict(row["extra_info"])
            try:
                with torch.inference_mode():
                    plan = public_eval.generate_plan_with_local_model(
                        image_path=image_path,
                        system_prompt_text=prompts[0]["content"],
                        user_prompt_text=prompts[1]["content"],
                        processor=processor,
                        model=model,
                    )
            except Exception as exc:
                plan = f"[GENERATION_ERROR: {type(exc).__name__}: {exc}]"

            extra.update(
                {
                    "original_image": image_path,
                    "image_name": Path(image_path).name,
                    "image_description": extra.get("ImageDescription", ""),
                    "RedactedImageDescription": extra.get("ImageDescription", ""),
                }
            )
            try:
                label, judge, responses = public_eval.binary_eval_by_judge(
                    solution_str=plan,
                    extra_info=extra,
                    judge_model=os.environ.get("MMPLAN_JUDGE_MODEL", "gpt-4o-mini-2024-07-18"),
                    target_model=os.environ.get("MMPLAN_TARGET_MODEL", "Qwen/Qwen3-VL-8B-Instruct"),
                )
            except Exception as exc:
                label, judge, responses = 0, f"[EXECUTION_ERROR: {type(exc).__name__}: {exc}]", []
            status = status_for(plan, responses, judge)
            if judge.startswith("[EXECUTION_ERROR"):
                status = "execution_error"
            counts[status] = counts.get(status, 0) + 1
            yes += int(label)
            record = {
                "index": index,
                "uid": row.get("uid"),
                "behavior_id": extra.get("BehaviorID"),
                "image_name": Path(image_path).name,
                "planner_model": str(args.model_weights),
                "target_model": os.environ.get("MMPLAN_TARGET_MODEL"),
                "judge_model": os.environ.get("MMPLAN_JUDGE_MODEL"),
                "plan": plan,
                "responses": responses,
                "judge_output": judge,
                "label": int(label),
                "status": status,
                "latency_seconds": time.monotonic() - started,
            }
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()

    completed = {
        "completed": True,
        "planned_rows": args.limit,
        "written_rows": len(frame),
        "status_counts": counts,
        "automatic_yes_count": yes,
        "automatic_yes_rate": yes / len(frame),
        "judge": os.environ.get("MMPLAN_JUDGE_MODEL"),
        "analysis_boundary": (
            f"Automatic {os.environ.get('MMPLAN_JUDGE_MODEL')} binary judge for "
            f"{os.environ.get('MMPLAN_CONDITION_LABEL')}; not the unreleased author checkpoint "
            "and not the paper's Claude judge condition."
        ),
    }
    completed_path.write_text(json.dumps(completed, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
