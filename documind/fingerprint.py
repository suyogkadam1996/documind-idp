"""A fingerprint of what a picture SHOWS. Finds the same photo again, even if it was made smaller,
saved again or mirrored.

An ordinary file fingerprint changes completely with one different pixel. This one (a "perceptual
hash") describes only the rough pattern of light and dark, in 64 yes/no answers.
"""

import cv2
import numpy as np
from PIL import Image, ImageOps

SAME = 10  # up to this many different answers out of 64, it counts as the same photo


def fingerprint(picture: Image.Image) -> str:
    small = np.asarray(picture.convert("L").resize((32, 32), Image.Resampling.LANCZOS), dtype=np.float32)
    rough = cv2.dct(small)[:8, :8].flatten()     # only the slow changes between light and dark
    answers = rough > np.median(rough[1:])
    return f"{int(''.join('1' if yes else '0' for yes in answers), 2):016x}"


def difference(one: str, other: str) -> int:
    return (int(one, 16) ^ int(other, 16)).bit_count()


def both_ways(picture: Image.Image) -> list[str]:
    """Also mirrored, because that is the simplest trick to hide a copied photo."""
    return [fingerprint(picture), fingerprint(ImageOps.mirror(picture))]


def same_photo(one: list[str], other: list[str]) -> bool:
    return min(difference(a, b) for a in one for b in other[:1]) <= SAME
