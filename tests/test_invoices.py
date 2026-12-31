"""The whole way: PDF -> text -> (simulated) AI -> checks. No key needed."""

from datetime import date
from pathlib import Path

import httpx2
import openai
import pytest
from pretend_ai import PretendAI
from right_answers import PERFECT, perfect

from documind.ai import AIUnavailable, MessageRefused
from documind.checks import check_invoice, is_ready, look_at
from documind.invoice import Invoice, read_invoice
from documind.pdf import CannotRead, NoText, read_text

FOLDER = Path(__file__).parent.parent / "data" / "invoices"
TODAY = date(2026, 12, 29)


def judge(file: str, answer: dict):
    text = read_text(FOLDER / file)
    return check_invoice(read_invoice(PretendAI(answer), text), text, TODAY)


def failed(checks) -> list[str]:
    return [check.name for check in checks if check.ok is not True]


# --- the example invoices, read perfectly

@pytest.mark.parametrize("file", ["brettner.pdf", "lamps.pdf"])
def test_good_invoices_are_ready(file):
    checks = judge(file, perfect(file))
    assert is_ready(checks), failed(checks)


def test_wrong_total_is_found():
    checks = judge("fabrics_wrong_total.pdf", perfect("fabrics_wrong_total.pdf"))
    assert failed(checks) == ["Net total + VAT = total"]
    assert look_at(checks) == ["total"]


def test_wrong_iban_is_found():
    checks = judge("cleaning_wrong_iban.pdf", perfect("cleaning_wrong_iban.pdf"))
    assert failed(checks) == ["The IBAN has no typing mistake"]


def test_scan_has_no_text_inside():
    with pytest.raises(NoText):
        read_text(FOLDER / "brettner_scan.pdf")


def test_broken_and_missing_files(tmp_path):
    (tmp_path / "broken.pdf").write_text("this is not a PDF")
    for name in ("broken.pdf", "nothing.pdf"):
        with pytest.raises(CannotRead):
            read_text(tmp_path / name)


# --- mistakes of the AI

@pytest.mark.parametrize("file", ["brettner.pdf", "lamps.pdf"])
def test_every_changed_number_is_found(file):
    """Change each amount on its own, by one cent or one piece: no change may slip through."""
    def changed(value):
        digits = [i for i, letter in enumerate(value) if letter.isdigit()]
        last = digits[-1]
        return value[:last] + str((int(value[last]) + 1) % 10) + value[last + 1:]

    tried = 0
    for name in ("net_total", "vat_rate", "vat_amount", "total"):
        answer = perfect(file)
        answer[name] = changed(answer[name])
        assert not is_ready(judge(file, answer)), name
        tried += 1
    for kind, names in (("lines", ("quantity", "unit_price", "amount")), ("extras", ("amount",))):
        for number in range(len(PERFECT[file][kind])):
            for name in names:
                answer = perfect(file)
                answer[kind][number][name] = changed(answer[kind][number][name])
                assert not is_ready(judge(file, answer)), (kind, number, name)
                tried += 1
    assert tried >= 8


@pytest.mark.parametrize("name", ["supplier", "customer", "invoice_number", "invoice_date", "iban",
                                  "currency", "net_total", "vat_rate", "vat_amount", "total"])
def test_missing_field_is_never_ready(name):
    answer = perfect("brettner.pdf")
    answer[name] = None
    checks = judge("brettner.pdf", answer)
    assert not is_ready(checks)
    assert name.replace("_", " ") in look_at(checks)


def test_forgotten_line_is_found():
    answer = perfect("lamps.pdf")
    del answer["lines"][1]
    assert "Lines and extras add up to the net total" in failed(judge("lamps.pdf", answer))


def test_forgotten_minus_is_found():
    answer = perfect("lamps.pdf")
    answer["extras"][0]["amount"] = "72.46"
    assert not is_ready(judge("lamps.pdf", answer))


def test_invented_values_are_found():
    """This IBAN is a real one, only not the one on the page: just the page check finds it."""
    answer = perfect("brettner.pdf")
    answer["iban"] = perfect("lamps.pdf")["iban"]
    answer["order_number"] = "B-99999"
    checks = judge("brettner.pdf", answer)
    assert failed(checks) == ["Every value is on the page"]
    assert look_at(checks) == ["order number", "iban"]


def test_part_of_a_number_does_not_count_as_printed():
    text = "Total 1.834,00 EUR"
    invoice = Invoice(total="834,00")
    page_check = check_invoice(invoice, text, TODAY)[1]
    assert page_check.ok is False


def test_wide_gaps_in_names_are_closed():
    answer = perfect("brettner.pdf")
    answer["supplier"] = "Brettner  & Sons  Chair  Works"      # what the real AI copied
    text = read_text(FOLDER / "brettner.pdf")
    invoice = read_invoice(PretendAI(answer), text)
    assert invoice.supplier == "Brettner & Sons Chair Works"
    assert is_ready(check_invoice(invoice, text, TODAY))


def test_small_differences_in_writing_are_fine():
    answer = perfect("brettner.pdf")
    answer["vat_rate"] = "19%"                                 # printed as "19 %"
    answer["iban"] = answer["iban"].replace(" ", "")
    answer["lines"][0]["amount"] = "786,00 EUR"
    answer["lines"][0]["quantity"] = 15                        # a number instead of text
    assert is_ready(judge("brettner.pdf", answer))


def test_no_lines_and_no_extras():
    checks = judge("brettner.pdf", {"supplier": "Brettner & Sons Chair Works", "lines": None, "extras": None})
    assert not is_ready(checks)
    assert "lines" in look_at(checks)


# --- things that are right on paper but wrong for us

def check_with(old: str, new: str, **fields):
    text = read_text(FOLDER / "brettner.pdf")
    assert old in text
    return check_invoice(Invoice(**{**perfect("brettner.pdf"), **fields}), text.replace(old, new), TODAY)


def test_dates_must_make_sense():
    name = "The dates make sense"
    assert failed(check_with("23.12.2026", "23.12.2027", invoice_date="23.12.2027", due_date=None)) == [name]
    assert failed(check_with("22.01.2027", "22.01.2026", due_date="22.01.2026")) == [name]


def test_must_be_for_us_and_in_euros():
    name = "The invoice is for us, in euros"
    assert failed(check_with("OakRoom Furniture", "Hotel Seeblick", customer="Hotel Seeblick")) == [name]
    assert failed(check_with("EUR", "USD", currency="USD", net_total="834,00", vat_amount="158,46",
                             total="992,46")) == [name]


# --- talking to the AI

def test_ai_gets_one_chance_to_correct_the_shape():
    ai = PretendAI("no JSON", perfect("brettner.pdf"))
    assert read_invoice(ai, "text").total == "992,46 EUR"
    assert len(ai.questions) == 2
    ai = PretendAI("no JSON", "still none")
    with pytest.raises(AIUnavailable):
        read_invoice(ai, "text")


def test_document_is_kept_apart_from_our_instructions():
    ai = PretendAI(perfect("brettner.pdf"))
    read_invoice(ai, "THE INVOICE TEXT")
    system, document = ai.questions[0]["messages"]
    assert "THE INVOICE TEXT" not in system["content"]
    assert document == {"role": "user", "content": "THE INVOICE TEXT"}


def test_prices_next_to_each_other_are_kept_apart():
    """Otherwise the AI gateway takes "18.50      444.00" for a phone number and hides it."""
    ai = PretendAI(perfect("fabrics_wrong_total.pdf"))
    read_invoice(ai, read_text(FOLDER / "fabrics_wrong_total.pdf"))
    assert "18.50 | 444.00" in ai.questions[0]["messages"][1]["content"]


def test_attack_is_not_tried_again():
    response = httpx2.Response(400, request=httpx2.Request("POST", "http://sentinel"))
    refused = openai.BadRequestError("no", response=response, body={"code": "attack_blocked"})
    ai = PretendAI(refused)
    with pytest.raises(MessageRefused):
        read_invoice(ai, "text")
    assert len(ai.questions) == 1


def test_euro_sign_is_enough():
    text = read_text(FOLDER / "brettner.pdf").replace("EUR", "€")
    answer = {**perfect("brettner.pdf"), "net_total": "834,00", "vat_amount": "158,46", "total": "992,46"}
    assert is_ready(check_invoice(Invoice(**answer), text, TODAY))
