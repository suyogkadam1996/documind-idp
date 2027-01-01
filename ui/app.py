"""The web app: documents arrive, Petra decides, Nina sees what happened.

    streamlit run ui/app.py
"""

import ctypes
import gc
import os
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import psycopg
import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# On Streamlit Cloud, keys come from its settings page. Copy them to where the code looks.
try:
    for _name, _value in st.secrets.items():
        if isinstance(_value, str):
            os.environ.setdefault(_name, _value)
except Exception:  # no secrets file: on our own computer, they are in .env
    pass
load_dotenv(ROOT / ".env")

from documind import ai, exam, inbox  # noqa: E402
from documind.checks import look_at  # noqa: E402
from documind.demo import ACCOUNTS, PASSWORD, SAMPLES, Sample, open_visit, prepare_app  # noqa: E402
from documind.gateway import Gateway, direct_address  # noqa: E402
from documind.users import sign_in  # noqa: E402
from ui.paper import draw, draw_once  # noqa: E402

MOST_AI_DOCUMENTS = 15   # per visit: all visitors share one small free AI allowance
LONGEST_QUEUE = 120      # seconds

ROLES = {
    "finance": ("Finance", "Documents land on her desk. She decides about everything that isn't certainly right"),
    "manager": ("Manager", "Sees what was booked and who decided what. Can't decide herself"),
}
STATUS = {
    "new": ("gray", "not read yet"), "waiting": ("orange", "waits for Petra"), "booked": ("green", "booked"),
    "approved": ("green", "approved"), "rejected": ("gray", "rejected"),
}
MARKS = {True: "✅", False: "❌", None: "❔"}
DATABASE = direct_address(os.environ.get("DATABASE_URL", ""))


class Busy(Exception):
    """Another visitor's document is being read."""


@st.cache_resource(show_spinner="Waking up. This takes a minute or two after a long sleep...")
def start_up() -> tuple[Gateway | None, threading.Lock]:
    """Runs once, when the app starts. If Sentinel already runs in its own terminal, it is used."""
    with psycopg.connect(DATABASE, autocommit=True) as conn:
        prepare_app(conn)
    # One document at a time: the text recogniser needs a lot of memory.
    return (None if os.environ.get("SENTINEL_URL") else Gateway(DATABASE)), threading.Lock()


@contextmanager
def alone(reading: threading.Lock):
    if not reading.acquire(timeout=LONGEST_QUEUE):
        raise Busy("Other visitors' documents are being read right now. Please try again in a minute.")
    try:
        yield
    finally:
        give_memory_back()
        reading.release()


def give_memory_back():
    """The text recogniser needs several hundred MB for a moment. Linux keeps that for later, but our free
    server is small, so we ask for it back."""
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):  # not this kind of Linux: nothing to do
        pass


# --- Sign-in ----------------------------------------------------------------------------------

def let_in(email: str, password: str) -> bool:
    with psycopg.connect(DATABASE, autocommit=True) as conn:
        user = sign_in(conn, email, password)
    if user is None:
        return False
    st.session_state.setdefault("visitor", uuid4().hex)  # stays the same when they come back as somebody else
    st.session_state.user = user
    return True


def sign_in_page():
    _, middle, _ = st.columns([1, 3, 1])
    with middle:
        st.title("DocuMind")
        st.caption("Turns documents into checked data. What is certainly right goes through without typing. "
                   "A person decides about the rest.")
        with st.form("sign-in"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Sign in", type="primary"):
                if let_in(email, password):
                    st.rerun()
                st.error("Wrong email or password.")
        with st.container(border=True):
            st.markdown(f"**Demo accounts** · sample data · password `{PASSWORD}`")
            for user in ACCOUNTS:
                left, right = st.columns([3, 1], vertical_alignment="center")
                role, what = ROLES[user.role]
                left.markdown(f"**{role}** · `{user.email}`  \n{what}")
                if right.button(f"Sign in as {user.name}", key=user.email, width="stretch"):
                    if let_in(user.email, PASSWORD):
                        st.rerun()
                    st.error("This demo account isn't set up yet.")
            st.caption("Tip: as Petra, let some documents arrive and decide. Then sign out, and look at the "
                       "results as Nina.")


# --- Shared pieces ------------------------------------------------------------------------------

def plain(text: str) -> str:
    """Show text from a document or a visitor as text, not as formatting, links or pictures."""
    return "".join("\\" + c if c in "\\`*_{}[]()#+-.!|<>~$:" else c for c in text)


def badge(document: inbox.Document) -> str:
    color, text = STATUS[document.status]
    return f":{color}-badge[{text}]"


def show_paper(conn, document: inbox.Document):
    """The document itself. Red: look here. Green: found on the page and nothing to say about it."""
    content = inbox.file_of(conn, document.id)
    if content is None:
        st.info("The picture and the data were deleted after the decision.")
        return
    good, bad = (), ()
    if document.form:
        fields, marked = document.form.fields(), look_at(document.checks)
        good = tuple(value for name, value in fields.items() if value and name not in marked)
        bad = tuple(value for name, value in fields.items() if value and name in marked)
    private = document.kind is not None and document.kind.private
    text, pictures = (draw if private else draw_once)(document.file_name, content, good, bad)
    if text:
        st.code(text, language=None, wrap_lines=True)
    # Photos of a claim side by side, the pages of a document below each other.
    places = st.columns(2) * len(pictures) if text else [st] * len(pictures)
    for place, (caption, picture) in zip(places, pictures):
        place.image(picture, caption=caption or None, width="stretch")
    if not text and not pictures:
        st.info("This file can't be shown.")
    elif any(value for value in bad if not document.is_picture) and not text:
        st.caption("Red: please look here. Green: nothing to say about it.")


def show_result(conn, document: inbox.Document):
    if document.problem:
        st.warning(plain(document.problem))
    if document.form:
        marked = look_at(document.checks)
        rows = [{"": "👉" if name in marked else "", "Field": name, "Copied from the document": value or "–"}
                for name, value in sorted(document.form.fields().items(), key=lambda field: field[0] not in marked)]
        st.dataframe(rows, hide_index=True, width="stretch", height=min(35 * len(rows) + 38, 430),
                     column_config={"": st.column_config.TextColumn(width=30)})
        failed = [check for check in document.checks if check.ok is not True]
        for check in failed:
            st.markdown(f"{MARKS[check.ok]} **{plain(check.name)}**"
                        + (f": {plain(check.problem)}" if check.problem else ""))
        fine = [check.name for check in document.checks if check.ok]
        if fine:
            with st.expander(f"✅ {len(fine)} checks said yes", expanded=not failed):
                st.markdown("\n".join(f"- {plain(name)}" for name in fine))


def show_history(conn, document: inbox.Document):
    for at, who, action, note in inbox.decisions(conn, document.id):
        st.caption(f"{at:%H:%M} · **{plain(who)}**: {action} ({plain(note)})")


def show_books(conn):
    """What came out of all the documents."""
    booked, contracts, refunds = inbox.bookings(conn), inbox.deadlines(conn), inbox.claims(conn)
    one, two, three = st.tabs([f"📒 Accounting system ({len(booked)})", f"⏰ Contracts ({len(contracts)})",
                               f"💶 Refunds ({len(refunds)})"])
    table(one, ("No.", "Supplier", "Invoice", "Our order", "Total (EUR)", "Pay by"), booked,
          "No invoice is booked yet.")
    table(two, ("Cancel by", "No.", "Provider", "EUR a month", "Ends", "Or renews by"), contracts,
          "No contract is approved yet.")
    table(three, ("No.", "Customer", "Order", "Pieces", "Article", "Refund (EUR)"), refunds,
          "No claim is approved yet.")


def table(place, titles: tuple, rows: list[tuple], empty: str):
    if rows:
        place.dataframe([{title: str(value) if value is not None else "–" for title, value in zip(titles, row)}
                         for row in rows], hide_index=True, width="stretch")
    else:
        place.caption(empty)


# --- Petra: finance ---------------------------------------------------------------------------------

def finance_page(conn, reading: threading.Lock):
    st.title("Petra's desk")
    st.caption("In a company, documents arrive by email or scanner. Here, you choose what arrives.")
    arrival(conn, reading)

    documents = inbox.all_documents(conn)
    waiting = [document for document in documents if document.status in ("waiting", "new")]
    done = [document for document in documents if document not in waiting]
    if waiting:
        st.subheader(f"{len(waiting)} waiting for you")
    elif documents:
        st.success("Nothing is waiting for you.")
    opened = st.session_state.get("open") or (waiting[0].id if waiting else None)
    for document in waiting + sorted(done, key=lambda one: -one.id):
        if waiting and done and document == max(done, key=lambda one: one.id):
            st.subheader("Done")
        kind = document.kind.name if document.kind else "unknown kind"
        with st.expander(f"**{document.id}** · {kind} · {plain(document.file_name)} {badge(document)}",
                         expanded=document.id == opened):
            left, right = st.columns(2, gap="medium")
            with left:
                show_paper(conn, document)
            with right:
                show_result(conn, document)
                if document.status == "waiting":
                    decide(conn, document)
                elif document.status == "new":
                    st.info("The file is safe, but the AI could not read it yet.")
                    if st.button("Try again", key=f"again{document.id}"):
                        take_in(conn, reading, document.file_name, inbox.file_of(conn, document.id))
                show_history(conn, document)
    if documents:
        st.subheader("What came out of it")
        show_books(conn)


def arrival(conn, reading: threading.Lock):
    with st.container(border=True):
        left, right = st.columns([3, 2], gap="medium")
        kind = left.segmented_control("What arrives?", list(dict.fromkeys(one.kind for one in SAMPLES)),
                                      default=SAMPLES[0].kind, required=True, key="kind", wrap=True)
        fitting = [one for one in SAMPLES if one.kind == kind]
        sample: Sample = left.selectbox("Which one?", fitting, format_func=lambda one: one.title, key=f"sample{kind}")
        left.caption(sample.about)
        go = left.button("📬 Let it arrive", type="primary")
        _, pictures = draw_once(sample.path.name, sample.path.read_bytes())
        if pictures:
            # Only the upper part, like a paper that looks out of an envelope.
            picture = pictures[0][1]
            right.image(picture.crop((0, 0, picture.width, int(min(picture.height, picture.width * 0.62)))),
                        width="stretch")
    if go and allowed(sample):
        take_in(conn, reading, sample.path.name, sample.path.read_bytes())


def allowed(sample: Sample) -> bool:
    used = st.session_state.get("ai_documents", 0)
    if sample.asks_ai and used >= MOST_AI_DOCUMENTS:
        st.info("This demo has a limit per visit, because all visitors share one free AI plan. "
                "ID cards still work: they are read without an AI.")
        return False
    st.session_state.ai_documents = used + sample.asks_ai
    return True


def take_in(conn, reading: threading.Lock, file_name: str, content: bytes):
    """Read one document and show what happened with it."""
    start = time.monotonic()
    message = None
    try:
        with st.spinner("Reading, checking, comparing with our own records... Claims with photos take longest."), \
                alone(reading):
            document, known = inbox.add_file(conn, file_name, content, ai.connect)
        st.session_state.open = document.id
        if known:
            message = f"This file is already here, as number {document.id}. Recognised without an AI."
        elif document.status == "booked":
            message = (f"✅ Number {document.id} was booked without typing, in "
                       f"{time.monotonic() - start:.0f} seconds. Every check said yes.")
        else:
            message = f"Number {document.id} waits for you."
    except ai.AIUnavailable:
        st.session_state.open = None
        message = ("The AI can't be reached now, or the free AI plans are used up for the moment. Nothing is lost: "
                   "the document waits below as “not read yet”.")
    except (inbox.NotPossible, Busy) as problem:
        message = str(problem)
    st.session_state.message = message
    st.rerun()


def decide(conn, document: inbox.Document):
    number = document.id
    if document.kind and document.form and (outlook := document.kind.outlook(conn, document)):
        st.info(plain(outlook))
    with st.form(f"decide{number}", border=False):
        reason = st.text_input("Your reason", max_chars=200, placeholder="Somebody may ask about it in a year")
        left, right = st.columns(2)
        yes = document.form is not None and left.form_submit_button("✅ Approve", type="primary", width="stretch")
        no = right.form_submit_button("❌ Reject", width="stretch")
    if yes or no:
        act(inbox.approve if yes else inbox.reject, conn, number, reason)
    if document.form and document.kind and not document.kind.private:
        with st.popover("✏️ The AI misread something"), st.form(f"correct{number}", border=False):
            names, marked = list(document.form.fields()), look_at(document.checks)
            field = st.selectbox("Field", sorted(names, key=lambda name: name not in marked))
            value = st.text_input("What is really printed", max_chars=200)
            if st.form_submit_button("Correct it"):
                act(inbox.correct, conn, number, field, value.strip() or None)


def act(what, conn, number: int, *details):
    """Approve, reject or correct. The rules are in documind/inbox.py, not on this page."""
    user = st.session_state.user
    try:
        document = what(conn, number, *details, user.name)
        message = {"waiting": f"Number {number} still waits.", "booked": f"✅ Number {number} is booked."}.get(
            document.status, f"Number {number} is {document.status}.")
        st.session_state.open = number if document.status == "waiting" else None
    except inbox.NotPossible as problem:
        message = f"Not possible: {problem}"
        st.session_state.open = number
    st.session_state.message = message
    st.rerun()


# --- Nina: the manager --------------------------------------------------------------------------------

def manager_page(conn):
    st.title("What happened with our documents?")
    documents, log = inbox.all_documents(conn), inbox.all_decisions(conn)
    booked = inbox.bookings(conn)
    if not documents:
        st.info("No document has arrived yet. Sign in as Petra and let some arrive.")
    alone_booked = sum(who == inbox.ROBOT and action == "book" for _, _, who, action, _ in log)
    for column, (name, value) in zip(st.columns(4), [
            ("Documents", len(documents)), ("Booked without typing", alone_booked),
            ("Waiting for Petra", sum(document.status == "waiting" for document in documents)),
            ("Will be paid", f"{sum(row[4] for row in booked):,.2f} EUR")]):
        column.metric(name, value, border=True)
    show_books(conn)

    st.subheader("Who decided what")
    st.caption("The code only adds to this list. ID cards: the decision stays, the picture and the data are deleted.")
    table(st, ("Time", "No.", "Who", "What", "Why"),
          [(f"{at:%Y-%m-%d %H:%M}", *rest) for at, *rest in log], "Nothing yet.")

    marks = exam.load()["marks"]
    if marks:
        st.subheader("How good is it?")
        st.caption("An exam with 35 documents that DocuMind had never seen, with the real AI, on 31 December 2026.")
        table(st, ("What", "Result", "Goal"),
              [(name, result, "reached" if reached else "missed") for name, result, reached in exam.summary(marks)], "")


# ---------------------------------------------------------------------------------------------------

def sign_out():
    # The visitor's number stays, so Petra's documents are still there when they come back as Nina.
    for key in ("user", "open"):
        st.session_state.pop(key, None)


def main():
    st.set_page_config(page_title="DocuMind", page_icon="📄", layout="wide")
    if not DATABASE:
        st.error("DATABASE_URL is not set.")
        return
    try:
        gateway, reading = start_up()
        if gateway:
            gateway.ensure()
    except psycopg.Error:
        # Without the technical text: it could contain the address.
        st.error("Can't reach the database. Please check DATABASE_URL in the app's secrets.")
        return
    except RuntimeError as problem:  # its messages contain no secrets
        st.error(f"{problem} Please reload the page in a minute.")
        return
    user = st.session_state.get("user")
    if user is None:
        sign_in_page()
        return
    with st.sidebar:
        st.markdown(f"**{user.name}** · {ROLES[user.role][0]}")
        st.button("Sign out", on_click=sign_out, width="stretch")
        st.caption("OakRoom Furniture, its suppliers and all documents are made up. You see only your own visit, "
                   "and it is deleted after a day. Your own files can't be uploaded here, so nobody shows real "
                   "invoices or ID cards to a demo.")
    if message := st.session_state.pop("message", None):
        (st.success if message.startswith("✅") else st.warning)(plain(message))
    with psycopg.connect(DATABASE, autocommit=True) as conn:
        open_visit(conn, st.session_state.visitor)
        if user.role == "finance":
            finance_page(conn, reading)
        else:
            manager_page(conn)


main()
