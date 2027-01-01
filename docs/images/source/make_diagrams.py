"""Draws the README diagrams as SVG and PNG (diagrams as code).

Run:  python docs/images/source/make_diagrams.py
Edit the boxes and arrows below to change a diagram.
"""
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from svgkit import *  # noqa: E402,F403

BROWN = "#7a6a3a"

# ======================= 1. PROCESS FLOW (swimlanes) =======================
s = SVG(2200, 720)
s.lane(20, 20, 2160, 130, "Sender", "#fbfdfc", GREEN)
s.lane(20, 150, 2160, 370, "DocuMind", BLUE_BG, BLUE)
s.lane(20, 520, 2160, 180, "Petra", "#fbfdfc", BROWN)

s.pill(180, 85, 200, 46, "Sends a document")
s.box(180, 300, 180, 84, ["Save the file", "fingerprint: is it", "already known?"], stroke=BLUE)
s.box(420, 300, 190, 84, ["Get the text out", "from the PDF, or with a", "local text recogniser"], stroke=BLUE)
s.diamond(670, 300, 180, 120, ["Hidden text or", "orders to an AI?"])
s.diamond(900, 300, 160, 120, ["ID card?"])
s.box(900, 455, 190, 70, ["Read without an AI", "check digits, validity"], stroke=BLUE)
s.box(1130, 300, 190, 84, ["AI fills in a form", "copies what is printed,", "can do nothing else"], stroke=BLUE)
s.box(1365, 300, 190, 84, ["Check every value", "on the page? sums,", "IBAN, dates"], stroke=BLUE)
s.box(1600, 300, 200, 84, ["Compare with our records", "supplier, bank account,", "order, booked before?"], stroke=BLUE)
s.diamond(1830, 300, 170, 120, ["Invoice, and", "all checks yes?"])
s.pill(2070, 300, 170, 46, "Booked once")

s.box(1130, 610, 230, 84, ["Sees the document", "with a mark on the field", "to look at, and the reason"])
s.diamond(1420, 610, 170, 116, ["What does", "she say?"])
s.pill(1690, 610, 150, 46, "Rejected")
s.box(1830, 455, 210, 70, ["Accept it", "the code allows it, or refuses"], stroke=BLUE)
s.pill(2070, 455, 170, 46, "Approved")

s.arrow([(180, 108), (180, 256)])
s.arrow([(270, 300), (323, 300)])
s.arrow([(515, 300), (578, 300)])
s.arrow([(760, 300), (818, 300)], label="no", label_at=(789, 282))
s.arrow([(670, 360), (670, 610), (1013, 610)], label="yes: stop, no AI is asked", label_at=(840, 610))
s.arrow([(980, 300), (1033, 300)], label="no", label_at=(1007, 282))
s.arrow([(900, 360), (900, 418)], label="yes", label_at=(900, 387))
s.arrow([(995, 455), (1095, 455), (1095, 566)])
s.arrow([(1225, 300), (1268, 300)])
s.arrow([(1460, 300), (1498, 300)])
s.arrow([(1700, 300), (1743, 300)])
s.arrow([(1915, 300), (1983, 300)], label="yes", label_at=(1948, 282))
s.arrow([(1830, 360), (1830, 400), (1170, 400), (1170, 566)], label="no, or a contract or claim", label_at=(1600, 400))
s.arrow([(1245, 610), (1333, 610)])
s.arrow([(1505, 610), (1613, 610)], label="no", label_at=(1559, 592))
s.arrow([(1420, 552), (1420, 455), (1723, 455)], label="yes, with a reason", label_at=(1570, 455))
s.arrow([(1365, 589), (1365, 344)], label="the AI misread it", label_at=(1330, 498))
s.arrow([(1935, 455), (1983, 455)])
s.arrow([(1910, 420), (1910, 370), (2070, 370), (2070, 325)], label="invoice", label_at=(1990, 370))
(HERE / "process-flow.svg").write_text(s.render())

# ======================= 2. ARCHITECTURE =======================
a = SVG(1620, 740)
for x, label in [(110, "People"), (330, "Interfaces"), (740, "Core"), (1170, "AI models"), (1470, "Data")]:
    a.add(f'<text x="{x}" y="34" text-anchor="middle" font-family="{FONT}" font-size="12" font-weight="700" '
          f'letter-spacing="1.5" fill="{MUTED}">{label.upper()}</text>')

a.box(110, 160, 150, 52, ["Petra", "finance"], fill=GREEN_BG, stroke=GREEN, r=26)
a.box(110, 260, 150, 52, ["Nina", "manager"], fill=GREEN_BG, stroke=GREEN, r=26)
a.box(110, 570, 150, 52, ["Suppliers", "and customers"], fill=GREEN_BG, stroke=GREEN, r=26)
a.box(330, 210, 180, 90, ["Web app", "Streamlit · sign-in", "marks on the document"])
a.box(330, 360, 180, 60, ["Command line", "the same rules"])

a.group(205, 510, 250, 200, "Mailbox in the cloud", "#fbfaf4", BROWN)
a.box(330, 570, 210, 50, ["Bucket, then queue", "S3 and SQS, by Terraform"], stroke=BROWN)
a.box(330, 655, 210, 56, ["Worker", "3 attempts, then “failed”"], stroke=BROWN)

a.group(520, 60, 440, 630, "One document", "#f7faff", BLUE)
a.box(740, 130, 400, 60, ["Desk (inbox.py)", "save first · correct, approve, reject · book once"], stroke=BLUE)
a.box(630, 235, 180, 76, ["Text from the PDF", "invisible words", "are noticed"], stroke=BLUE)
a.box(850, 235, 180, 76, ["Text recogniser", "scans and photos,", "on our computer"], stroke=BLUE)
a.box(740, 345, 400, 60, ["Gatekeeper", "orders to an AI? an ID card? · before any AI"], stroke=GOLD)
a.box(740, 445, 400, 64, ["One form per kind", "invoice, contract, claim: with AI · ID card: without"], stroke=BLUE)
a.box(740, 545, 400, 60, ["Checks", "is it on the page? sums, IBAN, dates · no AI"], stroke=BLUE)
a.box(740, 640, 400, 60, ["Comparison with our records", "supplier, bank account, order, booked before"], stroke=BLUE)

a.group(1060, 220, 220, 330, "Sentinel gateway", "#fbfaf4", GOLD)
a.box(1170, 295, 186, 74, ["Keys and budget", "hides account numbers,", "switches to a backup"], stroke=GOLD)
a.box(1170, 395, 186, 64, ["Groq", "GPT-OSS reads text,", "Qwen reads pictures"], stroke=GOLD)
a.box(1170, 490, 186, 60, ["Google Gemini", "backup"], stroke=GOLD, dash="5 4")

a.box(1470, 130, 210, 120, ["PostgreSQL", "documents · decisions", "bookings · contracts", "refunds"], stroke=INK)
a.box(1470, 640, 210, 90, ["Our own records", "suppliers · orders", "contract rules", "customers"], stroke=INK)
a.box(1470, 395, 210, 80, ["Exam results", "35 unseen documents,", "checked on every push"], fill="#fafafa", stroke=LINE)

a.arrow([(185, 160), (212, 160), (212, 195), (238, 195)])
a.arrow([(185, 260), (212, 260), (212, 225), (238, 225)])
a.arrow([(185, 570), (223, 570)])
a.arrow([(330, 595), (330, 625)])
a.arrow([(435, 655), (490, 655), (490, 145), (538, 145)])
a.arrow([(420, 210), (460, 210), (460, 120), (538, 120)])
a.arrow([(420, 360), (475, 360), (475, 132), (538, 132)])
a.arrow([(630, 160), (630, 195)])
a.arrow([(850, 160), (850, 195)])
a.arrow([(630, 273), (630, 313)])
a.arrow([(850, 273), (850, 313)])
a.arrow([(740, 375), (740, 411)])
a.arrow([(740, 477), (740, 513)])
a.arrow([(740, 575), (740, 608)])
a.arrow([(940, 445), (1010, 445), (1010, 295), (1075, 295)], label="the page", label_at=(1010, 375))
a.arrow([(1170, 332), (1170, 361)])
a.arrow([(1170, 427), (1170, 458)], dashed=True)
a.arrow([(1363, 640), (942, 640)], label="what we know", label_at=(1160, 640))
a.arrow([(940, 130), (1363, 130)], label="every document, check and decision", label_at=(1160, 130))
(HERE / "architecture.svg").write_text(a.render())

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.environ.get("BROWSER_PATH"))
    for name, drawing in (("process-flow", s), ("architecture", a)):
        page = browser.new_page(viewport={"width": drawing.w, "height": drawing.h}, device_scale_factor=1.5)
        page.goto((HERE / f"{name}.svg").as_uri())
        page.screenshot(path=HERE.parent / f"{name}.png")
    browser.close()
print("written")
