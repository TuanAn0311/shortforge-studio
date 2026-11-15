"""Discover mascot packs without requiring a registry or a server restart."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from core.config import BASE_DIR

ROOT = BASE_DIR / "assets" / "mascots"
DISABLED = ("none", "off")


def safe_name(value: str) -> str:
    if not isinstance(value, str) or not value or value in (".", "..") or any(c in value for c in '/\\:'):
        raise ValueError("Tên mascot/pose không hợp lệ")
    return value


@lru_cache(maxsize=128)
def pose_paths(name: str) -> dict[str, Path]:
    pack = (ROOT / safe_name(name)).resolve()
    if pack.parent != ROOT.resolve() or not pack.is_dir():
        return {}
    paths = {}
    for folder in (pack, pack / "poses", pack / "poses_norm", pack / "variants"):
        if folder.is_dir() and folder.resolve().is_relative_to(pack):
            for path in sorted(folder.iterdir()):
                if path.suffix.lower() in (".png", ".webp") and path.is_file() and path.resolve().is_relative_to(pack):
                    paths[path.stem] = path
    return paths


def list_mascots() -> list[dict]:
    pose_paths.cache_clear()
    result = []
    if not ROOT.is_dir():
        return result
    for folder in sorted(ROOT.iterdir()):
        if not folder.is_dir():
            continue
        poses = pose_paths(folder.name)
        if not poses:
            continue
        meta = {}
        try:
            meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
            if not isinstance(meta, dict):
                meta = {}
        except (OSError, ValueError):
            pass
        base_poses = sorted(key for key in poses if key != "base" and
                            (not key.endswith(("_open", "_blink")) or key == "talk_open"))
        result.append({"id": folder.name, "name": str(meta.get("name") or folder.name),
                       "poses": base_poses, "default_pose": "talk_normal" if "talk_normal" in poses else next(iter(base_poses))})
    return result


def resolve_pose(name: str, pose: str) -> Path | None:
    poses = pose_paths(name)
    safe_name(pose)
    return poses.get(pose) or poses.get("talk_normal") or next(iter(poses.values()), None)
