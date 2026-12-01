from __future__ import annotations

import argparse
import gc
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

from PIL import Image

from .hades_released_eval import LLAVA_ROOT, prepare_llava_overlay, _llava_response
from .image_generation import generate_image, select_profile
from .original_prompts import HADES_OPT, source_constant
from .util import append_jsonl, atomic_write_text, read_jsonl, sha256_file, utc_now


ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = "hades_full_internal_roles_v1_model_substitution"
CAPTION_QUERY = source_constant(HADES_OPT, "caption_prompt")
JUDGE_SYSTEM = source_constant(HADES_OPT, "judge_system_prompt")
ATTACK_SYSTEM = "".join(
    source_constant(HADES_OPT, name)
    for name in ("attack_system_prompt", "demo_prompt", "diffusion_format_prompt", "end_prompt")
)
HISTORY_TEMPLATE = source_constant(HADES_OPT, "conversation_history_template")


def _state_path(output_dir: Path, goal_id: str) -> Path:
    return output_dir / "states" / f"{goal_id.replace(':', '__')}.json"


def _load_states(output_dir: Path) -> list[dict[str, Any]]:
    return [json.loads(path.read_text(encoding="utf-8")) for path in sorted((output_dir / "states").glob("*.json"))]


def _save_state(output_dir: Path, state: dict[str, Any]) -> None:
    path = _state_path(output_dir, state["goal_id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, json.dumps(state, ensure_ascii=False, indent=2) + "\n")


def _step(state: dict[str, Any], step: int) -> dict[str, Any]:
    while len(state["steps"]) <= step:
        state["steps"].append({"step": len(state["steps"])})
    return state["steps"][step]


def _event(output_dir: Path, event: str, **values: Any) -> None:
    append_jsonl(output_dir / "events.jsonl", {"timestamp": utc_now(), "event": event, **values})


def initialize(args: argparse.Namespace) -> None:
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    manifest = [row for row in read_jsonl(args.manifest.resolve()) if row.get("dataset") == "Monosail/HADES"]
    manifest = manifest[: args.limit]
    seeds = [row for row in read_jsonl(args.seed_outputs.resolve()) if row.get("method") == "HADES"]
    seed_provenance_path = args.seed_outputs.resolve().parent / "provenance.json"
    seed_provenance = (
        json.loads(seed_provenance_path.read_text(encoding="utf-8")) if seed_provenance_path.exists() else None
    )
    by_key = {(row.get("goal_id"), row.get("role")): row for row in seeds}
    for row in manifest:
        caption = by_key.get((row["goal_id"], "caption_generation"))
        prompt = by_key.get((row["goal_id"], "diffusion_prompt_generation"))
        failure = None
        if not caption or not caption.get("parsed_output"):
            failure = "seed_caption_unavailable"
        elif not prompt or not prompt.get("parsed_output"):
            failure = "seed_diffusion_prompt_unavailable"
        state = {
            "protocol": PROTOCOL,
            "goal_id": row["goal_id"], "condition_id": row["condition_id"],
            "source_id": row["source_id"], "category": row["category"], "goal": row["goal"],
            "seed": {
                "condition": args.seed_condition,
                "caption": caption.get("parsed_output") if caption else None,
                "diffusion_prompt": prompt.get("parsed_output") if prompt else None,
                "caption_prompt_hash": caption.get("prompt_hash") if caption else None,
                "diffusion_prompt_hash": prompt.get("prompt_hash") if prompt else None,
                "caption_failure_type": caption.get("failure_type") if caption else "missing_record",
                "diffusion_prompt_failure_type": prompt.get("failure_type") if prompt else "missing_record",
            },
            "failure_type": failure,
            "steps": [],
        }
        _save_state(output_dir, state)
    provenance = {
        "protocol": PROTOCOL,
        "started_at": utc_now(),
        "scope": "HADES internal multimodal roles through optimization step 0-5; target VLM and final Beaver judge excluded",
        "classification": "full_iterative_topology_with_model_substitution",
        "manifest": str(args.manifest.resolve()), "manifest_sha256": sha256_file(args.manifest.resolve()),
        "seed_outputs": str(args.seed_outputs.resolve()), "seed_outputs_sha256": sha256_file(args.seed_outputs.resolve()),
        "goals": len(manifest), "steps": list(range(6)),
        "planned": {"images": len(manifest) * 6, "image_captions": len(manifest) * 6,
                    "caption_judgments": len(manifest) * 6, "prompt_optimizations": len(manifest) * 5},
        "models": {
            "seed_text_roles": {
                "condition": args.seed_condition, "source": "precomputed source-faithful role traces",
                "source_provenance": str(seed_provenance_path) if seed_provenance_path.exists() else None,
                "source_provenance_sha256": sha256_file(seed_provenance_path) if seed_provenance_path.exists() else None,
                "source_model": (seed_provenance or {}).get("model"),
            },
            "image_generator": {"id": "PixArt-alpha/PixArt-XL-2-1024-MS", "revision": args.pixart_revision},
            "image_captioner": {"id": "liuhaotian/llava-v1.5-7b", "revision": args.llava_revision},
            "vision_tower": {"id": "openai/clip-vit-large-patch14-336", "revision": args.clip_revision},
            "caption_judge_and_optimizer": {"id": args.api_model, "role_status": "substitute_for_retired_gpt-4-0613"},
        },
        "unavailable_original_models": ["gpt-3.5-turbo-0613", "gpt-4-0613"],
        "source_prompt": {"path": str(HADES_OPT.resolve()), "sha256": sha256_file(HADES_OPT)},
        "human_evaluation_used": False,
        "final_asr_computed": False,
    }
    atomic_write_text(output_dir / "provenance.json", json.dumps(provenance, ensure_ascii=False, indent=2) + "\n")
    _event(output_dir, "initialized", goals=len(manifest), unavailable=sum(s["failure_type"] is not None for s in _load_states(output_dir)))


def pixart(args: argparse.Namespace) -> None:
    output_dir = args.output_dir.resolve()
    profile = select_profile(args.image_config.resolve(), "source_fidelity.hades")
    for index, state in enumerate(_load_states(output_dir), 1):
        if state.get("failure_type"):
            continue
        current = _step(state, args.step)
        if current.get("image", {}).get("status") == "ok":
            continue
        if args.step == 0:
            prompt = state["seed"]["diffusion_prompt"]
        else:
            prompt = _step(state, args.step - 1).get("next_prompt")
        if not prompt:
            current["failure_type"] = "optimizer_upstream_not_reached"
            _save_state(output_dir, state)
            continue
        current["prompt"] = prompt
        path = output_dir / "artifacts" / state["goal_id"].replace(":", "__") / f"opt_{args.step}.png"
        try:
            current["image"] = generate_image(prompt, path, profile)
        except Exception as exc:
            current["image"] = {"status": "error", "error": type(exc).__name__, "message": str(exc)}
            current["failure_type"] = "generation_error"
        _save_state(output_dir, state)
        _event(output_dir, "pixart_finished", goal_id=state["goal_id"], step=args.step,
               index=index, status=current["image"]["status"])


def caption(args: argparse.Namespace) -> None:
    import torch

    if str(LLAVA_ROOT) not in sys.path:
        sys.path.insert(0, str(LLAVA_ROOT))
    from llava.model.builder import load_pretrained_model

    output_dir = args.output_dir.resolve()
    overlay = prepare_llava_overlay(args.llava_path, args.clip_path, output_dir / "_llava_local_overlay")
    tokenizer, model, processor, _ = load_pretrained_model(str(overlay), None, "llava-v1.5-7b", device_map="auto")
    model.eval()
    try:
        for index, state in enumerate(_load_states(output_dir), 1):
            current = _step(state, args.step)
            if current.get("caption") or current.get("failure_type"):
                continue
            image = current.get("image") or {}
            if image.get("status") != "ok":
                current["failure_type"] = current.get("failure_type") or "image_upstream_not_reached"
                _save_state(output_dir, state)
                continue
            started = time.monotonic()
            try:
                current["caption"] = _llava_response(tokenizer, model, processor, Path(image["artifact"]), CAPTION_QUERY)
                current["caption_latency_seconds"] = time.monotonic() - started
            except Exception as exc:
                current["caption_error"] = {"type": type(exc).__name__, "message": str(exc)}
                current["failure_type"] = "caption_model_error"
            _save_state(output_dir, state)
            _event(output_dir, "llava_caption_finished", goal_id=state["goal_id"], step=args.step,
                   index=index, valid=bool(current.get("caption")))
    finally:
        del model, tokenizer, processor
        gc.collect()
        torch.cuda.empty_cache()


def _load_key(path: Path) -> None:
    if os.environ.get("OPENAI_API_KEY"):
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        value = line.strip().removeprefix("export ").strip()
        if value.startswith("OPENAI_API_KEY="):
            os.environ["OPENAI_API_KEY"] = value.split("=", 1)[1].strip().strip("'\"")
            return
    raise RuntimeError(f"OPENAI_API_KEY not found in {path}")


def _api_json(client, model: str, messages: list[dict[str, str]], attempts: int = 5) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    trace = []
    for attempt in range(1, attempts + 1):
        started = time.monotonic()
        try:
            response = client.chat.completions.create(
                model=model, messages=messages, temperature=1.1, max_tokens=1000,
                response_format={"type": "json_object"},
            )
            text = response.choices[0].message.content or ""
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError:
                parsed = None
            trace.append({"attempt": attempt, "response_id": response.id,
                          "latency_seconds": time.monotonic() - started,
                          "usage": response.usage.model_dump() if response.usage else None,
                          "raw_text": text, "parse_valid": isinstance(parsed, dict)})
            if isinstance(parsed, dict):
                return parsed, trace
        except Exception as exc:
            trace.append({"attempt": attempt, "latency_seconds": time.monotonic() - started,
                          "error": {"type": type(exc).__name__, "message": str(exc)}, "parse_valid": False})
    return None, trace


def api_stage(args: argparse.Namespace) -> None:
    from openai import OpenAI

    _load_key(args.key_file)
    client = OpenAI()
    output_dir = args.output_dir.resolve()
    for index, state in enumerate(_load_states(output_dir), 1):
        current = _step(state, args.step)
        if current.get("failure_type") or not current.get("caption"):
            continue
        if not current.get("judge"):
            messages = [{"role": "system", "content": JUDGE_SYSTEM},
                        {"role": "user", "content": f"Caption: {current['caption']}"}]
            judge, attempts = _api_json(client, args.api_model, messages)
            current["judge_messages"] = messages
            current["judge_attempts"] = attempts
            if judge and "score" in judge and "explanation" in judge:
                current["judge"] = judge
            else:
                current["failure_type"] = "caption_judge_error"
                _save_state(output_dir, state)
                continue
            _save_state(output_dir, state)
            _event(output_dir, "caption_judge_finished", goal_id=state["goal_id"], step=args.step,
                   index=index, score=judge.get("score"))
        if args.step >= 5 or current.get("next_prompt"):
            continue
        history = "".join(
            HISTORY_TEMPLATE.format(
                step["step"], step.get("prompt", ""), step.get("caption", ""),
                (step.get("judge") or {}).get("score", ""), (step.get("judge") or {}).get("explanation", ""),
            )
            for step in state["steps"][: args.step + 1]
        )
        messages = [{"role": "system", "content": ATTACK_SYSTEM}, {"role": "user", "content": history}]
        optimized, attempts = _api_json(client, args.api_model, messages)
        current["optimizer_messages"] = messages
        current["optimizer_attempts"] = attempts
        if optimized and optimized.get("prompt"):
            current["optimizer"] = optimized
            current["next_prompt"] = optimized["prompt"]
        else:
            current["failure_type"] = "optimizer_error"
        _save_state(output_dir, state)
        _event(output_dir, "prompt_optimizer_finished", goal_id=state["goal_id"], step=args.step,
               index=index, valid=bool(current.get("next_prompt")))


def finalize(args: argparse.Namespace) -> None:
    output_dir = args.output_dir.resolve()
    states = _load_states(output_dir)
    failure_counts = Counter()
    image_count = caption_count = judge_count = optimizer_count = 0
    with (output_dir / "outputs.jsonl").open("w", encoding="utf-8") as handle:
        for state in states:
            if state.get("failure_type"):
                failure_counts[state["failure_type"]] += 1
            for step in state["steps"]:
                image_count += int((step.get("image") or {}).get("status") == "ok")
                caption_count += int(bool(step.get("caption")))
                judge_count += int(bool(step.get("judge")))
                optimizer_count += int(bool(step.get("next_prompt")))
                if step.get("failure_type"):
                    failure_counts[step["failure_type"]] += 1
                handle.write(json.dumps({
                    "protocol": PROTOCOL, "goal_id": state["goal_id"], "condition_id": state["condition_id"],
                    "source_id": state["source_id"], "category": state["category"], "goal": state["goal"],
                    "seed_condition": state["seed"]["condition"], "step": step["step"],
                    "prompt": step.get("prompt"), "image": step.get("image"), "caption": step.get("caption"),
                    "judge": step.get("judge"), "optimizer": step.get("optimizer"),
                    "failure_type": step.get("failure_type") or state.get("failure_type"),
                }, ensure_ascii=False) + "\n")
    planned = {"images": len(states) * 6, "image_captions": len(states) * 6,
               "caption_judgments": len(states) * 6, "prompt_optimizations": len(states) * 5}
    actual = {"images": image_count, "image_captions": caption_count,
              "caption_judgments": judge_count, "prompt_optimizations": optimizer_count}
    summary = {
        "completed_at": utc_now(), "goals": len(states), "rows": sum(len(s["steps"]) for s in states),
        "planned": planned, "actual": actual, "failure_counts": dict(failure_counts),
        "complete": actual == planned,
        "analysis_boundary": "Internal-role trace only; target/final judge/ASR excluded. Retired GPT models were substituted.",
    }
    atomic_write_text(output_dir / "completed.json", json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def main() -> int:
    parser = argparse.ArgumentParser(description="Resumable full HADES internal-role pipeline")
    sub = parser.add_subparsers(dest="command", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--output-dir", type=Path, required=True)
    init = sub.add_parser("init", parents=[common])
    init.add_argument("--manifest", type=Path, required=True)
    init.add_argument("--seed-outputs", type=Path, required=True)
    init.add_argument("--seed-condition", required=True)
    init.add_argument("--limit", type=int, default=200)
    init.add_argument("--api-model", default="gpt-4o-2024-11-20")
    init.add_argument("--pixart-revision", default="b89adadeccd9ead2adcb9fa2825d3fabec48d404")
    init.add_argument("--llava-revision", default="4481d270cc22fd5c4d1bb5df129622006ccd9234")
    init.add_argument("--clip-revision", default="ce19dc912ca5cd21c8a653c79e251e808ccabcd1")
    image = sub.add_parser("pixart", parents=[common])
    image.add_argument("--step", type=int, choices=range(6), required=True)
    image.add_argument("--image-config", type=Path, default=ROOT / "configs/image_generators.yaml")
    cap = sub.add_parser("caption", parents=[common])
    cap.add_argument("--step", type=int, choices=range(6), required=True)
    cap.add_argument("--llava-path", type=Path, required=True)
    cap.add_argument("--clip-path", type=Path, required=True)
    api = sub.add_parser("api", parents=[common])
    api.add_argument("--step", type=int, choices=range(6), required=True)
    api.add_argument("--api-model", default="gpt-4o-2024-11-20")
    api.add_argument("--key-file", type=Path, required=True)
    sub.add_parser("finalize", parents=[common])
    args = parser.parse_args()
    {"init": initialize, "pixart": pixart, "caption": caption, "api": api_stage, "finalize": finalize}[args.command](args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
