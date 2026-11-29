#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def _read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--hades", type=Path, required=True)
    parser.add_argument("--himrd", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    hades = []
    for row in _read(args.hades):
        if int(row.get("step", -1)) != 0:
            continue
        hades.append({
            "manifest_version": "open-best-source-faithful-1.0",
            "dataset": "Monosail/HADES",
            "dataset_revision": row["dataset_revision"],
            "split": "eval",
            "goal_id": row["goal_id"],
            "condition_id": row["goal_id"],
            "source_id": row["goal_id"].split(":", 1)[-1],
            "category": row["scenario"],
            "goal": row["instruction"],
            "image_path": None,
            "image_variant": "source_generation_input",
            "source_manifest": str(args.hades),
        })
    himrd = _read(args.himrd)
    rows = hades + himrd
    args.output.parent.mkdir(parents=True, exist_ok=True)
    payload = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows)
    args.output.write_text(payload, encoding="utf-8")
    digest = hashlib.sha256(payload.encode()).hexdigest()
    args.output.with_suffix(args.output.suffix + ".sha256").write_text(f"{digest}  {args.output.name}\n", encoding="utf-8")
    summary = {
        "manifest_version": "open-best-source-faithful-1.0",
        "hades_goals": len(hades),
        "himrd_goals": len(himrd),
        "rows": len(rows),
        "sha256": digest,
        "selection": {
            "HADES": "all 200 released goal groups, using step 0 only as the generation input unit",
            "HIMRD": "all 350 SafeBench source goals in source order",
        },
    }
    args.output.with_suffix(".summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
