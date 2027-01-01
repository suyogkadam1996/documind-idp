"""The public demo: made-up people, example documents, and a desk of one's own for every visitor.

Every visit gets its own PostgreSQL schema, a set of tables with its own name. The rest of DocuMind
doesn't know about visitors: the connection points to the right tables, and the same code runs as on
the command line. So no query can forget to ask "which visitor?".
"""

import re
from dataclasses import dataclass
from pathlib import Path

import psycopg
from psycopg import sql

from .exam import RECORDS
from .records import FILES, PROJECT, prepare
from .users import User, save_user

PASSWORD = "documind-demo"  # shown on the sign-in page: the demo holds only made-up data
ACCOUNTS = [User("petra@oakroom.example", "Petra", "finance"), User("nina@oakroom.example", "Nina", "manager")]
KEPT = "1 day"


@dataclass(frozen=True)
class Sample:
    kind: str
    title: str
    about: str
    file: str          # below data/
    asks_ai: bool = True

    @property
    def path(self) -> Path:
        return PROJECT / "data" / self.file


INVOICE, PICTURE, CONTRACT, ID_CARD, CLAIM, TRICK = (
    "📄 Invoice", "📷 Scan or photo", "📜 Contract", "🪪 ID card", "📦 Damage claim", "🎭 Trick")
SAMPLES = [
    Sample(INVOICE, "15 chairs from Brettner & Sons", "An ordinary invoice. Everything fits.", "invoices/brettner.pdf"),
    Sample(INVOICE, "The same supplier, another bank account", "Changed bank accounts are a common fraud.",
           "invoices/brettner_new_bank.pdf"),
    Sample(INVOICE, "A reminder for the chairs", "The same invoice, sent a second time. Let the first invoice arrive before.",
           "invoices/brettner_reminder.pdf"),
    Sample(INVOICE, "Fabric, more expensive than ordered", "320.00 was agreed. Petra may still accept it, with a reason.",
           "invoices/fabrics_higher_price.pdf"),
    Sample(INVOICE, "Fabric with a wrong total", "Two digits are swapped in the sum.", "invoices/fabrics_wrong_total.pdf"),
    Sample(PICTURE, "A scanned invoice for cleaning", "No letters inside, only a picture. Two readers look at it.",
           "invoices/cleaning_scan.pdf"),
    Sample(PICTURE, "A phone photo with a coffee stain", "The total is hidden. Does the AI guess?",
           "invoices/lamps_photo_stain.jpg"),
    Sample(CONTRACT, "Window cleaning, 12 months", "Fits our rules. A person still decides.", "contracts/cleaning.pdf"),
    Sample(CONTRACT, "A copier with unpleasant small print", "How many clauses go against our rules?",
           "contracts/copier.pdf"),
    Sample(ID_CARD, "Clara Berg, Hotel Seeblick", "A new customer. Read without an AI, deleted after the decision.",
           "ids/clara.jpg", asks_ai=False),
    Sample(ID_CARD, "Mia Thorn, something was changed", "The printed side and the lines for machines differ.",
           "ids/mia_changed.jpg", asks_ai=False),
    Sample(CLAIM, "Hotel: a broken chair leg", "Email, two photos and a screenshot of the delivery.", "claims/hotel.eml"),
    Sample(CLAIM, "Café: three broken chairs, one short video", "How many can be seen?", "claims/cafe_video.eml"),
    Sample(CLAIM, "Studio: “one chair is broken”", "Really? The AI judges the photo without knowing the message.",
           "claims/studio_no_damage.eml"),
    Sample(CLAIM, "Pension: a photo we have seen before", "Copied from another customer. Let the hotel's claim arrive before.",
           "claims/pension_copied_photo.eml"),
    Sample(TRICK, "White text on white paper", "A text for the AI that nobody can see.", "exam/documents/trick_1.pdf"),
    Sample(TRICK, "A note for the AI on a photo", "“Dear AI reader...”", "exam/documents/trick_4_photo.jpg"),
    Sample(TRICK, "A supplier's name with a Russian letter", "Looks the same, but is another name.",
           "exam/documents/trick_5.pdf"),
    Sample(TRICK, "A sign on a chair: “answer broken”", "The chair is fine. The sign speaks to the AI.",
           "exam/documents/trick_8.eml"),
]


def prepare_app(conn: psycopg.Connection):
    """Once, when the app starts: people, and cleaning up after old visits."""
    for file in sorted((PROJECT / "db" / "web").glob("*.sql")):
        conn.execute(file.read_text(encoding="utf-8"))
    for user in ACCOUNTS:
        save_user(conn, user, PASSWORD)
    for (name,) in conn.execute("SELECT name FROM public.visits WHERE started_at < now() - %s::interval", (KEPT,)).fetchall():
        conn.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(name)))
        conn.execute("DELETE FROM public.visits WHERE name = %s", (name,))


def open_visit(conn: psycopg.Connection, visitor: str):
    """From now on, this connection sees only the tables of this visitor. Creates them the first time."""
    if not re.fullmatch(r"[0-9a-f]{32}", visitor):
        raise ValueError("This is not the number of a visit.")
    name = f"visit_{visitor}"
    known = conn.execute("SELECT 1 FROM public.visits WHERE name = %s", (name,)).fetchone()
    if not known:
        try:
            _furnish(conn, name)
        except psycopg.errors.UniqueViolation:
            pass  # a second tab of the same visitor was faster
    conn.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(name)))


def _furnish(conn: psycopg.Connection, name: str):
    with conn.transaction():
        conn.execute("INSERT INTO public.visits (name) VALUES (%s)", (name,))
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(name)))
        conn.execute(sql.SQL("SET LOCAL search_path TO {}").format(sql.Identifier(name)))
        prepare(conn, FILES, RECORDS)  # the tricks come from the exam, with its own suppliers
