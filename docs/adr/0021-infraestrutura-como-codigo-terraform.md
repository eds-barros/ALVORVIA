# ADR-0021: Organizar a infraestrutura em Terraform com módulos locais, uma raiz por ambiente e PgBouncer no ECS

| Campo | Valor |
|---|---|
| Status | Aceito (C1A.2 aprovado em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Arquitetura, Operações |
| Requisitos relacionados | RNF-SEG-02, RNF-SEG-05, RNF-SEG-07, RNF-DIS-01 a 04; R-A03; ADR-0008 |

## Contexto

O ADR-0008 definiu AWS sa-east-1 com ECS Fargate, RDS PostgreSQL 16, ElastiCache Redis e Terraform, mas não definiu:

- como organizar o código de infraestrutura e o estado;
- como impedir que segredos fiquem no estado do Terraform;
- como o CI se autentica na AWS;
- onde roda o pool de conexões. O risco R-A03 exige PgBouncer em modo transação, e o django-tenants troca o `search_path` a cada requisição.

O roadmap pede a IaC de dev e staging no C1A. Produção fica para a Etapa 8.

## Decisão

1. **Terraform ≥ 1.10 com o provedor AWS 6.x.** O código fica em `infra/terraform`:
   - `bootstrap/`: bucket do estado, executado uma vez por conta;
   - `modules/`: módulos locais de rede, KMS, ECR, banco, cache, S3, segredos, ALB/WAF, cluster, serviço ECS e OIDC do GitHub;
   - `modules/environment/`: composição completa de um ambiente;
   - `envs/<ambiente>/`: uma raiz fina por ambiente, com o dimensionamento em `terraform.tfvars`.
2. **Estado remoto em S3** com versionamento, SSE-KMS e **bloqueio nativo do S3** (`use_lockfile`), sem DynamoDB. É um bucket por conta e ambiente.
3. **Uma conta AWS por ambiente** (dev, staging, prod) é a recomendação. O código também funciona com uma conta só, porque os nomes levam o prefixo do ambiente.
4. **Segredos fora do estado:**
   - o Terraform cria apenas os contêineres no Secrets Manager; os valores são gravados pelo runbook;
   - a senha mestra do RDS é gerenciada pelo próprio RDS (`manage_master_user_password`);
   - as tarefas ECS recebem os segredos por injeção do ECS.
5. **PgBouncer como serviço ECS** em modo transação, descoberto por **ECS Service Connect** (`pgbouncer:6432`). A aplicação usa um usuário próprio, diferente do usuário mestre. A tarefa de migração conecta direto no RDS.
6. **CI sem chaves estáticas.** O GitHub Actions assume uma role por OIDC, restrita ao repositório e ao *environment* do GitHub.
7. **Verificação contínua da IaC:**
   - `fmt` e `validate`;
   - `terraform test` com provedor simulado, que testa o plano sem credenciais;
   - checkov, com exceções justificadas em `.checkov.yaml`.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Terraform, módulos locais, raiz por ambiente (escolhida)** | Simples, explícito, revisável em PR; dev e staging compartilham a mesma composição | Duplicação mínima nas raízes |
| Terraform workspaces | Uma única raiz | Estados no mesmo backend e mesma conta; fácil aplicar no ambiente errado |
| Terragrunt | DRY de backend e variáveis | Ferramenta e convenções a mais para um time pequeno |
| AWS CDK | Linguagem de programação, construções de alto nível | Diverge da stack definida (Terraform, ADR-0008); estado no CloudFormation |
| **RDS Proxy** em vez de PgBouncer | Gerenciado | A troca de `search_path` por requisição causa *pinning* da conexão e anula o pool; não reproduz o ambiente local |
| PgBouncer como *sidecar* em cada tarefa | Sem salto de rede | Um pool por tarefa: o número total de conexões ao RDS cresce com a escala |
| DynamoDB para bloqueio de estado | Padrão antigo | Recurso extra; o bloqueio nativo do S3 está disponível desde o Terraform 1.10 |

## Consequências

**Positivas**

- Ambientes reproduzíveis e revisáveis em PR, com testes que barram regressões de segurança e de topologia: banco Multi-AZ obrigatório fora de dev e retenção de backup mínima de 7 dias.
- Nenhum segredo da aplicação no estado nem no repositório.
- O mesmo modo de pool (transação) em local, CI, dev e staging (R-A03).

**Negativas / custos**

- Os valores dos segredos e o usuário da aplicação no banco dependem de um runbook manual até existir automação ([terraform.md §5](../infraestrutura/terraform.md#5-runbook-de-provisionamento)).
- O PgBouncer é mais um serviço a operar (imagem fixa espelhada no ECR, métricas e escala).
- O custo de dev e staging depende do orçamento, ainda **A VALIDAR** ([terraform.md §6](../infraestrutura/terraform.md#6-custos-estimados)).

**Ações decorrentes**

- Pipeline de deploy (build, push no ECR, migração e atualização dos serviços): Etapa 8, ou antes se o C1B precisar de staging.
- Produção (`envs/prod`), CloudFront, cópia de backups entre regiões e rotação automática da senha do banco: Etapa 8.

## Referências

- [docs/infraestrutura/terraform.md](../infraestrutura/terraform.md)
- [ADR-0008](0008-infraestrutura-aws-ecs.md), [riscos R-A03](../arquitetura/riscos.md)
