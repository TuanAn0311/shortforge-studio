"""Create aligned owl face variants from two edited reference images.

Run: python scripts/generate_mascot_variants.py
Requires Pillow, numpy and opencv-python. Original pose PNGs are never modified.
"""
from __future__ import annotations

import json
import argparse
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1] / "assets" / "mascots" / "cu-thong-minh"
POSES = ROOT / "poses_norm"
VARIANTS = ROOT / "variants"
ANCHOR = POSES / "teach_explain.png"
SIZE = (540, 540)
ALREADY_OPEN = {
    "idea_bulb", "idea_jump", "idea_question", "idea_thankyou", "idea_thumbs",
    "react_angry", "react_cheer", "react_sleepy", "react_surprised",
    "talk_laugh", "talk_open", "teach_up",
}
EYES_OCCLUDED = {"react_confident"}
FACE_ANCHORS = {
    # Tilted questioning pose: whole-image feature matches place the right eye too low.
    "idea_question": [(262, 234), (363, 187), (323, 266)],
    "teach_chart": [(266, 237), (363, 195), (332, 260)],
    "teach_left": [(246, 222), (334, 244), (290, 280)],
}


def rgba(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        return np.asarray(image.convert("RGBA").resize(SIZE, Image.Resampling.LANCZOS)).copy()


def gray(image: np.ndarray) -> np.ndarray:
    opacity = image[:, :, 3:4].astype(np.float32) / 255
    rgb = image[:, :, :3].astype(np.float32) * opacity + 255 * (1 - opacity)
    return cv2.cvtColor(rgb.astype(np.uint8), cv2.COLOR_RGB2GRAY)


def alignment(source: np.ndarray, target: np.ndarray) -> tuple[np.ndarray, int]:
    sift = cv2.SIFT_create()
    source_points, source_desc = sift.detectAndCompute(gray(source), None)
    target_points, target_desc = sift.detectAndCompute(gray(target), None)
    if source_desc is None or target_desc is None:
        raise ValueError("Không đủ chi tiết khuôn mặt để căn ảnh")
    pairs = cv2.BFMatcher().knnMatch(source_desc, target_desc, k=2)
    good = [first for first, second in pairs if first.distance < 0.72 * second.distance]
    if len(good) < 8:
        raise ValueError("Không tìm đủ điểm tương ứng trên khuôn mặt")
    src = np.float32([source_points[match.queryIdx].pt for match in good])
    dst = np.float32([target_points[match.trainIdx].pt for match in good])
    matrix, inliers = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=5)
    if matrix is None or inliers is None or int(inliers.sum()) < 8:
        raise ValueError("Không xác định được phép căn khuôn mặt")
    return matrix, int(inliers.sum())


def face_mask(kind: str) -> np.ndarray:
    mask = np.zeros(SIZE[::-1], dtype=np.uint8)
    if kind == "blink":
        # Stay inside the two eyeglass lenses, leaving the frames and cheeks untouched.
        cv2.ellipse(mask, (216, 225), (45, 47), 0, 0, 360, 255, -1)
        cv2.ellipse(mask, (327, 225), (45, 47), 0, 0, 360, 255, -1)
    else:
        cv2.ellipse(mask, (272, 283), (36, 35), 0, 0, 360, 255, -1)
    return cv2.GaussianBlur(mask, (5, 5), 0)


def teach_left_eye_mask() -> np.ndarray:
    mask = np.zeros(SIZE[::-1], dtype=np.uint8)
    cv2.ellipse(mask, (248, 228), (49, 49), 0, 0, 360, 255, -1)
    cv2.ellipse(mask, (340, 240), (57, 52), 0, 0, 360, 255, -1)
    return cv2.GaussianBlur(mask, (5, 5), 0)


def warp(image: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    return cv2.warpAffine(image, matrix, SIZE, flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def make_variant(base: np.ndarray, donor: np.ndarray, mask: np.ndarray) -> np.ndarray:
    # Preserve original transparency exactly, including antialiased silhouette pixels.
    weight = mask.astype(np.float32)[:, :, None] / 255
    result = base.copy()
    result[:, :, :3] = np.rint(base[:, :, :3] * (1 - weight) + donor[:, :, :3] * weight).astype(np.uint8)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate owl mouth and blink variants")
    parser.add_argument("--replace", action="store_true", help="Replace previously generated variants")
    parser.add_argument("--pose", help="Generate variants for one pose only")
    args = parser.parse_args()
    VARIANTS.mkdir(exist_ok=True)
    anchor = rgba(ANCHOR)
    donor_data = {}
    for kind, source_name in (("blink", "blink_reference.png"), ("open", "mouth_reference.png")):
        donor = rgba(ROOT / "sources" / source_name)
        matrix, count = alignment(donor, anchor)
        donor_data[kind] = (warp(donor, matrix), face_mask(kind))
        print(f"{source_name}: {count} matches")

    names = list(json.loads((ROOT / "meta.json").read_text(encoding="utf-8"))["poses"])
    if args.pose:
        if args.pose not in names:
            parser.error(f"Unknown pose: {args.pose}")
        names = [args.pose]
    teach_left_donor = rgba(ROOT / "sources" / "teach_left_blink_reference.png")
    created = 0
    for name in names:
        target_path = POSES / f"{name}.png"
        if not target_path.is_file():
            raise FileNotFoundError(target_path)
        target = rgba(target_path)
        matrix, count = alignment(anchor, target)
        if name in FACE_ANCHORS:
            matrix = cv2.getAffineTransform(
                np.float32([[216, 225], [327, 225], [272, 283]]),
                np.float32(FACE_ANCHORS[name]),
            )
        for kind, (donor, mask) in donor_data.items():
            destination = VARIANTS / f"{name}_{kind}.png"
            if destination.exists() and not args.replace:
                print(f"Existing asset kept: {destination.name}")
                continue
            if name == "teach_left" and kind == "blink":
                direct_matrix, _ = alignment(teach_left_donor, target)
                variant = make_variant(target, warp(teach_left_donor, direct_matrix), teach_left_eye_mask())
            elif (kind == "open" and name in ALREADY_OPEN) or (kind == "blink" and name in EYES_OCCLUDED):
                variant = target.copy()
            else:
                warped_donor = warp(donor, matrix)
                warped_mask = warp(mask, matrix)
                variant = make_variant(target, warped_donor, warped_mask)
            Image.fromarray(variant).save(destination, optimize=True)
            created += 1
        print(f"{name}: {count} matches")
    print(f"Created {created} variants in {VARIANTS}")


if __name__ == "__main__":
    main()
