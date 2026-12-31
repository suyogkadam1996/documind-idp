"""ID cards: checked completely on our own computer. No AI, nothing is sent anywhere.

At the bottom of every ID card are three lines for machines, 30 signs each (ICAO 9303, "TD1"):

    I<UTOX7K4402915<<<<<<<<<<<<<<<      card, country, document number
    9004127F3108154UTO<<<<<<<<<<<6      birth date, sex, valid until, country
    BERG<<CLARA<<<<<<<<<<<<<<<<<<<      surname, first names

Some of the digits are check digits, calculated from the others. They find reading mistakes, and also
clumsy changes: whoever changes the birth date must recalculate them.

What we can't see is whether the card is genuine. Therefore a person always decides.
"""

import re
from datetime import date

from pydantic import BaseModel

from .checks import Check, make_result, squeeze

COUNTRY = "UTO"  # Utopia, the made-up country in the official examples. No other card is accepted.
WORDS = re.compile(r"identity card|passport|personalausweis|reisepass|driving licen[cs]e", re.IGNORECASE)
LETTERS, DIGITS = str.maketrans("0158", "OISB"), str.maketrans("OIDSBQ", "010580")
EXPECTED = "We expect this person"


def machine_lines(text: str) -> list[str]:
    """The lines for machines in a recognised text, repaired where only one reading is possible."""
    lines = [re.sub(r"\s", "", line).upper() for line in text.splitlines()]
    lines = [line for line in lines if len(line) >= 25 and "<" in line and re.fullmatch(r"[A-Z0-9<]+", line)]
    return [_repair(number, line) for number, line in enumerate(lines, start=1)]


def _repair(number: int, line: str) -> str:
    """The recogniser mixes up O and 0, and miscounts long rows of "<".

    Both can be put right safely: the standard says where letters and where digits stand, and the
    "<" only fill the line. The document number may contain both, so there nothing is changed.
    """
    if number == 2 and (match := re.fullmatch(r"([^<]{18})<+(\w)", line)):
        front = match[1]
        return (front[:7].translate(DIGITS) + front[7] + front[8:15].translate(DIGITS)
                + front[15:].translate(LETTERS) + "<" * 11 + match[2].translate(DIGITS))
    if line.endswith("<"):
        line = line.rstrip("<").ljust(30, "<")
    if number == 1:
        return line[:5].translate(LETTERS) + line[5:14] + line[14:15].translate(DIGITS) + line[15:]
    return line.translate(LETTERS) if number == 3 else line


def is_id_card(text: str) -> bool:
    """Better one time too often than sending somebody's ID card to an AI company."""
    return len(machine_lines(text)) >= 2 or bool(WORDS.search(text))


def check_digit(text: str) -> str:
    """Multiply by 7, 3, 1, 7, 3, 1..., add up, take the last digit. A = 10, B = 11, ..., < = 0."""
    values = (0 if letter == "<" else int(letter, 36) for letter in text)
    return str(sum(value * (7, 3, 1)[place % 3] for place, value in enumerate(values)) % 10)


class IdCard(BaseModel):
    lines: list[str]

    @property
    def complete(self) -> bool:
        return (len(self.lines) == 3 and all(re.fullmatch(r"[A-Z0-9<]{30}", line) for line in self.lines)
                and bool(re.fullmatch(r"\d{7}.\d{7}.*\d", self.lines[1])))

    @property
    def country(self) -> str | None:
        return self.lines[0][2:5] if self.lines else None

    def details(self) -> dict:
        """Only for a complete card."""
        first, second, third = self.lines
        surname, _, names = third.partition("<<")
        return {"name": f"{names.replace('<', ' ').strip()} {surname.replace('<', ' ').strip()}",
                "document number": first[5:14].rstrip("<"),
                "birth date": _date(second[:6], past=True), "valid until": _date(second[8:14], past=False)}

    def fields(self) -> dict[str, str | None]:
        shown = {name: str(value) if value else None for name, value in self.details().items()} if self.complete else {}
        return shown | {f"line {n}": line for n, line in enumerate(self.lines, start=1)}

    def corrected(self, name: str, value: str | None) -> "IdCard":
        """Only the three lines can be corrected. Everything else is read from them."""
        if name not in ("line 1", "line 2", "line 3") or not value:
            raise KeyError(name)
        lines = (self.lines + [""] * 3)[:3]
        lines[int(name[-1]) - 1] = re.sub(r"\s", "", value).upper()
        return IdCard(lines=[line for line in lines if line])


def _date(text: str, past: bool) -> date | None:
    """YYMMDD. The century is not on the card: a birth date can't be in the future."""
    year = 2000 + int(text[:2])
    if past and year > date.today().year:
        year -= 100
    try:
        return date(year, int(text[2:4]), int(text[4:]))
    except ValueError:
        return None


def check_id_card(card: IdCard, page_text: str, applicants: list[tuple], today: date | None = None) -> list[Check]:
    """applicants: (id, name, birth date, company)"""
    today = today or date.today()
    names = ["The lines for machines are complete", "The check digits fit", "The printed side says the same",
             "The card is still valid", "The person is an adult", EXPECTED]
    if not card.complete:
        return [Check(names[0], False, "please compare them with the picture",
                      tuple(f"line {n}" for n in range(1, len(card.lines) + 1))),
                *(Check(name, None) for name in names[1:])]
    details = card.details()
    born, until = details["birth date"], details["valid until"]
    return [
        Check(names[0], True),
        make_result(names[1], _wrong_digits(card)),
        make_result(names[2], _different_in_print(details, page_text)),
        Check(names[3], None) if until is None else
        Check(names[3], until >= today, "" if until >= today else "it has expired", () if until >= today else ("valid until",)),
        _adult(names[4], born, today),
        Check(EXPECTED, True) if find_applicant(card, applicants) else
        Check(EXPECTED, False, "nobody with this name and birth date has applied", ("name", "birth date")),
    ]


def _wrong_digits(card: IdCard) -> dict[str, str]:
    first, second, _ = card.lines
    parts = {"document number": (first[5:14], first[14]), "birth date": (second[:6], second[6]),
             "valid until": (second[8:14], second[14]),
             "line 2": (first[5:] + second[:7] + second[8:15] + second[18:29], second[29])}
    return {name: f"{name}: the check digit doesn't fit" for name, (text, digit) in parts.items()
            if check_digit(text) != digit}


def _different_in_print(details: dict, page_text: str) -> dict[str, str]:
    """The card shows everything twice. Somebody who changes the print often forgets the lines."""
    printed = squeeze("\n".join(line for line in page_text.splitlines() if "<" not in line), "")
    problems = {}
    for name, value in details.items():
        text = f"{value:%d.%m.%Y}" if isinstance(value, date) else str(value)
        # Without gaps: the recogniser sometimes loses the "<" between two first names.
        words = text.split() if name == "name" else [text]
        if value is None or any(squeeze(word, "") not in printed for word in words):
            problems[name] = f"{name}: the printed side doesn't show the same"
    return problems


def _adult(name: str, born: date | None, today: date) -> Check:
    if born is None:
        return Check(name, None)
    age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    return Check(name, age >= 18, "" if age >= 18 else "younger than 18", () if age >= 18 else ("birth date",))


def find_applicant(card: IdCard, applicants: list[tuple]) -> int | None:
    details = card.details()
    for id_, name, birth_date, _ in applicants:
        if squeeze(name, "") == squeeze(details["name"], "") and birth_date == details["birth date"]:
            return id_
    return None


def register(conn, document_id: int, card: IdCard, who: str, applicants: list[tuple]):
    conn.execute("INSERT INTO id_checks (document_id, applicant_id, valid_until, checked_by) VALUES (%s, %s, %s, %s)",
                 (document_id, find_applicant(card, applicants), card.details()["valid until"], who))
