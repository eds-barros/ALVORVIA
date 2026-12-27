# Terraform: ambientes dev, staging e produção

| Campo | Valor |
|---|---|
| Código | `infra/terraform` |
| Decisões | [ADR-0008](../adr/0008-infraestrutura-aws-ecs.md), [ADR-0021](../adr/0021-infraestrutura-como-codigo-terraform.md) |
| Situação | Código validado (`validate`, `terraform test`, checkov). **Nenhum `plan` ou `apply` foi executado contra a AWS** |

## 1. Topologia

```mermaid
flowchart LR
    U[Usuários] --> WAF[WAF regional<br/>regras gerenciadas + limite por IP]
    WAF --> ALB[ALB HTTPS<br/>TLS 1.2/1.3, *.domínio]
    subgraph VPC["VPC (2 AZs)"]
        subgraph PUB[Sub-redes públicas]
            ALB
            NAT[NAT]
        end
        subgraph APP[Sub-redes de aplicação]
            WEB[web<br/>Next.js :3000]
            API[api<br/>Django :8000]
            WK[worker<br/>Celery]
            BT[beat<br/>Celery, 1 tarefa]
            PGB[pgbouncer :6432<br/>modo transação]
            MIG[migrate<br/>tarefa avulsa]
        end
        subgraph DATA[Sub-redes de dados, sem internet]
            RDS[(RDS PostgreSQL 16)]
            RED[(ElastiCache Redis 7<br/>TLS)]
        end
    end
    ALB -- "*.domínio, console" --> WEB
    ALB -- "api.domínio" --> API
    ALB -- "*/api/v1/webhooks/*" --> API
    WEB -- "Service Connect<br/>http://api:8000" --> API
    API --> PGB
    WK --> PGB
    BT --> PGB
    PGB --> RDS
    MIG -- direto --> RDS
    API --> RED
    WK --> RED
    BT --> RED
    API --> S3[(S3 arquivos<br/>SSE-KMS)]
    APP --> NAT
```

| Camada | Recursos | Regras |
|---|---|---|
| Borda | WAF (IP reputation, Common, KnownBadInputs, SQLi, limite por IP), ALB, ACM curinga, Route 53 | HTTP só redireciona; `drop_invalid_header_fields`; logs do ALB (S3) e do WAF (CloudWatch), com `authorization` e `cookie` redigidos |
| Aplicação | ECS Fargate: `web`, `api`, `worker`, `beat`, `pgbouncer`, `migrate` | Sem IP público; raiz somente leitura (exceto PgBouncer); segredos injetados pelo ECS; logs cifrados; *circuit breaker* com rollback |
| Dados | RDS PostgreSQL 16, ElastiCache Redis 7 | Sem rota para a internet; entrada só dos security groups autorizados; KMS; `rds.force_ssl`; PITR |
| Arquivos | S3 por ambiente, GuardDuty Malware Protection for S3 | Bloqueio de acesso público, SSE-KMS, versionamento, somente TLS, CORS restrito ao domínio; verificação antimalware com etiqueta lida pela API antes do download (ADR-0029) |
| Chaves | KMS `data`, `secrets` e `logs` | Rotação anual automática |

### Proxies confiáveis e IP do cliente (C1B.2)

O IP do cliente é lido do `X-Forwarded-For`, contando os proxies confiáveis a partir do fim ([ADR-0025](../adr/0025-sessao-no-bff-renovacao-e-ip-do-cliente.md)). O módulo `environment` define:

| Serviço | Variável | Valor | Motivo |
|---|---|---|---|
| `api` | `TRUSTED_PROXY_COUNT` | `1` | O BFF (serviço `web`) envia um `X-Forwarded-For` de um único endereço |
| `web` | `TRUSTED_PROXY_COUNT` | `1` | O ALB acrescenta o IP do cliente ao fim do cabeçalho |
| `web` | `ALVORVIA_PUBLIC_SCHEME` | `https` | Links do Console para o host de cada instituição |

**A VALIDAR:** se o ECS Service Connect acrescenta endereço ao `X-Forwarded-For` entre `web` e `api`. Se acrescentar, o valor na `api` passa a `2`.

## 2. Estrutura do código

```text
infra/terraform/
├── .checkov.yaml               # exceções do SAST de IaC, com justificativa
├── bootstrap/                  # bucket do estado (uma vez por conta)
├── backup-account/             # conta secundária: cofre da segunda cópia (C9.4)
├── modules/
│   ├── network/                # VPC, sub-redes, NAT, endpoint S3, flow logs
│   ├── kms/ ecr/ secrets/ storage/
│   ├── database/               # RDS + parâmetros + monitoramento
│   ├── cache/                  # ElastiCache
│   ├── alb/                    # ALB, ACM, DNS, WAF, logs
│   ├── ecs-cluster/            # cluster + namespace do Service Connect
│   ├── ecs-service/            # serviço Fargate genérico
│   ├── monitoring/             # tópico, métricas dos logs e alarmes (C9.2)
│   ├── backup/                 # AWS Backup diário, 35 dias, cofre com trava (C9.2)
│   ├── email/                  # Amazon SES: domínio, DKIM, DMARC e alarmes (C9.4)
│   ├── github-oidc/            # role de deploy sem chaves estáticas
│   └── environment/            # composição de um ambiente (+ tests/)
└── envs/
    ├── dev/                    # terraform.tfvars: dimensionamento de dev
    ├── staging/                # terraform.tfvars: dimensionamento de staging
    └── prod/                   # terraform.tfvars: dimensionamento de produção (C9.4)
```

## 3. Estado remoto

1. Com credenciais de administrador da conta, rode o bootstrap uma única vez:

    ```bash
    terraform -chdir=infra/terraform/bootstrap init
    terraform -chdir=infra/terraform/bootstrap apply -var environment=dev
    ```

2. Crie `envs/dev/backend.hcl` a partir de `backend.hcl.example`, com o nome do bucket e a chave KMS que o bootstrap exibiu. Esse arquivo não é versionado, porque contém o ID da conta.
3. Inicialize: `terraform -chdir=infra/terraform/envs/dev init -backend-config=backend.hcl`.

O bloqueio usa `use_lockfile` (arquivo `.tflock` no próprio bucket), sem DynamoDB.

## 4. Dimensionamento por ambiente

| Item | dev | staging | prod |
|---|---|---|---|
| AZs / NAT | 2 / 1 NAT compartilhado | 2 / 1 NAT por AZ | 3 / 1 NAT por AZ |
| RDS | `db.t4g.small`, single-AZ, backup 7 dias, sem proteção contra exclusão | `db.t4g.medium`, **Multi-AZ**, backup 14 dias, proteção contra exclusão | `db.t4g.large`, **Multi-AZ**, backup 35 dias, proteção contra exclusão |
| Redis | `cache.t4g.micro`, sem réplica | `cache.t4g.small` + 1 réplica (failover) | Igual a staging |
| web / api | 1 tarefa cada | 2 a 4 / 2 a 6 tarefas (autoscaling por CPU 60%) | 2 a 6 / 2 a 8 tarefas |
| worker / beat / pgbouncer | 1 / 1 / 1 | 2 / 1 / 2 | 2 / 1 / 2 |
| Retenção de logs | 30 dias | 90 dias | 365 dias |

Os testes de plano impedem, em qualquer ambiente diferente de dev, banco sem Multi-AZ ou sem proteção contra exclusão, e retenção de backup menor que 7 dias. Em produção, recusam também NAT único, menos de 35 dias de recuperação, menos de um ano de logs, serviço com uma só tarefa, falta de destinatário de alarme e falta da segunda cópia.

Os tamanhos de produção são o ponto de partida. **A VALIDAR** com o teste de carga em staging e o volume do piloto (PR-03). O passo a passo está em [implantação em produção](../operacao/implantacao-em-producao.md).

## 5. Runbook de provisionamento

Executar após o primeiro `apply` de cada ambiente.

1. **Imagem do PgBouncer.** Espelhe a versão fixa no ECR do ambiente:

    ```bash
    docker pull edoburu/pgbouncer:v1.26.2-p0
    docker tag edoburu/pgbouncer:v1.26.2-p0 <ecr>/alvorvia-dev/pgbouncer:v1.26.2-p0
    docker push <ecr>/alvorvia-dev/pgbouncer:v1.26.2-p0
    ```

2. **Usuário da aplicação no banco.** Faça isto por sessão ECS Exec na tarefa `migrate`, nunca expondo o RDS:
    - leia a senha mestra no segredo indicado pela saída `database_master_secret_arn`;
    - crie `alvorvia_app` com senha aleatória, sem `SUPERUSER` nem `CREATEROLE`, dono do banco `alvorvia`.
3. **Valores dos segredos.** Grave com `aws secretsmanager put-secret-value`:

    | Segredo | Conteúdo |
    |---|---|
    | `alvorvia-<amb>/django-secret-key` | Texto aleatório com 50 ou mais caracteres |
    | `alvorvia-<amb>/field-encryption-keys` | Chaves Fernet separadas por vírgula (ADR-0013) |
    | `alvorvia-<amb>/pii-hmac-key` | Texto aleatório com 48 ou mais bytes |
    | `alvorvia-<amb>/jwt-signing-key` | Texto aleatório com 48 ou mais bytes, diferente dos demais (ADR-0023) |
    | `alvorvia-<amb>/vapid-private-key` | Saída de `manage.py generate_vapid_keys` (Web Push do portal, ADR-0019). Trocar a chave invalida as assinaturas dos navegadores |
    | `alvorvia-<amb>/database-app` | JSON `{"username", "password", "url": "postgres://alvorvia_app:…@pgbouncer:6432/alvorvia", "direct_url": "postgres://alvorvia_app:…@<endpoint-rds>:5432/alvorvia?sslmode=require"}` |

4. **Primeira implantação.** Com os segredos gravados, rode o workflow `deploy` ([implantação §5](../operacao/implantacao-em-producao.md#5-publicar-uma-versao)). Ele constrói as imagens, migra e atualiza os serviços.
    Para o primeiro tenant, rode `python manage.py provision_tenant --slug … --admin-email …` como tarefa avulsa, ou use o Console. Para a equipe da plataforma, crie o superusuário (`createsuperuser`) e os grupos `platform_superadmin`, `platform_support` e `platform_finance` no Django admin.
5. **Conferência.** `https://api.<domínio>/healthz`, `https://<slug>.<domínio>/api/health` e os logs sem dados pessoais (checklist do [frontend-shell §8](../modulos/frontend-shell.md#8-checklist-de-verificacao-manual)).

!!! note "Resolução de tenant pelo BFF (DT-09, resolvida no C1B.1)"
    O BFF chama a API por `http://api:8000` com o cabeçalho `X-Tenant`. A API só aceita o cabeçalho nos hosts de `TENANT_HEADER_HOSTS` (`api`) e confere o tenant com a claim `tid` do JWT (ADR-0023).

!!! note "Correções da C9.4"
    A leitura para produção encontrou quatro defeitos, que só apareceriam na AWS: o PgBouncer era declarado como HTTP no Service Connect; a função de deploy não podia registrar versões; cada deploy deixaria dois agendadores ativos por instantes; e os e-mails de alarme só podiam ser preenchidos em arquivo versionado. Os três primeiros têm teste ou regra no código.

O envio de e-mails usa a API do Amazon SES, com a função da tarefa ECS (DT-18). Falta a saída da sandbox, pedida no console: [implantação §4](../operacao/implantacao-em-producao.md#4-e-mail).

## 6. Custos estimados

Ordem de grandeza mensal em sa-east-1, sob demanda e sem impostos. **A VALIDAR** com a AWS Pricing Calculator e com o orçamento de infraestrutura, que é uma pendência da Etapa 5.

| Ambiente | Principais componentes | Estimativa (US$/mês) |
|---|---|---|
| prod | 3 NAT, RDS large Multi-AZ, Redis com réplica, cerca de 10 tarefas, ALB, WAF, cópias em duas contas | **A VALIDAR** na calculadora da AWS |
| dev | NAT, RDS small, Redis micro, 5 tarefas Fargate pequenas, ALB, WAF, KMS, logs | 300 a 450 |
| staging | 2 NAT, RDS medium Multi-AZ, Redis com réplica, cerca de 10 tarefas, ALB, WAF | 800 a 1.200 |

Para reduzir o custo, há três alavancas: desligar dev fora do horário (`desired_count = 0` e RDS parado), usar Fargate Spot no worker e usar um NAT só em staging, aceitando a perda de alta disponibilidade.

## 7. Verificações

| Verificação | Comando | Resultado em 2026-12-18 |
|---|---|---|
| Formatação | `terraform fmt -recursive -check` | Sem pendências |
| Validação | `terraform -chdir=<raiz> init -backend=false && terraform validate` (bootstrap, backup-account, dev, staging, prod) | Válido (2026-12-27) |
| Testes de plano | `terraform -chdir=modules/environment test` | 9 de 9 passando (2026-12-27) |
| SAST de IaC | `checkov -d infra/terraform --config-file infra/terraform/.checkov.yaml` | 722 verificações aprovadas, 0 falhas (2026-12-27) |

Os testes de plano encontraram dois defeitos, corrigidos antes da entrega:

- `for_each` sobre IDs de security group conhecidos só no apply: passaram a ser mapas com chaves estáticas;
- `count` dependente de JSON de política: passou a ser um indicador booleano.

### Exceções do checkov

| Regras | Justificativa | Débito |
|---|---|---|
| CKV_AWS_109/111/356, CKV2_AWS_64 | Política de chave KMS padrão; o uso é concedido por IAM | — |
| CKV_AWS_260, CKV_AWS_378 | Porta 80 só redireciona; TLS termina no ALB e o tráfego interno fica na VPC | — |
| CKV_AWS_150 | Proteção contra exclusão do ALB desligada só em dev | — |
| CKV_AWS_192, CKV2_AWS_76 | A regra Log4j está no grupo KnownBadInputs, declarado em bloco dinâmico | — |
| CKV_AWS_161 | O PgBouncer não suporta autenticação IAM | — |
| CKV_AWS_338 | Retenção de logs por ambiente; produção com 1 ano, conferido no plano | — |
| CKV_AWS_145 | Logs do ALB só aceitam SSE-S3 | — |
| CKV_AWS_18, CKV_AWS_144, CKV2_AWS_62 | Logs de acesso do S3, replicação entre regiões e notificações | DT-13 |
| CKV2_AWS_57 | Rotação automática de segredos | DT-12 |
| CKV_AWS_31, CKV2_AWS_50 | Redis sem AUTH/RBAC; sem failover em dev | DT-11 |
| CKV_AWS_394 | Zonas escolhidas na criação, estáveis | — |
