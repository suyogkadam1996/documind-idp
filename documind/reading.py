"""Chooses the right way to read a file.

    PDF with text inside   ->  copy the letters, a text AI finds the fields
    scan or photo          ->  an AI looks at the picture, a text recogniser is the second reader
    email (.eml)           ->  a damage claim with photos, videos and screenshots (documind/claim.py)
"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .invoice import Invoice, read_invoice, see_invoice
from .mail import Mail, read_mail
from .pdf import NoText, read_text
from .pictures import PHOTOS, as_jpeg, load_pictures, recognise_text


@dataclass(frozen=True)
class Page:
    text: str               # PDF: the exact letters. Picture: what Reader 2 recognised.
    pictures: list[bytes]   # empty for a PDF with text inside
    mail: Mail | None = None

    @property
    def is_picture(self) -> bool:
        return bool(self.pictures)


def open_page(path: str | Path) -> Page:
    """Everything that is possible without an AI. Raises CannotRead."""
    if Path(path).suffix.lower() == ".eml":
        mail = read_mail(path)
        return Page(mail.text, [], mail)
    if Path(path).suffix.lower() not in PHOTOS:
        try:
            return Page(read_text(path), [])
        except NoText:
            pass
    pictures = load_pictures(path)
    # Reader 2 goes first: if it finds nothing, the picture is too bad, and we don't ask the AI.
    return Page(recognise_text(pictures), [as_jpeg(picture) for picture in pictures])


def find_fields(page: Page, connect: Callable) -> Invoice:
    client = connect()
    return see_invoice(client, page.pictures) if page.is_picture else read_invoice(client, page.text)
