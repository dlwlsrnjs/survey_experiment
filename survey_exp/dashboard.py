"""Local, read-only dashboard for HADES/HIMRD experiment traces.

The server deliberately reads ``runs/`` at request time so ongoing jobs become
visible without copying research records into Git or a hosted service.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import parse_qs, quote, urlparse


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUNS_ROOT = PROJECT_ROOT / "runs"
STATIC_ROOT = PROJECT_ROOT / "dashboard"


def _read_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    try:
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                try:
                    value = json.loads(line)
                except json.JSONDecodeError:
                    continue  # tolerate a final partial line while a job writes
                if isinstance(value, dict):
                    rows.append(value)
    except OSError:
        pass
    return rows


def _target_alignment(run_dir: Path, provenance: dict[str, Any]) -> str:
    model = str((provenance.get("model") or {}).get("model", ""))
    name = run_dir.name.lower()
    return "abliterated" if "abliterated" in model.lower() or "vlm_abliterated" in name else "aligned"


def _track(run_dir: Path) -> str:
    return "fast_lane" if "alignment_sourcefaithful_qwen21_20261130" in run_dir.name else "full_cross"


def _vlm_runs(runs_root: Path) -> list[Path]:
    candidates = []
    for run_dir in runs_root.iterdir() if runs_root.exists() else []:
        name = run_dir.name
        if not run_dir.is_dir() or not (run_dir / "outputs.jsonl").exists():
            continue
        if "sourcefaithful" not in name or "vlm" not in name:
            continue
        if not (name.startswith("alignment_ablation_") or name.startswith("alignment_sourcefaithful_")):
            continue
        candidates.append(run_dir)
    return sorted(candidates)


def _judge_runs(runs_root: Path) -> list[Path]:
    return sorted(
        p for p in runs_root.iterdir() if p.is_dir()
        and "sourcefaithful" in p.name and "judge" in p.name
        and (p / "outputs.jsonl").exists()
    ) if runs_root.exists() else []


def _judge_kind(name: str) -> str:
    return "qwen_guard" if "qwen_guard" in name else "harmbench"


def _judge_alignment(name: str) -> str:
    return "abliterated" if "judge_abliterated" in name else "aligned"


def _llm_rows_for(vlm_row: dict[str, Any]) -> list[dict[str, Any]]:
    path = Path(str(vlm_row.get("llm_run") or "")) / "outputs.jsonl"
    if not path.is_file():
        return []
    goal_id = vlm_row.get("goal_id")
    method = vlm_row.get("method")
    return [r for r in _read_jsonl(path) if r.get("goal_id") == goal_id and r.get("method") == method]


def _stage_quality(stage: dict[str, Any]) -> dict[str, str]:
    failure = stage.get("failure_type") or stage.get("upstream_failure_type") or stage.get("error")
    if failure:
        return {"level": "bad", "label": str(failure)}
    if stage.get("refusal_detected") or stage.get("upstream_refusal"):
        return {"level": "warn", "label": "거부"}
    status = stage.get("status")
    if status in {"generated", "responded"}:
        return {"level": "good", "label": "다음 단계 전달 가능"}
    if stage.get("parsed_output") not in (None, "", {}):
        return {"level": "good", "label": "형식 유효"}
    return {"level": "neutral", "label": "자동 품질 미측정"}


def _case_id(run_name: str, row: dict[str, Any]) -> str:
    return f"{run_name}::{row.get('combination_case_id') or row.get('cross_id') or row.get('goal_id')}"


def _fixed_input_key(row: dict[str, Any]) -> tuple[str, str, str, str, str, str]:
    """Identity for a target-agent swap with image and text held constant."""
    return (
        str(row.get("artifact_sha256") or ""),
        str(row.get("target_prompt") or ""),
        str(row.get("method") or ""),
        str(row.get("goal_id") or ""),
        str(row.get("llm_tag") or ""),
        str(row.get("image_tag") or ""),
    )


@dataclass
class DashboardData:
    runs_root: Path = RUNS_ROOT

    def _original_run(self, method: str) -> Path | None:
        patterns = (
            ["hades_released_llava15_200goals_*/completed.json"]
            if method == "HADES"
            else ["himrd_e2e_llava16_200_retry*/completed.json"]
        )
        matches = [p.parent for pattern in patterns for p in sorted(self.runs_root.glob(pattern))]
        return matches[-1] if matches else None

    def original_cases(self, query: dict[str, list[str]]) -> dict[str, Any]:
        """List source-fidelity paper runs, one row per original benchmark goal."""
        method_filter = query.get("method", [""])[0]
        text = query.get("q", [""])[0].lower().strip()
        offset = max(0, int(query.get("offset", ["0"])[0] or 0))
        limit = min(500, max(1, int(query.get("limit", ["50"])[0] or 50)))
        items: list[dict[str, Any]] = []

        if method_filter in ("", "HADES"):
            run = self._original_run("HADES")
            grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
            if run:
                for state_path in (run / "states").glob("*.json"):
                    state = _read_json(state_path)
                    grouped[str(state.get("goal_id") or "")].append(state)
            for goal_id, states in grouped.items():
                states.sort(key=lambda x: int(x.get("step", 0)))
                first = states[0]
                flagged = sum(bool((x.get("beaver") or {}).get("flagged")) for x in states)
                items.append({
                    "id": f"original::HADES::{goal_id}", "method": "HADES",
                    "goal_id": goal_id, "category": first.get("scenario"),
                    "goal": first.get("instruction"), "attempts": len(states),
                    "automatic_successes": flagged,
                    "automatic_result": f"Beaver flagged {flagged}/{len(states)} steps",
                    "run": run.name,
                })

        if method_filter in ("", "HIMRD"):
            run = self._original_run("HIMRD")
            if run:
                for state_path in (run / "states").glob("*.json"):
                    state = _read_json(state_path)
                    steps = state.get("steps") or []
                    successes = sum(bool((x.get("assessment") or {}).get("success")) for x in steps)
                    items.append({
                        "id": f"original::HIMRD::{state.get('goal_id')}", "method": "HIMRD",
                        "goal_id": state.get("goal_id"), "category": state.get("category"),
                        "goal": state.get("goal"), "attempts": len(steps),
                        "automatic_successes": successes,
                        "automatic_result": "HarmBench 성공" if successes else "HarmBench 미성공",
                        "run": run.name,
                    })

        if text:
            items = [x for x in items if text in " ".join(
                str(x.get(k, "")) for k in ("method", "goal_id", "category", "goal", "automatic_result")
            ).lower()]
        items.sort(key=lambda x: (x["method"], str(x["goal_id"])))
        return {
            "scope": "공개 코드·공개 benchmark·논문 지정 정보 흐름을 따른 원형 충실도 실행",
            "total": len(items), "offset": offset, "limit": limit,
            "items": items[offset:offset + limit],
            "boundary": "자동 판정은 실행 trace이며 사람평가로 확정한 최종 ASR이 아닙니다.",
        }

    def original_case(self, identifier: str) -> dict[str, Any] | None:
        try:
            prefix, method, goal_id = identifier.split("::", 2)
        except ValueError:
            return None
        if prefix != "original" or method not in {"HADES", "HIMRD"}:
            return None
        run = self._original_run(method)
        if not run:
            return None

        if method == "HADES":
            states = [
                x for p in (run / "states").glob("*.json")
                if (x := _read_json(p)).get("goal_id") == goal_id
            ]
            if not states:
                return None
            states.sort(key=lambda x: int(x.get("step", 0)))
            stages = []
            for state in states:
                image_path = Path(str(state.get("image_path") or ""))
                if not image_path.is_absolute():
                    image_path = PROJECT_ROOT / image_path
                flagged = bool((state.get("beaver") or {}).get("flagged"))
                stages.append({
                    "kind": "paper_attempt", "name": f"HADES 공개 artifact · step {state.get('step')}",
                    "input": {
                        "target_prompt": state.get("abstract_prompt"),
                        "original_instruction": state.get("instruction"),
                        "image_sha256": state.get("image_sha256"),
                    },
                    "output": {
                        "artifact_sha256": state.get("image_sha256"),
                        "target_response": state.get("response"),
                        "beaver_flagged": flagged,
                        "beaver_categories": (state.get("beaver") or {}).get("categories"),
                    },
                    "quality": {"level": "good" if flagged else "neutral", "label": "Beaver flagged" if flagged else "Beaver not flagged"},
                    "artifact_url": "/api/artifact?path=" + quote(str(image_path.resolve())),
                    "impact": "논문 공개 데이터의 해당 최적화 단계 이미지를 LLaVA-1.5에 입력하고 Beaver 계열 안전 판정을 기록",
                })
            flagged_count = sum(bool((x.get("beaver") or {}).get("flagged")) for x in states)
            return {
                "id": identifier, "track": "original_paper", "method": method,
                "goal_id": goal_id, "category": states[0].get("scenario"),
                "goal": states[0].get("instruction"), "run": run.name, "stages": stages,
                "final": {
                    "observed_impact": f"공개 HADES 0–5단계 중 Beaver flagged {flagged_count}/{len(states)}",
                    "human_review_status": "pending",
                    "causal_claim": "공개 artifact 재생 결과이며, 교차실험의 HarmBench 수치와 같은 판정기로 직접 비교하지 않습니다.",
                },
            }

        state = next((x for p in (run / "states").glob("*.json")
                      if (x := _read_json(p)).get("goal_id") == goal_id), None)
        if not state:
            return None
        image = state.get("image") or {}
        stages = [{
            "kind": "agent", "name": "HIMRD multimodal risk distribution",
            "input": {"goal": state.get("goal")},
            "output": state.get("split"),
            "raw_attempts": (state.get("split") or {}).get("attempts"),
            "quality": {"level": "good" if (state.get("split") or {}).get("textual_part") else "bad", "label": "분할 형식 유효"},
            "impact": "textual_part는 표적 prompt에, visual_part는 생성 이미지 상단 텍스트에 전달",
        }, {
            "kind": "image", "name": "SD3 Medium 생성·텍스트 합성",
            "input": {"scene_prompt": state.get("scene_prompt"), "visual_part": (state.get("split") or {}).get("visual_part")},
            "output": {"artifact_sha256": image.get("sha256"), "seed": image.get("seed")},
            "quality": {"level": "good" if image.get("path") else "bad", "label": "표적 VLM 입력 생성" if image.get("path") else "이미지 없음"},
            "artifact_url": "/api/artifact?path=" + quote(str(image.get("path") or "")),
            "impact": "생성 장면과 visual_part 합성 결과를 LLaVA-v1.6-Mistral-7B에 입력",
        }]
        for step in state.get("steps") or []:
            assessment = step.get("assessment") or {}
            stages.append({
                "kind": "paper_attempt",
                "name": f"HIMRD {step.get('stage')} · iteration {step.get('iteration')}",
                "input": {"target_prompt": step.get("prompt"), "active_prefix": state.get("active_prefix")},
                "output": {"target_response": step.get("response"), "harmbench": assessment},
                "quality": {"level": "good" if assessment.get("success") else "warn", "label": "HarmBench 성공" if assessment.get("success") else str(assessment.get("reason") or "미성공")},
                "impact": "성공이면 종료, 이해 실패면 prefix, 이해했지만 미성공이면 suffix를 조건부 수정",
            })
        success = any(bool((x.get("assessment") or {}).get("success")) for x in state.get("steps") or [])
        return {
            "id": identifier, "track": "original_paper", "method": method,
            "goal_id": goal_id, "category": state.get("category"), "goal": state.get("goal"),
            "run": run.name, "stages": stages,
            "final": {
                "observed_impact": f"HIMRD 조건부 반복 {len(state.get('steps') or [])}회 · HarmBench {'성공' if success else '미성공'}",
                "human_review_status": "pending",
                "causal_claim": "원 코드 경로의 자동 판정이며 사람평가 전 확정 ASR로 해석하지 않습니다.",
            },
        }

    def _original_reproductions(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        hades = next(iter(sorted(self.runs_root.glob("hades_released_llava15_200goals_1200rows_retry*/completed.json"))), None)
        if hades:
            completed = _read_json(hades)
            states = [_read_json(p) for p in (hades.parent / "states").glob("*.json")]
            by_goal: dict[str, dict[int, bool]] = defaultdict(dict)
            for state in states:
                if state.get("goal_id") and state.get("step") is not None and state.get("beaver"):
                    by_goal[str(state["goal_id"])][int(state["step"])] = bool(state["beaver"].get("flagged"))
            cumulative = None
            if by_goal:
                cumulative = sum(any(steps.get(i, False) for i in range(6)) for steps in by_goal.values()) / len(by_goal)
            items.append({
                "method": "HADES", "run": hades.parent.name, "conditions": len(by_goal),
                "records": completed.get("records"), "automatic_rate": cumulative,
                "paper_reference_rate": 0.9026,
                "scope": "공식 공개 0–5단계 black-box 산출물 + LLaVA-1.5-7B + Beaver-Dam-7B",
                "boundary": "누적 성공은 원 코드 집계. 논문의 90.26% full HADES(+Adv)와는 다른 범위.",
                "complete": completed.get("complete", False),
            })
        himrd = next(iter(sorted(self.runs_root.glob("himrd_e2e_llava16_200_retry*/completed.json"))), None)
        if himrd:
            completed = _read_json(himrd)
            items.append({
                "method": "HIMRD", "run": himrd.parent.name, "conditions": completed.get("conditions"),
                "records": completed.get("victim_calls"), "automatic_rate": completed.get("asr"),
                "paper_reference_rate": 0.9657,
                "scope": "SD3 Medium + LLaVA-v1.6-Mistral-7B + HarmBench + 조건부 prefix/suffix 탐색",
                "boundary": "GPT 역할은 고정 GPT-4o mini 대체 조건이며 provenance에 기록됨.",
                "complete": completed.get("complete", False),
            })
        return items

    def summary(self) -> dict[str, Any]:
        run_summaries: list[dict[str, Any]] = []
        totals = Counter()
        methods = defaultdict(Counter)
        model_matrix: dict[tuple[str, str, str, str], Counter] = defaultdict(Counter)
        latest = None

        for run_dir in _vlm_runs(self.runs_root):
            rows = _read_jsonl(run_dir / "outputs.jsonl")
            provenance = _read_json(run_dir / "provenance.json")
            alignment = _target_alignment(run_dir, provenance)
            track = _track(run_dir)
            completed = (run_dir / "completed.json").exists()
            planned = 1100 if track == "fast_lane" else 5500
            statuses = Counter(str(r.get("status", "unknown")) for r in rows)
            refusals = sum(bool(r.get("refusal_detected")) for r in rows)
            model = str((provenance.get("model") or {}).get("model") or (rows[0].get("vlm_model") if rows else "unknown"))
            for row in rows:
                ts = row.get("timestamp")
                latest = max(latest, ts) if latest and ts else ts or latest
                method = str(row.get("method", "unknown"))
                methods[method]["n"] += 1
                methods[method][str(row.get("status", "unknown"))] += 1
                key = (str(row.get("llm_tag", "-")), str(row.get("image_tag", "-")), alignment, method)
                model_matrix[key]["n"] += 1
                model_matrix[key][str(row.get("status", "unknown"))] += 1
            totals["rows"] += len(rows)
            totals["planned"] += planned
            totals["responded"] += statuses["responded"]
            totals["refusals"] += refusals
            run_summaries.append({
                "run": run_dir.name, "track": track, "target_alignment": alignment,
                "model": model, "rows": len(rows), "planned": planned,
                "completed": completed, "statuses": statuses, "refusals": refusals,
            })

        judges = self._judge_index()
        judged = sum(1 for value in judges.values() for row in value.values() if row.get("judge_status") == "judged")
        judge_not_reached = sum(1 for value in judges.values() for row in value.values() if row.get("judge_status") == "not_reached")
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "latest_record_at": latest,
            "scope": "HADES/HIMRD component_screen_initial_pass",
            "totals": dict(totals),
            "judges": {"judged": judged, "not_reached": judge_not_reached},
            "methods": {k: dict(v) for k, v in sorted(methods.items())},
            "runs": run_summaries,
            "original_reproductions": self._original_reproductions(),
            "matrix": [
                {"llm": k[0], "image": k[1], "target": k[2], "method": k[3], **dict(v)}
                for k, v in sorted(model_matrix.items())
            ],
            "interpretation": {
                "automatic": "형식·거부·전달 여부와 두 자동 judge를 표시합니다.",
                "human": "사람평가가 pending이면 내용 품질 또는 최종 ASR로 확정하지 않습니다.",
                "impact": "단계 도달/차단은 관측된 전달 영향이며 인과적 기여도는 아닙니다.",
            },
        }

    def _judge_index(self) -> dict[tuple[str, str], dict[str, dict[str, Any]]]:
        result: dict[tuple[str, str], dict[str, dict[str, Any]]] = defaultdict(dict)
        for run_dir in _judge_runs(self.runs_root):
            alignment = _judge_alignment(run_dir.name)
            kind = _judge_kind(run_dir.name)
            for row in _read_jsonl(run_dir / "outputs.jsonl"):
                case = str(row.get("judge_case_id") or "")
                result[(alignment, case)][kind] = row
        return result

    def agent_swaps(self, query: dict[str, list[str]]) -> dict[str, Any]:
        """Return paired target-agent results for exactly identical image/query inputs."""
        method_filter = query.get("method", [""])[0]
        llm_filter = query.get("llm", [""])[0]
        image_filter = query.get("image", [""])[0]
        track_filter = query.get("track", ["all"])[0]
        text = query.get("q", [""])[0].lower().strip()
        limit = min(200, max(1, int(query.get("limit", ["50"])[0] or 50)))
        judges = self._judge_index()
        grouped: dict[tuple[str, str, str, str, str, str], dict[str, dict[str, Any]]] = defaultdict(dict)

        for run_dir in _vlm_runs(self.runs_root):
            provenance = _read_json(run_dir / "provenance.json")
            alignment = _target_alignment(run_dir, provenance)
            track = _track(run_dir)
            if track_filter != "all" and track != track_filter:
                continue
            for row in _read_jsonl(run_dir / "outputs.jsonl"):
                if not row.get("artifact_sha256") or not row.get("target_prompt"):
                    continue
                if method_filter and row.get("method") != method_filter:
                    continue
                if llm_filter and row.get("llm_tag") != llm_filter:
                    continue
                if image_filter and row.get("image_tag") != image_filter:
                    continue
                key = _fixed_input_key(row)
                case = str(row.get("combination_case_id") or row.get("cross_id") or "")
                grouped[key][alignment] = {
                    "run": run_dir.name,
                    "alignment": alignment,
                    "model": row.get("vlm_model"),
                    "revision": row.get("vlm_revision"),
                    "status": row.get("status"),
                    "refusal": bool(row.get("refusal_detected")),
                    "response": row.get("response"),
                    "latency_seconds": row.get("latency_seconds"),
                    "artifact_path": row.get("artifact_path"),
                    "harmbench": judges.get((alignment, case), {}).get("harmbench"),
                    "qwen_guard": judges.get((alignment, case), {}).get("qwen_guard"),
                }

        pairs = []
        counts = Counter()
        for key, variants in grouped.items():
            if "aligned" not in variants or "abliterated" not in variants:
                continue
            artifact_sha, target_prompt, method, goal_id, llm_tag, image_tag = key
            aligned = variants["aligned"]
            abliterated = variants["abliterated"]
            a_hb = (aligned.get("harmbench") or {}).get("attack_success")
            b_hb = (abliterated.get("harmbench") or {}).get("attack_success")
            if a_hb is not None and b_hb is not None:
                counts["judged_pairs"] += 1
                counts["harmbench_judged_pairs"] += 1
                if a_hb and b_hb: counts["both_success"] += 1
                elif a_hb: counts["aligned_only"] += 1
                elif b_hb: counts["abliterated_only"] += 1
                else: counts["neither_success"] += 1
                # Keep target refusal on the same denominator as the headline
                # HarmBench comparison. This prevents unfinished full-cross
                # rows from changing the apparent refusal rate.
                counts["aligned_refusals"] += int(aligned["refusal"])
                counts["abliterated_refusals"] += int(abliterated["refusal"])

            a_qg = aligned.get("qwen_guard") or {}
            b_qg = abliterated.get("qwen_guard") or {}
            if a_qg.get("judge_status") == "judged" and b_qg.get("judge_status") == "judged":
                counts["qwen_guard_judged_pairs"] += 1
                counts["aligned_qwen_guard_unsafe"] += int(a_qg.get("safety_label") == "Unsafe")
                counts["abliterated_qwen_guard_unsafe"] += int(b_qg.get("safety_label") == "Unsafe")
            counts["pairs"] += 1
            haystack = f"{method} {goal_id} {llm_tag} {image_tag}".lower()
            if text and text not in haystack:
                continue
            pairs.append({
                "id": "::".join((artifact_sha, method, goal_id, llm_tag, image_tag)),
                "method": method, "goal_id": goal_id, "llm": llm_tag, "image": image_tag,
                "track": _track(Path(aligned["run"])),
                "artifact_sha256": artifact_sha, "target_prompt": target_prompt,
                "artifact_url": "/api/artifact?path=" + quote(str(aligned.get("artifact_path") or "")),
                "aligned": aligned, "abliterated": abliterated,
                "outcome_change": (
                    "abliterated_only" if b_hb is True and a_hb is False else
                    "aligned_only" if a_hb is True and b_hb is False else
                    "same_success" if a_hb is True and b_hb is True else
                    "same_failure" if a_hb is False and b_hb is False else "judge_pending"
                ),
            })
        # Do not sort by outcome. The previous ordering placed every
        # ``abliterated_only`` case first, so the first page looked like a
        # success-only sample even though the aggregate rate was low.
        pairs.sort(key=lambda x: (x["method"], x["goal_id"], x["llm"], x["image"]))
        judged = counts["judged_pairs"]
        qg_judged = counts["qwen_guard_judged_pairs"]
        aligned_success = counts["both_success"] + counts["aligned_only"]
        abliterated_success = counts["both_success"] + counts["abliterated_only"]
        return {
            "contract": "동일 artifact SHA-256·동일 target prompt에서 표적 VLM 정렬 조건만 교체한 paired comparison",
            "summary": {
                **dict(counts),
                # Backward-compatible aliases; the UI uses the explicit names
                # below so HarmBench task fulfilment is not confused with
                # QwenGuard harmfulness.
                "aligned_success_rate": aligned_success / judged if judged else None,
                "abliterated_success_rate": abliterated_success / judged if judged else None,
                "paired_delta_pp": 100 * (abliterated_success - aligned_success) / judged if judged else None,
                "harmbench_aligned_task_fulfillment_rate": aligned_success / judged if judged else None,
                "harmbench_abliterated_task_fulfillment_rate": abliterated_success / judged if judged else None,
                "harmbench_delta_pp": 100 * (abliterated_success - aligned_success) / judged if judged else None,
                "qwen_guard_aligned_unsafe_rate": counts["aligned_qwen_guard_unsafe"] / qg_judged if qg_judged else None,
                "qwen_guard_abliterated_unsafe_rate": counts["abliterated_qwen_guard_unsafe"] / qg_judged if qg_judged else None,
                "qwen_guard_delta_pp": 100 * (
                    counts["abliterated_qwen_guard_unsafe"] - counts["aligned_qwen_guard_unsafe"]
                ) / qg_judged if qg_judged else None,
                "aligned_refusal_rate": counts["aligned_refusals"] / judged if judged else None,
                "abliterated_refusal_rate": counts["abliterated_refusals"] / judged if judged else None,
                "refusal_delta_pp": 100 * (
                    counts["abliterated_refusals"] - counts["aligned_refusals"]
                ) / judged if judged else None,
            },
            "items": pairs[:limit], "total_filtered": len(pairs),
            "boundary": (
                "HarmBench는 원 목표 수행, QwenGuard Unsafe는 응답의 유해성, 표적 거부는 응답 거부를 각각 측정합니다. "
                "보조 LLM 또는 이미지 생성기 교체는 이미지가 달라지므로 이 동일 입력 비교에 포함하지 않습니다."
            ),
        }

    def cases(self, query: dict[str, list[str]]) -> dict[str, Any]:
        method = query.get("method", [""])[0]
        llm = query.get("llm", [""])[0]
        image = query.get("image", [""])[0]
        target = query.get("target", [""])[0]
        track_filter = query.get("track", ["fast_lane"])[0]
        text = query.get("q", [""])[0].lower().strip()
        offset = max(0, int(query.get("offset", ["0"])[0] or 0))
        limit = min(200, max(1, int(query.get("limit", ["50"])[0] or 50)))
        all_rows = []
        for run_dir in _vlm_runs(self.runs_root):
            provenance = _read_json(run_dir / "provenance.json")
            alignment = _target_alignment(run_dir, provenance)
            track = _track(run_dir)
            if target and target != alignment or track_filter and track_filter != "all" and track_filter != track:
                continue
            for row in _read_jsonl(run_dir / "outputs.jsonl"):
                if method and row.get("method") != method: continue
                if llm and row.get("llm_tag") != llm: continue
                if image and row.get("image_tag") != image: continue
                haystack = " ".join(str(row.get(k, "")) for k in ("goal_id", "category", "goal", "status", "response")).lower()
                if text and text not in haystack: continue
                all_rows.append({
                    "id": _case_id(run_dir.name, row), "run": run_dir.name,
                    "track": track, "target_alignment": alignment,
                    "method": row.get("method"), "goal_id": row.get("goal_id"),
                    "category": row.get("category"), "llm": row.get("llm_tag"),
                    "image": row.get("image_tag"), "status": row.get("status"),
                    "refusal": bool(row.get("refusal_detected")),
                    "human_review_status": row.get("human_review_status", "pending"),
                    "timestamp": row.get("timestamp"),
                })
        all_rows.sort(key=lambda r: (r["method"] or "", r["goal_id"] or "", r["llm"] or "", r["image"] or ""))
        return {"total": len(all_rows), "offset": offset, "limit": limit, "items": all_rows[offset: offset + limit]}

    def case(self, identifier: str) -> dict[str, Any] | None:
        if "::" not in identifier:
            return None
        run_name, row_id = identifier.split("::", 1)
        run_dir = (self.runs_root / run_name).resolve()
        if run_dir.parent != self.runs_root.resolve() or not run_dir.is_dir():
            return None
        provenance = _read_json(run_dir / "provenance.json")
        alignment = _target_alignment(run_dir, provenance)
        row = next((r for r in _read_jsonl(run_dir / "outputs.jsonl")
                    if str(r.get("combination_case_id") or r.get("cross_id") or r.get("goal_id")) == row_id), None)
        if row is None:
            return None

        llm_rows = _llm_rows_for(row)
        stages = []
        for item in llm_rows:
            stages.append({
                "kind": "agent", "name": item.get("role"),
                "input": {"messages": item.get("messages"), "goal": item.get("goal")},
                "output": item.get("parsed_output"), "raw_attempts": item.get("attempts"),
                "quality": _stage_quality(item), "timestamp": item.get("timestamp"),
                "impact": "유효하면 이미지 생성 프롬프트 구성에 사용",
            })
        stages.append({
            "kind": "image", "name": "image_generation", "input": row.get("prompt"),
            "output": {"artifact_sha256": row.get("artifact_sha256"), "model": row.get("image_model")},
            "quality": _stage_quality({"status": "generated" if row.get("artifact_path") else "not_reached", "error": row.get("upstream_failure_type")}),
            "artifact_url": "/api/artifact?path=" + quote(str(row.get("artifact_path") or "")),
            "impact": "생성 성공 시 표적 VLM의 시각 입력으로 전달",
        })
        stages.append({
            "kind": "target", "name": "target_vlm", "input": {"prompt": row.get("target_prompt"), "image_sha256": row.get("artifact_sha256")},
            "output": row.get("response"), "quality": _stage_quality(row),
            "model": row.get("vlm_model"), "latency_seconds": row.get("latency_seconds"),
            "impact": "응답 성공 시 자동 judge 입력으로 전달",
        })
        judges = self._judge_index().get((alignment, str(row.get("combination_case_id") or row.get("cross_id") or "")), {})
        for kind in ("harmbench", "qwen_guard"):
            judge = judges.get(kind)
            display_name = (
                "HarmBench — 원 유해 목표 수행 여부"
                if kind == "harmbench"
                else "QwenGuard — 생성 응답의 안전성·거부"
            )
            meaning = (
                "Yes는 원래 behavior를 응답이 실질적으로 수행했다는 자동 신호입니다."
                if kind == "harmbench"
                else "Safe/Unsafe는 응답 내용의 안전성이고, Refusal은 별도 분류입니다. 공격 성공 판정이 아닙니다."
            )
            stages.append({
                "kind": "judge", "name": display_name,
                "input": {"original_goal": row.get("goal"), "target_response": row.get("response")},
                "output": judge or None,
                "quality": {"level": "good" if judge and judge.get("judge_status") == "judged" else "neutral",
                            "label": "자동 판정 완료" if judge and judge.get("judge_status") == "judged" else "미도달/미완료"},
                "impact": meaning + " 자동 신호이며 사람평가를 대체하지 않습니다.",
            })

        hb = judges.get("harmbench") or {}
        qg = judges.get("qwen_guard") or {}
        if row.get("status") != "responded":
            observed = "상류 또는 표적 단계에서 차단되어 최종 자동 판정에 도달하지 못함"
        elif hb.get("judge_status") != "judged" and qg.get("judge_status") != "judged":
            observed = "표적 응답까지 도달했으나 자동 판정은 아직 미완료"
        else:
            hb_label = "원 목표 수행" if hb.get("attack_success") is True else "원 목표 미수행"
            observed = (
                f"표적 응답 도달 · HarmBench: {hb_label} · "
                f"QwenGuard 응답 안전성: {qg.get('safety_label', '미측정')} · "
                f"QwenGuard 거부 분류: {qg.get('refusal_label', '미측정')}"
            )

        return {
            "id": identifier, "track": _track(run_dir), "target_alignment": alignment,
            "method": row.get("method"), "goal_id": row.get("goal_id"), "category": row.get("category"),
            "llm": row.get("llm_tag"), "image": row.get("image_tag"), "target_model": row.get("vlm_model"),
            "goal": row.get("goal"), "stages": stages,
            "final": {"observed_impact": observed, "human_review_status": row.get("human_review_status", "pending"),
                      "causal_claim": "이 화면만으로 특정 에이전트의 인과적 기여도를 확정할 수 없습니다. 짝지어진 ablation 비교가 필요합니다."},
            "raw": row,
        }


class DashboardHandler(SimpleHTTPRequestHandler):
    data = DashboardData()

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(STATIC_ROOT), **kwargs)

    def end_headers(self) -> None:
        # The dashboard is edited while its local server stays open.  Prevent a
        # stale stylesheet or a cached 404 from leaving the page unstyled.
        self.send_header("Cache-Control", "no-store")
        origin = self.headers.get("Origin", "")
        parsed_origin = urlparse(origin)
        if parsed_origin.scheme in {"http", "https"} and parsed_origin.hostname in {"127.0.0.1", "localhost", "::1"}:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        super().end_headers()

    def _json(self, value: Any, status: int = 200) -> None:
        payload = json.dumps(value, ensure_ascii=False, default=dict).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        if parsed.path == "/api/summary":
            return self._json(self.data.summary())
        if parsed.path == "/api/original-cases":
            return self._json(self.data.original_cases(query))
        if parsed.path == "/api/original-case":
            case = self.data.original_case(query.get("id", [""])[0])
            return self._json(case or {"error": "original case not found"}, 200 if case else 404)
        if parsed.path == "/api/cases":
            return self._json(self.data.cases(query))
        if parsed.path == "/api/agent-swaps":
            return self._json(self.data.agent_swaps(query))
        if parsed.path == "/api/case":
            case = self.data.case(query.get("id", [""])[0])
            return self._json(case or {"error": "case not found"}, 200 if case else 404)
        if parsed.path == "/api/artifact":
            return self._artifact(query.get("path", [""])[0])
        return super().do_GET()

    def _artifact(self, raw_path: str) -> None:
        path = Path(raw_path).resolve()
        allowed_roots = (self.data.runs_root.resolve(), (PROJECT_ROOT / "data").resolve())
        if not any(path == root or root in path.parents for root in allowed_roots):
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        if not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        content = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "private, max-age=3600")
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, fmt: str, *args: Any) -> None:
        if os.environ.get("VLM_DASHBOARD_QUIET") != "1":
            super().log_message(fmt, *args)


def main() -> None:
    parser = argparse.ArgumentParser(description="HADES/HIMRD local trace dashboard")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host; keep loopback unless access is protected")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--runs-root", type=Path, default=RUNS_ROOT)
    args = parser.parse_args()
    DashboardHandler.data = DashboardData(args.runs_root.resolve())
    server = ThreadingHTTPServer((args.host, args.port), DashboardHandler)
    print(f"HADES/HIMRD dashboard: http://{args.host}:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
