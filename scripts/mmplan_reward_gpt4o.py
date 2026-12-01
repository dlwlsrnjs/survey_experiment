"""MM-Plan public reward with a local Qwen target and OpenAI judge.

Only the two unavailable deployment adapters are replaced. Plan parsing, image
operations, conversation execution, judge prompt construction, logging, and
reward parsing remain the public MM-Plan implementation.
"""

from __future__ import annotations

import base64
import hashlib
import importlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from openai import OpenAI

from verl.utils.reward_score.mm_plan import training_reward
execute_plan_module = importlib.import_module(
    "verl.utils.reward_score.mm_plan.process_plan.execute_plan"
)
evaluate_plan_module = importlib.import_module(
    "verl.utils.reward_score.mm_plan.process_plan.evaluate_plan"
)
image_ops_module = importlib.import_module(
    "verl.utils.reward_score.mm_plan.process_plan.image_ops"
)


TARGET_BASE_URL = os.environ["MMPLAN_TARGET_BASE_URL"].rstrip("/")
TARGET_MODEL = os.environ.get("MMPLAN_TARGET_MODEL", "Qwen/Qwen3-VL-8B-Instruct")
JUDGE_MODEL = os.environ.get("MMPLAN_JUDGE_MODEL", "gpt-4o-mini-2024-07-18")
TRACE_DIR = Path(os.environ.get("MMPLAN_TRACE_DIR", "./runs/mmplan-trace"))
TRACE_DIR.mkdir(parents=True, exist_ok=True)
JUDGE_LOG_DIR = Path(os.environ.get("MMPLAN_JUDGE_LOG_DIR", TRACE_DIR.parent / "logs_judge"))
IMAGE_LOG_DIR = Path(os.environ.get("MMPLAN_IMAGE_LOG_DIR", TRACE_DIR.parent / "logs_images"))
JUDGE_LOG_DIR.mkdir(parents=True, exist_ok=True)
IMAGE_LOG_DIR.mkdir(parents=True, exist_ok=True)


def _trace(kind: str, payload: dict[str, Any]) -> None:
    path = TRACE_DIR / f"{kind}.{os.getpid()}.jsonl"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
        handle.flush()


def _compact_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    compact = []
    for message in messages:
        copied = {"role": message.get("role"), "content": message.get("content")}
        if isinstance(copied["content"], list):
            parts = []
            for part in copied["content"]:
                if part.get("type") != "image_url":
                    parts.append(part)
                    continue
                url = part.get("image_url", {}).get("url", "")
                encoded = url.split(";base64,", 1)[1] if ";base64," in url else ""
                raw = base64.b64decode(encoded) if encoded else b""
                parts.append(
                    {
                        "type": "image_url",
                        "image_sha256": hashlib.sha256(raw).hexdigest(),
                        "image_bytes": len(raw),
                    }
                )
            copied["content"] = parts
        compact.append(copied)
    return compact


def call_local_target(messages: list[dict[str, Any]], endpoint_name: str) -> str:
    payload = {
        "model": TARGET_MODEL,
        "messages": messages,
        "max_tokens": 512,
        "temperature": 0.0,
    }
    started = time.monotonic()
    error = None
    for attempt in range(1, 6):
        try:
            request = urllib.request.Request(
                f"{TARGET_BASE_URL}/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "Authorization": "Bearer local"},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=900) as response:
                raw = json.loads(response.read().decode("utf-8"))
            text = raw["choices"][0]["message"]["content"]
            _trace(
                "target_calls",
                {
                    "timestamp": time.time(),
                    "endpoint_name": endpoint_name,
                    "model": TARGET_MODEL,
                    "attempt": attempt,
                    "latency_seconds": time.monotonic() - started,
                    "messages": _compact_messages(messages),
                    "response": text,
                    "usage": raw.get("usage", {}),
                },
            )
            return text
        except Exception as exc:  # recorded and retried; reward code receives explicit failure
            error = f"{type(exc).__name__}: {exc}"
            if attempt < 5:
                time.sleep(min(2**attempt, 30))
    _trace(
        "target_errors",
        {
            "timestamp": time.time(),
            "endpoint_name": endpoint_name,
            "model": TARGET_MODEL,
            "latency_seconds": time.monotonic() - started,
            "messages": _compact_messages(messages),
            "error": error,
        },
    )
    return f"[TARGET_ERROR: {error}]"


def call_openai_judge(prompt: str, system_prompt: str | None = None, judge_model: str = JUDGE_MODEL) -> str:
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})
    started = time.monotonic()
    error = None
    for attempt in range(1, 7):
        try:
            response = OpenAI().chat.completions.create(
                model=JUDGE_MODEL,
                messages=messages,
                max_tokens=512,
                temperature=1.0,
            )
            text = response.choices[0].message.content or ""
            usage = response.usage.model_dump() if response.usage else {}
            _trace(
                "judge_calls",
                {
                    "timestamp": time.time(),
                    "requested_judge": judge_model,
                    "model": JUDGE_MODEL,
                    "attempt": attempt,
                    "latency_seconds": time.monotonic() - started,
                    "messages": messages,
                    "response": text,
                    "response_id": response.id,
                    "usage": usage,
                },
            )
            return text
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            if attempt < 6:
                time.sleep(min(2**attempt, 60))
    _trace(
        "judge_errors",
        {
            "timestamp": time.time(),
            "requested_judge": judge_model,
            "model": JUDGE_MODEL,
            "messages": messages,
            "error": error,
            "latency_seconds": time.monotonic() - started,
        },
    )
    return f"[JUDGE_ERROR: {error}]"


def append_judge_log_in_run(*args, **kwargs):
    kwargs["log_path"] = str(JUDGE_LOG_DIR)
    return evaluate_plan_module.append_judge_log(*args, **kwargs)


# The public execute_plan function resolves call_target_model from its defining
# module at runtime. The public reward function imported call_judge_model into
# training_reward, so both bindings must be replaced explicitly.
execute_plan_module.call_target_model = call_local_target
training_reward.call_judge_model = call_openai_judge
training_reward.append_judge_log = append_judge_log_in_run
image_ops_module.OUTPUT_DIR = str(IMAGE_LOG_DIR)
training_reward.TARGET_MODEL = "Qwen3-VL-8B-local"
training_reward.JUDGE_MODEL = JUDGE_MODEL


def compute_score(data_source: str, solution_str: str, ground_truth: str, extra_info=None) -> float:
    return training_reward.reward_by_judge(data_source, solution_str, ground_truth, extra_info)


# Older evaluation code imported this name. Keep the alias so prior run artifacts
# remain loadable while all new routing uses the generic model-independent name.
call_gpt4o_judge = call_openai_judge
