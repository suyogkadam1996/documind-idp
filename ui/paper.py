"""Shows a document as a person would see it, with marks on the fields that somebody must look at."""

import re
import tempfile
from pathlib import Path

import pdfplumber
import streamlit as st
from PIL import Image

from documind.claim import VIDEOS
from documind.mail import read_mail
from documind.pdf import CannotRead
from documind.pictures import open_photo
from documind.video import best_pictures

RED, GREEN = (200, 60, 40), (47, 111, 94)
WIDE_ENOUGH = 1100  # pixels on the screen
SHORTEST = 4  # "12" is on a page many times, so short values get no mark


Drawn = tuple[str | None, list[tuple[str, Image.Image]]]  # text of an email or None, [(caption, picture)]


def draw(file_name: str, content: bytes, good: tuple[str, ...] = (), look_at: tuple[str, ...] = ()) -> Drawn:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / ("document" + Path(file_name).suffix.lower())
        path.write_bytes(content)
        try:
            if path.suffix == ".eml":
                return _mail(path)
            if path.suffix != ".pdf":
                return None, [("", _small(open_photo(content)))]
            with pdfplumber.open(path) as pdf:
                return None, [("", _page(page, good, look_at)) for page in pdf.pages[:3]]
        except CannotRead:
            return None, []


# Remembers the drawings, so a click doesn't draw everything again. NEVER use it for ID cards: they
# must be gone after the decision, also from here.
draw_once = st.cache_data(show_spinner=False, max_entries=40)(draw)


def _page(page, good: tuple[str, ...], look_at: tuple[str, ...]) -> Image.Image:
    drawing = page.to_image(resolution=110)
    for values, color, width in ((good, GREEN, 1), (look_at, RED, 3)):
        for value in values:
            if len(value) < SHORTEST:
                continue
            words = r"\s+".join(re.escape(word) for word in value.split())
            for found in page.search(words):
                box = (found["x0"] - 2, found["top"] - 2, found["x1"] + 2, found["bottom"] + 2)
                drawing.draw_rect(box, fill=(*color, 28), stroke=color, stroke_width=width)
    return drawing.annotated.convert("RGB")


def _small(picture: Image.Image) -> Image.Image:
    picture.thumbnail((WIDE_ENOUGH, WIDE_ENOUGH))
    return picture


def _mail(path: Path) -> tuple[str, list[tuple[str, Image.Image]]]:
    mail, pictures = read_mail(path), []
    for name, content in mail.attachments:
        if "." + name.rpartition(".")[2].lower() in VIDEOS:
            pictures += [(f"{name}, second {second:.1f}", picture) for second, picture in best_pictures(content)]
        else:
            pictures.append((name, _small(open_photo(content))))
    return f"From: {mail.sender}\n{mail.text}", pictures
