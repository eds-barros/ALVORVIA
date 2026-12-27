variable "name" {
  description = "Nome do serviço (ex.: api)."
  type        = string
}

variable "environment_name" {
  description = "Prefixo do ambiente (ex.: alvorvia-dev)."
  type        = string
}

variable "cluster_arn" {
  type = string
}

variable "vpc_id" {
  type = string
}

variable "subnet_ids" {
  type = list(string)
}

variable "image" {
  description = "Imagem com tag imutável (ex.: <conta>.dkr.ecr.sa-east-1.amazonaws.com/alvorvia-dev/api:<sha>)."
  type        = string
}

variable "cpu" {
  type = number
}

variable "memory" {
  type = number
}

variable "desired_count" {
  type = number
}

variable "command" {
  type    = list(string)
  default = null
}

variable "container_port" {
  description = "Porta exposta; null para serviços sem entrada (worker, beat)."
  type        = number
  default     = null
}

variable "environment" {
  description = "Variáveis não sensíveis."
  type        = map(string)
  default     = {}
}

variable "secrets" {
  description = "Variável → ARN do segredo (opcionalmente com sufixo :chave-json::)."
  type        = map(string)
  default     = {}
}

variable "secret_arns" {
  description = "ARNs (sem sufixo) que a role de execução pode ler."
  type        = list(string)
  default     = []
}

variable "secrets_kms_key_arn" {
  type = string
}

variable "logs_kms_key_arn" {
  type = string
}

variable "log_retention_days" {
  type    = number
  default = 30
}

variable "target_group_arn" {
  type    = string
  default = null
}

variable "service_connect" {
  description = "Publica o serviço no Service Connect com este nome DNS (null: apenas cliente)."
  type = object({
    namespace_arn = string
    dns_name      = optional(string)
  })
}

variable "ingress_security_group_ids" {
  description = "SGs que podem acessar container_port, por nome estável (chaves conhecidas no plan)."
  type        = map(string)
  default     = {}
}

variable "task_role_policy_json" {
  description = "Permissões da aplicação (S3, SES etc.). Exige attach_task_role_policy = true."
  type        = string
  default     = null
}

variable "attach_task_role_policy" {
  description = "Indicador conhecido no plan (o JSON da política só é conhecido no apply)."
  type        = bool
  default     = false
}

variable "autoscaling" {
  description = "Escala por CPU; null desabilita."
  type = object({
    min_capacity       = number
    max_capacity       = number
    target_cpu_percent = number
  })
  default = null
}

variable "health_check_grace_period_seconds" {
  type    = number
  default = 60
}

variable "app_protocol" {
  description = "Protocolo que o Service Connect interpreta: http, http2 ou grpc. null: TCP puro (ex.: PgBouncer)."
  type        = string
  default     = "http"
}

variable "singleton" {
  description = "Nunca duas tarefas ao mesmo tempo: no deploy, a antiga para antes de a nova subir."
  type        = bool
  default     = false
}

variable "enable_execute_command" {
  description = "ECS Exec para diagnóstico (auditado no log do cluster)."
  type        = bool
  default     = false
}

variable "readonly_root_filesystem" {
  type    = bool
  default = true
}

variable "writable_paths" {
  description = "Diretórios graváveis (volumes efêmeros) quando a raiz é somente leitura."
  type        = list(string)
  default     = ["/tmp"]
}
