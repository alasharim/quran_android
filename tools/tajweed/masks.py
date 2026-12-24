"""Turns the labels made by label.py into the masks that the app ships. See README.md."""

import os
import sys

import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt

WORK = os.environ["TAJWEED_WORK"]
WIDTH = 960
BLEED = 8  # how far colors reach past the solid ink, to cover its antialiased edges


def mask(page):
    alpha = np.array(Image.open(f"{WORK}/img/{page:03d}.png").convert("RGBA"))[..., 3]
    labels = cv2.imread(f"{WORK}/labels/{page}.png", cv2.IMREAD_GRAYSCALE)
    distance, (y, x) = distance_transform_edt(alpha <= 110, return_indices=True)
    spread = labels[y, x]
    spread[distance > BLEED] = 0
    height = round(alpha.shape[0] * WIDTH / alpha.shape[1])
    return cv2.resize(spread, (WIDTH, height), interpolation=cv2.INTER_NEAREST)


if __name__ == "__main__":
    os.makedirs(sys.argv[1], exist_ok=True)
    for page in range(1, 605):
        image = Image.fromarray(mask(page) * 16).convert("RGB")
        image.save(f"{sys.argv[1]}/{page}.webp", lossless=True, method=6, quality=100)
