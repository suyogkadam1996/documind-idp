"""Create the tables and load our suppliers and orders from data/records/.

    python scripts/setup_database.py

Safe to run again, for example after changing a file in data/records/.
"""

import os
import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from documind.records import prepare  # noqa: E402

url = os.environ.get("DATABASE_URL") or sys.exit("DATABASE_URL is not set. Rebuild the container.")
try:
    with psycopg.connect(url, autocommit=True) as conn:
        prepare(conn)
        suppliers, orders = conn.execute(
            "SELECT (SELECT count(*) FROM suppliers), (SELECT count(*) FROM orders)").fetchone()
except psycopg.OperationalError:
    sys.exit("Can't reach the database. Is it running?")
except psycopg.Error as problem:
    sys.exit(f"Nothing was changed, because of a mistake in data/records/: {problem}")
print(f"Ready: {suppliers} suppliers, {orders} orders.")
