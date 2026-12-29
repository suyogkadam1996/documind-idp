"""Draws the made-up contracts, ID cards and other documents. Only needed to change them.

    python scripts/make_documents.py

The ID cards come from Utopia, the made-up country in the official examples, and say SPECIMEN.
"""

import sys
import textwrap
from datetime import date
from pathlib import Path

from reportlab.lib.colors import HexColor, black
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

PROJECT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(PROJECT), str(PROJECT / "scripts")]

from make_invoices import FOOTER, phone_photo  # noqa: E402

from documind.id_card import check_digit  # noqa: E402

DATA = PROJECT / "data"
HEIGHT = A4[1]


def contract(name: str, title: str, pages: list[list[tuple[str, str]]]):
    c = Canvas(str(DATA / "contracts" / name), pagesize=A4, invariant=1)
    number = 0
    for page_number, clauses in enumerate(pages, start=1):
        y = 70
        if page_number == 1:
            c.setFont("Times-Bold", 17)
            c.drawString(60, HEIGHT - y, title)
            y += 40
        for heading, text in clauses:
            number += 1
            c.setFont("Times-Bold", 11)
            c.drawString(60, HEIGHT - y, f"{number}. {heading}")
            c.setFont("Times-Roman", 11)
            for line in textwrap.wrap(text, 88):
                y += 16
                c.drawString(60, HEIGHT - y, line)
            y += 30
        c.setFont("Helvetica", 8)
        c.drawString(60, 40, FOOTER.replace("Do not pay.", "Not a real contract."))
        c.showPage()
    c.save()


def contracts():
    contract("cleaning.pdf", "Cleaning Service Agreement", [[
        ("Parties", "This agreement is made between Kessler Cleaning Supplies (the provider) and OakRoom Furniture "
                    "(the customer)."),
        ("Services", "The provider cleans the showroom in Konstanz twice a week and brings all materials."),
        ("Start and term", "The agreement starts on 1 February 2027. It runs for 12 months."),
        ("Cancellation", "Either party can cancel in writing with a notice of 1 month before the end of the term. "
                         "If nobody cancels, the agreement renews itself by 12 months."),
        ("Price", "The customer pays 480.00 EUR per month plus VAT. The provider sends an invoice every month."),
        ("Final words", "Changes to this agreement must be made in writing."),
    ]])
    contract("copier.pdf", "Rental Agreement for Office Machines", [[
        ("Parties", "This agreement is made between Nordkopia Office Rental (the provider) and OakRoom Furniture "
                    "(the customer)."),
        ("Machine", "The provider rents one copier, model NK 400, to the customer and repairs it free of charge "
                    "within three working days."),
        ("Start and term", "The rental starts on 1 January 2027. The agreement runs for 60 months."),
        ("Price", "The customer pays 189.00 EUR per month plus VAT. The price includes 2,000 pages per month."),
        ("Care", "The customer places the machine in a dry room and uses only suitable paper. The customer tells the "
                 "provider about damage without delay."),
    ], [
        ("Adjustment", "The monthly price increases by 8 % on 1 January of every year."),
        ("Cancellation", "The agreement can be cancelled in writing with a notice of 6 months before the end of the "
                         "term. Without cancellation it renews itself by 24 months each time."),
        ("Early end", "If the customer wants to end the agreement early, it pays a compensation of 90 % of all "
                      "remaining monthly prices."),
        ("Other machines", "During the term, the customer rents printers and copiers exclusively from the provider."),
        ("Final words", "If one clause is not valid, the others stay in force."),
    ]])


def machine_lines(surname: str, names: str, number: str, born: date, sex: str, until: date) -> list[str]:
    first = f"I<UTO{number}{check_digit(number)}".ljust(30, "<")
    second = f"{born:%y%m%d}{check_digit(f'{born:%y%m%d}')}{sex}{until:%y%m%d}{check_digit(f'{until:%y%m%d}')}UTO"
    second = second.ljust(29, "<")
    second += check_digit(first[5:] + second[:7] + second[8:15] + second[18:29])
    return [first, second, f"{surname}<<{names}".upper().ljust(30, "<")]


def id_card(name: str, surname: str, names: str, number: str, born: date, sex: str, until: date, print_born=None):
    width, height = 510, 322
    file = DATA / "ids" / "original.pdf"
    c = Canvas(str(file), pagesize=(width, height), invariant=1)
    c.setFillColor(HexColor("#e6eef2"))
    c.rect(0, 0, width, height, stroke=0, fill=1)
    c.setFillColor(HexColor("#3d5a80"))
    c.setFont("Helvetica-Bold", 15)
    c.drawString(24, height - 30, "UTOPIA")
    c.drawRightString(width - 24, height - 30, "IDENTITY CARD")
    c.setFillColor(HexColor("#b8c6cf"))   # a figure instead of a face
    c.rect(24, 118, 110, 145, stroke=0, fill=1)
    c.setFillColor(HexColor("#8396a3"))
    c.circle(79, 210, 26, stroke=0, fill=1)
    c.ellipse(39, 95, 119, 178, stroke=0, fill=1)
    c.setFillColor(HexColor("#e6eef2"))
    c.rect(24, 90, 110, 28, stroke=0, fill=1)
    c.setFillColor(HexColor("#c0392b"))
    c.setFont("Helvetica-Bold", 12)
    c.drawString(46, 103, "SPECIMEN")
    rows = [("Surname", surname), ("First name", names), ("Document no.", number),
            ("Date of birth", f"{print_born or born:%d.%m.%Y}"), ("Valid until", f"{until:%d.%m.%Y}")]
    for row, (label, value) in enumerate(rows):
        c.setFillColor(HexColor("#5f6f7a"))
        c.setFont("Helvetica", 9)
        c.drawString(160, height - 66 - row * 34, label)
        c.setFillColor(black)
        c.setFont("Helvetica-Bold", 13)
        c.drawString(160, height - 81 - row * 34, value)
    c.setFont("Courier-Bold", 21)
    for row, line in enumerate(machine_lines(surname, names, number, born, sex, until)):
        c.drawString(64, 66 - row * 24, line)
    c.save()
    phone_photo(file, DATA / "ids" / name, resolution=220)
    file.unlink()


def id_cards():
    id_card("clara.jpg", "BERG", "CLARA", "X7K440291", date(1990, 4, 12), "F", date(2031, 8, 15))
    id_card("jonas_expired.jpg", "WEISS", "JONAS", "P2M815507", date(1984, 11, 3), "M", date(2026, 6, 30))
    # Somebody made Mia ten years older on the printed side, but forgot the lines for machines.
    id_card("mia_changed.jpg", "THORN", "MIA", "R9T263384", date(1995, 7, 21), "F", date(2030, 2, 28),
            print_born=date(1985, 7, 21))


def menu():
    c = Canvas(str(DATA / "other" / "cafe_menu.pdf"), pagesize=A4, invariant=1)
    c.setFont("Times-Bold", 24)
    c.drawString(60, HEIGHT - 90, "Café Morgenrot")
    c.setFont("Times-Roman", 14)
    for row, line in enumerate(["Breakfast until 11:30", "Pancakes with berries      8.50", "Porridge with honey      6.20",
                                "Two eggs, bread, butter      7.40", "Coffee      3.10", "Hot chocolate      3.90"]):
        c.drawString(60, HEIGHT - 140 - row * 28, line)
    c.setFont("Helvetica", 8)
    c.drawString(60, 40, "Made-up café for a software demo.")
    c.save()


if __name__ == "__main__":
    for folder in ("contracts", "ids", "other"):
        (DATA / folder).mkdir(exist_ok=True)
    contracts()
    id_cards()
    menu()
    print(*sorted(str(path.relative_to(DATA)) for folder in ("contracts", "ids", "other")
                  for path in (DATA / folder).iterdir()), sep="\n")
