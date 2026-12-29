"""Scans and phone photos: a picture has no letters inside, so somebody has to look at it.

TWO READERS THAT DON'T KNOW EACH OTHER
  Reader 1, an AI that sees      understands which number is the total    (documind/invoice.py)
  Reader 2, a text recogniser    only turns shapes into letters (OCR)     (this file)

Reader 1 can guess a number that is covered by a coffee stain. Reader 2 can't: it knows nothing
about invoices. So a value only counts if both of them see it. Reader 2 runs on our own computer,
is free, and needs no internet.
"""

import io
import logging
import os
import re
import sys
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

import numpy as np
import pdfplumber
from PIL import Image, ImageOps, UnidentifiedImageError

from .pdf import FEWEST_LETTERS, CannotRead

PHOTOS = (".jpg", ".jpeg", ".png", ".webp")
MAX_PICTURES = 3      # the AI takes at most 3 pictures in one question
LONGEST_SIDE = 2000   # pixels: enough for small print, and small enough to send
SURE_ENOUGH = 0.6     # Reader 2 tells how sure it is about each line; below this we ignore the line


def load_pictures(path: str | Path) -> list[Image.Image]:
    """One picture per page, upright and not too big."""
    try:
        if Path(path).suffix.lower() in PHOTOS:
            # Phones store "turned by 90 degrees" as a note. exif_transpose really turns the picture.
            pictures = [ImageOps.exif_transpose(Image.open(path))]
        else:
            with pdfplumber.open(path) as pdf:
                if len(pdf.pages) > MAX_PICTURES:
                    raise CannotRead(f"The scan has {len(pdf.pages)} pages, more than {MAX_PICTURES}.")
                pictures = [page.to_image(resolution=170).original for page in pdf.pages]
        pictures = [picture.convert("RGB") for picture in pictures]
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as error:
        raise CannotRead("The picture is damaged or in an unknown format.") from error
    for picture in pictures:
        picture.thumbnail((LONGEST_SIDE, LONGEST_SIDE))  # only ever makes it smaller
    return pictures


def open_photo(content: bytes) -> Image.Image:
    """A photo from an attachment."""
    try:
        picture = ImageOps.exif_transpose(Image.open(io.BytesIO(content))).convert("RGB")
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as error:
        raise CannotRead("A picture is damaged or in an unknown format.") from error
    picture.thumbnail((LONGEST_SIDE, LONGEST_SIDE))
    return picture


def as_jpeg(picture: Image.Image) -> bytes:
    file = io.BytesIO()
    picture.save(file, "JPEG", quality=88)
    return file.getvalue()


@contextmanager
def _quiet():
    """The library below Reader 2 prints a harmless warning about the hardware, past Python."""
    sys.stderr.flush()
    normal, nowhere = os.dup(2), os.open(os.devnull, os.O_WRONLY)
    try:
        os.dup2(nowhere, 2)
        yield
    finally:
        os.dup2(normal, 2)
        os.close(normal)
        os.close(nowhere)


@lru_cache(maxsize=1)
def _reader_2():
    from rapidocr import RapidOCR  # slow to load, so only when a picture really arrives
    logging.getLogger("RapidOCR").setLevel(logging.ERROR)
    return RapidOCR(params={"Global.log_level": "error"})


def text_lines(picture: Image.Image) -> list[str]:
    """Reader 2 on one picture: one line for each piece of text it finds. May be empty."""
    with _quiet():  # the models are only loaded at the first picture, so the warning comes here too
        # It wants blue-green-red. use_cls=False: don't guess for each line if it is upside down.
        found = _reader_2()(np.asarray(picture)[:, :, ::-1], use_cls=False)
    texts = [text for text, sure in zip(found.txts or (), found.scores or ()) if sure >= SURE_ENOUGH]
    # Two texts close together sometimes lose the gap: "22.12.2026Payable until"
    return [re.sub(r"(?<=\d)(?=[A-Z][a-z])", " ", text) for text in texts]


def recognise_text(pictures: list[Image.Image]) -> str:
    """Reader 2 on all pages of a document. Raises CannotRead if a page is unreadable."""
    lines = []
    for number, picture in enumerate(pictures, start=1):
        page = text_lines(picture)
        if len("".join(page)) < FEWEST_LETTERS:
            raise CannotRead(f"Picture {number} can't be read. It is too blurry, too dark or empty.")
        lines += page
    return "\n".join(lines)
