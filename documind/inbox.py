"""The desk where documents arrive, wait for a person, and get booked.

    new  ->  booked      only invoices: every check said yes, nobody had to type anything
         ->  waiting     Petra corrects, approves or rejects  ->  booked, approved or rejected

"Booked" means: written into the accounting system (simulated by the table bookings).
There is only ONE function that finishes a document, _finish(). What it does for an invoice, a
contract or an ID card is written in documind/kinds.py.
"""

import hashlib
import json
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from .ai import MessageRefused
from .checks import Check, is_printed, is_ready
from .kinds import KINDS, Kind, Refused, recognise
from .pdf import CannotRead
from .reading import open_page

ROBOT = "DocuMind"  # the name in the list of decisions when no person was needed


class NotPossible(Exception):
    """This decision isn't allowed now. The message says why."""


@dataclass(frozen=True)
class Document:
    id: int
    file_name: str
    status: str
    page_text: str | None
    kind: Kind | None
    form: BaseModel | None                   # an Invoice, a Contract or an IdCard
    checks: list[Check]
    problem: str | None
    is_picture: bool = False
    confirmed: frozenset[str] = frozenset()  # fields a person has looked up on the picture


# --- a document arrives

def add(conn, path: str | Path, connect: Callable) -> tuple[Document, bool]:
    """Take in one file. Returns (document, was it already here?).

    connect: opens the way to the AI. It is only called when the AI is really needed.
    The file is saved BEFORE anything reads it. If the AI is off, the document stays "new", and
    adding the file again goes on from there.
    """
    try:
        file = Path(path).read_bytes()
    except OSError as error:
        raise NotPossible(f"Can't open {path}.") from error
    return _add(conn, Path(path), file, connect)


def add_file(conn, file_name: str, content: bytes, connect: Callable) -> tuple[Document, bool]:
    """The same for a file that is not on this computer, for example from the web app or the cloud."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / Path(file_name).name  # the ending tells what kind of file it is
        path.write_bytes(content)
        return _add(conn, path, content, connect)


def _add(conn, path: Path, file: bytes, connect: Callable) -> tuple[Document, bool]:
    fingerprint = hashlib.sha256(file).hexdigest()
    created = conn.execute(
        "INSERT INTO documents (file_name, file, fingerprint) VALUES (%s, %s, %s)"
        " ON CONFLICT (fingerprint) DO NOTHING RETURNING id", (path.name, file, fingerprint)).fetchone()
    id_ = (created or conn.execute("SELECT id FROM documents WHERE fingerprint = %s", (fingerprint,)).fetchone())[0]
    if find(conn, id_).status != "new":
        return find(conn, id_), True

    page = kind = form = problem = None
    try:
        page = open_page(path)
        kind = recognise(page, connect)
        form = kind.read(page, connect)
    except (CannotRead, MessageRefused) as error:
        problem = str(error)
    except Refused as error:
        conn.execute("DELETE FROM documents WHERE id = %s AND status = 'new'", (id_,))
        raise NotPossible(str(error)) from error
    # "AND status": if two programs read the same file, only the first one goes on.
    mine = conn.execute(
        "UPDATE documents SET status = 'waiting', page_text = %s, is_picture = %s, kind = %s, form = %s, problem = %s"
        " WHERE id = %s AND status = 'new' RETURNING id",
        (page and page.text, bool(page and page.is_picture), kind and kind.name,
         Jsonb(form.model_dump(mode="json")) if form else None, problem, id_)).fetchone()
    if mine and form:
        _check_and_finish(conn, id_, ROBOT, "every check said yes")
    return find(conn, id_), False


# --- what a person can do

def correct(conn, id_: int, name: str, value: str | None, who: str) -> Document:
    """The AI misread a field: put in what is really printed. Then everything is checked again.

    The new value must be on the page too. So a person can repair the AI's mistake, but can't
    quietly change what the supplier wrote. On a scan or photo our code can't look it up, so there
    the person's word counts, and it is written down who said it.
    """
    document = _waiting(conn, id_)
    if document.form is None:
        raise NotPossible(f"There are no fields to correct. {document.problem}")
    try:
        form = document.form.corrected(name, value)
    except KeyError:
        raise NotPossible(f'There is no field "{name}". Fields: {", ".join(document.form.fields())}') from None
    old, new = document.form.fields()[name], form.fields()[name]  # new: without extra spaces
    # A claim has a second place where values are printed: the screenshot of the delivery page.
    printed = f"{document.page_text}\n{getattr(form, 'screen_text', None) or ''}"
    if new and not document.is_picture and not is_printed(name, new, printed):
        raise NotPossible(f'"{new}" is not printed on the page. If the other side made the mistake, reject the'
                          " document and ask for a new one.")
    with conn.transaction():
        _lock(conn, id_)
        conn.execute("UPDATE documents SET form = %s, confirmed = %s WHERE id = %s",
                     (Jsonb(form.model_dump(mode="json")), Jsonb(sorted(document.confirmed | {name})), id_))
        # The notes are kept for years, so nothing personal from an ID card may be in them.
        _note(conn, id_, who, "correct", name if document.kind.private else f"{name}: {old or '-'} -> {new or '-'}")
    _check_and_finish(conn, id_, who, "every check said yes after the correction")
    return find(conn, id_)


def approve(conn, id_: int, reason: str, who: str) -> Document:
    """A person says yes. Which checks they may overrule depends on the kind of document."""
    _needs_reason(reason)
    document = _waiting(conn, id_)
    if document.form is None:
        raise NotPossible(f"There is nothing to approve. {document.problem}")
    checks = _check(conn, document)
    in_the_way = [check for check in checks if check.ok is not True and check.name not in document.kind.may_allow]
    if in_the_way:
        raise NotPossible("This can't be approved. " + "; ".join(
            f"{check.name}: {check.problem or 'could not be checked'}" for check in in_the_way))
    if not _finish(conn, document, who, "approve", reason):
        raise NotPossible("This invoice was already booked.")
    return find(conn, id_)


def reject(conn, id_: int, reason: str, who: str) -> Document:
    _needs_reason(reason)
    document = _waiting(conn, id_)
    with conn.transaction():
        _lock(conn, id_)
        conn.execute("UPDATE documents SET status = 'rejected' WHERE id = %s", (id_,))
        _note(conn, id_, who, "reject", reason)
        _forget(conn, document)
    return find(conn, id_)


# --- looking things up

def find(conn, id_: int) -> Document:
    row = conn.execute("SELECT id, file_name, status, page_text, kind, form, checks, problem,"
                       " is_picture, confirmed"
                       " FROM documents WHERE id = %s", (id_,)).fetchone()
    if row is None:
        raise NotPossible(f"There is no document {id_}.")
    *start, kind, form, checks, problem, is_picture, confirmed = row
    kind = KINDS.get(kind)
    return Document(*start, kind, kind.form.model_validate(form) if form else None,
                    [Check(**{**check, "fields": tuple(check["fields"])}) for check in checks],
                    problem, is_picture, frozenset(confirmed))


def all_documents(conn) -> list[Document]:
    """The ones that need a person come first."""
    ids = conn.execute("SELECT id FROM documents ORDER BY status NOT IN ('waiting', 'new'), id").fetchall()
    return [find(conn, id_) for (id_,) in ids]


def decisions(conn, id_: int) -> list[tuple]:
    return conn.execute("SELECT at, who, action, note FROM decisions WHERE document_id = %s ORDER BY id",
                        (id_,)).fetchall()


def all_decisions(conn) -> list[tuple]:
    """Everything that was decided, the newest first."""
    return conn.execute("SELECT at, document_id, who, action, note FROM decisions ORDER BY id DESC").fetchall()


def file_of(conn, id_: int) -> bytes | None:
    """The file as it arrived. None: it was an ID card and is deleted."""
    row = conn.execute("SELECT file FROM documents WHERE id = %s", (id_,)).fetchone()
    return row and row[0]


def bookings(conn) -> list[tuple]:
    return conn.execute(
        "SELECT b.document_id, s.name, d.form ->> 'invoice_number', b.order_reference, b.total, b.due_date"
        " FROM bookings b JOIN suppliers s ON s.id = b.supplier_id JOIN documents d ON d.id = b.document_id"
        " ORDER BY b.booked_at, b.document_id").fetchall()


def deadlines(conn) -> list[tuple]:
    """Our contracts, the most urgent one first."""
    return conn.execute("SELECT cancel_by, document_id, provider, monthly_price, ends, renewal FROM contracts"
                        " ORDER BY cancel_by").fetchall()


def claims(conn) -> list[tuple]:
    return conn.execute("SELECT c.document_id, o.customer, c.order_number, c.pieces, o.article, c.refund FROM claims c"
                        " JOIN sales_orders o ON o.number = c.order_number ORDER BY c.approved_at").fetchall()


# --- inside

def _check(conn, document: Document) -> list[Check]:
    """Always fresh: since the last time, a twin of this invoice may have been booked."""
    checks = document.kind.check(conn, document)
    conn.execute("UPDATE documents SET checks = %s WHERE id = %s",
                 (Jsonb(json.loads(json.dumps([asdict(check) for check in checks]))), document.id))
    return checks


def _check_and_finish(conn, id_: int, who: str, note: str):
    document = find(conn, id_)
    ready = is_ready(_check(conn, document))
    if ready and document.kind.alone and not _finish(conn, document, who, "book", note):
        _check(conn, document)  # a twin was faster: show that in the checks


def _finish(conn, document: Document, who: str, action: str, note: str) -> bool:
    """Write the result where it belongs, exactly once. False: this invoice is already booked."""
    try:
        with conn.transaction():  # result, status and note: all of them or none
            _lock(conn, document.id, unchanged=document)
            document.kind.finish(conn, document, who)
            conn.execute("UPDATE documents SET status = %s WHERE id = %s", (document.kind.done, document.id))
            _note(conn, document.id, who, action, note)
            _forget(conn, document)
    except psycopg.errors.UniqueViolation:
        return False
    return True


def _forget(conn, document: Document):
    """ID cards: after the decision, delete the picture and everything that was read from it."""
    if document.kind and document.kind.private:
        conn.execute("UPDATE documents SET file = NULL, file_name = '(deleted ID card)', page_text = NULL,"
                     " form = NULL, checks = '[]', confirmed = '[]' WHERE id = %s", (document.id,))


def _waiting(conn, id_: int) -> Document:
    document = find(conn, id_)
    if document.status != "waiting":
        reason = "It was not read yet. Add the file again." if document.status == "new" else f"It is {document.status}."
        raise NotPossible(f"Document {id_} doesn't wait for a decision. {reason}")
    return document


def _lock(conn, id_: int, unchanged: Document | None = None):
    """Hold the document until the transaction ends, so two people can't decide at the same time."""
    status, form = conn.execute("SELECT status, form FROM documents WHERE id = %s FOR UPDATE", (id_,)).fetchone()
    if status != "waiting" or (unchanged and form != unchanged.form.model_dump(mode="json")):
        raise NotPossible(f"Somebody else just changed document {id_}. Look at it again.")


def _note(conn, id_: int, who: str, action: str, note: str):
    conn.execute("INSERT INTO decisions (document_id, who, action, note) VALUES (%s, %s, %s, %s)",
                 (id_, who, action, note))


def _needs_reason(reason: str):
    if not reason.strip():
        raise NotPossible("Please write a reason. Somebody may ask about it in a year.")
