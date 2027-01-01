"""The mailbox in the cloud. First build it: see infra/README.md.

    python scripts/cloud.py upload data/invoices/lamps.pdf    put files into the bucket
    python scripts/cloud.py worker                            handle everything that waits, then stop
    python scripts/cloud.py worker --forever                  keep waiting for new files (Ctrl+C stops)
    python scripts/cloud.py status                            how many wait, how many failed
    python scripts/cloud.py retry-failed                      try the failed ones again
"""

import argparse
import os
import sys
from pathlib import Path

import psycopg
from botocore.exceptions import BotoCoreError, ClientError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from documind.ai import connect  # noqa: E402
from documind.cloud import TRY_AGAIN, Cloud  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("upload").add_argument("files", nargs="+")
    commands.add_parser("worker").add_argument("--forever", action="store_true")
    commands.add_parser("status")
    commands.add_parser("retry-failed")
    options = parser.parse_args()
    try:
        return run(Cloud(), options)
    except (BotoCoreError, ClientError) as problem:
        print(f"Can't use the cloud: {problem}\nIs the practice cloud running, and did you run terraform apply?")
    except psycopg.OperationalError:
        print("Can't reach the database. Is it running?")
    except OSError as problem:
        print(f"Can't open the file: {problem}")
    except KeyboardInterrupt:
        print("\nStopped. Nothing is lost.")
        return 0
    return 1


def run(cloud: Cloud, options) -> int:
    if options.command == "upload":
        for file in options.files:
            print(f"uploaded  {cloud.upload(file)}")
    elif options.command == "retry-failed":
        print(f"{cloud.retry_failed()} messages are waiting again")
    elif options.command == "worker":
        url = os.environ.get("DATABASE_URL") or sys.exit("DATABASE_URL is not set.")
        with psycopg.connect(url, autocommit=True) as conn:
            while True:
                said = cloud.work_once(conn, connect, wait=5)
                for line in said or []:
                    print(line, flush=True)
                # A message that failed comes back after some seconds, so look a little longer.
                if said is None and not options.forever and not _more_to_come(cloud):
                    break
    if options.command != "worker" or not options.forever:
        print("   ".join(f"{name}: {number}" for name, number in cloud.waiting().items()))
    return 0


def _more_to_come(cloud: Cloud) -> bool:
    import time
    now = cloud.waiting()
    if now["being handled"]:
        time.sleep(TRY_AGAIN / 2)
    return bool(now["waiting"] or now["being handled"])


if __name__ == "__main__":
    sys.exit(main())
