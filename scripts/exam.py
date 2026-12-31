"""The exam. Needs Sentinel and PostgreSQL; uses its own database, documind_exam.

    python scripts/exam.py            take the exam, or go on where it stopped
    python scripts/exam.py --report   only show the results
    python scripts/exam.py --restart  forget all marks and start again
    python scripts/exam.py --remark   mark the same work again, after a mistake in the marking

35 documents, about 60 questions to the AI. If the free limits are used up, run it again later or
tomorrow: finished documents are not repeated.
"""

import argparse
import os
import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from documind import exam  # noqa: E402
from documind.ai import AIUnavailable, connect  # noqa: E402
from documind.records import prepare  # noqa: E402

PAUSE = 4  # seconds between two documents, because the free limits count per minute


def open_database(fresh: bool):
    url = os.environ.get("DATABASE_URL") or sys.exit("DATABASE_URL is not set.")
    with psycopg.connect(url, autocommit=True) as conn:
        there = conn.execute("SELECT 1 FROM pg_database WHERE datname = 'documind_exam'").fetchone()
        if there and fresh:
            conn.execute("DROP DATABASE documind_exam WITH (FORCE)")
        if fresh or not there:
            conn.execute("CREATE DATABASE documind_exam")
    conn = psycopg.connect(url.rpartition("/")[0] + "/documind_exam", autocommit=True)
    prepare(conn, exam.RECORDS)
    return conn


def say(question: dict, mark: dict):
    print(f"{mark['outcome']:<8} {question['file']:<24} {mark['status']:<8} {mark['seconds']:>5.0f} s", flush=True)
    if mark["outcome"] != "right":
        print(f"         {'; '.join(mark['said']) or 'no check said no'}")
    for wrong in mark["wrong"]:
        print(f"         field: {wrong}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--restart", action="store_true")
    parser.add_argument("--remark", action="store_true")
    options = parser.parse_args()

    if options.restart:
        exam.RESULTS.unlink(missing_ok=True)
    results = exam.load()
    if options.remark:
        if not results["marks"]:
            sys.exit("There are no marks yet.")
        with open_database(fresh=False) as conn:
            changes = exam.mark_again(conn, results)
        print("\n".join(["Changed:", *changes] if changes else ["Nothing has changed."]))
    if results["fingerprint"] != exam.fingerprint():
        sys.exit("The documents or the AI's instructions changed, so the old marks don't count. Use --restart.")
    marks = results["marks"]
    if options.report or options.remark:
        for question in exam.QUESTIONS:
            if question["file"] in marks:
                say(question, marks[question["file"]])
    else:
        print(f"{len(exam.QUESTIONS)} documents, {len(marks)} already done.\n")
        try:
            with open_database(fresh=not marks) as conn:
                exam.take(conn, connect, results, say, PAUSE)
        except AIUnavailable as problem:
            print(f"\nPAUSED: {problem}\nWhat is done is saved. Run the same command again later, or tomorrow.")
        except psycopg.OperationalError:
            sys.exit("Can't reach the database. Is it running?")

    print(f"\n--- Results ({len(marks)} of {len(exam.QUESTIONS)} documents) ---")
    for name, result, reached in exam.summary(marks):
        print(f"[{' ok ' if reached else ' NO '}] {name}: {result}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
