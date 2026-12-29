"""The desk where documents arrive, wait for a person, and get booked.

    new  ->  booked      every check said yes, nobody had to type anything
         ->  waiting     Petra corrects, approves or rejects  ->  booked or rejected

"Booked" means: written into the accounting system (simulated by the table bookings).
There is only ONE function that books, _book(), and the database refuses the same invoice twice.
"""

import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from .ai import MessageRefused
from .checks import Check, check_invoice, is_printed, is_ready, to_values
from .invoice import Invoice
from .pdf import CannotRead
from .reading import find_fields, open_page
from .records import A_PERSON_MAY_ALLOW, check_records, find_order, find_supplier, number_key

ROBOT = "DocuMind"  # the name in the list of decisions when no person was needed


class NotPossible(Exception):
    """This decision isn't allowed now. The message says why."""


@dataclass(frozen=True)
class Document:
    id: int
    file_name: str
    status: str
    page_text: str | None
    invoice: Invoice | None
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
    fingerprint = hashlib.sha256(file).hexdigest()
    created = conn.execute(
        "INSERT INTO documents (file_name, file, fingerprint) VALUES (%s, %s, %s)"
        " ON CONFLICT (fingerprint) DO NOTHING RETURNING id", (Path(path).name, file, fingerprint)).fetchone()
    id_ = (created or conn.execute("SELECT id FROM documents WHERE fingerprint = %s", (fingerprint,)).fetchone())[0]
    if find(conn, id_).status != "new":
        return find(conn, id_), True

    page = invoice = problem = None
    try:
        page = open_page(path)
        invoice = find_fields(page, connect)
    except (CannotRead, MessageRefused) as error:
        problem = str(error)
    with conn.transaction():
        # "AND status": if two programs read the same file, only the first one goes on.
        mine = conn.execute(
            "UPDATE documents SET status = 'waiting', page_text = %s, is_picture = %s, invoice = %s,"
            " problem = %s"
            " WHERE id = %s AND status = 'new' RETURNING id",
            (page and page.text, bool(page and page.is_picture), Jsonb(invoice.model_dump()) if invoice else None, problem, id_)).fetchone()
    if mine and invoice:
        _check_and_book(conn, id_, ROBOT, "every check said yes")
    return find(conn, id_), False


# --- what a person can do

def correct(conn, id_: int, name: str, value: str | None, who: str) -> Document:
    """The AI misread a field: put in what is really printed. Then everything is checked again.

    The new value must be on the page too. So a person can repair the AI's mistake, but can't
    quietly change what the supplier wrote. On a scan or photo our code can't look it up, so there
    the person's word counts, and it is written down who said it.
    """
    document = _waiting(conn, id_)
    if document.invoice is None:
        raise NotPossible(f"There are no fields to correct. {document.problem}")
    try:
        invoice = document.invoice.corrected(name, value)
    except KeyError:
        raise NotPossible(f'There is no field "{name}". Fields: {", ".join(document.invoice.fields())}') from None
    old, new = document.invoice.fields()[name], invoice.fields()[name]  # new: without extra spaces
    if new and not document.is_picture and not is_printed(name, new, document.page_text):
        raise NotPossible(f'"{new}" is not printed on the page. If the supplier made the mistake, reject the'
                          " invoice and ask for a new one.")
    with conn.transaction():
        _lock(conn, id_)
        confirmed = sorted(document.confirmed | {name}) if document.is_picture else []
        conn.execute("UPDATE documents SET invoice = %s, confirmed = %s WHERE id = %s",
                     (Jsonb(invoice.model_dump()), Jsonb(confirmed), id_))
        _note(conn, id_, who, "correct", f"{name}: {old or '-'} -> {new or '-'}")
    _check_and_book(conn, id_, who, "every check said yes after the correction")
    return find(conn, id_)


def approve(conn, id_: int, reason: str, who: str) -> Document:
    """Book it although we didn't order it like this. Wrong sums or accounts can't be approved."""
    _needs_reason(reason)
    document = _waiting(conn, id_)
    if document.invoice is None:
        raise NotPossible(f"There is nothing to book. {document.problem}")
    checks = _check(conn, document)
    in_the_way = [check for check in checks if check.ok is not True and check.name not in A_PERSON_MAY_ALLOW]
    if in_the_way:
        raise NotPossible("This can't be approved. " + "; ".join(
            f"{check.name}: {check.problem or 'could not be checked'}" for check in in_the_way))
    if not _book(conn, document, checks, who, "approve", reason):
        raise NotPossible("This invoice was already booked.")
    return find(conn, id_)


def reject(conn, id_: int, reason: str, who: str) -> Document:
    _needs_reason(reason)
    _waiting(conn, id_)
    with conn.transaction():
        _lock(conn, id_)
        conn.execute("UPDATE documents SET status = 'rejected' WHERE id = %s", (id_,))
        _note(conn, id_, who, "reject", reason)
    return find(conn, id_)


# --- looking things up

def find(conn, id_: int) -> Document:
    row = conn.execute("SELECT id, file_name, status, page_text, invoice, checks, problem,"
                       " is_picture, confirmed"
                       " FROM documents WHERE id = %s", (id_,)).fetchone()
    if row is None:
        raise NotPossible(f"There is no document {id_}.")
    *start, invoice, checks, problem, is_picture, confirmed = row
    return Document(*start, Invoice.model_validate(invoice) if invoice else None,
                    [Check(**{**check, "fields": tuple(check["fields"])}) for check in checks],
                    problem, is_picture, frozenset(confirmed))


def all_documents(conn) -> list[Document]:
    """The ones that need a person come first."""
    ids = conn.execute("SELECT id FROM documents ORDER BY status NOT IN ('waiting', 'new'), id").fetchall()
    return [find(conn, id_) for (id_,) in ids]


def decisions(conn, id_: int) -> list[tuple]:
    return conn.execute("SELECT at, who, action, note FROM decisions WHERE document_id = %s ORDER BY id",
                        (id_,)).fetchall()


def bookings(conn) -> list[tuple]:
    return conn.execute(
        "SELECT b.document_id, s.name, d.invoice ->> 'invoice_number', b.order_reference, b.total, b.due_date"
        " FROM bookings b JOIN suppliers s ON s.id = b.supplier_id JOIN documents d ON d.id = b.document_id"
        " ORDER BY b.booked_at, b.document_id").fetchall()


# --- inside

def _check(conn, document: Document) -> list[Check]:
    """Both kinds of checks, always fresh: since the last time, a twin may have been booked."""
    checks = check_invoice(document.invoice, document.page_text, is_picture=document.is_picture,
                           confirmed=document.confirmed)
    checks += check_records(conn, document.invoice, document.id)
    conn.execute("UPDATE documents SET checks = %s WHERE id = %s",
                 (Jsonb(json.loads(json.dumps([asdict(check) for check in checks]))), document.id))
    return checks


def _check_and_book(conn, id_: int, who: str, note: str):
    document = find(conn, id_)
    checks = _check(conn, document)
    if is_ready(checks) and not _book(conn, document, checks, who, "book", note):
        _check(conn, document)  # a twin was faster: show that in the checks


def _book(conn, document: Document, checks: list[Check], who: str, action: str, note: str) -> bool:
    """Write the invoice into the accounting system, exactly once. False: it is already there."""
    invoice, (values, _) = document.invoice, to_values(document.invoice.fields())
    supplier_id, _ = find_supplier(conn, invoice)
    order = find_order(conn, invoice, supplier_id)
    try:
        with conn.transaction():  # booking, status and note: all of them or none
            _lock(conn, document.id, unchanged=invoice)
            conn.execute(
                "INSERT INTO bookings (document_id, supplier_id, invoice_number, order_reference, invoice_date,"
                " due_date, net_total, vat_amount, total, iban) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (document.id, supplier_id, number_key(invoice.invoice_number), order and order[0],
                 values["invoice date"], values.get("due date"), values["net total"], values["vat amount"],
                 values["total"], invoice.iban))
            conn.execute("UPDATE documents SET status = 'booked' WHERE id = %s", (document.id,))
            _note(conn, document.id, who, action, note)
    except psycopg.errors.UniqueViolation:
        return False
    return True


def _waiting(conn, id_: int) -> Document:
    document = find(conn, id_)
    if document.status != "waiting":
        reason = "It was not read yet. Add the file again." if document.status == "new" else f"It is {document.status}."
        raise NotPossible(f"Document {id_} doesn't wait for a decision. {reason}")
    return document


def _lock(conn, id_: int, unchanged: Invoice | None = None):
    """Hold the document until the transaction ends, so two people can't decide at the same time."""
    status, invoice = conn.execute("SELECT status, invoice FROM documents WHERE id = %s FOR UPDATE", (id_,)).fetchone()
    if status != "waiting" or (unchanged and Invoice.model_validate(invoice) != unchanged):
        raise NotPossible(f"Somebody else just changed document {id_}. Look at it again.")


def _note(conn, id_: int, who: str, action: str, note: str):
    conn.execute("INSERT INTO decisions (document_id, who, action, note) VALUES (%s, %s, %s, %s)",
                 (id_, who, action, note))


def _needs_reason(reason: str):
    if not reason.strip():
        raise NotPossible("Please write a reason. Somebody may ask about it in a year.")
