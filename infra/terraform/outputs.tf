output "alb_dns_name" {
  description = "Point var.domain_name (CNAME/alias) here."
  value       = aws_lb.api.dns_name
}

output "ecr_repository_url" {
  value = aws_ecr_repository.backend.repository_url
}

output "cluster_name" {
  value = aws_ecs_cluster.main.name
}

output "private_subnet_ids" {
  value = aws_subnet.private[*].id
}

output "app_security_group_id" {
  value = aws_security_group.app.id
}

output "app_secret_arn" {
  value = aws_secretsmanager_secret.app.arn
}

output "media_bucket" {
  value = aws_s3_bucket.media.bucket
}

output "deploy_role_arn" {
  description = "Set as the AWS_DEPLOY_ROLE_ARN variable on the matching GitHub environment."
  value       = aws_iam_role.deploy.arn
}

output "alerts_topic_arn" {
  description = "Subscribe the on-call email/Slack to this topic."
  value       = aws_sns_topic.alerts.arn
}
