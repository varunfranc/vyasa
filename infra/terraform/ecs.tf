resource "aws_ecs_cluster" "main" {
  name = local.name
  setting {
    name  = "containerInsights"
    value = "enabled"
  }
}

resource "aws_cloudwatch_log_group" "app" {
  for_each          = toset(["api", "worker", "agent", "migrate"])
  name              = "/vyasa/${var.env}/${each.key}"
  retention_in_days = 30 # logs must never carry transcripts; see backend logging rules
}

# ---------------------------------------------------------------- IAM

data "aws_iam_policy_document" "ecs_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "execution" {
  name               = "${local.name}-execution"
  assume_role_policy = data.aws_iam_policy_document.ecs_assume.json
}

resource "aws_iam_role_policy_attachment" "execution" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_iam_role_policy" "execution_secrets" {
  role = aws_iam_role.execution.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue"]
      Resource = [aws_secretsmanager_secret.app.arn]
    }]
  })
}

resource "aws_iam_role" "task" {
  name               = "${local.name}-task"
  assume_role_policy = data.aws_iam_policy_document.ecs_assume.json
}

resource "aws_iam_role_policy" "task_s3" {
  role = aws_iam_role.task.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
      Resource = ["${aws_s3_bucket.media.arn}/*"]
    }]
  })
}

# ---------------------------------------------------------------- task definitions

locals {
  image = "${aws_ecr_repository.backend.repository_url}:${var.image_tag}"
  secret_keys = [
    "VYASA_DATABASE_URL", "ANTHROPIC_API_KEY", "SARVAM_API_KEY", "LIVEKIT_URL", "LIVEKIT_API_KEY",
    "LIVEKIT_API_SECRET", "VYASA_LIVEKIT_SIP_TRUNK_ID", "VYASA_WA_PHONE_NUMBER_ID", "VYASA_WA_BUSINESS_NUMBER",
    "VYASA_WA_ACCESS_TOKEN", "VYASA_WA_APP_SECRET", "VYASA_WA_VERIFY_TOKEN", "VYASA_FCM_PROJECT_ID",
    "VYASA_FCM_SERVICE_ACCOUNT_JSON", "VYASA_INTERNAL_API_TOKEN", "VYASA_OPS_ALERT_WEBHOOK_URL",
  ]
  secrets = [for k in local.secret_keys : { name = k, valueFrom = "${aws_secretsmanager_secret.app.arn}:${k}::" }]
  environment = [
    { name = "VYASA_ENV", value = var.env },
    { name = "VYASA_PUBLIC_BASE_URL", value = "https://${var.domain_name}" },
    { name = "VYASA_S3_BUCKET", value = aws_s3_bucket.media.bucket },
    { name = "VYASA_AWS_REGION", value = var.region },
  ]
  services = {
    api     = { command = ["vyasa-api"], cpu = 512, memory = 1024, port = 8000 }
    worker  = { command = ["vyasa-worker"], cpu = 512, memory = 1024, port = null }
    agent   = { command = ["vyasa-agent", "start"], cpu = 2048, memory = 4096, port = null }
    migrate = { command = ["alembic", "upgrade", "head"], cpu = 256, memory = 512, port = null }
  }
}

resource "aws_ecs_task_definition" "app" {
  for_each                 = local.services
  family                   = "${local.name}-${each.key}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = each.value.cpu
  memory                   = each.value.memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn
  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "X86_64"
  }
  container_definitions = jsonencode([{
    name         = each.key
    image        = local.image
    command      = each.value.command
    essential    = true
    environment  = local.environment
    secrets      = local.secrets
    portMappings = each.value.port == null ? [] : [{ containerPort = each.value.port, protocol = "tcp" }]
    # Agents drain in-flight calls on deploy (LiveKit worker drain); give them time to finish.
    stopTimeout = each.key == "agent" ? 120 : 30
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.app[each.key].name
        awslogs-region        = var.region
        awslogs-stream-prefix = each.key
      }
    }
  }])
}

resource "aws_ecs_service" "app" {
  for_each = {
    api    = var.api_desired
    worker = var.worker_desired
    agent  = var.agent_desired
  }
  name                               = each.key
  cluster                            = aws_ecs_cluster.main.id
  task_definition                    = aws_ecs_task_definition.app[each.key].arn
  desired_count                      = each.value
  launch_type                        = "FARGATE"
  deployment_minimum_healthy_percent = 100
  deployment_maximum_percent         = 200
  enable_execute_command             = var.env != "prod"

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  network_configuration {
    subnets          = aws_subnet.private[*].id
    security_groups  = [aws_security_group.app.id]
    assign_public_ip = false
  }

  dynamic "load_balancer" {
    for_each = each.key == "api" ? [1] : []
    content {
      target_group_arn = aws_lb_target_group.api.arn
      container_name   = "api"
      container_port   = 8000
    }
  }

  lifecycle {
    # autoscaling owns the count; CI (backend-deploy) owns the task definition revision
    ignore_changes = [desired_count, task_definition]
  }
  depends_on = [aws_lb_listener.https]
}

# ---------------------------------------------------------------- agent autoscaling
# Calls cluster around 5:30-8:00 IST. Scale on CPU, and pre-warm with a schedule before the peak.

resource "aws_appautoscaling_target" "agent" {
  service_namespace  = "ecs"
  resource_id        = "service/${aws_ecs_cluster.main.name}/${aws_ecs_service.app["agent"].name}"
  scalable_dimension = "ecs:service:DesiredCount"
  min_capacity       = var.agent_desired
  max_capacity       = var.agent_max
}

resource "aws_appautoscaling_policy" "agent_cpu" {
  name               = "${local.name}-agent-cpu"
  service_namespace  = aws_appautoscaling_target.agent.service_namespace
  resource_id        = aws_appautoscaling_target.agent.resource_id
  scalable_dimension = aws_appautoscaling_target.agent.scalable_dimension
  policy_type        = "TargetTrackingScaling"
  target_tracking_scaling_policy_configuration {
    target_value = 55
    predefined_metric_specification {
      predefined_metric_type = "ECSServiceAverageCPUUtilization"
    }
    scale_in_cooldown  = 600
    scale_out_cooldown = 60
  }
}

resource "aws_appautoscaling_scheduled_action" "agent_morning_up" {
  name               = "${local.name}-agent-morning-up"
  service_namespace  = aws_appautoscaling_target.agent.service_namespace
  resource_id        = aws_appautoscaling_target.agent.resource_id
  scalable_dimension = aws_appautoscaling_target.agent.scalable_dimension
  schedule           = "cron(15 5 * * ? *)"
  timezone           = "Asia/Kolkata"
  scalable_target_action {
    min_capacity = max(var.agent_desired, ceil(var.agent_max / 2))
    max_capacity = var.agent_max
  }
}

resource "aws_appautoscaling_scheduled_action" "agent_morning_down" {
  name               = "${local.name}-agent-morning-down"
  service_namespace  = aws_appautoscaling_target.agent.service_namespace
  resource_id        = aws_appautoscaling_target.agent.resource_id
  scalable_dimension = aws_appautoscaling_target.agent.scalable_dimension
  schedule           = "cron(30 9 * * ? *)"
  timezone           = "Asia/Kolkata"
  scalable_target_action {
    min_capacity = var.agent_desired
    max_capacity = var.agent_max
  }
}
