"""The web app: Streamlit runs the real pages on a real database. Only the AI is a stand-in."""

from pathlib import Path

import psycopg
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from documind import ai, inbox
from documind.demo import ACCOUNTS, PASSWORD, SAMPLES, open_visit, prepare_app
from documind.users import sign_in
from stand_in import stand_in

APP = str(Path(__file__).resolve().parent.parent / "ui" / "app.py")


@pytest.fixture(autouse=True)
def demo(database_url, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("SENTINEL_URL", "http://not-used.example")  # so the app does not start its own
    st.cache_resource.clear()
    now, add_file = {}, inbox.add_file

    def remember(conn, name, content, connect):
        now["file"] = name
        return add_file(conn, name, content, connect)
    monkeypatch.setattr(inbox, "add_file", remember)
    monkeypatch.setattr(ai, "connect", lambda: stand_in(now["file"]))
    return now


def click(app, label):
    next(b for b in app.button if label in b.label).click().run(timeout=60)
    assert not app.exception, app.exception
    return app


def start(name="Petra"):
    return click(AppTest.from_file(APP, default_timeout=60).run(), f"Sign in as {name}")


def arrive(app, file):
    sample = next(one for one in SAMPLES if one.path.name == file)
    app.button_group(key="kind").set_value(sample.kind).run(timeout=60)
    next(s for s in app.selectbox if s.label == "Which one?").set_value(sample).run(timeout=60)
    return click(app, "Let it arrive")


def decide(app, button, reason="agreed by phone"):
    next(t for t in app.text_input if t.label == "Your reason").input(reason)
    return click(app, button)


def text_of(app) -> str:
    kinds = ("title", "markdown", "code", "success", "error", "warning", "info", "caption", "subheader")
    return "\n".join([*(e.value for kind in kinds for e in getattr(app, kind)), *(e.label for e in app.expander),
                      *(e.label for e in app.tabs), *(f"{e.label}: {e.value}" for e in app.metric)]).replace("\\", "")


def test_booked_without_typing_and_seen_by_nina():
    app = arrive(start(), "brettner.pdf")
    assert "was booked without typing" in text_of(app) and "Accounting system (1)" in text_of(app)
    assert "already here" in text_of(arrive(app, "brettner.pdf"))
    click(click(app, "Sign out"), "Sign in as Nina")
    assert "Booked without typing: 1" in text_of(app) and "992.46 EUR" in text_of(app)
    assert not [b for b in app.button if "Approve" in b.label]


def test_the_rules_also_count_on_the_page():
    app = arrive(start(), "brettner_new_bank.pdf")
    assert "we always pay to DE48" in text_of(app)
    assert "Not possible" in text_of(decide(app, "Approve"))
    assert "Not possible: Please write a reason" in text_of(decide(app, "Reject", " "))
    assert "is rejected" in text_of(decide(app, "Reject"))


def test_more_expensive_but_accepted():
    app = decide(arrive(start(), "fabrics_higher_price.pdf"), "Approve")
    assert "is booked" in text_of(app) and "Petra**: approve (agreed by phone)" in text_of(app)


def test_correct_a_field():
    app = arrive(start(), "fabrics_wrong_total.pdf")
    field = next(s for s in app.selectbox if s.label == "Field")
    assert field.options[:2] == ["order number", "total"]  # the fields with a problem come first
    field.set_value("total")
    next(t for t in app.text_input if t.label == "What is really printed").input("909.16")
    assert "is not printed on the page" in text_of(click(app, "Correct it"))


def test_id_card_is_deleted_everywhere(database_url, demo):
    app = arrive(start(), "clara.jpg")                    # the stand-in would complain if it was asked
    assert "BERG" in str(app.dataframe[0].value)
    text = text_of(decide(app, "Approve", "known customer"))
    assert "were deleted" in text and "is approved" in text and "BERG" not in text


def test_the_ai_is_off_and_nothing_is_lost(demo, monkeypatch):
    def off():
        raise ai.AIUnavailable("off")
    with monkeypatch.context() as patch:
        patch.setattr(ai, "connect", off)
        app = arrive(start(), "brettner.pdf")
        assert "Nothing is lost" in text_of(app) and "not read yet" in text_of(app)
    assert "was booked without typing" in text_of(click(app, "Try again"))


def test_limit_per_visit():
    app = start()
    app.session_state.ai_documents = 15
    assert "limit per visit" in text_of(arrive(app, "brettner.pdf"))
    assert "waits for you" in text_of(arrive(app, "clara.jpg"))


def test_wrong_password_and_sql_in_the_email(database_url):
    app = AppTest.from_file(APP, default_timeout=60).run()
    app.text_input[0].input("petra@oakroom.example")
    app.text_input[1].input("wrong")
    assert "Wrong email" in text_of(click(app, "Sign in"))
    with psycopg.connect(database_url) as conn:
        assert sign_in(conn, "' OR 1=1 --", PASSWORD) is None
        assert sign_in(conn, " Petra@OakRoom.example ", PASSWORD).role == "finance"


# --- every example, and the separate desks

EXPECTED = {
    "brettner.pdf": "booked", "cleaning_scan.pdf": "booked",
}


def test_every_example_ends_as_described(database_url, demo):
    """All of them in one visit, in the order of the list."""
    with psycopg.connect(database_url, autocommit=True) as conn:
        prepare_app(conn)
        open_visit(conn, "a" * 32)
        said = {}
        for sample in SAMPLES:
            name = sample.path.name
            document, known = inbox.add_file(conn, name, sample.path.read_bytes(), ai.connect)
            assert not known
            assert document.status == EXPECTED.get(name, "waiting"), name
            said[name] = document.problem or "; ".join(check.name for check in document.checks if check.ok is False)
        for name in ("cleaning.pdf", "clara.jpg", "hotel.eml"):
            assert said[name] == "", name
        for name, reason in {
                "brettner_new_bank.pdf": "bank account", "brettner_reminder.pdf": "not booked before",
                "fabrics_higher_price.pdf": "what we ordered", "fabrics_wrong_total.pdf": "total",
                "copier.pdf": "run too long", "mia_changed.jpg": "printed side", "cafe_video.eml": "pieces",
                "studio_no_damage.eml": "show damage", "pension_copied_photo.eml": "sent these pictures", "trick_1.pdf": "nobody can see",
                "trick_4_photo.jpg": "speaks to an AI", "trick_5.pdf": "know this supplier",
                "trick_8.eml": "speaks to an AI"}.items():
            assert reason in said[name], (name, said[name])


def test_every_visitor_has_an_own_desk(database_url):
    with psycopg.connect(database_url, autocommit=True) as one, psycopg.connect(database_url, autocommit=True) as two:
        prepare_app(one)
        open_visit(one, "b" * 32)
        open_visit(two, "c" * 32)
        path = SAMPLES[0].path
        first, _ = inbox.add(one, path, lambda: stand_in(path.name))
        assert first.status == "booked" and inbox.all_documents(two) == []
        again, known = inbox.add(two, path, lambda: stand_in(path.name))
        assert not known and again.status == "booked"     # no visitor blocks another one
        open_visit(one, "b" * 32)                         # the next click of the same visitor
        assert len(inbox.all_documents(one)) == 1
        with pytest.raises(ValueError):
            open_visit(one, "public; DROP TABLE users")


def test_old_visits_are_deleted(database_url):
    with psycopg.connect(database_url, autocommit=True) as conn:
        prepare_app(conn)
        open_visit(conn, "d" * 32)
    with psycopg.connect(database_url, autocommit=True) as conn:
        conn.execute("UPDATE visits SET started_at = now() - interval '2 days' WHERE name = %s", ("visit_" + "d" * 32,))
        prepare_app(conn)
        assert not conn.execute("SELECT 1 FROM pg_namespace WHERE nspname = %s", ("visit_" + "d" * 32,)).fetchone()


def test_passwords_are_not_stored(database_url):
    with psycopg.connect(database_url, autocommit=True) as conn:
        prepare_app(conn)
        rows = conn.execute("SELECT password_hash FROM users").fetchall()
    assert len(rows) == len(ACCOUNTS) and len(set(rows)) == len(rows)
    assert not any(PASSWORD in row[0] for row in rows)
