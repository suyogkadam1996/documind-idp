"""Step 4: does the invoice fit to what WE know? Supplier list, orders, earlier invoices.

An invoice can be perfect on paper and still be wrong: never ordered, already booked, or with the
bank account of a thief. Only our own records can show that.
"""

import csv
import re
from pathlib import Path

import psycopg

from .checks import Check, squeeze, to_values
from .claim import Claim, Known, Order
from .invoice import Invoice

PROJECT = Path(__file__).resolve().parent.parent
FILES = PROJECT / "data" / "records"

SUPPLIER = "We know this supplier"
BANK = "The bank account is the one we know"
BOOKED = "This invoice was not booked before"
ORDER = "We ordered this"
AMOUNT = "The amount is what we ordered"
SECOND = "The order has no other invoice"

# With a good reason, a person may book an invoice although one of these says no: small things are
# bought without an order, and prices change. Everything else must be put right first.
A_PERSON_MAY_ALLOW = {ORDER, AMOUNT, SECOND}


def prepare(conn: psycopg.Connection, folder: Path = FILES):
    """Create the tables and load everything we know from the CSV files. All or nothing."""
    with conn.transaction():
        for file in sorted((PROJECT / "db").glob("*.sql")):
            conn.execute(file.read_text(encoding="utf-8"))
        for row in _rows(folder / "suppliers.csv"):
            conn.execute("INSERT INTO suppliers (name, iban) VALUES (%(name)s, %(iban)s)"
                         " ON CONFLICT (name) DO UPDATE SET iban = excluded.iban", row)
        for row in _rows(folder / "orders.csv"):
            conn.execute(
                "INSERT INTO orders VALUES (%(our_reference)s, %(supplier_order_no)s,"
                " (SELECT id FROM suppliers WHERE name = %(supplier)s), %(net_total)s)"
                " ON CONFLICT (our_reference) DO UPDATE SET net_total = excluded.net_total,"
                " supplier_order_no = excluded.supplier_order_no, supplier_id = excluded.supplier_id", row)
        for row in _rows(folder / "contract_rules.csv"):
            conn.execute("INSERT INTO contract_rules VALUES (%(rule)s, %(most)s)"
                         " ON CONFLICT (rule) DO UPDATE SET most = excluded.most", row)
        for row in _rows(folder / "applicants.csv"):
            conn.execute("INSERT INTO applicants (name, birth_date, company) VALUES (%(name)s, %(birth_date)s,"
                         " %(company)s) ON CONFLICT (name, birth_date) DO UPDATE SET company = excluded.company", row)
        for row in _rows(folder / "sales_orders.csv"):
            conn.execute("INSERT INTO sales_orders VALUES (%(number)s, %(customer)s, %(email)s, %(article)s, %(goods)s,"
                         " %(quantity)s, %(unit_price)s) ON CONFLICT (number) DO UPDATE SET customer = excluded.customer,"
                         " email = excluded.email, article = excluded.article, goods = excluded.goods,"
                         " quantity = excluded.quantity, unit_price = excluded.unit_price", row)


def _rows(file: Path) -> list[dict]:
    with open(file, encoding="utf-8", newline="") as lines:
        return [{name: value or None for name, value in row.items()} for row in csv.DictReader(lines)]


def number_key(invoice_number: str) -> str:
    """"RE-2026-1187" and "re-2026- 1187" are the same invoice."""
    return re.sub(r"\s", "", invoice_number).casefold()


def find_supplier(conn, invoice: Invoice) -> tuple[int, str] | None:
    """(id, bank account). Only the exact name counts: "Brettner & Son" could be a thief."""
    for id_, name, iban in conn.execute("SELECT id, name, iban FROM suppliers").fetchall():
        if invoice.supplier and squeeze(name, " ") == squeeze(invoice.supplier, " "):
            return id_, iban
    return None


def find_order(conn, invoice: Invoice, supplier_id: int) -> tuple | None:
    """(our reference, net total). Suppliers print our number, their own, or both."""
    if not invoice.order_number:
        return None
    return conn.execute(
        "SELECT our_reference, net_total FROM orders WHERE supplier_id = %s"
        " AND lower(%s) IN (lower(our_reference), lower(supplier_order_no))",
        (supplier_id, invoice.order_number)).fetchone()


def check_records(conn, invoice: Invoice, document_id: int) -> list[Check]:
    supplier = find_supplier(conn, invoice)
    if supplier is None:
        why = f'"{invoice.supplier}" is not in our supplier list' if invoice.supplier else "no supplier was found"
        # Without the supplier, nothing else can be compared.
        return [Check(SUPPLIER, False, why, ("supplier",)),
                *(Check(name, None) for name in (BANK, BOOKED, ORDER, AMOUNT, SECOND))]
    supplier_id, known_iban = supplier
    return [Check(SUPPLIER, True), _bank(invoice, known_iban),
            _not_booked(conn, invoice, supplier_id, document_id),
            *_order(conn, invoice, supplier_id, document_id)]


def _bank(invoice: Invoice, known_iban: str) -> Check:
    if not invoice.iban:
        return Check(BANK, None)
    if squeeze(invoice.iban, "") == squeeze(known_iban, ""):
        return Check(BANK, True)
    return Check(BANK, False, f"we always pay to {known_iban}. First look if it was read correctly. If yes, call the"
                              " supplier on the number you already have, never on a number from this invoice", ("iban",))


def _not_booked(conn, invoice: Invoice, supplier_id: int, document_id: int) -> Check:
    if not invoice.invoice_number:
        return Check(BOOKED, None)
    earlier = conn.execute(
        "SELECT document_id FROM bookings WHERE supplier_id = %s AND invoice_number = %s AND document_id <> %s",
        (supplier_id, number_key(invoice.invoice_number), document_id)).fetchone()
    if earlier is None:
        return Check(BOOKED, True)
    return Check(BOOKED, False, f"{invoice.invoice_number} was already booked with document {earlier[0]}",
                 ("invoice number",))


def _order(conn, invoice: Invoice, supplier_id: int, document_id: int) -> list[Check]:
    order = find_order(conn, invoice, supplier_id)
    if order is None:
        why = (f"we have no order {invoice.order_number} with this supplier" if invoice.order_number
               else "there is no order number on the invoice")
        return [Check(ORDER, False, why, ("order number",)), Check(AMOUNT, None), Check(SECOND, None)]

    reference, ordered = order
    net = to_values(invoice.fields())[0].get("net total")
    if net is None:
        amount = Check(AMOUNT, None)
    elif net == ordered:
        amount = Check(AMOUNT, True)
    else:
        amount = Check(AMOUNT, False, f"{reference} was for {ordered}, the invoice says {net}", ("net total",))

    other = conn.execute("SELECT document_id FROM bookings WHERE order_reference = %s AND document_id <> %s",
                         (reference, document_id)).fetchone()
    second = Check(SECOND, True) if other is None else Check(
        SECOND, False, f"{reference} was already invoiced with document {other[0]}", ("order number",))
    return [Check(ORDER, True), amount, second]


def book(conn, document_id: int, invoice: Invoice):
    """Write the invoice into the accounting system. The database refuses the same invoice twice."""
    values, _ = to_values(invoice.fields())
    supplier_id, _ = find_supplier(conn, invoice)
    order = find_order(conn, invoice, supplier_id)
    conn.execute(
        "INSERT INTO bookings (document_id, supplier_id, invoice_number, order_reference, invoice_date,"
        " due_date, net_total, vat_amount, total, iban) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (document_id, supplier_id, number_key(invoice.invoice_number), order and order[0],
         values["invoice date"], values.get("due date"), values["net total"], values["vat amount"],
         values["total"], invoice.iban))


def contract_limits(conn) -> dict:
    return dict(conn.execute("SELECT rule, most FROM contract_rules").fetchall())


def applicants(conn) -> list[tuple]:
    return conn.execute("SELECT id, name, birth_date, company FROM applicants").fetchall()


def sales_order(conn, number: str | None) -> Order | None:
    row = number and conn.execute("SELECT number, customer, email, article, goods, quantity, unit_price"
                                  " FROM sales_orders WHERE lower(number) = lower(%s)", (number,)).fetchone()
    return Order(*row) if row else None


def known_about_claim(conn, claim: Claim, document_id: int) -> Known:
    """Compared only with EARLIER documents: the honest customer was first, the copy came later."""
    earlier, others = [], []
    for id_, order_number, status, pictures in conn.execute(
            "SELECT id, form ->> 'order_number', status, form -> 'pictures' FROM documents"
            " WHERE kind = 'claim' AND form IS NOT NULL AND id < %s ORDER BY id", (document_id,)).fetchall():
        if order_number and order_number == claim.order_number:
            if status != "rejected":
                earlier.append(id_)
        else:
            others += [(id_, picture["prints"]) for picture in pictures]
    return Known(sales_order(conn, claim.order_number), tuple(earlier), tuple(others))
