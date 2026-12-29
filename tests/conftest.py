"""Shared by the tests: a fresh database, separate from the one you work with."""

import os

import psycopg
import pytest

from documind.records import prepare


@pytest.fixture(scope="session")
def database_url():
    main = os.environ["DATABASE_URL"]
    with psycopg.connect(main, autocommit=True) as conn:
        conn.execute("DROP DATABASE IF EXISTS documind_test WITH (FORCE)")
        conn.execute("CREATE DATABASE documind_test")
    url = main.rpartition("/")[0] + "/documind_test"
    with psycopg.connect(url, autocommit=True) as conn:
        prepare(conn)
    return url


@pytest.fixture
def conn(database_url):
    """Our records are there, but no document has arrived yet."""
    with psycopg.connect(database_url, autocommit=True) as conn:
        conn.execute("TRUNCATE documents, decisions, bookings, contracts, id_checks, claims RESTART IDENTITY")
        prepare(conn)
        yield conn
