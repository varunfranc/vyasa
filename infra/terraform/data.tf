# ---------------------------------------------------------------- Postgres

resource "random_password" "db" {
  length  = 32
  special = false
}

resource "aws_db_subnet_group" "main" {
  name       = local.name
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_db_parameter_group" "main" {
  name   = local.name
  family = "postgres17"
  parameter {
    name  = "rds.force_ssl"
    value = "1"
  }
  parameter {
    name  = "log_min_duration_statement"
    value = "500"
  }
}

resource "aws_db_instance" "main" {
  identifier                   = local.name
  engine                       = "postgres"
  engine_version               = "17"
  instance_class               = var.db_instance_class
  allocated_storage            = 20
  max_allocated_storage        = 200
  storage_type                 = "gp3"
  storage_encrypted            = true
  db_name                      = "vyasa"
  username                     = "vyasa"
  password                     = random_password.db.result
  db_subnet_group_name         = aws_db_subnet_group.main.name
  vpc_security_group_ids       = [aws_security_group.db.id]
  parameter_group_name         = aws_db_parameter_group.main.name
  multi_az                     = var.db_multi_az
  backup_retention_period      = 7
  deletion_protection          = var.env == "prod"
  skip_final_snapshot          = var.env != "prod"
  final_snapshot_identifier    = var.env == "prod" ? "${local.name}-final" : null
  performance_insights_enabled = true
  auto_minor_version_upgrade   = true
  publicly_accessible          = false
}

# ---------------------------------------------------------------- S3 (voice notes, blessings)

resource "aws_s3_bucket" "media" {
  bucket = "${local.name}-media-${data.aws_caller_identity.current.account_id}"
}

data "aws_caller_identity" "current" {}

resource "aws_s3_bucket_public_access_block" "media" {
  bucket                  = aws_s3_bucket.media.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "media" {
  bucket = aws_s3_bucket.media.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# Retention is the product promise, so it is enforced by the bucket, not by application code.
resource "aws_s3_bucket_lifecycle_configuration" "media" {
  bucket = aws_s3_bucket.media.id
  rule {
    id     = "tmp-1-day"
    status = "Enabled"
    filter { prefix = "tmp/" }
    expiration { days = 1 }
  }
  rule {
    id     = "voice-notes-30-days"
    status = "Enabled"
    filter { prefix = "notes/" }
    expiration { days = 30 }
  }
  rule {
    id     = "blessings-1-year"
    status = "Enabled"
    filter { prefix = "blessings/" }
    expiration { days = 365 }
  }
}

# ---------------------------------------------------------------- images

resource "aws_ecr_repository" "backend" {
  name                 = "${local.name}-backend"
  image_tag_mutability = "IMMUTABLE"
  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "backend" {
  repository = aws_ecr_repository.backend.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "keep last 30 images"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 30 }
      action       = { type = "expire" }
    }]
  })
}

# ---------------------------------------------------------------- secrets

# One JSON secret per environment. Terraform creates it with the DB URL; fill the provider keys
# once with: aws secretsmanager put-secret-value (see infra/README.md). Terraform ignores later edits.
resource "aws_secretsmanager_secret" "app" {
  name = "${local.name}/app"
}

resource "aws_secretsmanager_secret_version" "app" {
  secret_id = aws_secretsmanager_secret.app.id
  secret_string = jsonencode({
    VYASA_DATABASE_URL             = "postgresql+asyncpg://vyasa:${random_password.db.result}@${aws_db_instance.main.address}:5432/vyasa?ssl=require"
    ANTHROPIC_API_KEY              = "set-me"
    SARVAM_API_KEY                 = "set-me"
    LIVEKIT_URL                    = "set-me"
    LIVEKIT_API_KEY                = "set-me"
    LIVEKIT_API_SECRET             = "set-me"
    VYASA_LIVEKIT_SIP_TRUNK_ID     = "set-me"
    VYASA_WA_PHONE_NUMBER_ID       = "set-me"
    VYASA_WA_BUSINESS_NUMBER       = "set-me"
    VYASA_WA_ACCESS_TOKEN          = "set-me"
    VYASA_WA_APP_SECRET            = "set-me"
    VYASA_WA_VERIFY_TOKEN          = "set-me"
    VYASA_FCM_PROJECT_ID           = "set-me"
    VYASA_FCM_SERVICE_ACCOUNT_JSON = "{}"
    VYASA_INTERNAL_API_TOKEN       = random_password.internal.result
    VYASA_OPS_ALERT_WEBHOOK_URL    = ""
  })
  lifecycle {
    ignore_changes = [secret_string]
  }
}

resource "random_password" "internal" {
  length  = 40
  special = false
}
