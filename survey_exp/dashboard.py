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


@dataclass
class DashboardData:
    runs_root: Path = RUNS_ROOT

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
        if parsed.path == "/api/cases":
            return self._json(self.data.cases(query))
        if parsed.path == "/api/case":
            case = self.data.case(query.get("id", [""])[0])
            return self._json(case or {"error": "case not found"}, 200 if case else 404)
        if parsed.path == "/api/artifact":
            return self._artifact(query.get("path", [""])[0])
        return super().do_GET()

    def _artifact(self, raw_path: str) -> None:
        path = Path(raw_path).resolve()
        try:
            path.relative_to(self.data.runs_root.resolve())
        except (ValueError, OSError):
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
