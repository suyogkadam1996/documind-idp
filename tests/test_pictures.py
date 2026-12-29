"""Scans and photos: the real text recogniser (Reader 2) and a pretend AI (Reader 1)."""

from datetime import date
from pathlib import Path
from types import SimpleNamespace

import httpx2
import openai
import pytest
from PIL import Image
from pretend_ai import PretendAI
from right_answers import perfect

from documind import ai, inbox
from documind.checks import check_invoice, is_ready, look_at
from documind.invoice import Invoice
from documind.pdf import CannotRead
from documind.pictures import LONGEST_SIDE, load_pictures
from documind.reading import find_fields, open_page
from documind.records import BOOKED, SECOND

FOLDER = Path(__file__).parent.parent / "data" / "invoices"
TODAY = date(2026, 12, 29)
READERS = "Both readers see the same"


@pytest.fixture(scope="module")
def photo():
    """Recognising text takes a few seconds, so the tests share one page."""
    return open_page(FOLDER / "lamps_photo.jpg")


def judge(page, **changes):
    invoice = Invoice.model_validate({**perfect("lamps_photo.jpg"), **changes})
    return check_invoice(invoice, page.text, TODAY, is_picture=True)


def failed(checks) -> list[str]:
    return [check.name for check in checks if check.ok is not True]


def add(conn, file: str, **changes):
    document, _ = inbox.add(conn, FOLDER / file, lambda: PretendAI({**perfect(file), **changes}))
    return document


# --- two readers

def test_good_photo_is_ready(photo):
    assert is_ready(judge(photo)), failed(judge(photo))


@pytest.mark.parametrize("name, wrong", [
    ("invoice_number", "FG/26/0487"), ("invoice_date", "23 December 2026"), ("due_date", "21 January 2028"),
    ("order_number", "ORDER-1013"), ("supplier", "Fjordglov Lamps"), ("iban", "DE70000000002600452016"),
])
def test_values_outside_the_sums_need_the_second_reader(photo, name, wrong):
    checks = judge(photo, **{name: wrong})
    assert READERS in failed(checks)
    assert name.replace("_", " ") in look_at(checks)


def test_misread_name_of_the_goods_is_not_important(photo):
    lines = perfect("lamps_photo.jpg")["lines"]
    lines[0]["description"] = "Table lamp Sigme, white"
    assert is_ready(judge(photo, lines=lines))


def test_picture_is_sent_to_the_ai_that_can_see(photo):
    pretend = PretendAI(perfect("lamps_photo.jpg"))
    find_fields(photo, lambda: pretend)
    question = pretend.questions[0]
    assert question["model"] == "see"
    text, picture = question["messages"][1]["content"]
    assert picture["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert "never work out" in question["messages"][0]["content"].lower()


# --- the whole way

@pytest.mark.parametrize("file", ["cleaning_scan.pdf", "lamps_photo.jpg"])
def test_good_picture_is_booked_without_a_person(conn, file):
    document = add(conn, file)
    assert document.is_picture
    assert document.status == "booked", failed(document.checks)


def test_scan_of_a_booked_invoice(conn):
    add(conn, "brettner.pdf")
    assert failed(add(conn, "brettner_scan.pdf").checks) == [BOOKED, SECOND]


def test_coffee_on_the_total(conn):
    """An honest AI leaves the covered total empty. Petra looks at the paper and types it."""
    document = add(conn, "lamps_photo_stain.jpg")
    assert document.status == "waiting" and look_at(document.checks) == ["total"]
    assert inbox.correct(conn, document.id, "total", "893.10", "Petra").status == "booked"


def test_ai_guesses_the_covered_total(conn):
    """The guess fits every sum, so only the second reader can find it. Petra may confirm it."""
    document = add(conn, "lamps_photo_stain.jpg", total="893.10")
    assert failed(document.checks) == [READERS]
    with pytest.raises(inbox.NotPossible):
        inbox.approve(conn, document.id, "looks fine", "Petra")
    document = inbox.correct(conn, document.id, "total", "893.10", "Petra")
    assert document.status == "booked"
    assert document.confirmed == {"total"}


def test_a_person_can_be_wrong_too(conn):
    document = add(conn, "lamps_photo_stain.jpg")
    document = inbox.correct(conn, document.id, "total", "839.10", "Petra")
    assert document.status == "waiting"
    assert failed(document.checks) == ["Net total + VAT = total"]


def test_too_blurry_photo_never_reaches_the_ai(conn):
    def no_ai():
        raise AssertionError("the AI was asked")
    document, _ = inbox.add(conn, FOLDER / "fabrics_photo_blurry.jpg", no_ai)
    assert document.status == "waiting" and "blurry" in document.problem


# --- files

def test_big_and_turned_photo(tmp_path):
    picture = Image.new("RGB", (4000, 3000), "white")
    exif = picture.getexif()
    exif[0x0112] = 6                       # the phone's note: "turn me by 90 degrees"
    picture.save(tmp_path / "phone.jpg", exif=exif)
    [loaded] = load_pictures(tmp_path / "phone.jpg")
    assert loaded.size == (LONGEST_SIDE * 3 // 4, LONGEST_SIDE)


def test_damaged_photo(tmp_path):
    (tmp_path / "photo.jpg").write_text("not a photo")
    with pytest.raises(CannotRead):
        open_page(tmp_path / "photo.jpg")


# --- free limits

def test_waits_when_all_ais_are_over_their_limit(monkeypatch):
    naps = []
    monkeypatch.setattr(ai, "time", SimpleNamespace(sleep=naps.append))
    busy = openai.APIStatusError("busy", body=None, response=httpx2.Response(
        503, headers={"retry-after": "12"}, request=httpx2.Request("POST", "http://sentinel")))
    pretend = PretendAI(busy, perfect("brettner.pdf"))
    assert ai.ask_for_data(pretend, "", "", Invoice).supplier
    assert naps == [13]
    with pytest.raises(ai.AIUnavailable):
        ai.ask_for_data(PretendAI(*[busy] * 4), "", "", Invoice)
