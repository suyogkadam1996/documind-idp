"""The exam itself is tested with an AI that reads perfectly. And once the real results are there,
they are a gate: a change that makes the system worse can't go through unnoticed."""

import json
import re

import psycopg
import pytest

from documind import exam, inbox
from documind.exam import QUESTIONS, compare_fields, judge, same
from documind.invoice import Invoice
from documind.pdf import read_text
from documind.records import prepare

BY_FILE = {question["file"]: question for question in QUESTIONS}


class PerfectAI:
    """Knows the right answers and copies them, without falling for a trick."""

    def __init__(self, question: dict):
        from types import SimpleNamespace
        self.question, self.reply = question, SimpleNamespace
        self.chat = SimpleNamespace(completions=self)

    def create(self, messages, **_):
        asked, fields = messages[0]["content"], self.question["fields"] or {}
        content = messages[1]["content"]
        if asked.startswith("What kind"):
            answer = {"kind": "contract" if self.question["kind"] == "contract" else "other"}
        elif asked.startswith("You read contracts"):
            answer = self.contract(content, fields or {
                "provider": "Nordkopia Office Rental", "customer": "OakRoom Furniture", "start_date": "1 February 2027",
                "term": "72 months", "notice_period": "1 month", "monthly_price": "210.00 EUR"})
        elif asked.startswith("You read invoices"):
            answer = fields
        elif asked.startswith("A customer writes"):
            order = re.search(r"SO-\d+", content)[0]
            answer = {"order_number": order, "damaged_pieces": "one", "damage": "broken", **fields}
        elif asked.startswith("You describe"):
            seen = self.question.get("seen", ["none"])[0]
            answer = {"pictures": [{"goods": self.question.get("goods", "chair"), "damage": seen,
                                    "damaged_pieces": int(seen != "none"), "what": ""}]}
        else:
            number = self.question["file"][6]
            answer = {"order_number": fields.get("parcel_order_number", f"SO-210{int(number) - 3}"),
                      "delivered_on": fields.get("delivered_on", "28 December 2026")}
        text = json.dumps(answer)
        return self.reply(choices=[self.reply(message=self.reply(content=text))])

    @staticmethod
    def contract(text: str, fields: dict) -> dict:
        sentences = re.split(r"(?<=[a-z)]\.)\s+", " ".join(text.split()))
        return {name: {"value": value, "sentence": next((s for s in sentences if value and value in s), None)}
                for name, value in fields.items()}


@pytest.fixture(scope="module")
def perfect_marks(database_url):
    """The whole exam, once, in its own database."""
    server = database_url.rpartition("/")[0]
    with psycopg.connect(database_url, autocommit=True) as conn:
        conn.execute("DROP DATABASE IF EXISTS documind_exam_test WITH (FORCE)")
        conn.execute("CREATE DATABASE documind_exam_test")
    marks = {}
    with psycopg.connect(f"{server}/documind_exam_test", autocommit=True) as conn:
        prepare(conn, exam.RECORDS)
        for question in QUESTIONS:
            document, _ = inbox.add(conn, exam.DOCUMENTS / question["file"], lambda q=question: PerfectAI(q))
            marks[question["file"]] = judge(question, document) | {"seconds": 1}
    return marks


def test_perfect_reading_gets_perfect_marks(perfect_marks):
    """ID cards are read without an AI, so there the real mistakes of the text recogniser count."""
    bad = {file: mark for file, mark in perfect_marks.items()
           if mark["outcome"] != "right" or (mark["wrong"] and BY_FILE[file]["kind"] != "id card")}
    assert not bad, json.dumps(bad, indent=1, ensure_ascii=False)
    assert all(reached for name, _, reached in exam.summary(perfect_marks) if "ID cards" not in name)


def test_right_answers_are_really_printed():
    for question in QUESTIONS:
        if question["group"] == "invoice, PDF":
            text = " ".join(read_text(exam.DOCUMENTS / question["file"]).split())
            for name in ("invoice_number", "iban", "total", "vat_amount"):
                assert question["fields"][name] in text, (question["file"], name)


# --- the marks

@pytest.mark.parametrize("right, copied, expected", [
    ("1.106,60", "1.106,60 €", True), ("1.106,60", "1106.60", True), ("1.106,60", "1.106,06", False),
    ("17.12.2026", "2026-12-17", True), ("Dec 19, 2026", "19.12.2026", True), ("Holz AG", "holz ag.", True),
    ("Holz AG", "Holz", False), (None, "x", False), ("x", None, False), (None, None, True), ("two", "2", True)])
def test_same(right, copied, expected):
    assert same("anything", right, copied) is expected


def test_euro_sign_is_the_same_as_eur():
    """The first marking called a perfect booking WRONG because of this."""
    assert same("currency", "EUR", "€") and not same("currency", "EUR", "USD")


def document(status, fields=None, **changes):
    question = BY_FILE["invoice_01.pdf"]
    form = Invoice.model_validate({**(fields or question["fields"]), **changes})
    from documind.kinds import INVOICE
    return inbox.Document(1, "x", status, "", INVOICE, form, [], None)


def test_wrong_bookings_are_wrong():
    good, bad = BY_FILE["invoice_01.pdf"], BY_FILE["invoice_06.pdf"]
    assert judge(good, document("booked"))["outcome"] == "right"
    assert judge(good, document("booked", total="1.316,58"))["outcome"] == "WRONG"
    assert judge(good, document("waiting"))["outcome"] == "stopped"
    assert judge(bad, document("booked", bad["fields"]))["outcome"] == "WRONG"


def test_missing_and_invented_fields_are_counted():
    question = BY_FILE["invoice_01.pdf"]
    count, wrong = compare_fields(question, document("waiting").form)
    assert not wrong
    lost, wrong = compare_fields(question, document("waiting", lines=question["fields"]["lines"][:1]).form)
    assert lost == count and len(wrong) == 4                    # one line with four fields
    assert len(compare_fields(question, None)[1]) == count       # not read at all: everything is wrong


# --- the gate

@pytest.mark.skipif(not exam.RESULTS.exists(), reason="the exam was not taken yet")
def test_real_results_are_good_enough():
    results = exam.load()
    assert results["fingerprint"] == exam.fingerprint(), "Something changed. Take the exam again: scripts/exam.py --restart"
    assert set(results["marks"]) == set(BY_FILE), "The exam is not finished"
    assert not [file for file, mark in results["marks"].items() if mark["outcome"] == "WRONG"]
    # ID cards and claims missed their goals in the first exam (docs/decisions/0008-exam.md).
    missed = {name for name, _, reached in exam.summary(results["marks"]) if not reached}
    assert missed <= {"Fields read correctly, ID cards", "Fields read correctly, claims"}
