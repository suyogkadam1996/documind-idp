"""An email with attachments, saved as a file (.eml). Damage claims arrive like this."""

from dataclasses import dataclass
from datetime import date
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr
from pathlib import Path

from .pdf import CannotRead

LONGEST_TEXT = 10_000    # signs
MOST_ATTACHMENTS = 8


@dataclass(frozen=True)
class Mail:
    sender: str                               # only the address, in small letters
    sent: date
    text: str                                 # subject and message
    attachments: tuple[tuple[str, bytes], ...]


def read_mail(path: str | Path) -> Mail:
    message = BytesParser(policy=policy.default).parsebytes(Path(path).read_bytes())
    try:
        sender = parseaddr(str(message["From"] or ""))[1].lower()
        body = message.get_body(preferencelist=("plain",))
        text = f"{message['Subject'] or ''}\n{body.get_content() if body else ''}".strip()
        sent = message["Date"].datetime.date()
        attachments = tuple((part.get_filename() or "attachment", part.get_content())
                            for part in message.iter_attachments()
                            if part.get_content_maintype() in ("image", "video"))
    except (AttributeError, LookupError, ValueError, UnicodeError) as error:
        raise CannotRead("The email is damaged.") from error
    if "@" not in sender or not text:
        raise CannotRead("The email has no sender or no text.")
    if len(text) > LONGEST_TEXT or len(attachments) > MOST_ATTACHMENTS:
        raise CannotRead("The email is too long or has too many attachments.")
    return Mail(sender, sent, text, attachments)
