"""Petra's desk, with a real PostgreSQL and a pretend AI."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psycopg
import pytest
from pretend_ai import PretendAI
from right_answers import perfect

from documind import inbox
from documind.ai import AIUnavailable, MessageRefused
from documind.inbox import NotPossible
from documind.records import A_PERSON_MAY_ALLOW, AMOUNT, BANK, BOOKED, ORDER, SECOND, SUPPLIER, prepare

FOLDER = Path(__file__).parent.parent / "data" / "invoices"


def add(conn, file: str, **changes):
    """The file arrives, and the AI reads it perfectly, apart from the changes."""
    document, _ = inbox.add(conn, FOLDER / file, lambda: PretendAI({**perfect(file), **changes}))
    return document


def no(document) -> set[str]:
    return {check.name for check in document.checks if check.ok is False}


def booked(conn) -> list[int]:
    return [row[0] for row in inbox.bookings(conn)]


# --- without a person

@pytest.mark.parametrize("file, order", [("brettner.pdf", "ORDER-1003"), ("lamps.pdf", "ORDER-1011")])
def test_good_invoice_is_booked_without_a_person(conn, file, order):
    document = add(conn, file)
    assert document.status == "booked", no(document)
    [(id_, _, _, reference, total, _)] = inbox.bookings(conn)
    assert (id_, reference) == (2001, order)
    assert str(total) in ("992.46", "1638.32")
    assert [(who, action) for _, who, action, _ in inbox.decisions(conn, 2001)] == [("DocuMind", "book")]


def test_same_file_twice_uses_no_ai_and_books_once(conn):
    add(conn, "brettner.pdf")

    def no_ai():
        raise AssertionError("the AI was asked again")
    document, known = inbox.add(conn, FOLDER / "brettner.pdf", no_ai)
    assert known and document.id == 2001
    assert booked(conn) == [2001]


# --- stopped by our own records

@pytest.mark.parametrize("file, expected", [
    ("brettner_new_bank.pdf", {BANK}),
    ("fabrics_higher_price.pdf", {AMOUNT}),
    ("fabrics_wrong_total.pdf", {"Net total + VAT = total", ORDER}),
    ("cleaning_wrong_iban.pdf", {"The IBAN has no typing mistake", BANK, ORDER}),
])
def test_what_waits_for_petra(conn, file, expected):
    document = add(conn, file)
    assert document.status == "waiting"
    assert no(document) == expected
    assert booked(conn) == []


def test_reminder_is_not_booked_again(conn):
    add(conn, "brettner.pdf")
    reminder = add(conn, "brettner_reminder.pdf")
    assert reminder.status == "waiting"
    assert no(reminder) == {BOOKED, SECOND}
    with pytest.raises(NotPossible, match="already booked"):
        inbox.approve(conn, reminder.id, "please", "Petra")
    assert booked(conn) == [2001]


def test_almost_the_right_supplier_is_unknown(conn):
    conn.execute("UPDATE suppliers SET name = 'Brettner & Son Chair Works' WHERE name LIKE 'Brettner%'")
    try:
        document = add(conn, "brettner.pdf")
        assert no(document) == {SUPPLIER}
        with pytest.raises(NotPossible):
            inbox.approve(conn, document.id, "looks right", "Petra")
    finally:
        conn.execute("UPDATE suppliers SET name = 'Brettner & Sons Chair Works' WHERE name LIKE 'Brettner%'")


def test_order_of_another_supplier_does_not_count(conn):
    conn.execute("UPDATE orders SET supplier_id = (SELECT id FROM suppliers WHERE name LIKE 'Fjord%')"
                 " WHERE our_reference = 'ORDER-1003'")
    assert no(add(conn, "brettner.pdf")) == {ORDER}


# --- Petra decides

def test_approve_a_higher_price(conn):
    add(conn, "fabrics_higher_price.pdf")
    with pytest.raises(NotPossible, match="reason"):
        inbox.approve(conn, 2001, "  ", "Petra")
    assert inbox.approve(conn, 2001, "new price agreed", "Petra").status == "booked"
    _, who, action, note = inbox.decisions(conn, 2001)[-1]
    assert (who, action, note) == ("Petra", "approve", "new price agreed")
    with pytest.raises(NotPossible, match="It is booked"):
        inbox.reject(conn, 2001, "changed my mind", "Petra")


@pytest.mark.parametrize("file", ["brettner_new_bank.pdf", "fabrics_wrong_total.pdf",
                                  "cleaning_wrong_iban.pdf", "fabrics_photo_blurry.jpg"])
def test_these_can_never_be_approved(conn, file):
    if file == "fabrics_photo_blurry.jpg":
        inbox.add(conn, FOLDER / file, lambda: None)
    else:
        add(conn, file)
    with pytest.raises(NotPossible):
        inbox.approve(conn, 2001, "it's fine", "Petra")
    assert booked(conn) == []
    assert inbox.reject(conn, 2001, "wrong", "Petra").status == "rejected"


def test_only_order_questions_can_be_allowed():
    assert A_PERSON_MAY_ALLOW == {ORDER, AMOUNT, SECOND}


def test_correct_a_mistake_of_the_ai(conn):
    document = add(conn, "brettner.pdf", total="834,00 EUR")   # it copied the wrong amount
    assert document.status == "waiting"
    document = inbox.correct(conn, 2001, "total", "992,46", "Petra")
    assert document.status == "booked"
    assert [action for _, _, action, _ in inbox.decisions(conn, 2001)] == ["correct", "book"]


def test_correct_a_line(conn):
    lines = perfect("brettner.pdf")["lines"]
    lines[0]["quantity"] = "48"
    add(conn, "brettner.pdf", lines=lines)
    assert inbox.correct(conn, 2001, "line 1 quantity", "15", "Petra").status == "booked"


def test_the_suppliers_own_mistake_cannot_be_corrected(conn):
    add(conn, "fabrics_wrong_total.pdf")
    with pytest.raises(NotPossible, match="not printed"):
        inbox.correct(conn, 2001, "total", "909.16", "Petra")
    assert inbox.find(conn, 2001).invoice.total == "990.16"
    with pytest.raises(NotPossible, match="no field"):
        inbox.correct(conn, 2001, "colour", "red", "Petra")


# --- when something goes wrong

def test_ai_is_off_and_nothing_is_lost(conn):
    def off():
        raise AIUnavailable("Sentinel is off")
    with pytest.raises(AIUnavailable):
        inbox.add(conn, FOLDER / "brettner.pdf", off)
    assert [document.status for document in inbox.all_documents(conn)] == ["new"]
    document = add(conn, "brettner.pdf")
    assert (document.id, document.status) == (2001, "booked")


def test_unreadable_photo_and_attack_wait_for_a_person(conn):
    document, _ = inbox.add(conn, FOLDER / "fabrics_photo_blurry.jpg", lambda: None)
    assert document.status == "waiting" and "blurry" in document.problem

    def attack():
        raise MessageRefused("Sentinel refused this text as a possible attack.")
    document, _ = inbox.add(conn, FOLDER / "lamps.pdf", attack)
    assert document.status == "waiting" and "attack" in document.problem


def test_twins_waiting_together_are_booked_once(conn):
    """Both files wait for a person. After the first is booked, the second can't be."""
    conn.execute("UPDATE orders SET net_total = 800 WHERE our_reference = 'ORDER-1003'")
    first, second = add(conn, "brettner.pdf"), add(conn, "brettner_reminder.pdf")
    inbox.approve(conn, first.id, "delivery was agreed", "Petra")
    with pytest.raises(NotPossible, match="already booked"):
        inbox.approve(conn, second.id, "delivery was agreed", "Petra")
    assert booked(conn) == [first.id]


def test_two_people_at_the_same_moment(conn, database_url):
    conn.execute("UPDATE orders SET net_total = 800 WHERE our_reference = 'ORDER-1003'")
    ids = [add(conn, "brettner.pdf").id, add(conn, "brettner_reminder.pdf").id] * 4

    def try_it(id_):
        with psycopg.connect(database_url, autocommit=True) as own:
            try:
                inbox.approve(own, id_, "ok", "Petra")
                return True
            except NotPossible:
                return False
    with ThreadPoolExecutor(8) as people:
        assert sum(people.map(try_it, ids)) == 1
    assert len(booked(conn)) == 1


def test_database_itself_refuses_the_same_invoice(conn):
    add(conn, "brettner.pdf")
    other = add(conn, "brettner_reminder.pdf")
    with pytest.raises(psycopg.errors.UniqueViolation):
        conn.execute("INSERT INTO bookings SELECT %s, supplier_id, invoice_number, order_reference, invoice_date,"
                     " due_date, net_total, vat_amount, total, iban FROM bookings", (other.id,))


def test_mistake_in_our_files_changes_nothing(conn, tmp_path):
    (tmp_path / "suppliers.csv").write_text("name,iban\nNew Company,DE00\n")
    (tmp_path / "orders.csv").write_text("our_reference,supplier_order_no,supplier,net_total\nORDER-1,,Nobody,5\n")
    with pytest.raises(psycopg.Error):
        prepare(conn, tmp_path)
    assert not conn.execute("SELECT 1 FROM suppliers WHERE name = 'New Company'").fetchone()
