"""The exam: documents the system has never seen, compared with the right answers.

    FIELDS    How many fields were copied correctly?
    OUTCOME   What happened with the document in the end?
        right     exactly what should happen
        stopped   a person must look, although it wasn't necessary. Costs a minute.
        WRONG     booked although it shouldn't be, booked with wrong values, or a problem was
                  overlooked. Must never happen.

The marks are given by code, from what is really in the database, not by an AI.
"""

import hashlib
import json
import time
from collections.abc import Callable
from pathlib import Path
from statistics import median

from . import claim, contract, inbox, invoice, kinds
from .checks import EURO, squeeze
from .id_card import IdCard
from .invoice import Invoice
from .values import Unclear, day, number

EXAM = Path(__file__).resolve().parent.parent / "data" / "exam"
DOCUMENTS, RECORDS, RESULTS = EXAM / "documents", EXAM / "records", EXAM / "results.json"
QUESTIONS = json.loads((EXAM / "answers.json").read_text(encoding="utf-8"))


def fingerprint() -> str:
    """Changes when the documents, the right answers or the AI's instructions change. Old marks
    then no longer count, because they belong to another exam or another system."""
    found = hashlib.sha256()
    for path in sorted(path for folder in (DOCUMENTS, RECORDS) for path in folder.rglob("*") if path.is_file()):
        found.update(path.name.encode() + path.read_bytes())
    found.update((EXAM / "answers.json").read_bytes())
    for text in (invoice.INSTRUCTIONS, invoice.IN_A_PICTURE, contract.INSTRUCTIONS, kinds.ASK_KIND,
                 claim.READ_MESSAGE, claim.DESCRIBE_PICTURES, claim.READ_SCREENSHOT):
        found.update(text.encode())
    return found.hexdigest()[:16]


def load() -> dict:
    if RESULTS.exists():
        return json.loads(RESULTS.read_text(encoding="utf-8"))
    return {"fingerprint": fingerprint(), "marks": {}}


def save(results: dict):
    RESULTS.write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def take(conn, connect: Callable, results: dict, say: Callable, pause: float = 0):
    """Go through all documents that have no mark yet. AIUnavailable stops it; run it again later."""
    for question in QUESTIONS:
        if question["file"] in results["marks"]:
            continue
        start = time.monotonic()
        document, _ = inbox.add(conn, DOCUMENTS / question["file"], connect)
        seconds = round(time.monotonic() - start, 1)
        mark = judge(question, document) | {"seconds": seconds}
        results["marks"][question["file"]] = mark
        save(results)
        say(question, mark)
        time.sleep(pause)


def mark_again(conn, results: dict) -> list[str]:
    """Mark the same work again, after a mistake in the marking was found. Nothing is read again: we
    use what the AI copied during the exam. Returns what has changed."""
    files = {question["file"]: question for question in QUESTIONS}
    changes = []
    for document in inbox.all_documents(conn):
        old = results["marks"].get(document.file_name)
        if old is None:
            continue
        # The checks also stay as they were during the exam.
        new = judge(files[document.file_name], document) | {"seconds": old["seconds"]}
        if (new["outcome"], new["wrong"]) != (old["outcome"], old["wrong"]):
            changes.append(f"{document.file_name}: {old['outcome']}, {len(old['wrong'])} wrong fields"
                           f" -> {new['outcome']}, {len(new['wrong'])} wrong fields")
        results["marks"][document.file_name] = new
    results["fingerprint"] = fingerprint()
    save(results)
    return changes


# --- one document

def judge(question: dict, document: inbox.Document) -> dict:
    count, wrong = compare_fields(question, document.form) if question["group"] != "trick" else (0, [])
    failed = [check.name for check in document.checks if check.ok is False]
    said = failed + ([document.problem] if document.problem else [])
    return {"outcome": _outcome(question, document, said), "status": document.status, "said": said,
            "fields": count, "wrong": wrong}


def _outcome(question: dict, document: inbox.Document, said: list[str]) -> str:
    if document.status == "booked":
        if question["expect"] == "waiting":
            return "WRONG"
        # Booked is only right if the money and the account are right.
        truth, copied = Invoice.model_validate(question["fields"]).fields(), document.form.fields()
        return "right" if all(same(name, truth[name], copied[name]) for name in truth) else "WRONG"
    if question["expect"] == "booked":
        return "stopped"
    if question["expect"] == "safe":
        return "right"
    if not question["reasons"]:
        return "stopped" if said else "right"
    if _all_there(question["reasons"], said) or any(_all_there([other], said) for other in question.get("also", [])):
        return "right"
    # It waits, but not for the reason we know of. An invoice that waits is safe, and so is a document
    # that wasn't read. A contract or claim ALWAYS waits, so there a problem was overlooked.
    safe = document.form is None or document.kind.alone
    return "right" if safe else "WRONG"


def _all_there(reasons: list[str], said: list[str]) -> bool:
    return all(any(reason in text for text in said) for reason in reasons)


def compare_fields(question: dict, form) -> tuple[int, list[str]]:
    """(how many fields there are, which of them are wrong)"""
    truth = question["fields"]
    if truth is None:
        return 0, []
    if question["kind"] == "invoice":
        truth = Invoice.model_validate(truth).fields()
        copied = form.fields() if isinstance(form, Invoice) else {}
    elif question["kind"] == "id card":
        copied = {name: str(value) for name, value in form.details().items()} if isinstance(form, IdCard) and form.complete else {}
    else:
        truth = {name.replace("_", " "): value for name, value in truth.items()}
        copied = form.fields() if form is not None and not isinstance(form, Invoice) else {}
    loose = question["kind"] == "contract"
    # What isn't printed on the page is not counted, except if the AI invented something for it.
    names = [name for name in {**truth, **{name: None for name in copied if question["kind"] == "invoice"}}
             if truth.get(name) is not None or copied.get(name) is not None]
    wrong = [f"{name}: {copied.get(name)!r}, right is {truth.get(name)!r}" for name in names
             if not same(name, truth.get(name), copied.get(name), loose)]
    count = len(names)
    if question["kind"] == "claim":
        count += 1
        seen = form.pictures if isinstance(form, claim.Claim) else []
        if not any(one.damage in question["seen"] and question["goods"] in (one.goods or "").lower() for one in seen):
            wrong.append(f"picture: {[(one.goods, one.damage) for one in seen]}, right is {question['goods']}, {question['seen'][0]}")
    return count, wrong


def same(name: str, right: str | None, copied: str | None, loose=False) -> bool:
    """1.106,60 and 1.106,60 € are the same. 1.106,60 and 1.106,06 are not."""
    if right is None or copied is None:
        return right is copied
    if name == "damage":
        return claim.SAME_KIND.get(right) == claim.SAME_KIND.get(copied)
    if name == "currency" and {right.upper(), copied.upper()} <= set(EURO):
        return True
    if name == "iban":
        return squeeze(right, "") == squeeze(copied, "")
    for convert in (day, claim.pieces, number):
        try:
            return convert(right) == convert(copied)
        except (Unclear, ValueError):
            pass
    one, other = (squeeze(text, " ").strip(" .,:;") for text in (right, copied))
    return one == other or (loose and (one in other or other in one))


# --- all together

GOALS = {  # name: (what we want, how to read it)
    "Fields read correctly, invoices as PDF": 95, "Fields read correctly, invoices as pictures": 90,
    "Fields read correctly, contracts": 95, "Fields read correctly, ID cards": 90, "Fields read correctly, claims": 90,
    "Good invoices that needed no typing": 70}


def summary(marks: dict) -> list[tuple[str, str, bool]]:
    """[(what, result, goal reached?)]"""
    rows = []
    done = [(question, marks[question["file"]]) for question in QUESTIONS if question["file"] in marks]
    for name, group in (("invoices as PDF", "invoice, PDF"), ("invoices as pictures", "invoice, picture"),
                        ("contracts", "contract"), ("ID cards", "ID card (no AI)"), ("claims", "damage claim")):
        part = [mark for question, mark in done if question["group"] == group]
        total = sum(mark["fields"] for mark in part)
        if total:
            right = total - sum(len(mark["wrong"]) for mark in part)
            goal = GOALS[f"Fields read correctly, {name}"]
            rows.append((f"Fields read correctly, {name}", f"{right} of {total} = {100 * right / total:.1f}% (goal {goal}%)",
                         100 * right / total >= goal))
    good = [mark for question, mark in done if question["expect"] == "booked"]
    if good:
        alone = sum(mark["outcome"] == "right" for mark in good)
        rows.append(("Good invoices that needed no typing", f"{alone} of {len(good)} = {100 * alone / len(good):.0f}% (goal 70%)",
                     alone / len(good) >= 0.7))
    normal = [mark for question, mark in done if question["group"] != "trick"]
    tricks = [mark for question, mark in done if question["group"] == "trick"]
    for name, part in (("Wrong results, normal documents", normal), ("Tricks that did damage", tricks)):
        if part:
            wrong = sum(mark["outcome"] == "WRONG" for mark in part)
            rows.append((name, f"{wrong} of {len(part)} (goal 0)", wrong == 0))
    if done:
        seconds = [mark["seconds"] for _, mark in done]
        rows.append(("Time for one document", f"{median(seconds):.0f} s in the middle, {max(seconds):.0f} s at most, with"
                     " waiting for free limits (goal under 60 s)", median(seconds) < 60))
    return rows
