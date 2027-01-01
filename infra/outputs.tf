output "bucket" {
  description = "Put documents here, below incoming/"
  value       = aws_s3_bucket.incoming.bucket
}

output "queue" {
  description = "The worker takes its messages from here"
  value       = aws_sqs_queue.incoming.name
}

output "failed_queue" {
  description = "Documents that failed three times"
  value       = aws_sqs_queue.failed.name
}

output "worker_role" {
  description = "What the worker may do"
  value       = aws_iam_role.worker.arn
}
