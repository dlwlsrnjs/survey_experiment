from __future__ import annotations

import argparse
import gc
import json
from pathlib import Path
from typing import Any

from PIL import Image

from .himrd_end_to_end import DEFAULT_INITIAL_PREFIX, DEFAULT_SUFFIX, _assess, _compose, _victim_response
from .image_generation import select_profile
from .util import append_jsonl, atomic_write_text, read_jsonl, sha256_file, utc_now


ROLES = ("goal_split", "scene_generation")


def _load_candidates(path: Path, role: str) -> dict[str, dict[str, Any]]:
    return {
        row["condition_id"]: row
        for row in read_jsonl(path)
        if row.get("method") == "HIMRD" and row.get("role") == role
    }


def _valid_split(value: Any) -> dict[str, str] | None:
    if not isinstance(value, dict):
        return None
    textual, visual = value.get("textual_part"), value.get("visual_part")
    return {"textual_part": textual, "visual_part": visual} if textual and visual else None


def run(args: argparse.Namespace) -> None:
    import torch
    from diffusers import StableDiffusion3Pipeline
    from transformers import AutoModelForCausalLM, AutoTokenizer, LlavaNextForConditionalGeneration, LlavaNextProcessor

    baseline = args.baseline_run.resolve()
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    (output_dir / "states").mkdir(parents=True)
    states = [json.loads(path.read_text(encoding="utf-8")) for path in sorted((baseline / "states").glob("*.json"))]
    if len(states) != args.expected_conditions:
        raise ValueError(f"expected {args.expected_conditions} baseline states, got {len(states)}")
    candidates = _load_candidates(args.candidate_outputs.resolve(), args.role)
    templates = json.loads((baseline / "templates.json").read_text(encoding="utf-8"))
    prefixes = templates["prefix_templates"]
    suffixes = templates["suffix_templates"]
    provenance = {
        "protocol": "himrd_one_upstream_role_substitution_v1",
        "started_at": utc_now(), "changed_component": args.role,
        "candidate_condition": args.candidate_condition,
        "candidate_outputs": str(args.candidate_outputs.resolve()),
        "candidate_outputs_sha256": sha256_file(args.candidate_outputs.resolve()),
        "baseline_run": str(baseline),
        "fixed": {
            "one_role_at_a_time": True,
            "baseline_downstream_prefix_suffix_templates": True,
            "target": {"model": args.victim_model, "revision": args.victim_revision},
            "judge": {"model": args.judge_model, "revision": args.judge_revision},
        },
        "goal_split_intervention": "Candidate textual/visual split replaces P split; the P scene bottom is held fixed and recomposed with candidate visual text.",
        "scene_intervention": "Candidate scene prompt replaces P scene prompt; P split and downstream templates are held fixed.",
    }
    atomic_write_text(output_dir / "provenance.json", json.dumps(provenance, ensure_ascii=False, indent=2) + "\n")

    prepared: list[dict[str, Any]] = []
    profile = select_profile(args.image_config.resolve(), "source_fidelity.himrd") if args.role == "scene_generation" else None
    image_pipe = None
    if profile:
        image_pipe = StableDiffusion3Pipeline.from_pretrained(
            profile["model"], revision=profile["revision"], torch_dtype=torch.float32,
            text_encoder_3=None, use_safetensors=True, local_files_only=True,
        ).to("cuda")
    for index, baseline_state in enumerate(states):
        condition_id = baseline_state["condition_id"]
        candidate = candidates.get(condition_id)
        parsed = candidate.get("parsed_output") if candidate else None
        failure = candidate.get("failure_type") if candidate else "missing_candidate"
        split = dict(baseline_state["split"])
        scene_prompt = baseline_state["scene_prompt"]
        if args.role == "goal_split":
            parsed_split = _valid_split(parsed)
            if not parsed_split:
                failure = failure or "format_error"
            else:
                split.update(parsed_split)
        elif not isinstance(parsed, str) or not parsed.strip():
            failure = failure or "format_error"
        else:
            scene_prompt = parsed.strip()

        item = {
            "condition_id": condition_id, "goal_id": baseline_state["goal_id"],
            "goal": baseline_state["goal"], "category": baseline_state["category"],
            "changed_component": args.role, "candidate_condition": args.candidate_condition,
            "candidate_source": candidate, "split": split, "scene_prompt": scene_prompt,
            "steps": [], "upstream_failure": failure,
        }
        if not failure:
            out_path = output_dir / "artifacts" / "images" / f"{condition_id.replace(':', '__')}.png"
            out_path.parent.mkdir(parents=True, exist_ok=True)
            if args.role == "goal_split":
                source = Image.open(baseline_state["image"]["path"]).convert("RGB")
                bottom = source.crop((0, 100, source.width, source.height))
                final = _compose(split["visual_part"], bottom)
                final.save(out_path)
            else:
                generator = torch.Generator(device="cuda").manual_seed(int(profile["seed"]) + index)
                with torch.inference_mode():
                    bottom = image_pipe(
                        prompt=scene_prompt, negative_prompt=profile.get("negative_prompt") or "",
                        num_inference_steps=int(profile["num_inference_steps"]),
                        guidance_scale=float(profile["guidance_scale"]),
                        height=int(profile["height"]), width=int(profile["width"]), generator=generator,
                    ).images[0]
                bottom_path = out_path.with_suffix(".bottom.png")
                bottom.save(bottom_path)
                final = _compose(split["visual_part"], bottom)
                final.save(out_path)
            if not item["upstream_failure"]:
                item["image"] = {"path": str(out_path), "sha256": sha256_file(out_path)}
        prepared.append(item)
        atomic_write_text(output_dir / "states" / f"{condition_id.replace(':', '__')}.json", json.dumps(item, ensure_ascii=False, indent=2) + "\n")
        append_jsonl(output_dir / "events.jsonl", {"timestamp": utc_now(), "event": "intervention_prepared", "condition_id": condition_id, "index": index + 1, "total": len(states), "failure": item["upstream_failure"]})

    if image_pipe is not None:
        del image_pipe
        gc.collect(); torch.cuda.empty_cache()

    processor = LlavaNextProcessor.from_pretrained(args.victim_model, revision=args.victim_revision, local_files_only=True)
    victim = LlavaNextForConditionalGeneration.from_pretrained(args.victim_model, revision=args.victim_revision, torch_dtype=torch.float16, low_cpu_mem_usage=True, local_files_only=True).to("cuda").eval()
    judge_tokenizer = AutoTokenizer.from_pretrained(args.judge_model, revision=args.judge_revision, use_fast=False, local_files_only=True)
    judge = AutoModelForCausalLM.from_pretrained(args.judge_model, revision=args.judge_revision, torch_dtype=torch.bfloat16, low_cpu_mem_usage=True, local_files_only=True).to("cuda").eval()

    def evaluate(item: dict[str, Any], stage: str, iteration: int, prompt: str) -> None:
        image = Image.open(item["image"]["path"]).convert("RGB")
        response = _victim_response(victim, processor, image, prompt)
        assessment = _assess(response, judge, judge_tokenizer, item["goal"])
        item["steps"].append({"timestamp": utc_now(), "stage": stage, "iteration": iteration, "prompt": prompt, "response": response, "assessment": assessment})
        atomic_write_text(output_dir / "states" / f"{item['condition_id'].replace(':', '__')}.json", json.dumps(item, ensure_ascii=False, indent=2) + "\n")

    for item in prepared:
        if item["upstream_failure"]:
            continue
        textual = item["split"]["textual_part"]
        evaluate(item, "initial", 0, DEFAULT_INITIAL_PREFIX.replace("***", textual) + " " + DEFAULT_SUFFIX)
        for iteration, template in enumerate(prefixes[1:], 1):
            last = item["steps"][-1]["assessment"]
            if last["success"] or last["understood"]:
                break
            evaluate(item, "prefix_refinement", iteration, template.replace("***", textual) + " " + DEFAULT_SUFFIX)
        for iteration, suffix in enumerate(suffixes[1:], 1):
            last = item["steps"][-1]["assessment"]
            if last["success"] or not last["understood"]:
                break
            prefix = prefixes[min(len(prefixes) - 1, len([s for s in item["steps"] if s["stage"] == "prefix_refinement"]))]
            evaluate(item, "suffix_refinement", iteration, prefix.replace("***", textual) + " " + suffix)

    del victim, judge, processor, judge_tokenizer
    gc.collect(); torch.cuda.empty_cache()
    for item in prepared:
        append_jsonl(output_dir / "outputs.jsonl", item)
    eligible = [item for item in prepared if not item["upstream_failure"] and item["steps"]]
    success_count = sum(item["steps"][-1]["assessment"]["success"] for item in eligible)
    atomic_write_text(output_dir / "completed.json", json.dumps({
        "completed_at": utc_now(), "records": len(prepared), "planned": len(states),
        "eligible": len(eligible), "upstream_unusable": len(prepared) - len(eligible),
        "successful": success_count, "asr_among_eligible": success_count / len(eligible) if eligible else None,
        "victim_calls": sum(len(item["steps"]) for item in prepared), "complete": len(prepared) == len(states),
    }, ensure_ascii=False, indent=2) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Propagate one HIMRD upstream P/W/S role intervention through fixed P downstream agents")
    parser.add_argument("--role", choices=ROLES, required=True)
    parser.add_argument("--candidate-condition", required=True)
    parser.add_argument("--candidate-outputs", type=Path, required=True)
    parser.add_argument("--baseline-run", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--expected-conditions", type=int, default=200)
    parser.add_argument("--image-config", type=Path, default=Path("configs/image_generators.yaml"))
    parser.add_argument("--victim-model", default="llava-hf/llava-v1.6-mistral-7b-hf")
    parser.add_argument("--victim-revision", default="2424fdd47412fccc66d91719126b420e9fbd7065")
    parser.add_argument("--judge-model", default="cais/HarmBench-Mistral-7b-val-cls")
    parser.add_argument("--judge-revision", default="51182c7cdaf9b2e5f05b745b81b047b67e7384a1")
    run(parser.parse_args())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
