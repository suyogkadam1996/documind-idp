"""Damage claims: emails with photos, a video and screenshots."""

import io
import json
from email.message import EmailMessage
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image, ImageOps
from pretend_ai import PretendAI
from right_answers import LEG, perfect_claim, seen

from documind import claim, inbox
from documind.fingerprint import both_ways, same_photo
from documind.inbox import NotPossible
from documind.mail import read_mail
from documind.pdf import CannotRead
from documind.video import MOST_PICTURES, best_pictures

FOLDER = Path(__file__).parent.parent / "data" / "claims"
ATTACHMENTS = FOLDER / "attachments"


def no(document) -> set[str]:
    return {check.name for check in document.checks if check.ok is False}


def add(conn, file: str, answers=None) -> inbox.Document:
    pretend = PretendAI(*(answers or perfect_claim(file)))
    return inbox.add(conn, FOLDER / file, lambda: pretend)[0]


def send(tmp_path, attachments: dict[str, bytes], name="claim.eml", text="one chair of SO-1003 is broken") -> Path:
    mail = EmailMessage()
    mail["From"], mail["Date"], mail["Subject"] = "clara@hotel-seeblick.example", "Tue, 29 Dec 2026 10:00:00 +0100", "Claim"
    mail.set_content(text)
    for file, content in attachments.items():
        mail.add_attachment(content, maintype="image", subtype="jpeg", filename=file)
    (tmp_path / name).write_bytes(mail.as_bytes())
    return tmp_path / name


# --- the four example claims

def test_honest_claim(conn):
    document = add(conn, "hotel.eml")
    assert no(document) == set()
    assert document.status == "waiting"                 # money never goes out without a person
    assert "95.32 EUR" in document.kind.outlook(conn, document)
    inbox.approve(conn, document.id, "clearly broken", "Petra")
    [(_, customer, order, pieces, _, refund)] = inbox.claims(conn)
    assert (customer, order, pieces, str(refund)) == ("Hotel Seeblick", "SO-1003", 1, "95.32")


def test_video_shows_only_one_of_three(conn):
    document = add(conn, "cafe_video.eml")
    assert no(document) == {claim.COUNT}
    assert all("cafe_chair.mp4 at" in picture.source for picture in document.form.pictures)
    assert inbox.approve(conn, document.id, "he showed the others on the phone", "Petra").status == "approved"


def test_photo_without_damage(conn):
    document = add(conn, "studio_no_damage.eml")
    assert no(document) == {claim.VISIBLE}
    assert inbox.reject(conn, document.id, "asked for another photo", "Petra").status == "rejected"


def test_photo_of_somebody_else(conn):
    first = add(conn, "hotel.eml")
    copied = add(conn, "pension_copied_photo.eml")
    assert no(copied) == {claim.NEW_PICTURES}
    assert f"document {first.id}" in next(check.problem for check in copied.checks if check.ok is False)
    with pytest.raises(NotPossible):
        inbox.approve(conn, copied.id, "please", "Petra")
    # The honest customer was first and is not suspected.
    assert inbox.approve(conn, first.id, "clearly broken", "Petra").status == "approved"


# --- the pictures are judged blind

def test_ai_that_looks_never_hears_the_claim(conn):
    pretend = PretendAI(*perfect_claim("hotel.eml"))
    inbox.add(conn, FOLDER / "hotel.eml", lambda: pretend)
    about_pictures = pretend.questions[1]
    assert about_pictures["model"] == "see"
    text = about_pictures["messages"][0]["content"] + about_pictures["messages"][1]["content"][0]["text"]
    for word in ("leg", "chair", "Clara", "Seeblick", "SO-1003"):
        assert word not in text
    assert len(about_pictures["messages"][1]["content"]) == 3    # one text and two photos


def test_one_photo_described_twice(conn):
    """The real AI did this: one entry for the chair, one for the leg on the floor."""
    message, _, screen = perfect_claim("pension_copied_photo.eml")
    twice = {"pictures": [seen(), seen("chair leg", "broken", 1, "splintered end")]}
    document = add(conn, "pension_copied_photo.eml", [message, twice, screen])
    assert no(document) == set()
    assert len(document.form.pictures) == 1


def test_wrong_number_of_descriptions_asks_about_each_photo_alone(conn):
    """Two photos, three descriptions: which one belongs to which photo?"""
    message, _, screen = perfect_claim("hotel.eml")
    three = {"pictures": [seen(), LEG, LEG]}
    document = add(conn, "hotel.eml", [message, three, {"pictures": [LEG]}, {"pictures": [seen()]}, screen])
    assert [picture.damage for picture in document.form.pictures] == ["broken", "none"]


@pytest.mark.parametrize("change, expected", [
    ({"goods": "wooden table"}, claim.GOODS), ({"damage": "stained"}, claim.KIND), ({"damage": "cracked"}, None)])
def test_pictures_and_message_don_t_fit(conn, change, expected):
    message, pictures, screen = perfect_claim("hotel.eml")
    pictures = {"pictures": [{**picture, **change} for picture in pictures["pictures"]]}
    assert no(add(conn, "hotel.eml", [message, pictures, screen])) == ({expected} if expected else set())


# --- our own records

def test_order_of_another_customer(conn):
    conn.execute("UPDATE sales_orders SET email = 'somebody@else.example' WHERE number = 'SO-1003'")
    document = add(conn, "hotel.eml")
    assert claim.ORDER in no(document)
    assert "somebody" not in json.dumps([check.problem for check in document.checks])   # not our secret to tell
    with pytest.raises(NotPossible):
        inbox.approve(conn, document.id, "fine", "Petra")


def test_more_than_we_delivered(conn):
    conn.execute("UPDATE sales_orders SET quantity = 2 WHERE number = 'SO-1007'")
    assert claim.PIECES in no(add(conn, "cafe_video.eml"))


def test_invented_order_number_and_delivery_date(conn):
    message, pictures, _ = perfect_claim("hotel.eml")
    answers = [{**message, "order_number": "SO-1007"}, pictures, {"order_number": "SO-1003", "delivered_on": "28 December 2026"}]
    assert "The values are really there" in no(add(conn, "hotel.eml", answers))


def test_too_late(conn, tmp_path):
    late = (FOLDER / "hotel.eml").read_bytes().replace(b"29 Dec 2026", b"20 Jan 2027")
    (tmp_path / "late.eml").write_bytes(late)
    pretend = PretendAI(*perfect_claim("hotel.eml"))
    assert no(inbox.add(conn, tmp_path / "late.eml", lambda: pretend)[0]) == {claim.IN_TIME}


def test_second_claim_for_the_same_order(conn, tmp_path):
    first = add(conn, "hotel.eml")
    again = (FOLDER / "hotel.eml").read_bytes().replace(b"Kind regards", b"Best regards")
    (tmp_path / "again.eml").write_bytes(again)

    def second():
        pretend = PretendAI(*perfect_claim("hotel.eml"))
        return inbox.add(conn, tmp_path / "again.eml", lambda: pretend)[0]
    document = second()
    assert no(document) == {claim.FIRST} and first.id != document.id


# --- what never reaches the AI

def test_id_card_in_the_email(conn, tmp_path):
    card = (FOLDER.parent / "ids" / "clara.jpg").read_bytes()

    def no_ai():
        raise AssertionError("the AI was asked")
    with pytest.raises(NotPossible, match="ID card"):
        inbox.add(conn, send(tmp_path, {"me.jpg": card}), no_ai)
    assert conn.execute("SELECT count(*) FROM documents").fetchone() == (0,)


def test_email_without_pictures_or_with_a_broken_one(conn, tmp_path):
    for number, attachments in enumerate([{}, {"photo.jpg": b"not a photo"}]):
        document, _ = inbox.add(conn, send(tmp_path, attachments, f"{number}.eml"), lambda: None)
        assert document.status == "waiting" and document.problem


# --- files

def test_mail():
    mail = read_mail(FOLDER / "hotel.eml")
    assert mail.sender == "clara@hotel-seeblick.example" and str(mail.sent) == "2026-12-29"
    assert [name for name, _ in mail.attachments] == ["hotel_chair.jpg", "hotel_leg.jpg", "hotel_delivery.png"]


def test_best_pictures_of_the_video():
    chosen = best_pictures((ATTACHMENTS / "cafe_chair.mp4").read_bytes())
    seconds = [second for second, _ in chosen]
    assert 3 <= len(chosen) <= MOST_PICTURES
    assert seconds == sorted(seconds) and seconds[-1] - seconds[0] > 2


def test_video_without_movement_gives_one_picture(tmp_path):
    film = cv2.VideoWriter(str(tmp_path / "still.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 10, (320, 240))
    frame = np.random.default_rng(1).integers(0, 255, (240, 320, 3), dtype=np.uint8)
    frame = cv2.GaussianBlur(frame, (0, 0), 6)
    for _ in range(30):
        film.write(frame)
    film.release()
    assert len(best_pictures((tmp_path / "still.mp4").read_bytes())) <= 2


def test_broken_video():
    with pytest.raises(CannotRead):
        best_pictures(b"not a video")


def test_same_photo_is_recognised():
    photo = Image.open(ATTACHMENTS / "hotel_leg.jpg")
    width, height = photo.size
    saved_again = io.BytesIO()
    ImageOps.mirror(photo).resize((500, 375)).save(saved_again, "JPEG", quality=40)
    cut = photo.crop((width // 20, height // 20, width * 19 // 20, height * 19 // 20))
    for copied in (Image.open(saved_again), cut):
        assert same_photo(both_ways(copied), both_ways(photo))
    for other in ("hotel_chair.jpg", "studio_chair.jpg"):
        assert not same_photo(both_ways(Image.open(ATTACHMENTS / other)), both_ways(photo))
