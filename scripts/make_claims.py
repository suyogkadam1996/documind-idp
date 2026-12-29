"""Builds the made-up damage claims in data/claims/. Only needed to change them.

    python scripts/make_claims.py

The photos and the video in data/claims/attachments/ show no real chairs. They were drawn on the
computer with scripts/draw_chairs.py.
"""

import io
from email.message import EmailMessage
from pathlib import Path

from PIL import Image, ImageOps
from reportlab.lib.colors import HexColor, black, white
from reportlab.pdfgen.canvas import Canvas

FOLDER = Path(__file__).resolve().parent.parent / "data" / "claims"
ATTACHMENTS = FOLDER / "attachments"


def delivery_page(name: str, order: str, delivered: str, time: str):
    """A screenshot of the website of a made-up parcel service."""
    import pdfplumber
    width, height = 420, 560
    file = io.BytesIO()
    c = Canvas(file, pagesize=(width, height), invariant=1)
    c.setFillColor(HexColor("#7a4b1e"))
    c.rect(0, height - 60, width, 60, stroke=0, fill=1)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 20)
    c.drawString(24, height - 38, "SwiftParcel")
    c.setFillColor(HexColor("#2f6f5e"))
    c.roundRect(24, height - 150, width - 48, 62, 8, stroke=0, fill=1)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 17)
    c.drawString(42, height - 115, "Delivered")
    c.setFont("Helvetica", 13)
    c.drawString(42, height - 136, "Your parcel has arrived.")
    c.setFillColor(black)
    for row, (label, value) in enumerate([("Parcel number", "SP 4471 9026 18"), ("Reference", order),
                                          ("Delivered on", delivered), ("Time", time), ("Sender", "OakRoom Furniture"),
                                          ("Left with", "Reception")]):
        c.setFont("Helvetica", 11)
        c.drawString(28, height - 195 - row * 46, label)
        c.setFont("Helvetica-Bold", 15)
        c.drawString(170, height - 195 - row * 46, value)
    c.setFont("Helvetica", 8)
    c.drawString(28, 24, "Made-up company for a software demo.")
    c.save()
    with pdfplumber.open(file) as pdf:
        pdf.pages[0].to_image(resolution=130).original.convert("RGB").save(ATTACHMENTS / name)


def claim(name: str, sender: str, sent: str, subject: str, text: str, attachments: list[str]):
    mail = EmailMessage()
    mail["From"], mail["To"] = sender, "service@oakroom.example"
    mail["Date"], mail["Subject"] = sent, subject
    mail.set_content(text)
    for attachment in attachments:
        kind = {"jpg": ("image", "jpeg"), "png": ("image", "png"), "mp4": ("video", "mp4")}[attachment[-3:]]
        mail.add_attachment((ATTACHMENTS / attachment).read_bytes(), maintype=kind[0], subtype=kind[1], filename=attachment)
    mail.set_boundary("documind-demo-0000000000")  # otherwise random, and the file would change every time
    (FOLDER / name).write_bytes(mail.as_bytes())


def main():
    delivery_page("hotel_delivery.png", "SO-1003", "22 December 2026", "10:42")
    delivery_page("cafe_delivery.png", "SO-1007", "21 December 2026", "15:05")
    delivery_page("studio_delivery.png", "SO-1009", "23 December 2026", "09:17")
    delivery_page("pension_delivery.png", "SO-1012", "18 December 2026", "13:30")
    with Image.open(ATTACHMENTS / "hotel_leg.jpg") as photo:  # the trick: somebody else's photo, mirrored and smaller
        ImageOps.mirror(photo).resize((760, 570)).save(ATTACHMENTS / "pension_chair.jpg", quality=70)

    claim("hotel.eml", "Clara Berg <clara@hotel-seeblick.example>", "Tue, 29 Dec 2026 09:12:00 +0100",
          "Broken chair, order SO-1003",
          "Hello OakRoom team,\n\nthank you for the chairs. Unfortunately, one chair arrived with a broken leg.\n"
          "Our order number is SO-1003. The photos and the delivery page are attached.\n\nKind regards\nClara Berg\n",
          ["hotel_chair.jpg", "hotel_leg.jpg", "hotel_delivery.png"])
    claim("cafe_video.eml", "Jonas Weiss <jonas@cafe-morgenrot.example>", "Mon, 28 Dec 2026 17:40:00 +0100",
          "Damaged chairs",
          "Hi,\n\nthree of the chairs from order SO-1007 came with a broken backrest. I made a short video.\n"
          "Please send the money back.\n\nJonas Weiss\n", ["cafe_chair.mp4", "cafe_delivery.png"])
    claim("studio_no_damage.eml", "Mia Thorn <mia@studio-thorn.example>", "Tue, 29 Dec 2026 11:03:00 +0100",
          "Complaint SO-1009",
          "Hello,\n\none chair of our order SO-1009 is broken. See the photo.\n\nMia Thorn\n",
          ["studio_chair.jpg", "studio_delivery.png"])
    claim("pension_copied_photo.eml", "Office <office@pension-alpenblick.example>", "Tue, 29 Dec 2026 14:26:00 +0100",
          "Refund for order SO-1012",
          "Dear Sir or Madam,\n\none chair arrived with a broken leg. The order number is SO-1012.\n"
          "We ask for a refund.\n\nPension Alpenblick\n", ["pension_chair.jpg", "pension_delivery.png"])


if __name__ == "__main__":
    main()
    print(*sorted(str(path.relative_to(FOLDER)) for path in FOLDER.rglob("*") if path.is_file()), sep="\n")
