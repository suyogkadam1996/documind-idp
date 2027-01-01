"""The mailbox in the cloud, with moto: a pretend AWS inside the test."""

import json
import re
from pathlib import Path

import boto3
import pytest
from moto import mock_aws
from pretend_ai import PretendAI
from right_answers import perfect

from documind import cloud as cloud_module
from documind import inbox
from documind.ai import AIUnavailable
from documind.cloud import MOST_TRIES, Cloud

ROOT = Path(__file__).parent.parent
RECIPE = (ROOT / "infra" / "main.tf").read_text(encoding="utf-8")


@pytest.fixture
def cloud(monkeypatch):
    """Built by hand like in infra/main.tf, because Terraform itself is not needed for these tests."""
    for name, value in (("AWS_ACCESS_KEY_ID", "test"), ("AWS_SECRET_ACCESS_KEY", "test"), ("DOCUMIND_ENV", "test")):
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(cloud_module, "TRY_AGAIN", 0)
    with mock_aws():
        s3, sqs = boto3.client("s3", "eu-central-1"), boto3.client("sqs", "eu-central-1")

        def queue(name, **attributes):
            url = sqs.create_queue(QueueName=name, Attributes=attributes)["QueueUrl"]
            return sqs.get_queue_attributes(QueueUrl=url, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
        failed = queue("documind-test-failed")
        arn = queue("documind-test-incoming", RedrivePolicy=json.dumps(
            {"deadLetterTargetArn": failed, "maxReceiveCount": MOST_TRIES}))
        s3.create_bucket(Bucket="documind-test-incoming",
                         CreateBucketConfiguration={"LocationConstraint": "eu-central-1"})
        s3.put_bucket_notification_configuration(
            Bucket="documind-test-incoming", NotificationConfiguration={"QueueConfigurations": [
                {"QueueArn": arn, "Events": ["s3:ObjectCreated:*"]}]})
        yield Cloud()


def files_left(cloud) -> int:
    return cloud.s3.list_objects_v2(Bucket=cloud.bucket)["KeyCount"]


def work(cloud, conn, connect) -> list[str]:
    """Handle everything that waits, like the worker does."""
    said = []
    while (one := cloud.work_once(conn, connect, wait=0)) is not None:
        said += one
    return said


def reads(file):
    return lambda: PretendAI(perfect(file))


def off():
    raise AIUnavailable("Sentinel is off")


def test_from_the_bucket_to_the_books(cloud, conn):
    cloud.upload(ROOT / "data" / "invoices" / "lamps.pdf")
    said = work(cloud, conn, reads("lamps.pdf"))
    assert "2001 BOOKED lamps.pdf" in said
    assert files_left(cloud) == 0
    assert cloud.waiting() == {"waiting": 0, "being handled": 0, "failed": 0}


def test_ai_is_off_and_nothing_is_lost(cloud, conn):
    cloud.upload(ROOT / "data" / "invoices" / "lamps.pdf")
    said = [line for line in work(cloud, conn, off) if "attempt" in line]
    assert len(said) == MOST_TRIES and "failed" in said[-1]
    assert cloud.waiting()["failed"] == 1 and files_left(cloud) == 1
    assert cloud.retry_failed() == 1
    assert "2001 BOOKED lamps.pdf" in work(cloud, conn, reads("lamps.pdf"))
    assert files_left(cloud) == 0


def test_worker_stops_before_deleting_the_message(cloud, conn, monkeypatch):
    """The power goes off right after the booking. The message comes back, but nothing is booked twice."""
    cloud.upload(ROOT / "data" / "invoices" / "lamps.pdf")

    class PowerCut(Exception):
        pass
    real = cloud.s3.delete_object

    def cut(**_):
        raise PowerCut
    cloud.s3.delete_object = cut
    with pytest.raises(PowerCut):
        work(cloud, conn, reads("lamps.pdf"))
    assert [document.status for document in inbox.all_documents(conn)] == ["booked"]
    cloud.s3.delete_object = real
    key = cloud.s3.list_objects_v2(Bucket=cloud.bucket)["Contents"][0]["Key"]
    assert cloud._handle(conn, off, key) == "2001 BOOKED lamps.pdf (was already here)"
    assert cloud._handle(conn, off, key) == "lamps.pdf: was already handled"
    assert len(inbox.bookings(conn)) == 1


def test_refused_file_is_deleted_from_the_bucket(cloud, conn, monkeypatch):
    def refuse(*_):
        raise inbox.NotPossible("we may not keep it")
    monkeypatch.setattr(inbox, "add_file", refuse)
    cloud.upload(ROOT / "data" / "ids" / "clara.jpg")
    assert any(line.startswith("REFUSED clara.jpg") for line in work(cloud, conn, off))
    assert files_left(cloud) == 0 and cloud.waiting()["failed"] == 0


def test_name_with_spaces_and_umlauts(cloud, conn, tmp_path):
    file = tmp_path / "Rechnung März 1+1.pdf"
    file.write_bytes((ROOT / "data" / "invoices" / "lamps.pdf").read_bytes())
    cloud.upload(file)
    assert "2001 BOOKED Rechnung März 1+1.pdf" in work(cloud, conn, reads("lamps.pdf"))


# --- the recipe

def test_recipe_and_code_fit_together():
    assert re.search(r"maxReceiveCount\s*=\s*(\d+)", RECIPE)[1] == str(MOST_TRIES)
    for name in ("-incoming", "-failed"):
        assert f'"${{local.name}}{name}' in RECIPE


def test_no_key_and_no_star_in_the_recipe():
    everything = "".join(path.read_text(encoding="utf-8") for path in (ROOT / "infra").glob("*.tf"))
    assert not re.search(r"AKIA[0-9A-Z]{16}|gsk_|AIza", everything)
    assert not re.search(r'(actions|resources)\s*=\s*\[\s*"\*"', everything)   # nobody may do everything
