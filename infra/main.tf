# The recipe for DocuMind's mailbox in the cloud (AWS), written for Terraform.
#
#     file arrives -> bucket -> message in the queue -> our worker reads it
#                                   | failed 3 times
#                                   v
#                              queue "failed" -> alarm
#
# Not in here: the computer for the worker and the database (docs/decisions/0009-cloud-mailbox.md).

locals {
  name = "documind-${var.environment}"
}

# --- the bucket: a folder in the cloud where documents arrive

resource "aws_s3_bucket" "incoming" {
  bucket        = "${local.name}-incoming${var.bucket_suffix}"
  force_destroy = var.practice # only the practice cloud may delete a bucket with files in it
}

# Nobody from the internet can see the files, even if somebody makes a mistake later.
resource "aws_s3_bucket_public_access_block" "incoming" {
  bucket                  = aws_s3_bucket.incoming.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "incoming" {
  bucket = aws_s3_bucket.incoming.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# The worker deletes each file after saving it in the database. This is the second net.
resource "aws_s3_bucket_lifecycle_configuration" "incoming" {
  bucket = aws_s3_bucket.incoming.id
  rule {
    id     = "delete-forgotten-files"
    status = "Enabled"
    filter {
      prefix = "incoming/"
    }
    expiration {
      days = 14
    }
  }
}

# --- the queues: a waiting line, so that nothing gets lost while the worker is busy or off

resource "aws_sqs_queue" "failed" {
  name                      = "${local.name}-failed"
  message_retention_seconds = 1209600 # 14 days, the longest possible
  sqs_managed_sse_enabled   = true
}

resource "aws_sqs_queue" "incoming" {
  name                       = "${local.name}-incoming"
  visibility_timeout_seconds = 300    # a message that a worker holds is hidden from others for 5 minutes
  message_retention_seconds  = 345600 # 4 days
  receive_wait_time_seconds  = 10     # wait for a message instead of asking again and again
  sqs_managed_sse_enabled    = true

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.failed.arn
    maxReceiveCount     = 3 # after three failures, a person must look
  })
}

# Only our own bucket may put messages into the queue.
data "aws_iam_policy_document" "bucket_to_queue" {
  statement {
    actions   = ["sqs:SendMessage"]
    resources = [aws_sqs_queue.incoming.arn]
    principals {
      type        = "Service"
      identifiers = ["s3.amazonaws.com"]
    }
    condition {
      test     = "ArnEquals"
      variable = "aws:SourceArn"
      values   = [aws_s3_bucket.incoming.arn]
    }
  }
}

resource "aws_sqs_queue_policy" "incoming" {
  queue_url = aws_sqs_queue.incoming.id
  policy    = data.aws_iam_policy_document.bucket_to_queue.json
}

# "When a file arrives, write a message."
resource "aws_s3_bucket_notification" "incoming" {
  bucket = aws_s3_bucket.incoming.id
  queue {
    queue_arn     = aws_sqs_queue.incoming.arn
    events        = ["s3:ObjectCreated:*"]
    filter_prefix = "incoming/"
  }
  depends_on = [aws_sqs_queue_policy.incoming]
}

# --- the safe for the AI keys. Only the empty safe: a key must never stand in these files.

resource "aws_secretsmanager_secret" "ai_keys" {
  name                    = "${local.name}/ai-keys"
  description             = "Keys for the AI gateway. Put the value in by hand."
  recovery_window_in_days = var.practice ? 0 : 7
}

# --- what the worker may do: read and delete files, take messages, read its keys. Nothing else.

data "aws_iam_policy_document" "who" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "worker" {
  name               = "${local.name}-worker"
  assume_role_policy = data.aws_iam_policy_document.who.json
}

data "aws_iam_policy_document" "worker" {
  statement {
    sid       = "Files"
    actions   = ["s3:GetObject", "s3:DeleteObject"]
    resources = ["${aws_s3_bucket.incoming.arn}/incoming/*"]
  }
  statement {
    sid       = "Messages"
    actions   = ["sqs:GetQueueUrl", "sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:ChangeMessageVisibility"]
    resources = [aws_sqs_queue.incoming.arn]
  }
  statement {
    sid       = "Keys"
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [aws_secretsmanager_secret.ai_keys.arn]
  }
}

resource "aws_iam_role_policy" "worker" {
  name   = "documents-only"
  role   = aws_iam_role.worker.id
  policy = data.aws_iam_policy_document.worker.json
}

# --- the alarm: one failed document is enough

resource "aws_sns_topic" "alarm" {
  name = "${local.name}-alarm"
}

resource "aws_sns_topic_subscription" "alarm" {
  count     = var.alarm_email == "" ? 0 : 1
  topic_arn = aws_sns_topic.alarm.arn
  protocol  = "email"
  endpoint  = var.alarm_email
}

resource "aws_cloudwatch_metric_alarm" "failed" {
  alarm_name          = "${local.name}-failed-documents"
  alarm_description   = "At least one document failed three times."
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateNumberOfMessagesVisible"
  dimensions          = { QueueName = aws_sqs_queue.failed.name }
  statistic           = "Maximum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alarm.arn]
}
