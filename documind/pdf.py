"""Step 1: get the text out of a PDF. No AI is needed for this.

TWO KINDS OF PDF
  Made by a program   the letters are stored in the file, so we can copy them exactly.
  A scan or photo     the file only holds a picture. There are no letters to copy.

This file handles the first kind. The second kind is read in documind/pictures.py.
"""

from pathlib import Path

import pdfplumber
from pdfminer.pdfexceptions import PDFException
from pdfplumber.utils.exceptions import PdfminerException

from .tricks import invisible_words, mostly_a_picture

MAX_PAGES = 5
FEWEST_LETTERS = 20  # a page with fewer letters is a picture, or empty


class CannotRead(Exception):
    """We can't get text out of this file. The message says why; a person must look."""


class NoText(CannotRead):
    """The PDF is fine, but at least one page is only a picture."""


def read_text(path: str | Path) -> str:
    """All text of the PDF. Columns stay columns: spaces are kept where the page has gaps."""
    try:
        with pdfplumber.open(path) as pdf:
            if len(pdf.pages) > MAX_PAGES:
                raise CannotRead(f"The file has {len(pdf.pages)} pages, more than {MAX_PAGES}.")
            for number, page in enumerate(pdf.pages, start=1):
                if mostly_a_picture(page):
                    raise NoText(f"Page {number} is a picture.")
                if hidden := invisible_words(page):
                    raise CannotRead(f"Page {number} contains text that nobody can see: {' '.join(hidden[:12])}...")
            pages = [page.extract_text(layout=True) or "" for page in pdf.pages]
    except FileNotFoundError:
        raise CannotRead(f"There is no file {path}.") from None
    except (PDFException, PdfminerException) as error:
        raise CannotRead("The file is damaged, locked with a password, or not a PDF.") from error

    for number, page in enumerate(pages, start=1):
        # One unreadable page is enough to stop: an amount could be on it.
        if len("".join(page.split())) < FEWEST_LETTERS:
            raise NoText(f"Page {number} has no text inside. It is probably a scan or a photo.")
    lines = [line.rstrip() for page in pages for line in page.splitlines()]
    return "\n".join(line for line in lines if line)
