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


def perfect(file: str) -> dict:
    return copy.deepcopy(PERFECT[file])
