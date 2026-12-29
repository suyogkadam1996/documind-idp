"""Short videos: an AI for pictures can't watch a video, so we choose the best single pictures.

A video of 5 seconds has about 150 pictures. Most of them show the same thing, and some are blurry
because the phone moved. We keep a few that are sharp and as different from each other as possible.
"""

import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from .fingerprint import difference, fingerprint
from .pdf import CannotRead

LONGEST = 60            # seconds
LOOKS_PER_SECOND = 4
MOST_PICTURES = 6       # two questions to the AI, with three pictures each


def best_pictures(video: bytes) -> list[tuple[float, Image.Image]]:
    """[(second, picture)], in the order of the video."""
    seen = _look_into(video)
    sharpest = max(sharpness for _, _, sharpness in seen)
    seen = [(second, picture) for second, picture, sharpness in seen if sharpness > 0.3 * sharpest]

    prints = [fingerprint(picture) for _, picture in seen]
    chosen = [0]
    while len(chosen) < min(MOST_PICTURES, len(seen)):
        # Which picture is least like those we already have?
        distance = [min(difference(one, prints[c]) for c in chosen) for one in prints]
        best = int(np.argmax(distance))
        if distance[best] == 0:
            break
        chosen.append(best)
    return [seen[c] for c in sorted(chosen)]


def _look_into(video: bytes) -> list[tuple[float, Image.Image, float]]:
    with tempfile.TemporaryDirectory() as folder:  # the library only opens files
        file = Path(folder) / "video"
        file.write_bytes(video)
        film = cv2.VideoCapture(str(file))
        try:
            speed = film.get(cv2.CAP_PROP_FPS) or 0
            if not film.isOpened() or not 1 <= speed <= 240:
                raise CannotRead("The video can't be opened.")
            step, seen, number = max(1, round(speed / LOOKS_PER_SECOND)), [], 0
            while film.grab():                      # grab: go on without unpacking the picture
                if number > LONGEST * speed:
                    raise CannotRead(f"The video is longer than {LONGEST} seconds.")
                if number % step == 0:
                    ok, frame = film.retrieve()
                    if ok:
                        grey = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                        sharpness = float(cv2.Laplacian(grey, cv2.CV_64F).var())  # many edges = sharp
                        picture = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                        seen.append((number / speed, picture, sharpness))
                number += 1
        finally:
            film.release()
    if not seen:
        raise CannotRead("The video has no pictures.")
    return seen
