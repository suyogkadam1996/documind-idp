"""Petra's desk: documents arrive, get checked, booked, or wait for her.

    python scripts/documents.py add data/invoices/brettner.pdf     one file or several
    python scripts/documents.py list                               everything, waiting ones first
    python scripts/documents.py show 2002                          one document with all checks
    python scripts/documents.py correct 2002 "due date" "20.01.2027"  the AI misread a field
    python scripts/documents.py approve 2002 "agreed by phone"     accept it
    python scripts/documents.py reject 2002 "wrong total"          don't accept it
    python scripts/documents.py booked                             what is in the accounting system
    python scripts/documents.py deadlines                          contracts: the last day to cancel
    python scripts/documents.py claims                             approved refunds
"""

import argparse
import os
import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from documind import inbox  # noqa: E402
from documind.ai import AIUnavailable, connect  # noqa: E402
from documind.checks import look_at  # noqa: E402

MARKS = {True: " ok ", False: "STOP", None: " ?  "}


def main() -> int:
    parser = argparse.ArgumentParser(description="Petra's desk.")
    parser.add_argument("--by", default="Petra", help="who decides")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("add").add_argument("files", nargs="+")
    commands.add_parser("list")
    commands.add_parser("booked")
    commands.add_parser("deadlines")
    commands.add_parser("claims")
    commands.add_parser("show").add_argument("number", type=int)
    fix = commands.add_parser("correct")
    fix.add_argument("number", type=int)
    fix.add_argument("field")
    fix.add_argument("value", help='what is printed on the page, or "" for nothing')
    for name in ("approve", "reject"):
        command = commands.add_parser(name)
        command.add_argument("number", type=int)
        command.add_argument("reason")
    options = parser.parse_args()

    url = os.environ.get("DATABASE_URL") or sys.exit("DATABASE_URL is not set. Rebuild the container.")
    try:
        with psycopg.connect(url, autocommit=True) as conn:
            return run(conn, options)
    except inbox.NotPossible as problem:
        print(f"Not possible: {problem}")
    except AIUnavailable as problem:
        print(f"The file is saved, but it was not read yet: {problem}\nLater, add it again.")
    except psycopg.errors.UndefinedTable:
        print("The tables are missing. Run:  python scripts/setup_database.py")
    except psycopg.OperationalError:
        print("Can't reach the database. Is it running?")
    return 1


def run(conn, options) -> int:
    if options.command == "add":
        for file in options.files:
            document, known = inbox.add(conn, file, connect)
            if known:
                print(f"{document.id}  {document.file_name}: this file is already here ({document.status}). No AI used.")
            else:
                line(document)
    elif options.command == "list":
        for document in inbox.all_documents(conn):
            line(document)
    elif options.command == "booked":
        rows = inbox.bookings(conn)
        for id_, supplier, number, order, total, due in rows:
            print(f"{id_}  {supplier:<28} {number:<14} {order or 'no order':<11} {total:>10} EUR   pay by {due or '-'}")
        print(f"{len(rows)} invoices booked, {sum(row[4] for row in rows)} EUR")
    elif options.command == "deadlines":
        for cancel_by, id_, provider, price, ends, renewal in inbox.deadlines(conn):
            then = f"or it renews by {renewal}" if renewal else f"it ends on {ends} anyway"
            print(f"cancel by {cancel_by}  {id_}  {provider:<28} {price:>9} EUR a month   {then}")
    elif options.command == "claims":
        rows = inbox.claims(conn)
        for id_, customer, order, pieces, article, refund in rows:
            print(f"{id_}  {customer:<20} {order:<9} {pieces} x {article:<26} {refund:>9} EUR back")
        print(f"{len(rows)} claims approved, {sum(row[5] for row in rows)} EUR")
    elif options.command == "show":
        show(conn, inbox.find(conn, options.number))
    else:
        decide = {"approve": inbox.approve, "reject": inbox.reject}
        if options.command == "correct":
            document = inbox.correct(conn, options.number, options.field, options.value or None, options.by)
        else:
            document = decide[options.command](conn, options.number, options.reason, options.by)
        line(document)
    return 0


def line(document):
    """One document in one line, and below it the reasons why it waits."""
    kind = document.kind.name if document.kind else "?"
    print(f"{document.id}  {document.status.upper():<9} {kind:<9} {document.file_name}")
    if document.status == "waiting":
        for why in [document.problem] if document.problem else reasons(document):
            print(f"        - {why}")


def reasons(document) -> list[str]:
    found = [f"{check.name}: NO, {check.problem}" for check in document.checks if check.ok is False]
    return found or ["All checks said yes. A person must decide."]


def show(conn, document):
    line(document)
    if document.form:
        marked = look_at(document.checks)
        print("\nFields (>> = look here)")
        for name, value in document.form.fields().items():
            print(f"   {'>>' if name in marked else '  '} {name:<22} {value or '-'}")
        for name, clause in getattr(document.form, "clauses", dict)().items():
            if name in marked and clause.sentence:
                print(f'\n   {name}, in the contract: "{clause.sentence}"')
        print("\nChecks")
        for check in document.checks:
            print(f"   [{MARKS[check.ok]}] {check.name}" + (f": {check.problem}" if check.problem else ""))
        outlook = document.status == "waiting" and document.kind.outlook(conn, document)
        if outlook:
            print(f"\n{outlook}")
    history = inbox.decisions(conn, document.id)
    if history:
        print("\nWho did what")
        for at, who, action, note in history:
            print(f"   {at:%Y-%m-%d %H:%M}  {who}: {action} ({note})")


if __name__ == "__main__":
    sys.exit(main())
