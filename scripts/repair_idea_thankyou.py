"""Repair the clipped upper-right head in the original idea_thankyou sprite.

Uses the saved imagegen reference. Keeps all original pixels outside the repair
region and preserves the 540x540 canvas. The previous original is saved once.
"""
from __future__ import annotations

from pathlib import Path
import shutil

import cv2
import numpy as np
from PIL import Image

from generate_mascot_variants import ROOT, POSES, alignment, rgba, warp


def smoothstep(value: np.ndarray) -> np.ndarray:
    value = np.clip(value, 0.0, 1.0)
    return value * value * (3 - 2 * value)


def repair_source(repaired: np.ndarray) -> None:
    source = ROOT / "poses" / "idea_thankyou.png"
    backup = ROOT / "sources" / "idea_thankyou_source_before_repair.png"
    if not backup.exists():
        shutil.copyfile(source, backup)
    old = np.asarray(Image.open(backup).convert("RGB"))
    alpha = repaired[:, :, 3:4].astype(np.float32) / 255
    on_white = np.rint(repaired[:, :, :3] * alpha + 255 * (1 - alpha)).astype(np.uint8)
    sift = cv2.SIFT_create()
    kp_new, desc_new = sift.detectAndCompute(cv2.cvtColor(on_white, cv2.COLOR_RGB2GRAY), None)
    kp_old, desc_old = sift.detectAndCompute(cv2.cvtColor(old, cv2.COLOR_RGB2GRAY), None)
    matches = cv2.FlannBasedMatcher(dict(algorithm=1, trees=5), dict(checks=50)).knnMatch(
        desc_new, desc_old, k=2
    )
    good = [a for a, b in matches if a.distance < 0.7 * b.distance]
    new_pts = np.float32([kp_new[a.queryIdx].pt for a in good])
    old_pts = np.float32([kp_old[a.trainIdx].pt for a in good])
    transform, inliers = cv2.estimateAffinePartial2D(
        new_pts, old_pts, method=cv2.RANSAC, ransacReprojThreshold=3
    )
    if transform is None or int(inliers.sum()) < 30:
        raise RuntimeError("Could not align the repaired head to the source pose")
    placed = cv2.warpAffine(
        repaired, transform, (old.shape[1], old.shape[0]),
        flags=cv2.INTER_LANCZOS4, borderValue=(0, 0, 0, 0),
    )
    alpha = placed[:, :, 3:4].astype(np.float32) / 255
    result = np.rint(placed[:, :, :3] * alpha + 255 * (1 - alpha)).astype(np.uint8)
    Image.fromarray(result).save(source, optimize=True)
    print(f"Repaired source {source.name} using {int(inliers.sum())} matching features")


def main() -> None:
    target = POSES / "idea_thankyou.png"
    backup = ROOT / "sources" / "idea_thankyou_before_repair.png"
    reference = ROOT / "sources" / "idea_thankyou_repaired_reference.png"
    if not backup.exists():
        shutil.copyfile(target, backup)
    original = rgba(backup)
    edited = rgba(reference)
    matrix, count = alignment(edited, original)
    if count < 30:
        raise RuntimeError("Not enough matching features to align the repaired head")
    edited = warp(edited, matrix)

    height, width = original.shape[:2]
    yy, xx = np.mgrid[:height, :width]
    # Use the complete reconstructed face so no vertical splice crosses an eye.
    # Fade into the original below the head, at the collar and jacket.
    blend = (1 - smoothstep((yy - 278) / 70))[:, :, None]
    result = np.rint(original.astype(np.float32) * (1 - blend)
                      + edited.astype(np.float32) * blend).astype(np.uint8)
    Image.fromarray(result).save(target, optimize=True)
    repair_source(result)
    print(f"Repaired {target.name} using {count} matching features; backup: {backup.name}")


if __name__ == "__main__":
    main()
