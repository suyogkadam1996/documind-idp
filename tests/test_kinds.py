"""Contracts, ID cards, and recognising what kind of document arrives."""

from datetime import date
from pathlib import Path

import pytest
from pretend_ai import PretendAI
from right_answers import clause, perfect

from documind import contract, id_card, inbox
from documind.contract import Duration, duration, important_dates, move
from documind.id_card import IdCard, check_digit, machine_lines
from documind.inbox import NotPossible
from documind.reading import Page
from documind.values import Unclear, iban_is_real

DATA = Path(__file__).parent.parent / "data"


def no_ai():
    raise AssertionError("the AI was asked")


def no(document) -> set[str]:
    return {check.name for check in document.checks if check.ok is False}


def add_contract(conn, file: str, asked_for_kind=False, **changes):
    answers = [{"kind": "contract"}] if asked_for_kind else []
    pretend = PretendAI(*answers, {**perfect(file), **changes})
    return inbox.add(conn, DATA / "contracts" / file, lambda: pretend)[0]


def add_card(conn, file: str):
    return inbox.add(conn, DATA / "ids" / file, no_ai)[0]


# --- which kind?

def test_menu_is_none_of_our_documents(conn):
    pretend = PretendAI({"kind": "other"})
    document, _ = inbox.add(conn, DATA / "other" / "cafe_menu.pdf", lambda: pretend)
    assert document.status == "waiting" and "no invoice, no contract" in document.problem
    with pytest.raises(NotPossible):
        inbox.approve(conn, document.id, "yum", "Petra")


def test_both_words_in_the_text_ask_the_ai(conn):
    """The cleaning contract also talks about invoices."""
    assert add_contract(conn, "cleaning.pdf", asked_for_kind=True).kind.name == "contract"


# --- contracts

def test_good_contract_still_needs_a_person(conn):
    document = add_contract(conn, "cleaning.pdf", asked_for_kind=True)
    assert no(document) == set() and document.status == "waiting"
    assert inbox.approve(conn, document.id, "checked with the shop manager", "Petra").status == "approved"
    [(cancel_by, _, provider, price, ends, renewal)] = inbox.deadlines(conn)
    assert (provider, str(price), renewal) == ("Kessler Cleaning Supplies", "480.00", "12 months")
    assert (ends, cancel_by) == (date(2028, 1, 31), date(2027, 12, 31))


def test_risky_contract(conn):
    document = add_contract(conn, "copier.pdf")
    assert no(document) == {
        "It doesn't run too long", "We can cancel at short notice", "It doesn't renew itself for too long",
        "The price doesn't go up too much", contract.NO_PENALTY, contract.NOT_TIED}
    with pytest.raises(NotPossible, match="reason"):
        inbox.approve(conn, document.id, "", "Petra")
    assert inbox.reject(conn, document.id, "too long, no way out", "Petra").status == "rejected"
    assert inbox.deadlines(conn) == []


@pytest.mark.parametrize("name", ["renewal", "yearly_increase", "penalty", "exclusivity"])
def test_overlooked_clause_is_found(conn, name):
    document = add_contract(conn, "copier.pdf", **{name: None})
    assert contract.OVERLOOKED in no(document)


def test_invented_clause_is_found(conn):
    document = add_contract(conn, "copier.pdf", term=clause("12 months", "The agreement runs for 12 months."))
    assert "Every sentence is really in the contract" in no(document)
    with pytest.raises(NotPossible):
        inbox.approve(conn, document.id, "fine", "Petra")


def test_value_must_be_in_its_sentence(conn):
    document = add_contract(conn, "copier.pdf", term=clause("24 months", "The agreement runs for 60 months."))
    assert "Every sentence is really in the contract" in no(document)
    document = inbox.correct(conn, document.id, "term", "60 months", "Petra")
    assert "Every sentence is really in the contract" not in no(document)
    with pytest.raises(NotPossible, match="not printed"):
        inbox.correct(conn, document.id, "term", "36 months", "Petra")


def test_contract_of_somebody_else(conn):
    sentence = perfect("copier.pdf")["provider"]["sentence"]
    document = add_contract(conn, "copier.pdf", customer=clause("Nordkopia Office Rental", sentence))
    with pytest.raises(NotPossible, match="with us"):
        inbox.approve(conn, document.id, "fine", "Petra")


@pytest.mark.parametrize("text, expected", [
    ("60 months", Duration(60)), ("2 years", Duration(24)), ("six weeks", Duration(days=42)),
    ("30 days", Duration(days=30)), ("Three months", Duration(3)), ("three (3) months", Duration(3))])
def test_durations(text, expected):
    assert duration(text) == expected


def test_unclear_duration():
    for text in ("a while", "forever", "12"):
        with pytest.raises(Unclear):
            duration(text)


def test_dates():
    assert move(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert important_dates(date(2027, 1, 1), Duration(12), Duration(1)) == (date(2027, 12, 31), date(2027, 11, 30))
    assert important_dates(date(2027, 1, 1), Duration(12), Duration(days=30)) == (date(2027, 12, 31), date(2027, 12, 1))


# --- ID cards

def test_good_card_needs_a_person_and_is_deleted_after(conn):
    document = add_card(conn, "clara.jpg")
    assert document.status == "waiting" and no(document) == set()
    assert inbox.approve(conn, document.id, "same person as on the video call", "Petra").status == "approved"
    # Nothing personal is left, only the result.
    row = conn.execute("SELECT file, page_text, form, checks::text, file_name FROM documents").fetchone()
    assert row == (None, None, None, "[]", "(deleted ID card)")
    assert conn.execute("SELECT a.name, c.checked_by FROM id_checks c JOIN applicants a ON a.id = c.applicant_id"
                        ).fetchall() == [("Clara Berg", "Petra")]


@pytest.mark.parametrize("file, expected", [
    ("jonas_expired.jpg", "The card is still valid"), ("mia_changed.jpg", "The printed side says the same")])
def test_bad_card_can_never_be_approved(conn, file, expected):
    document = add_card(conn, file)
    assert no(document) == {expected}
    with pytest.raises(NotPossible):
        inbox.approve(conn, document.id, "she is nice", "Petra")
    inbox.reject(conn, document.id, "asked for a valid card", "Petra")
    assert conn.execute("SELECT file, form FROM documents").fetchone() == (None, None)


def test_unknown_person(conn):
    conn.execute("DELETE FROM applicants WHERE name = 'Clara Berg'")
    assert no(add_card(conn, "clara.jpg")) == {id_card.EXPECTED}


def test_corrections_of_a_card_leave_no_personal_data_in_the_notes(conn):
    document = add_card(conn, "clara.jpg")
    line = document.form.lines[2]
    inbox.correct(conn, document.id, "line 3", line.replace("CLARA", "CLARE"), "Petra")
    assert no(inbox.find(conn, document.id)) == {"The printed side says the same", id_card.EXPECTED}
    inbox.correct(conn, document.id, "line 3", line, "Petra")
    assert {note for _, _, _, note in inbox.decisions(conn, document.id)} == {"line 3"}


def test_real_countries_are_refused_and_not_kept(conn, monkeypatch):
    card = machine_lines("I<D<<X7K4402914<<<<<<<<<<<<<<<\n9004126F3108158D<<<<<<<<<<<<<2\nBERG<<CLARA<<<<<<<<<<<<<<<<<<<")
    assert len(card) == 3
    monkeypatch.setattr(inbox, "open_page", lambda path: Page("\n".join(card), [b"picture"]))
    with pytest.raises(NotPossible, match="not kept"):
        inbox.add(conn, DATA / "ids" / "clara.jpg", no_ai)
    assert conn.execute("SELECT count(*) FROM documents").fetchone() == (0,)


def test_card_without_readable_lines_never_reaches_the_ai(conn, monkeypatch):
    monkeypatch.setattr(inbox, "open_page", lambda path: Page("UTOPIA IDENTITY CARD Surname BERG", [b"picture"]))
    document = add_card(conn, "clara.jpg")
    assert document.status == "waiting" and "can't be read" in document.problem


def test_check_digits_of_the_official_example():
    """From the standard, ICAO 9303 part 5."""
    lines = ["I<UTOD231458907<<<<<<<<<<<<<<<", "7408122F1204159UTO<<<<<<<<<<<6", "ERIKSSON<<ANNA<MARIA<<<<<<<<<<"]
    assert machine_lines("\n".join(lines)) == lines
    assert check_digit("D23145890") == "7"
    checks = id_card.check_id_card(IdCard(lines=lines), "ANNA MARIA ERIKSSON D23145890 12.08.1974 15.04.2012",
                                   [(1, "Anna Maria Eriksson", date(1974, 8, 12), "")], today=date(2012, 1, 1))
    assert all(check.ok for check in checks), checks


def test_reading_mistakes_are_repaired_only_where_it_is_safe():
    read = "I<UT0D231458907<<<<<<<<<<<<\n74O8122F12O4159UT0<<<<<<<<<6\nERIKSS0N<<ANNA<MARIA<<<<<<<"
    assert machine_lines(read) == ["I<UTOD231458907<<<<<<<<<<<<<<<", "7408122F1204159UTO<<<<<<<<<<<6",
                                   "ERIKSSON<<ANNA<MARIA<<<<<<<<<<"]


def test_every_wrong_digit_in_the_second_line_is_found():
    lines = ["I<UTOD231458907<<<<<<<<<<<<<<<", "7408122F1204159UTO<<<<<<<<<<<6", "ERIKSSON<<ANNA<MARIA<<<<<<<<<<"]
    for place in [*range(7), *range(8, 15), 29]:
        wrong = str((int(lines[1][place]) + 1) % 10)
        changed = [lines[0], lines[1][:place] + wrong + lines[1][place + 1:], lines[2]]
        assert id_card._wrong_digits(IdCard(lines=changed)), place


# --- the mistake of the real AI in part 3

def test_iban_with_one_zero_too_many():
    assert iban_is_real("DE70000000002600452018")
    assert not iban_is_real("DE700000000002600452018")
