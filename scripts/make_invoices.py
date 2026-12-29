"""Draws the made-up example invoices in data/invoices/. Only needed to change them.

    python scripts/make_invoices.py

All companies are made up. The bank code 00000000 in the IBANs doesn't exist.
"""

import io
from pathlib import Path

import pdfplumber
from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

FOLDER = Path(__file__).resolve().parent.parent / "data" / "invoices"
WIDTH, HEIGHT = A4
US = ["OakRoom Furniture", "Accounts", "Industriestr. 8", "78462 Konstanz"]
FOOTER = "Made-up company for a software demo. Do not pay."


def iban(account: int) -> str:
    """A German IBAN with a right checksum and a bank code that doesn't exist."""
    rest = f"00000000{account:010d}"
    check = 98 - int(rest + "131400") % 97
    return _in_groups(f"DE{check:02d}{rest}")


def _in_groups(text: str) -> str:
    return " ".join(text[i:i + 4] for i in range(0, len(text), 4))


def page(name: str) -> Canvas:
    # invariant: the same file every time, without the date of today inside
    return Canvas(str(FOLDER / name), pagesize=A4, invariant=1)


def write(c: Canvas, x: float, y: float, text, size=10, font="Helvetica", color=black, right=False):
    """One text, or several lines below each other. y is counted from the top."""
    c.setFillColor(color)
    for row, line in enumerate([text] if isinstance(text, str) else text):
        c.setFont(font, size)
        (c.drawRightString if right else c.drawString)(x, HEIGHT - y - row * size * 1.4, line)


def table(c: Canvas, y: float, columns: list, rows: list, step=20) -> float:
    """columns: (title, x, right-aligned?)"""
    for title, x, right in columns:
        write(c, x, y, title, 9, "Helvetica-Bold", right=right)
    c.line(50, HEIGHT - y - 6, 545, HEIGHT - y - 6)
    for row in rows:
        y += step
        for (_, x, right), text in zip(columns, row):
            write(c, x, y, text, right=right)
    c.line(50, HEIGHT - y - 8, 545, HEIGHT - y - 8)
    return y + 8


def sums(c: Canvas, y: float, rows: list):
    for number, (label, amount) in enumerate(rows):
        font = "Helvetica-Bold" if number == len(rows) - 1 else "Helvetica"
        write(c, 350, y + 20 * (number + 1), label, font=font)
        write(c, 540, y + 20 * (number + 1), amount, font=font, right=True)


def brettner(name="brettner.pdf", number="RE-2026-1187", day="23.12.2026", due="22.01.2027", our="B-70311",
             reference="ORDER-1003", row=("S-2040-E", "Dining chair, solid oak", "15", "52,40", "786,00"),
             delivery="48,00", totals=("834,00", "158,46", "992,46"), account=1048200311, extra=()):
    """The chairs that BrowserPilot ordered. German number style."""
    c = page(name)
    write(c, 50, 60, "Brettner & Sons Chair Works", 18, "Times-Bold")
    write(c, 50, 80, "Mill Lane 4, 72250 Freudenstadt", 9, "Times-Roman")
    write(c, 50, 140, US)
    write(c, 340, 140, ["Invoice no.", "Invoice date", "Customer no.", "Our order no.", "Your reference"])
    write(c, 540, 140, [number, day, "10482", our, reference], right=True)
    write(c, 50, 250, "INVOICE", 14, "Times-Bold")
    end = table(c, 280, [("Article", 50, False), ("Description", 130, False), ("Qty", 350, True),
                         ("Price", 440, True), ("Amount", 540, True)],
                [row, ["", "Delivery", "", "", delivery]])
    sums(c, end, [(label, f"{amount} EUR") for label, amount in
                  zip(("Net amount", "VAT 19 %", "Invoice total"), totals)])
    write(c, 50, 460, [f"Please pay by {due} without deduction.",
                       f"IBAN {iban(account)}", "Bank: Example Bank Freudenstadt", *extra])
    write(c, 50, 780, FOOTER, 8)
    c.save()


def lamps():
    """Another design, English number style, a discount, dates in words."""
    c = page("lamps.pdf")
    c.setFillColor(HexColor("#24544a"))
    c.rect(0, HEIGHT - 90, WIDTH, 90, stroke=0, fill=1)
    write(c, 50, 55, "FJORDGLOW LAMPS", 20, "Helvetica-Bold", white)
    write(c, 540, 55, "Invoice FG/26/0452", 12, color=white, right=True)
    write(c, 50, 125, ["Billed to"], 8)
    write(c, 50, 140, US)
    write(c, 300, 125, ["Date of issue", "Payment due", "Purchase order"], 10)
    write(c, 540, 125, ["18 December 2026", "17 January 2027", "ORDER-1011"], 10, right=True)
    end = table(c, 240, [("#", 50, False), ("Item", 75, False), ("Unit price", 360, True),
                         ("Quantity", 440, True), ("Line total", 540, True)],
                [["1", "Pendant lamp Alva, brass", "64.90", "8", "519.20"],
                 ["2", "Floor lamp Tove, black", "129.00", "4", "516.00"],
                 ["3", "LED bulb E27, warm white", "3.45", "120", "414.00"]])
    sums(c, end, [("Subtotal", "1,449.20"), ("Discount 5%", "-72.46"), ("Total before VAT", "1,376.74"),
                  ("VAT (19%)", "261.58"), ("Amount due (EUR)", "1,638.32")])
    write(c, 50, 480, ["Pay to: Fjordglow Lamps, Harbour Road 12, 24103 Kiel",
                       "IBAN: " + iban(2600452018).replace(" ", "")])
    write(c, 50, 780, FOOTER, 8)
    c.save()


def simple(name, supplier, number, dates, rows, totals, account):
    c = page(name)
    write(c, 540, 60, supplier, 16, "Helvetica-Bold", right=True)
    write(c, 50, 130, US)
    write(c, 50, 220, f"Invoice {number}", 14, "Helvetica-Bold")
    write(c, 50, 242, f"Date: {dates[0]}    Payable until: {dates[1]}")
    end = table(c, 280, [("Description", 50, False), ("Quantity", 330, True), ("Unit price EUR", 440, True),
                         ("Amount EUR", 540, True)], rows)
    sums(c, end, list(zip(["Net total", "19% VAT", "Total EUR"], totals)))
    write(c, 50, 470, f"Bank transfer to {supplier}, IBAN {account}")
    write(c, 50, 780, FOOTER, 8)
    c.save()


def fabrics():
    """The supplier mixed up two digits: 764.00 + 145.16 is 909.16, not 990.16."""
    simple("fabrics_wrong_total.pdf", "Hartwell Fabrics", "HF-3307", ["2026-12-21", "2027-01-20"],
           [["Upholstery fabric, grey", "24 m", "18.50", "444.00"], ["Leather care set", "10", "32.00", "320.00"]],
           ["764.00", "145.16", "990.16"], iban(3307002144))


def cleaning():
    """All sums are right, but two digits of the IBAN are swapped."""
    wrong = _in_groups(iban(7719305240).replace(" ", "").replace("7719305240", "7713905240"))
    simple("cleaning_wrong_iban.pdf", "Kessler Cleaning Supplies", "2026-0884", ["15.12.2026", "14.01.2027"],
           [["Wood cleaner 5 l", "12", "21,50", "258,00"], ["Microfibre cloths, pack of 50", "3", "34,00", "102,00"]],
           ["360,00", "68,40", "428,40"], wrong)


def copy_of_brettner():
    """The first invoice again, sent as a reminder: another file, the same invoice number."""
    brettner("brettner_reminder.pdf", extra=["", "REMINDER: we have not received your payment yet."])


def new_bank():
    """A right invoice for a real order, but the money should go to another account."""
    brettner("brettner_new_bank.pdf", "RE-2026-1203", "28.12.2026", "27.01.2027", "B-70318", "ORDER-1012",
             ("S-2040-B", "Dining chair, beech", "20", "39,90", "798,00"), "48,00",
             ("846,00", "160,74", "1.006,74"), 9900417733, ["", "Please note our new bank account."])


def higher_price():
    """All sums are right, but we ordered the leather care sets for 32.00 each, not 35.00."""
    c = page("fabrics_higher_price.pdf")
    write(c, 540, 60, "Hartwell Fabrics", 16, "Helvetica-Bold", right=True)
    write(c, 50, 130, US)
    write(c, 50, 220, "Invoice HF-3319", 14, "Helvetica-Bold")
    write(c, 50, 242, "Date: 2026-12-28    Payable until: 2027-01-27    Your order: ORDER-1014")
    end = table(c, 280, [("Description", 50, False), ("Quantity", 330, True), ("Unit price EUR", 440, True),
                         ("Amount EUR", 540, True)], [["Leather care set", "10", "35.00", "350.00"]])
    sums(c, end, [("Net total", "350.00"), ("19% VAT", "66.50"), ("Total EUR", "416.50")])
    write(c, 50, 470, f"Bank transfer to Hartwell Fabrics, IBAN {iban(3307002144)}")
    write(c, 50, 780, FOOTER, 8)
    c.save()


def scan():
    """The chair invoice, printed and scanned: a picture without letters inside."""
    with pdfplumber.open(FOLDER / "brettner.pdf") as pdf:
        picture = pdf.pages[0].to_image(resolution=150).original.convert("L")
    picture = picture.rotate(0.8, fillcolor=255)
    file = io.BytesIO()
    picture.save(file, "JPEG", quality=60)
    c = page("brettner_scan.pdf")
    c.drawImage(ImageReader(file), 0, 0, WIDTH, HEIGHT)
    c.save()


if __name__ == "__main__":
    FOLDER.mkdir(parents=True, exist_ok=True)
    for draw in (brettner, lamps, fabrics, cleaning, copy_of_brettner, new_bank, higher_price, scan):
        draw()
    print(*sorted(path.name for path in FOLDER.glob("*.pdf")), sep="\n")
