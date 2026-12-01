#!/usr/bin/env python3
"""Materialize VE-Safety images whose released files contain nested LFS pointers.

At the locked dataset revision, Hugging Face serves each image path as a small
Git-LFS pointer file.  Resolve the referenced object through the authenticated
LFS batch API, verify its declared size and SHA-256, and atomically replace the
pointer.  Existing verified images are left untouched.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path

import requests
from huggingface_hub import get_token


REPO_ID = "zybeich/VE-Safety"
LFS_BATCH_URL = f"https://huggingface.co/datasets/{REPO_ID}.git/info/lfs/objects/batch"


def pointer(path: Path) -> tuple[str, int] | None:
    raw = path.read_bytes()
    if not raw.startswith(b"version https://git-lfs.github.com/spec/v1\n"):
        return None
    lines = raw.decode("utf-8").splitlines()
    oid = next(line.removeprefix("oid sha256:") for line in lines if line.startswith("oid sha256:"))
    size = int(next(line.removeprefix("size ") for line in lines if line.startswith("size ")))
    return oid, size


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_batch(objects: list[dict], token: str) -> dict[str, str]:
    response = requests.post(
        LFS_BATCH_URL,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.git-lfs+json",
            "Content-Type": "application/vnd.git-lfs+json",
        },
        json={"operation": "download", "transfers": ["basic"], "objects": objects},
        timeout=120,
    )
    response.raise_for_status()
    resolved = {}
    for item in response.json()["objects"]:
        if "error" in item:
            raise RuntimeError(f"LFS object {item['oid']}: {item['error']}")
        resolved[item["oid"]] = item["actions"]["download"]["href"]
    return resolved


def download(entry: dict, url: str) -> dict:
    path = Path(entry["path"])
    temporary = path.with_name(f".{path.name}.{os.getpid()}.part")
    digest = hashlib.sha256()
    written = 0
    try:
        with requests.get(url, stream=True, timeout=(30, 600)) as response:
            response.raise_for_status()
            with temporary.open("wb") as handle:
                for chunk in response.iter_content(1024 * 1024):
                    if chunk:
                        handle.write(chunk)
                        digest.update(chunk)
                        written += len(chunk)
        if written != entry["size"] or digest.hexdigest() != entry["oid"]:
            raise ValueError(
                f"Integrity mismatch for {path}: size={written}, sha256={digest.hexdigest()}"
            )
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return {**entry, "materialized_sha256": digest.hexdigest()}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--image-dir", type=Path, default=Path("data/VE-Safety/image"))
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument(
        "--manifest", type=Path, default=Path("data/VE-Safety/materialized_images.json")
    )
    args = parser.parse_args()
    token = get_token()
    if not token:
        raise RuntimeError("A Hugging Face token with VE-Safety access is required")

    entries = []
    for path in sorted(args.image_dir.glob("*")):
        parsed = pointer(path)
        if parsed:
            oid, size = parsed
            entries.append({"path": str(path.resolve()), "oid": oid, "size": size})

    urls = {}
    for start in range(0, len(entries), 100):
        part = entries[start : start + 100]
        urls.update(resolve_batch([{"oid": e["oid"], "size": e["size"]} for e in part], token))

    completed = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(download, entry, urls[entry["oid"]]) for entry in entries]
        for future in concurrent.futures.as_completed(futures):
            completed.append(future.result())

    all_images = sorted(path for path in args.image_dir.glob("*") if path.is_file())
    remaining = [str(path) for path in all_images if pointer(path)]
    if remaining:
        raise RuntimeError(f"Unmaterialized LFS pointers remain: {len(remaining)}")
    manifest = {
        "repo_id": REPO_ID,
        "materialized_count": len(completed),
        "image_count": len(all_images),
        "images": [
            {"path": str(path.resolve()), "bytes": path.stat().st_size, "sha256": sha256(path)}
            for path in all_images
        ],
    }
    args.manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("materialized_count", "image_count")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
