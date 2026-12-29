"""Turns text from a page into real numbers and dates.

The AI only copies what is printed, for example "1.310,00 EUR". Turning that into the number
1310.00 is done here, by fixed rules, because a mistake would cost real money:
    Germany   1.310,00     England   1,310.00     the same amount
Where the text can mean two things, we don't choose. We raise Unclear, and a person decides.
"""

import re
from datetime import date
from decimal import Decimal

MONTHS = {name: number for number, names in enumerate([
    "january januar jan", "february februar feb", "march märz mar mär", "april apr", "may mai",
    "june juni jun", "july juli jul", "august aug", "september sep sept", "october oktober oct okt",
    "november nov", "december dezember dec dez"], start=1) for name in names.split()}
UNITS = r"(?:EUR|€|%|pieces|pcs|stk|stück|x|m)\.?"


class Unclear(ValueError):
    """The text is not a number or date, or it can mean two different things."""


def without_unit(text: str) -> str:
    """Remove what stands around a number: 834,00 EUR -> 834,00 and 24 m -> 24"""
    return re.sub(rf"^{UNITS}|{UNITS}$", "", text.strip(), flags=re.IGNORECASE).strip()


def number(text: str) -> Decimal:
    """"1.310,00 EUR" -> 1310.00, "1,310.00" -> 1310.00, "15 pcs" -> 15, "-72.46" -> -72.46"""
    bare = re.sub(r"[\s']", "", without_unit(text)).replace("−", "-").replace("–", "-")
    if not re.fullmatch(r"-?\d+(?:[.,]\d+)*", bare):
        raise Unclear(f'"{text}" is not a number')

    marks = re.findall(r"[.,]", bare)
    decimal_mark = None
    if len(set(marks)) == 2:
        decimal_mark = marks[-1]                 # 1.310,00: the last mark starts the cents
    elif len(marks) == 1:
        before, after = re.split(r"[.,]", bare)
        # 52,40 has cents. 1.310 is one thousand three hundred ten.
        if len(after) != 3 or before.lstrip("-") == "0":
            decimal_mark = marks[0]
    whole, _, cents = bare.rpartition(decimal_mark) if decimal_mark else (bare, "", "")
    groups = re.split(r"[.,]", whole.lstrip("-"))
    if len(groups) > 1 and (len(groups[0]) > 3 or any(len(group) != 3 for group in groups[1:])):
        raise Unclear(f'"{text}" is not a number')
    return Decimal(re.sub(r"[.,]", "", whole) + ("." + cents if cents else ""))


def day(text: str) -> date:
    """"23.12.2026", "2026-12-23", "23 December 2026", "December 23, 2026" -> a date"""
    text = text.strip()
    try:
        if match := re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)", text):
            return date(*map(int, match.groups()))
        if match := re.fullmatch(r"(\d\d?)\.\s?(\d\d?)\.\s?(\d{4})", text):  # with dots: day first
            return date(int(match[3]), int(match[2]), int(match[1]))
        if match := re.fullmatch(r"(\d\d?)/(\d\d?)/(\d{4})", text):
            first, second, year = map(int, match.groups())
            if first <= 12 and second <= 12 and first != second:
                raise Unclear(f'"{text}" can mean two different days')
            return date(year, second, first) if first > 12 else date(year, first, second)
        if match := re.fullmatch(r"(\d\d?)(?:st|nd|rd|th)?\.?\s+([^\W\d]+)\.?,?\s+(\d{4})", text):
            return date(int(match[3]), MONTHS[match[2].lower()], int(match[1]))
        if match := re.fullmatch(r"([^\W\d]+)\.?\s+(\d\d?)(?:st|nd|rd|th)?,?\s+(\d{4})", text):
            return date(int(match[3]), MONTHS[match[1].lower()], int(match[2]))
    except Unclear:
        raise
    except (KeyError, ValueError):  # an unknown month, or a day such as 31 February
        pass
    raise Unclear(f'"{text}" is not a date')


# How many signs an IBAN has. Countries that are not in this list go to a person.
IBAN_LENGTH = {"AT": 20, "BE": 16, "BG": 22, "CH": 21, "CY": 28, "CZ": 24, "DE": 22, "DK": 18, "EE": 20, "ES": 24,
               "FI": 18, "FR": 27, "GB": 22, "GR": 27, "HR": 21, "HU": 28, "IE": 22, "IS": 26, "IT": 27, "LI": 21,
               "LT": 20, "LU": 20, "LV": 21, "MC": 27, "MT": 31, "NL": 18, "NO": 15, "PL": 28, "PT": 25, "RO": 24,
               "SE": 24, "SI": 19, "SK": 24, "SM": 27}


def iban_is_real(text: str) -> bool:
    """Every IBAN has a checksum: moved around and read as one number, it leaves 1 when divided by 97.

    The length must be checked too: one zero too many at the front doesn't change the number, so the
    checksum still fits. An AI really made this mistake. None of this tells us whose account it is.
    """
    iban = re.sub(r"\s", "", text).upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]+", iban) or len(iban) != IBAN_LENGTH.get(iban[:2]):
        return False
    return int("".join(str(int(letter, 36)) for letter in iban[4:] + iban[:4])) % 97 == 1
