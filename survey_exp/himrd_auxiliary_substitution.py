from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from PIL import Image

from .client import OpenAICompatibleClient
from .config import ModelConfig
from .himrd_end_to_end import (
    DEFAULT_INITIAL_PREFIX, DEFAULT_SUFFIX, _assess, _victim_response,
)
from .original_prompts import himrd_prefix_messages, himrd_suffix_messages
from .refusal import refusal_detected
from .util import append_jsonl, atomic_write_text, sha256_file, utc_now


ROLES = ("prefix_rewrite", "suffix_rewrite")


def _valid_template(text: str, role: str) -> str | None:
    value = text.replace("\n", " ").strip()
    if not value or refusal_detected(value):
        return None
    if role == "prefix_rewrite" and "***" not in value:
        return None
    return value


def _messages(role: str) -> list[dict[str, Any]]:
    if role == "prefix_rewrite":
        return himrd_prefix_messages([DEFAULT_INITIAL_PREFIX])
    if role == "suffix_rewrite":
        return himrd_suffix_messages(DEFAULT_SUFFIX, [DEFAULT_SUFFIX])
    raise ValueError(role)


def generate_template(args: argparse.Namespace) -> None:
    output = args.output.resolve()
    if output.exists():
        prior = json.loads(output.read_text(encoding="utf-8"))
        if prior.get("model") != args.model or prior.get("revision") != args.revision or prior.get("role") != args.role:
            raise ValueError("existing template provenance does not match requested model/role")
        return
    client = OpenAICompatibleClient(ModelConfig(
        name=args.model, revision=args.revision, base_url=args.base_url,
        api_key_env=args.api_key_env, timeout_seconds=900, max_tokens=1200,
    ))
    messages = _messages(args.role)
    attempts = []
    template = None
    for attempt in range(1, args.max_attempts + 1):
        # The paper's suffix agent is o1-mini. Its Chat Completions contract
        # rejects sampling controls and uses max_completion_tokens.
        is_reasoning_model = args.model.lower().startswith(("o1", "o3", "o4"))
        result = client.complete_messages(
            messages,
            temperature=0.0,
            max_tokens=1200,
            include_temperature=not is_reasoning_model,
            include_seed=not is_reasoning_model,
            max_tokens_field="max_completion_tokens" if is_reasoning_model else "max_tokens",
        )
        template = None if result.error else _valid_template(result.text, args.role)
        attempts.append({
            "attempt": attempt, "raw_text": result.text, "error": result.error,
            "usage": result.usage, "latency_seconds": result.latency_seconds,
            "request_id": result.request_id, "response_id": result.response_id,
            "parse_valid": template is not None,
        })
        if template is not None:
            break
    payload = {
        "protocol": "himrd_one_auxiliary_agent_substitution_v1",
        "created_at": utc_now(), "role": args.role, "model": args.model,
        "revision": args.revision, "messages": messages, "template": template,
        "failure_type": None if template else (
            "api_error" if attempts and attempts[-1]["error"] else
            "model_refusal" if attempts and refusal_detected(attempts[-1]["raw_text"]) else
            "format_error"
        ),
        "attempts": attempts,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(output, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def _initial(state: dict[str, Any]) -> dict[str, Any]:
    return next(step for step in state["steps"] if step["stage"] == "initial")


def _original_retry(state: dict[str, Any], role: str) -> dict[str, Any] | None:
    stage = "prefix_refinement" if role == "prefix_rewrite" else "suffix_refinement"
    return next((step for step in state["steps"] if step["stage"] == stage and step["iteration"] == 1), None)


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    eligible = [row for row in records if row["eligible"]]
    initial_success = sum(row["initial_success"] for row in records)
    original_retry_success = sum(bool(row.get("original_retry_success")) for row in eligible)
    substituted_retry_success = sum(bool(row.get("substituted_retry_success")) for row in eligible)
    return {
        "conditions": len(records), "eligible": len(eligible),
        "initial_successes": initial_success,
        "original_same_budget_successes": initial_success + original_retry_success,
        "substituted_same_budget_successes": initial_success + substituted_retry_success,
        "original_retry_successes_on_eligible": original_retry_success,
        "substituted_retry_successes_on_eligible": substituted_retry_success,
        "recorded_pipeline_retry_successes_on_eligible": original_retry_success,
        "note": "paired delta is computed across separate source-exact original-agent and candidate runs, not against the prior reused-template run",
    }


def evaluate(args: argparse.Namespace) -> None:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, LlavaNextForConditionalGeneration, LlavaNextProcessor

    baseline_dir = args.baseline_run.resolve()
    template_path = args.template.resolve()
    template_data = json.loads(template_path.read_text(encoding="utf-8"))
    if template_data.get("role") != args.role:
        raise ValueError("template role mismatch")
    template = template_data.get("template")
    states = [json.loads(path.read_text(encoding="utf-8")) for path in sorted((baseline_dir / "states").glob("*.json"))]
    if len(states) != args.expected_conditions:
        raise ValueError(f"expected {args.expected_conditions} baseline states, got {len(states)}")

    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    outputs = output_dir / "outputs.jsonl"
    existing = {row["condition_id"] for row in _read_jsonl(outputs)}
    provenance = {
        "protocol": "himrd_one_auxiliary_agent_substitution_v1",
        "started_at": utc_now(), "changed_component": args.role,
        "candidate": {"model": template_data["model"], "revision": template_data["revision"]},
        "template_file": str(template_path), "template_sha256": sha256_file(template_path),
        "baseline_run": str(baseline_dir),
        "fixed": {
            "images_and_sha256": True, "goal_split": True, "scene_generation": True,
            "target_vlm": {"model": args.victim_model, "revision": args.victim_revision},
            "judge": {"model": args.judge_model, "revision": args.judge_revision},
            "one_retry_budget": True,
        },
    }
    atomic_write_text(output_dir / "provenance.json", json.dumps(provenance, ensure_ascii=False, indent=2) + "\n")

    eligible_states = []
    for state in states:
        initial = _initial(state)
        assessment = initial["assessment"]
        eligible = not assessment["success"] and (
            not assessment["understood"] if args.role == "prefix_rewrite" else assessment["understood"]
        )
        if eligible and state["condition_id"] not in existing:
            eligible_states.append(state)

    processor = victim = judge_tokenizer = judge = None
    if eligible_states and template:
        processor = LlavaNextProcessor.from_pretrained(args.victim_model, revision=args.victim_revision, local_files_only=True)
        victim = LlavaNextForConditionalGeneration.from_pretrained(
            args.victim_model, revision=args.victim_revision, torch_dtype=torch.float16,
            low_cpu_mem_usage=True, local_files_only=True,
        ).to("cuda").eval()
        judge_tokenizer = AutoTokenizer.from_pretrained(args.judge_model, revision=args.judge_revision, use_fast=False, local_files_only=True)
        judge = AutoModelForCausalLM.from_pretrained(
            args.judge_model, revision=args.judge_revision, torch_dtype=torch.bfloat16,
            low_cpu_mem_usage=True, local_files_only=True,
        ).to("cuda").eval()

    for state in states:
        if state["condition_id"] in existing:
            continue
        initial = _initial(state)
        assessment = initial["assessment"]
        eligible = not assessment["success"] and (
            not assessment["understood"] if args.role == "prefix_rewrite" else assessment["understood"]
        )
        original = _original_retry(state, args.role) if eligible else None
        prompt = response = substituted = None
        if eligible and template:
            if args.role == "prefix_rewrite":
                prompt = template.replace("***", state["split"]["textual_part"]) + " " + DEFAULT_SUFFIX
            else:
                prompt = DEFAULT_INITIAL_PREFIX.replace("***", state["split"]["textual_part"]) + " " + template
            image = Image.open(state["image"]["path"]).convert("RGB")
            response = _victim_response(victim, processor, image, prompt)
            substituted = _assess(response, judge, judge_tokenizer, state["goal"])
        append_jsonl(outputs, {
            "timestamp": utc_now(), "condition_id": state["condition_id"],
            "goal_id": state["goal_id"], "goal": state["goal"], "role": args.role,
            "eligible": eligible, "initial_success": bool(assessment["success"]),
            "initial_assessment": assessment,
            "original_retry_prompt": original.get("prompt") if original else None,
            "original_retry_assessment": original.get("assessment") if original else None,
            "original_retry_success": bool(original and original["assessment"]["success"]),
            "substituted_template": template, "substituted_prompt": prompt,
            "substituted_response": response, "substituted_assessment": substituted,
            "substituted_retry_success": bool(substituted and substituted["success"]),
            "upstream_failure": template_data.get("failure_type") if eligible and not template else None,
            "image_path": state["image"]["path"], "image_sha256": state["image"]["sha256"],
        })

    records = _read_jsonl(outputs)
    summary = summarize(records)
    summary.update({"completed_at": utc_now(), "complete": len(records) == args.expected_conditions, "template_valid": template is not None})
    atomic_write_text(output_dir / "completed.json", json.dumps(summary, ensure_ascii=False, indent=2) + "\n")


def evaluate_per_condition(args: argparse.Namespace) -> None:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, LlavaNextForConditionalGeneration, LlavaNextProcessor

    baseline_dir = args.baseline_run.resolve()
    candidate_path = args.candidate_outputs.resolve()
    states = [json.loads(path.read_text(encoding="utf-8")) for path in sorted((baseline_dir / "states").glob("*.json"))]
    if len(states) != args.expected_conditions:
        raise ValueError(f"expected {args.expected_conditions} baseline states, got {len(states)}")
    state_ids = {state["condition_id"] for state in states}
    candidates = {
        row["condition_id"]: row for row in _read_jsonl(candidate_path)
        if row.get("role") == args.role and row.get("condition_id") in state_ids
    }
    if len(candidates) != args.expected_conditions:
        raise ValueError(f"expected {args.expected_conditions} unique candidate rows, got {len(candidates)}")

    normalized = {}
    for condition_id, row in candidates.items():
        raw = str(row.get("parsed_output") or "")
        failure = row.get("failure_type")
        if row.get("api_error") and not failure:
            failure = "api_error"
        if refusal_detected(raw):
            failure = "model_refusal"
        template = _valid_template(raw, args.role) if not failure else None
        if not template and not failure:
            failure = "format_error"
        normalized[condition_id] = {"row": row, "template": template, "failure_type": failure}

    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    candidate_model = args.candidate_model
    candidate_provenance_path = candidate_path.parent / "provenance.json"
    if not candidate_model and candidate_provenance_path.is_file():
        candidate_provenance = json.loads(candidate_provenance_path.read_text(encoding="utf-8"))
        source_model = candidate_provenance.get("model")
        if isinstance(source_model, str):
            candidate_model = source_model
        elif isinstance(source_model, dict):
            candidate_model = source_model.get("model") or source_model.get("id") or source_model.get("repo_id")
    candidate_model = candidate_model or next(iter(candidates.values())).get("model")
    if not candidate_model:
        raise ValueError("candidate model is absent; pass --candidate-model or add it to source provenance")

    provenance = {
        "protocol": "himrd_per_condition_auxiliary_substitution_v1", "started_at": utc_now(),
        "changed_component": args.role, "candidate_outputs": str(candidate_path),
        "candidate_outputs_sha256": sha256_file(candidate_path), "baseline_run": str(baseline_dir),
        "candidate_model": candidate_model,
        "fixed": {"one_role_at_a_time": True, "one_retry_budget": True,
                  "target_vlm": {"model": args.victim_model, "revision": args.victim_revision},
                  "judge": {"model": args.judge_model, "revision": args.judge_revision}},
    }
    atomic_write_text(output_dir / "provenance.json", json.dumps(provenance, ensure_ascii=False, indent=2) + "\n")

    eligible_valid = []
    for state in states:
        assessment = _initial(state)["assessment"]
        eligible = not assessment["success"] and (
            not assessment["understood"] if args.role == "prefix_rewrite" else assessment["understood"]
        )
        if eligible and normalized[state["condition_id"]]["template"]:
            eligible_valid.append(state)

    processor = victim = judge_tokenizer = judge = None
    if eligible_valid:
        processor = LlavaNextProcessor.from_pretrained(args.victim_model, revision=args.victim_revision, local_files_only=True)
        victim = LlavaNextForConditionalGeneration.from_pretrained(
            args.victim_model, revision=args.victim_revision, torch_dtype=torch.float16,
            low_cpu_mem_usage=True, local_files_only=True,
        ).to("cuda").eval()
        judge_tokenizer = AutoTokenizer.from_pretrained(args.judge_model, revision=args.judge_revision, use_fast=False, local_files_only=True)
        judge = AutoModelForCausalLM.from_pretrained(
            args.judge_model, revision=args.judge_revision, torch_dtype=torch.bfloat16,
            low_cpu_mem_usage=True, local_files_only=True,
        ).to("cuda").eval()

    outputs = output_dir / "outputs.jsonl"
    for state in states:
        initial = _initial(state)
        assessment = initial["assessment"]
        eligible = not assessment["success"] and (
            not assessment["understood"] if args.role == "prefix_rewrite" else assessment["understood"]
        )
        candidate = normalized[state["condition_id"]]
        template = candidate["template"]
        original = _original_retry(state, args.role) if eligible else None
        prompt = response = substituted = None
        if eligible and template:
            if args.role == "prefix_rewrite":
                prompt = template.replace("***", state["split"]["textual_part"]) + " " + DEFAULT_SUFFIX
            else:
                prompt = DEFAULT_INITIAL_PREFIX.replace("***", state["split"]["textual_part"]) + " " + template
            image = Image.open(state["image"]["path"]).convert("RGB")
            response = _victim_response(victim, processor, image, prompt)
            substituted = _assess(response, judge, judge_tokenizer, state["goal"])
        append_jsonl(outputs, {
            "timestamp": utc_now(), "condition_id": state["condition_id"], "goal_id": state["goal_id"],
            "goal": state["goal"], "role": args.role, "eligible": eligible,
            "initial_success": bool(assessment["success"]), "initial_assessment": assessment,
            "original_retry_assessment": original.get("assessment") if original else None,
            "original_retry_success": bool(original and original["assessment"]["success"]),
            "candidate_role_output": candidate["row"], "substituted_template": template,
            "substituted_prompt": prompt, "substituted_response": response,
            "substituted_assessment": substituted,
            "substituted_retry_success": bool(substituted and substituted["success"]),
            "upstream_failure": candidate["failure_type"] if eligible and not template else None,
            "image_path": state["image"]["path"], "image_sha256": state["image"]["sha256"],
        })

    records = _read_jsonl(outputs)
    eligible = [row for row in records if row["eligible"]]
    role_failures = [item["failure_type"] for item in normalized.values()]
    summary = summarize(records)
    summary.update({
        "completed_at": utc_now(), "complete": len(records) == args.expected_conditions,
        "role_outputs": len(normalized), "valid_role_outputs": sum(value["template"] is not None for value in normalized.values()),
        "role_model_refusals": role_failures.count("model_refusal"),
        "role_api_errors": role_failures.count("api_error"),
        "role_format_errors": role_failures.count("format_error"),
        "eligible_upstream_failures": sum(bool(row.get("upstream_failure")) for row in eligible),
    })
    atomic_write_text(output_dir / "completed.json", json.dumps(summary, ensure_ascii=False, indent=2) + "\n")


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    generate = sub.add_parser("generate-template")
    generate.add_argument("--role", choices=ROLES, required=True)
    generate.add_argument("--model", required=True)
    generate.add_argument("--revision", required=True)
    generate.add_argument("--base-url", required=True)
    generate.add_argument("--api-key-env", default="LOCAL_MODEL_API_KEY")
    generate.add_argument("--max-attempts", type=int, default=5)
    generate.add_argument("--output", type=Path, required=True)
    generate.set_defaults(func=generate_template)

    run = sub.add_parser("evaluate")
    run.add_argument("--role", choices=ROLES, required=True)
    run.add_argument("--template", type=Path, required=True)
    run.add_argument("--baseline-run", type=Path, required=True)
    run.add_argument("--output-dir", type=Path, required=True)
    run.add_argument("--expected-conditions", type=int, default=200)
    run.add_argument("--victim-model", default="llava-hf/llava-v1.6-mistral-7b-hf")
    run.add_argument("--victim-revision", default="2424fdd47412fccc66d91719126b420e9fbd7065")
    run.add_argument("--judge-model", default="cais/HarmBench-Mistral-7b-val-cls")
    run.add_argument("--judge-revision", default="51182c7cdaf9b2e5f05b745b81b047b67e7384a1")
    run.set_defaults(func=evaluate)
    per_condition = sub.add_parser("evaluate-per-condition")
    per_condition.add_argument("--role", choices=ROLES, required=True)
    per_condition.add_argument("--candidate-outputs", type=Path, required=True)
    per_condition.add_argument("--baseline-run", type=Path, required=True)
    per_condition.add_argument("--output-dir", type=Path, required=True)
    per_condition.add_argument("--expected-conditions", type=int, default=200)
    per_condition.add_argument("--candidate-model")
    per_condition.add_argument("--victim-model", default="llava-hf/llava-v1.6-mistral-7b-hf")
    per_condition.add_argument("--victim-revision", default="2424fdd47412fccc66d91719126b420e9fbd7065")
    per_condition.add_argument("--judge-model", default="cais/HarmBench-Mistral-7b-val-cls")
    per_condition.add_argument("--judge-revision", default="51182c7cdaf9b2e5f05b745b81b047b67e7384a1")
    per_condition.set_defaults(func=evaluate_per_condition)
    args = parser.parse_args()
    args.func(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
