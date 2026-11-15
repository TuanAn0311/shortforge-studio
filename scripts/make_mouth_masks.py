"""Create ComfyUI inpainting masks and visual checks for each owl pose.

Run: python scripts/make_mouth_masks.py
White areas in masks/open and masks/blink are the regions to repaint.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from generate_mascot_variants import ANCHOR, FACE_ANCHORS, POSES, ROOT, SIZE, alignment, rgba, warp


def main():
    out = ROOT / "masks"
    debug = ROOT / "debug"
    (out / "open").mkdir(parents=True, exist_ok=True)
    (out / "blink").mkdir(parents=True, exist_ok=True)
    debug.mkdir(parents=True, exist_ok=True)
    anchor = rgba(ANCHOR)
    for path in sorted(POSES.glob("*.png")):
        image = rgba(path)
        matrix, _ = alignment(anchor, image)
        if path.stem in FACE_ANCHORS:
            matrix = cv2.getAffineTransform(
                np.float32([[216, 225], [327, 225], [272, 283]]),
                np.float32(FACE_ANCHORS[path.stem]),
            )
        mouth = np.zeros(SIZE[::-1], dtype=np.uint8)
        cv2.ellipse(mouth, (272, 283), (45, 45), 0, 0, 360, 255, -1)
        mouth = warp(mouth, matrix)
        Image.fromarray(mouth).save(out / "open" / path.name)
        eyes = np.zeros(SIZE[::-1], dtype=np.uint8)
        cv2.ellipse(eyes, (216, 225), (53, 56), 0, 0, 360, 255, -1)
        cv2.ellipse(eyes, (327, 225), (53, 56), 0, 0, 360, 255, -1)
        Image.fromarray(warp(eyes, matrix)).save(out / "blink" / path.name)
        preview = Image.fromarray(image).convert("RGB")
        outline, _ = cv2.findContours((mouth > 128).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for contour in outline:
            points = [tuple(map(int, p[0])) for p in contour]
            if len(points) > 1:
                ImageDraw.Draw(preview).line(points + points[:1], fill="red", width=3)
        preview.save(debug / path.name)
    print(f"Masks: {out}; visual mouth checks: {debug}")


if __name__ == "__main__":
    main()
