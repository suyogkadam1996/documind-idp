"""Text from a page -> numbers, dates and bank accounts."""

from datetime import date
from decimal import Decimal

import pytest

from documind.values import Unclear, day, iban_is_real, number


@pytest.mark.parametrize("text, expected", [
    ("1.310,00 EUR", "1310.00"), ("1,310.00", "1310.00"), ("€ 52,40", "52.40"), ("15", "15"),
    ("24 m", "24"), ("19 %", "19"), ("-72.46", "-72.46"), ("−72,46", "-72.46"), ("1.310", "1310"),
    ("1.234.567,89", "1234567.89"), ("2,5", "2.5"), ("0,125", "0.125"), ("1 310,00", "1310.00"),
])
def test_numbers(text, expected):
    assert number(text) == Decimal(expected)


@pytest.mark.parametrize("text", ["", "about 15", "12.34.56", "1,2,3", "15 chairs", "52,40 x 3"])
def test_not_a_number(text):
    with pytest.raises(Unclear):
        number(text)


@pytest.mark.parametrize("text", [
    "23.12.2026", "2026-12-23", "23 December 2026", "23. Dezember 2026", "December 23, 2026",
    "23/12/2026", "12/23/2026", "Dec 23rd, 2026",
])
def test_dates(text):
    assert day(text) == date(2026, 12, 23)


@pytest.mark.parametrize("text", ["03/04/2027", "31.02.2027", "23 Foo 2026", "soon", "23.12.26"])
def test_unclear_dates(text):
    with pytest.raises(Unclear):
        day(text)


def test_iban_checksum():
    assert iban_is_real("DE48 0000 0000 1048 2003 11")
    assert not iban_is_real("DE48 0000 0000 1048 2003 12")   # one digit wrong
    assert not iban_is_real("DE48 0000 0000 1084 2003 11")   # two digits swapped
    assert not iban_is_real("hello")
