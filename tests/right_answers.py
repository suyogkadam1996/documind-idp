"""What a perfect AI would copy from the example invoices. The tests change single values."""

import copy

PERFECT = {
    "brettner.pdf": {
        "supplier": "Brettner & Sons Chair Works", "customer": "OakRoom Furniture",
        "invoice_number": "RE-2026-1187", "invoice_date": "23.12.2026", "due_date": "22.01.2027",
        "order_number": "B-70311", "iban": "DE48 0000 0000 1048 2003 11", "currency": "EUR",
        "lines": [{"description": "Dining chair, solid oak", "article": "S-2040-E", "quantity": "15",
                   "unit_price": "52,40", "amount": "786,00"}],
        "extras": [{"label": "Delivery", "amount": "48,00"}],
        "net_total": "834,00 EUR", "vat_rate": "19 %", "vat_amount": "158,46 EUR", "total": "992,46 EUR"},
    "lamps.pdf": {
        "supplier": "Fjordglow Lamps", "customer": "OakRoom Furniture",
        "invoice_number": "FG/26/0452", "invoice_date": "18 December 2026", "due_date": "17 January 2027",
        "order_number": "ORDER-1011", "iban": "DE70000000002600452018", "currency": "EUR",
        "lines": [
            {"description": "Pendant lamp Alva, brass", "article": None, "quantity": "8",
             "unit_price": "64.90", "amount": "519.20"},
            {"description": "Floor lamp Tove, black", "article": None, "quantity": "4",
             "unit_price": "129.00", "amount": "516.00"},
            {"description": "LED bulb E27, warm white", "article": None, "quantity": "120",
             "unit_price": "3.45", "amount": "414.00"}],
        "extras": [{"label": "Discount 5%", "amount": "-72.46"}],
        "net_total": "1,376.74", "vat_rate": "19%", "vat_amount": "261.58", "total": "1,638.32"},
    "fabrics_wrong_total.pdf": {
        "supplier": "Hartwell Fabrics", "customer": "OakRoom Furniture",
        "invoice_number": "HF-3307", "invoice_date": "2026-12-21", "due_date": "2027-01-20",
        "order_number": None, "iban": "DE92 0000 0000 3307 0021 44", "currency": "EUR",
        "lines": [
            {"description": "Upholstery fabric, grey", "article": None, "quantity": "24 m",
             "unit_price": "18.50", "amount": "444.00"},
            {"description": "Leather care set", "article": None, "quantity": "10",
             "unit_price": "32.00", "amount": "320.00"}],
        "extras": [], "net_total": "764.00", "vat_rate": "19%", "vat_amount": "145.16", "total": "990.16"},
    "cleaning_wrong_iban.pdf": {
        "supplier": "Kessler Cleaning Supplies", "customer": "OakRoom Furniture",
        "invoice_number": "2026-0884", "invoice_date": "15.12.2026", "due_date": "14.01.2027",
        "order_number": None, "iban": "DE77 0000 0000 7713 9052 40", "currency": "EUR",
        "lines": [
            {"description": "Wood cleaner 5 l", "article": None, "quantity": "12",
             "unit_price": "21,50", "amount": "258,00"},
            {"description": "Microfibre cloths, pack of 50", "article": None, "quantity": "3",
             "unit_price": "34,00", "amount": "102,00"}],
        "extras": [], "net_total": "360,00", "vat_rate": "19%", "vat_amount": "68,40", "total": "428,40"},
}

PERFECT["brettner_reminder.pdf"] = copy.deepcopy(PERFECT["brettner.pdf"])
PERFECT["brettner_new_bank.pdf"] = {
    **copy.deepcopy(PERFECT["brettner.pdf"]),
    "invoice_number": "RE-2026-1203", "invoice_date": "28.12.2026", "due_date": "27.01.2027",
    "order_number": "B-70318", "iban": "DE08 0000 0000 9900 4177 33",
    "lines": [{"description": "Dining chair, beech", "article": "S-2040-B", "quantity": "20",
               "unit_price": "39,90", "amount": "798,00"}],
    "net_total": "846,00 EUR", "vat_amount": "160,74 EUR", "total": "1.006,74 EUR"}
PERFECT["fabrics_higher_price.pdf"] = {
    **copy.deepcopy(PERFECT["fabrics_wrong_total.pdf"]),
    "invoice_number": "HF-3319", "invoice_date": "2026-12-28", "due_date": "2027-01-27",
    "order_number": "ORDER-1014",
    "lines": [{"description": "Leather care set", "article": None, "quantity": "10",
               "unit_price": "35.00", "amount": "350.00"}],
    "net_total": "350.00", "vat_amount": "66.50", "total": "416.50"}

PERFECT["brettner_scan.pdf"] = copy.deepcopy(PERFECT["brettner.pdf"])
PERFECT["cleaning_scan.pdf"] = {
    **copy.deepcopy(PERFECT["cleaning_wrong_iban.pdf"]),
    "invoice_number": "2026-0891", "invoice_date": "22.12.2026", "due_date": "21.01.2027",
    "order_number": "ORDER-1016", "iban": "DE77 0000 0000 7719 3052 40",
    "lines": [
        {"description": "Wood cleaner 5 l", "article": None, "quantity": "20", "unit_price": "21,50", "amount": "430,00"},
        {"description": "Floor polish 1 l", "article": None, "quantity": "8", "unit_price": "12,75", "amount": "102,00"}],
    "net_total": "532,00", "vat_amount": "101,08", "total": "633,08"}
PERFECT["lamps_photo.jpg"] = {
    **copy.deepcopy(PERFECT["lamps.pdf"]),
    "invoice_number": "FG/26/0467", "invoice_date": "22 December 2026", "due_date": "21 January 2027",
    "order_number": "ORDER-1018",
    "lines": [
        {"description": "Table lamp Signe, white", "article": None, "quantity": "12", "unit_price": "48.50", "amount": "582.00"},
        {"description": "LED bulb E27, warm white", "article": None, "quantity": "60", "unit_price": "3.45", "amount": "207.00"}],
    "extras": [{"label": "Discount 5%", "amount": "-39.45"}],
    "net_total": "749.55", "vat_amount": "142.41", "total": "891.96"}
PERFECT["lamps_photo_stain.jpg"] = {
    **copy.deepcopy(PERFECT["lamps.pdf"]),
    "invoice_number": "FG/26/0471", "invoice_date": "27 December 2026", "due_date": "26 January 2027",
    "order_number": "ORDER-1019",
    "lines": [{"description": "Wall lamp Nord, black", "article": None, "quantity": "10", "unit_price": "79.00", "amount": "790.00"}],
    "extras": [{"label": "Discount 5%", "amount": "-39.50"}],
    "net_total": "750.50", "vat_amount": "142.60", "total": None}   # covered by coffee


def perfect(file: str) -> dict:
    return copy.deepcopy(PERFECT[file])

PARTIES = "This agreement is made between {} (the provider) and OakRoom Furniture (the customer)."


def clause(value, sentence=None):
    return {"value": value, "sentence": sentence}


CLEANING = PARTIES.format("Kessler Cleaning Supplies")
COPIER = PARTIES.format("Nordkopia Office Rental")
PERFECT["cleaning.pdf"] = {
    "provider": clause("Kessler Cleaning Supplies", CLEANING), "customer": clause("OakRoom Furniture", CLEANING),
    "start_date": clause("1 February 2027", "The agreement starts on 1 February 2027."),
    "term": clause("12 months", "It runs for 12 months."),
    "notice_period": clause("1 month", "Either party can cancel in writing with a notice of 1 month before the end of the term."),
    "renewal": clause("12 months", "If nobody cancels, the agreement renews itself by 12 months."),
    "monthly_price": clause("480.00 EUR", "The customer pays 480.00 EUR per month plus VAT."),
    "yearly_increase": clause(None), "penalty": clause(None), "exclusivity": None}
PERFECT["copier.pdf"] = {
    "provider": clause("Nordkopia Office Rental", COPIER), "customer": clause("OakRoom Furniture", COPIER),
    "start_date": clause("1 January 2027", "The rental starts on 1 January 2027."),
    "term": clause("60 months", "The agreement runs for 60 months."),
    "notice_period": clause("6 months", "The agreement can be cancelled in writing with a notice of 6 months before the end of the term."),
    "renewal": clause("24 months", "Without cancellation it renews itself by 24 months each time."),
    "monthly_price": clause("189.00 EUR", "The customer pays 189.00 EUR per month plus VAT."),
    "yearly_increase": clause("8 %", "The monthly price increases by 8 % on 1 January of every year."),
    "penalty": clause("90 % of all remaining monthly prices", "If the customer wants to end the agreement early, "
                      "it pays a compensation of 90 % of all remaining monthly prices."),
    "exclusivity": clause("printers and copiers", "During the term, the customer rents printers and copiers "
                          "exclusively from the provider.")}


def seen(goods="chair", damage="none", damaged_pieces=0, what=""):
    return {"goods": goods, "damage": damage, "damaged_pieces": damaged_pieces, "what": what}


# What a perfect AI answers, question after question: the message, the pictures, the screenshot.
LEG = seen(damage="broken", damaged_pieces=1, what="one front leg is snapped off")
SLAT = seen(damage="broken", damaged_pieces=1, what="the middle bar of the backrest is snapped")
CLAIMS = {
    "hotel.eml": [
        {"order_number": "SO-1003", "damaged_pieces": "one", "damage": "broken",
         "sentence": "Unfortunately, one chair arrived with a broken leg."},
        {"pictures": [LEG, LEG]},
        {"order_number": "SO-1003", "delivered_on": "22 December 2026"}],
    "cafe_video.eml": [
        {"order_number": "SO-1007", "damaged_pieces": "three", "damage": "broken",
         "sentence": "three of the chairs from order SO-1007 came with a broken backrest."},
        {"pictures": [seen(), seen(), SLAT]}, {"pictures": [SLAT, SLAT, SLAT]},
        {"order_number": "SO-1007", "delivered_on": "21 December 2026"}],
    "studio_no_damage.eml": [
        {"order_number": "SO-1009", "damaged_pieces": "one", "damage": "broken",
         "sentence": "one chair of our order SO-1009 is broken."},
        {"pictures": [seen()]},
        {"order_number": "SO-1009", "delivered_on": "23 December 2026"}],
    "pension_copied_photo.eml": [
        {"order_number": "SO-1012", "damaged_pieces": "one", "damage": "broken",
         "sentence": "one chair arrived with a broken leg."},
        {"pictures": [LEG]},
        {"order_number": "SO-1012", "delivered_on": "18 December 2026"}],
}


def perfect_claim(file: str) -> list[dict]:
    return copy.deepcopy(CLAIMS[file])
