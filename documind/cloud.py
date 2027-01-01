"""The mailbox in the cloud: a bucket for the files, and a queue that says which file has arrived.

    upload    file -> bucket. The cloud itself then writes a message into the queue.
    worker    message -> file -> Petra's desk (documind/inbox.py) -> delete the file and the message

THE MOST IMPORTANT RULE: a message is only deleted AFTER the document is safe in our database. If the
worker stops in the middle, the message comes back by itself, and the next worker starts again. So a
document can be handled twice, but never get lost. Twice is harmless: the database knows the file.
"""

import json
import os
import re
import tempfile
import uuid
from collections.abc import Callable
from pathlib import Path
from urllib.parse import unquote_plus

import boto3
import psycopg
from botocore.config import Config
from botocore.exceptions import ClientError

from . import inbox
from .ai import AIUnavailable

PRACTICE = "practice"
FOLDER = "incoming/"
TRY_AGAIN = 10        # seconds until a failed message comes back
MOST_TRIES = 3        # the same number as in infra/main.tf


class Cloud:
    def __init__(self, environment: str | None = None):
        environment = environment or os.environ.get("DOCUMIND_ENV", PRACTICE)
        settings = {"region_name": os.environ.get("AWS_REGION", "eu-central-1")}
        if environment == PRACTICE:  # never a real account by accident
            settings |= {"endpoint_url": os.environ.get("PRACTICE_CLOUD", "http://localhost:4566"),
                         "aws_access_key_id": "test", "aws_secret_access_key": "test",
                         "config": Config(s3={"addressing_style": "path"}, retries={"max_attempts": 2})}
        self.s3, self.sqs = boto3.client("s3", **settings), boto3.client("sqs", **settings)
        self.bucket = os.environ.get("DOCUMIND_BUCKET", f"documind-{environment}-incoming")
        self.queue = self.sqs.get_queue_url(QueueName=f"documind-{environment}-incoming")["QueueUrl"]
        self.failed = self.sqs.get_queue_url(QueueName=f"documind-{environment}-failed")["QueueUrl"]

    def upload(self, path: str | Path) -> str:
        """Two files can have the same name, so each gets a random part in front."""
        key = f"{FOLDER}{uuid.uuid4().hex[:8]}-{Path(path).name}"
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=Path(path).read_bytes())
        return key

    def waiting(self) -> dict[str, int]:
        def count(queue, name):
            return int(self.sqs.get_queue_attributes(QueueUrl=queue, AttributeNames=[name])["Attributes"][name])
        return {"waiting": count(self.queue, "ApproximateNumberOfMessages"),
                "being handled": count(self.queue, "ApproximateNumberOfMessagesNotVisible"),
                "failed": count(self.failed, "ApproximateNumberOfMessages")}

    def work_once(self, conn, connect: Callable, wait: int = 10) -> list[str] | None:
        """Handle one message. Returns what happened, or None if no message was waiting."""
        found = self.sqs.receive_message(QueueUrl=self.queue, MaxNumberOfMessages=1, WaitTimeSeconds=wait,
                                         AttributeNames=["ApproximateReceiveCount"]).get("Messages")
        if not found:
            return None
        message = found[0]
        attempt = int(message["Attributes"]["ApproximateReceiveCount"])
        said = []
        try:
            # One message can name several files. After setting up a queue, AWS also sends a test without any.
            for record in json.loads(message["Body"]).get("Records", []):
                said.append(self._handle(conn, connect, unquote_plus(record["s3"]["object"]["key"])))
        except (AIUnavailable, psycopg.OperationalError) as problem:
            # Not the document's fault. The message stays in the queue and comes back.
            self.sqs.change_message_visibility(QueueUrl=self.queue, ReceiptHandle=message["ReceiptHandle"],
                                               VisibilityTimeout=TRY_AGAIN)
            then = f"again in {TRY_AGAIN} s" if attempt < MOST_TRIES else 'it goes to the queue "failed"'
            return said + [f"attempt {attempt} of {MOST_TRIES} failed, {then}: {problem}"]
        self.sqs.delete_message(QueueUrl=self.queue, ReceiptHandle=message["ReceiptHandle"])
        return said or ["a test message from the cloud, nothing to do"]

    def _handle(self, conn, connect: Callable, key: str) -> str:
        name = re.sub(r"^[0-9a-f]{8}-", "", key.rpartition("/")[2])
        try:
            content = self.s3.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        except ClientError as error:
            if error.response["Error"]["Code"] in ("NoSuchKey", "404"):
                return f"{name}: was already handled"  # we stopped between deleting the file and the message
            raise
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / name  # the ending tells what kind of file it is
            path.write_bytes(content)
            try:
                document, known = inbox.add(conn, path, connect)
                result = f"{document.id} {document.status.upper()} {name}" + (" (was already here)" if known else "")
            except inbox.NotPossible as problem:  # for example a real ID card: we may not keep it
                result = f"REFUSED {name}: {problem}"
        # Now it is safe in the database (or refused). The bucket is only a mailbox, not an archive.
        self.s3.delete_object(Bucket=self.bucket, Key=key)
        return result

    def retry_failed(self) -> int:
        """Put the failed messages back into the normal queue, after the cause was repaired."""
        moved = 0
        while found := self.sqs.receive_message(QueueUrl=self.failed, MaxNumberOfMessages=10).get("Messages"):
            for message in found:
                self.sqs.send_message(QueueUrl=self.queue, MessageBody=message["Body"])
                self.sqs.delete_message(QueueUrl=self.failed, ReceiptHandle=message["ReceiptHandle"])
                moved += 1
        return moved
