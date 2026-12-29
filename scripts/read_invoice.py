"""Read one invoice and check it.

    python scripts/read_invoice.py data/invoices/brettner.pdf
    python scripts/read_invoice.py data/invoices/brettner.pdf --text     only show the text, no AI
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from documind.ai import AIUnavailable, MessageRefused, connect
from documind.checks import check_invoice, is_ready, look_at
from documind.pdf import CannotRead
from documind.reading import find_fields, open_page

MARKS = {True: " ok ", False: "STOP", None: " ?  "}


def main() -> int:
    parser = argparse.ArgumentParser(description="Read one invoice and check it.")
    parser.add_argument("file")
    parser.add_argument("--text", action="store_true", help="only show the text we find, no AI")
    options = parser.parse_args()

    try:
        print(f"1. Text of {options.file}")
        page = open_page(options.file)
        where = "recognised on the picture by the second reader" if page.is_picture else "found inside the file"
        print(f"   {len(page.text.split())} words {where}, without AI")
        if options.text:
            print("\n" + page.text)
            return 0

        print("2. The AI looks at the picture and copies the fields" if page.is_picture else "2. The AI copies the fields")
        invoice = find_fields(page, connect)
    except CannotRead as error:
        return a_person(str(error))
    except MessageRefused as error:
        return a_person(str(error))
    except AIUnavailable as error:
        print(f"   {error}")
        return 1

    checks = check_invoice(invoice, page.text, is_picture=page.is_picture)
    suspicious = look_at(checks)
    for name, value in invoice.fields().items():
        print(f"   {'>>' if name in suspicious else '  '} {name:<22} {value or '-'}")

    print("3. Our code checks them")
    for check in checks:
        print(f"   [{MARKS[check.ok]}] {check.name}" + (f": {check.problem}" if check.problem else ""))

    if is_ready(checks):
        print("\nREADY: all checks passed. Nothing was paid or booked.")
        return 0
    return a_person("Look at: " + ", ".join(suspicious))


def a_person(why: str) -> int:
    print(f"\nA PERSON MUST LOOK AT THIS. {why}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
