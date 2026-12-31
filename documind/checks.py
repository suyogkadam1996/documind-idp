"""Step 3: do the numbers on the invoice fit together? No AI here, only fixed rules.

An invoice is good for this, because its numbers must fit together. If the AI misreads one
number, the sums are wrong. If the supplier made a mistake, the sums are wrong too. In both
cases a person looks at it before any money is paid.

An invoice is READY only if every single check says yes. "Could not check" is not a yes.
"""

import re
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from .invoice import Invoice
from .values import Unclear, day, iban_is_real, number, without_unit

US = "OakRoom Furniture"
CENT = Decimal("0.01")
EURO = ("EUR", "€", "EURO")
MUST_HAVE = ["supplier", "customer", "invoice number", "invoice date", "iban", "currency",
             "net total", "vat rate", "vat amount", "total"]
MUST_HAVE_PER_LINE = ["description", "quantity", "unit price", "amount"]
AMOUNTS = ("quantity", "unit price", "amount", "net total", "vat rate", "vat amount", "total")
NAMES_OF_GOODS = ("description", "label")
DATES = ("invoice date", "due date")


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool | None               # None: could not be checked, because a value is missing
    problem: str = ""
    fields: tuple[str, ...] = ()  # where a person should look


def check_invoice(invoice: Invoice, page_text: str, today: date | None = None, *,
                  is_picture: bool = False, confirmed: frozenset[str] = frozenset()) -> list[Check]:
    """is_picture: page_text comes from the second reader (documind/pictures.py), not from the file.
    confirmed: fields that a person has looked up on the picture."""
    fields = invoice.fields()
    values, unreadable = to_values(fields)
    return [
        _everything_is_there(invoice, fields),
        _on_the_page(fields, page_text, is_picture, confirmed),
        make_result("Numbers and dates are readable", unreadable),
        _lines_multiply(invoice, values),
        _lines_add_up(invoice, values),
        _vat_is_right(values),
        _total_is_right(values),
        _bank_account(fields),
        _dates_make_sense(values, today or date.today()),
        _for_us_in_euros(fields),
    ]


def is_ready(checks: list[Check]) -> bool:
    return all(check.ok is True for check in checks)


def look_at(checks: list[Check]) -> list[str]:
    """The fields a person should look at, each one once."""
    return list(dict.fromkeys(field for check in checks for field in check.fields))


def make_result(name: str, problems: dict[str, str]) -> Check:
    """problems: field -> what is wrong with it"""
    return Check(name, not problems, "; ".join(problems.values()), tuple(problems))


def to_values(fields: dict) -> tuple[dict, dict[str, str]]:
    """Text -> numbers and dates. Also returns what could not be read."""
    values, unreadable = {}, {}
    for name, text in fields.items():
        if text is None:
            continue
        convert = day if name in DATES else number if name.endswith(AMOUNTS) else None
        if convert:
            try:
                values[name] = convert(text)
            except Unclear as error:
                unreadable[name] = f"{name}: {error}"
    return values, unreadable


def _everything_is_there(invoice: Invoice, fields: dict) -> Check:
    needed = MUST_HAVE + [f"line {n} {name}" for n in range(1, len(invoice.lines) + 1)
                          for name in MUST_HAVE_PER_LINE]
    needed += [f"extra {n} amount" for n in range(1, len(invoice.extras) + 1)]
    missing = {name: f"{name} is missing" for name in needed if fields[name] is None}
    if not invoice.lines:
        missing["lines"] = "no lines were found"
    return make_result("Everything needed is there", missing)


def _on_the_page(fields: dict, page_text: str, is_picture: bool, confirmed: frozenset[str]) -> Check:
    """The AI may only copy. A value that isn't printed on the page was made up or changed.

    On a picture, the text recogniser is the witness: both readers must see the same value. The names
    of the goods are left out there. They decide nothing, and "5 l" easily becomes "5 I".
    """
    title, why = (("Both readers see the same", "was only seen by the AI, not by the second reader") if is_picture
                  else ("Every value is on the page", "is not on the page"))
    problems = {name: f'{name}: "{text}" {why}'
                for name, text in fields.items()
                if text is not None and name not in confirmed and not is_printed(name, text, page_text)
                and not (is_picture and name.endswith(NAMES_OF_GOODS))}
    return make_result(title, problems)


def is_printed(name: str, text: str, page_text: str) -> bool:
    if name == "iban":  # printed in groups of four, or without gaps
        return squeeze(text, "") in squeeze(page_text, "")
    if name == "currency" and text.upper() in EURO:  # "EUR" and "€" mean the same
        return any(sign.casefold() in page_text.casefold() for sign in EURO)
    if name.endswith(AMOUNTS):  # "834,00 EUR" counts as printed when only "834,00" is there
        text = without_unit(text)
    # A long name can be broken over two lines of the page, so there we look for each word.
    parts = text.split() if name.endswith(NAMES_OF_GOODS) else [text]
    page = squeeze(page_text, " ")
    # The borders make sure that "834,00" is not found inside "1.834,00".
    return all(re.search(rf"(?<![\w.,]){re.escape(squeeze(part, ' '))}(?!\w|[.,]\d)", page) for part in parts)


def squeeze(text: str, gap: str) -> str:
    return gap.join(text.split()).casefold()


def _lines_multiply(invoice: Invoice, values: dict) -> Check:
    name, problems = "Each line: quantity x price = amount", {}
    for n in range(1, len(invoice.lines) + 1):
        names = [f"line {n} {part}" for part in ("quantity", "unit price", "amount")]
        if any(part not in values for part in names):
            return Check(name, None)
        quantity, price, amount = (values[part] for part in names)
        if _cents(quantity * price) != amount:
            why = f"line {n}: {quantity} x {price} is {_cents(quantity * price)}, not {amount}"
            problems |= {part: why for part in names}
    return Check(name, not problems, "; ".join(dict.fromkeys(problems.values())), tuple(problems)) \
        if invoice.lines else Check(name, None)


def _lines_add_up(invoice: Invoice, values: dict) -> Check:
    name = "Lines and extras add up to the net total"
    parts = [f"line {n} amount" for n in range(1, len(invoice.lines) + 1)]
    parts += [f"extra {n} amount" for n in range(1, len(invoice.extras) + 1)]
    if not invoice.lines or any(part not in values for part in [*parts, "net total"]):
        return Check(name, None)
    total = sum(values[part] for part in parts)
    if total == values["net total"]:
        return Check(name, True)
    return Check(name, False, f"the parts add up to {total}, not {values['net total']}", ("net total",))


def _vat_is_right(values: dict) -> Check:
    name, needed = "VAT is calculated correctly", ("net total", "vat rate", "vat amount")
    if any(part not in values for part in needed):
        return Check(name, None)
    net, rate, vat = (values[part] for part in needed)
    expected = _cents(net * rate / 100)
    # Some suppliers round the VAT of every line, so one cent more or less is normal.
    if abs(expected - vat) <= CENT:
        return Check(name, True)
    return Check(name, False, f"{rate}% of {net} is {expected}, not {vat}", ("vat rate", "vat amount"))


def _total_is_right(values: dict) -> Check:
    name, needed = "Net total + VAT = total", ("net total", "vat amount", "total")
    if any(part not in values for part in needed):
        return Check(name, None)
    net, vat, total = (values[part] for part in needed)
    if net + vat == total and total > 0:
        return Check(name, True)
    why = f"{net} + {vat} is {net + vat}, not {total}" if net + vat != total else "the total is not above zero"
    return Check(name, False, why, ("total",))


def _bank_account(fields: dict) -> Check:
    name = "The IBAN has no typing mistake"
    if fields["iban"] is None:
        return Check(name, None)
    if iban_is_real(fields["iban"]):
        return Check(name, True)
    return Check(name, False, "the length or the checksum inside the IBAN doesn't fit", ("iban",))


def _dates_make_sense(values: dict, today: date) -> Check:
    name, written, due = "The dates make sense", values.get("invoice date"), values.get("due date")
    if written is None:
        return Check(name, None)
    if written > today:
        return Check(name, False, f"the invoice date {written} is in the future", ("invoice date",))
    if due and due < written:
        return Check(name, False, f"it must be paid by {due}, before it was written", ("due date",))
    return Check(name, True)


def _for_us_in_euros(fields: dict) -> Check:
    problems = {}
    if fields["customer"] and squeeze(US, " ") not in squeeze(fields["customer"], " "):
        problems["customer"] = f'the invoice is for "{fields["customer"]}", not for {US}'
    if fields["currency"] and fields["currency"].upper() not in EURO:
        problems["currency"] = f'the currency is "{fields["currency"]}", not euros'
    if not problems and not (fields["customer"] and fields["currency"]):
        return Check("The invoice is for us, in euros", None)
    return make_result("The invoice is for us, in euros", problems)


def _cents(amount: Decimal) -> Decimal:
    return amount.quantize(CENT, ROUND_HALF_UP)
