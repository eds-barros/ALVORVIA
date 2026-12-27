# Serviço ECS Fargate genérico (ADR-0008, ADR-0021).
# Padrões de segurança: sem IP público, raiz somente leitura, usuário não root (definido na
# imagem), segredos injetados pelo ECS a partir do Secrets Manager, logs cifrados.

data "aws_region" "current" {}

locals {
  full_name = "${var.environment_name}-${var.name}"
  has_port  = var.container_port != null
  port_name = "http"
}

resource "aws_cloudwatch_log_group" "this" {
  name              = "/alvorvia/${var.environment_name}/${var.name}"
  retention_in_days = var.log_retention_days
  kms_key_id        = var.logs_kms_key_arn
}

# ---------------------------------------------------------------- IAM
data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "execution" {
  name               = "${local.full_name}-execution"
  assume_role_policy = data.aws_iam_policy_document.assume.json
}

resource "aws_iam_role_policy_attachment" "execution" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

data "aws_iam_policy_document" "execution_secrets" {
  count = length(var.secret_arns) > 0 ? 1 : 0
  statement {
    actions   = ["secretsmanager:GetSecretValue"]
    resources = var.secret_arns
  }
  statement {
    actions   = ["kms:Decrypt"]
    resources = [var.secrets_kms_key_arn]
  }
}

resource "aws_iam_role_policy" "execution_secrets" {
  count  = length(var.secret_arns) > 0 ? 1 : 0
  name   = "read-secrets"
  role   = aws_iam_role.execution.id
  policy = data.aws_iam_policy_document.execution_secrets[0].json
}

resource "aws_iam_role" "task" {
  name               = "${local.full_name}-task"
  assume_role_policy = data.aws_iam_policy_document.assume.json
}

resource "aws_iam_role_policy" "task" {
  count  = var.attach_task_role_policy ? 1 : 0
  name   = "app"
  role   = aws_iam_role.task.id
  policy = var.task_role_policy_json
}

data "aws_iam_policy_document" "exec" {
  statement {
    actions = [
      "ssmmessages:CreateControlChannel",
      "ssmmessages:CreateDataChannel",
      "ssmmessages:OpenControlChannel",
      "ssmmessages:OpenDataChannel",
    ]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "exec" {
  count  = var.enable_execute_command ? 1 : 0
  name   = "ecs-exec"
  role   = aws_iam_role.task.id
  policy = data.aws_iam_policy_document.exec.json
}

# ---------------------------------------------------------------- rede
resource "aws_security_group" "this" {
  name        = local.full_name
  description = "Tarefas do servico ${var.name}"
  vpc_id      = var.vpc_id
}

resource "aws_vpc_security_group_ingress_rule" "this" {
  for_each                     = local.has_port ? var.ingress_security_group_ids : {}
  security_group_id            = aws_security_group.this.id
  referenced_security_group_id = each.value
  ip_protocol                  = "tcp"
  from_port                    = var.container_port
  to_port                      = var.container_port
  description                  = "Entrada na porta do servico"
}

# Saída liberada: chamadas a AWS APIs, gateways de pagamento e e-mail passam pelo NAT.
resource "aws_vpc_security_group_egress_rule" "all" {
  security_group_id = aws_security_group.this.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
  description       = "Saida"
}

# ---------------------------------------------------------------- tarefa e serviço
resource "aws_ecs_task_definition" "this" {
  family                   = local.full_name
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.cpu
  memory                   = var.memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "X86_64"
  }

  container_definitions = jsonencode([
    merge(
      {
        name                   = var.name
        image                  = var.image
        essential              = true
        readonlyRootFilesystem = var.readonly_root_filesystem
        environment            = [for k, v in var.environment : { name = k, value = v }]
        secrets                = [for k, v in var.secrets : { name = k, valueFrom = v }]
        linuxParameters        = { initProcessEnabled = true }
        mountPoints = [for i, path in var.writable_paths : {
          sourceVolume  = "writable-${i}"
          containerPath = path
          readOnly      = false
        }]
        logConfiguration = {
          logDriver = "awslogs"
          options = {
            awslogs-group         = aws_cloudwatch_log_group.this.name
            awslogs-region        = data.aws_region.current.region
            awslogs-stream-prefix = var.name
          }
        }
        portMappings = local.has_port ? [merge(
          {
            name          = local.port_name
            containerPort = var.container_port
            protocol      = "tcp"
          },
          var.app_protocol == null ? {} : { appProtocol = var.app_protocol },
        )] : []
      },
      var.command == null ? {} : { command = var.command },
    )
  ])

  # Diretórios graváveis com raiz somente leitura.
  dynamic "volume" {
    for_each = var.writable_paths
    content {
      name = "writable-${volume.key}"
    }
  }
}

resource "aws_ecs_service" "this" {
  name                               = var.name
  cluster                            = var.cluster_arn
  task_definition                    = aws_ecs_task_definition.this.arn
  desired_count                      = var.desired_count
  launch_type                        = "FARGATE"
  enable_execute_command             = var.enable_execute_command
  propagate_tags                     = "SERVICE"
  health_check_grace_period_seconds  = var.target_group_arn == null ? null : var.health_check_grace_period_seconds
  deployment_minimum_healthy_percent = var.singleton ? 0 : 100
  deployment_maximum_percent         = var.singleton ? 100 : 200

  network_configuration {
    subnets          = var.subnet_ids
    security_groups  = [aws_security_group.this.id]
    assign_public_ip = false
  }

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  dynamic "load_balancer" {
    for_each = var.target_group_arn == null ? [] : [var.target_group_arn]
    content {
      target_group_arn = load_balancer.value
      container_name   = var.name
      container_port   = var.container_port
    }
  }

  service_connect_configuration {
    enabled   = true
    namespace = var.service_connect.namespace_arn

    dynamic "service" {
      for_each = local.has_port && var.service_connect.dns_name != null ? [var.service_connect.dns_name] : []
      content {
        port_name      = local.port_name
        discovery_name = service.value
        client_alias {
          port     = var.container_port
          dns_name = service.value
        }
      }
    }
  }

  lifecycle {
    # desired_count: controlado pelo autoscaling. task_definition: quem troca é o deploy (ops/deploy.py), que
    # parte da última revisão da família. Mudança feita aqui chega aos serviços no deploy seguinte (ADR-0051).
    ignore_changes = [desired_count, task_definition]
  }
}

# ---------------------------------------------------------------- autoscaling
resource "aws_appautoscaling_target" "this" {
  count              = var.autoscaling == null ? 0 : 1
  service_namespace  = "ecs"
  resource_id        = "service/${split("/", var.cluster_arn)[1]}/${aws_ecs_service.this.name}"
  scalable_dimension = "ecs:service:DesiredCount"
  min_capacity       = var.autoscaling.min_capacity
  max_capacity       = var.autoscaling.max_capacity
}

resource "aws_appautoscaling_policy" "cpu" {
  count              = var.autoscaling == null ? 0 : 1
  name               = "${local.full_name}-cpu"
  policy_type        = "TargetTrackingScaling"
  service_namespace  = aws_appautoscaling_target.this[0].service_namespace
  resource_id        = aws_appautoscaling_target.this[0].resource_id
  scalable_dimension = aws_appautoscaling_target.this[0].scalable_dimension
  target_tracking_scaling_policy_configuration {
    target_value       = var.autoscaling.target_cpu_percent
    scale_in_cooldown  = 300
    scale_out_cooldown = 60
    predefined_metric_specification {
      predefined_metric_type = "ECSServiceAverageCPUUtilization"
    }
  }
}
