# Implantação em produção

| Campo | Valor |
|---|---|
| Decisões | [ADR-0008](../adr/0008-infraestrutura-aws-ecs.md), [ADR-0021](../adr/0021-infraestrutura-como-codigo-terraform.md), [ADR-0048](../adr/0048-copia-de-seguranca-em-outra-conta-no-brasil.md), [ADR-0051](../adr/0051-deploy-manual-com-migracao-antes-e-volta-por-versao.md) |
| Código | `infra/terraform/envs/prod`, `infra/terraform/backup-account`, `backend/ops/deploy.py`, `.github/workflows/deploy.yml` |
| Situação | Código validado sem credenciais. **Nada foi aplicado na AWS** |

Faça tudo primeiro em staging. As etapas são as mesmas.

## 1. Antes de começar

| Item | Quem | Situação |
|---|---|---|
| Contas AWS: produção e cópia de segurança, na mesma organização | Product Owner | **A VALIDAR** |
| Domínio registrado e zona no Route 53 | Product Owner | **A VALIDAR** |
| Orçamento aprovado | Product Owner | **A VALIDAR** |
| Quem recebe os alarmes | Operação | **A VALIDAR** |
| Quem guarda a cópia externa das chaves | Segurança e DPO | **A VALIDAR** |

## 2. Conta da cópia de segurança

1. Na conta de gerenciamento da organização, habilite a cópia entre contas do AWS Backup.
2. Com as credenciais da conta de cópia, rode o `bootstrap` com `-var environment=backup`.
3. Crie `backup-account/backend.hcl` e aplique:

    ```bash
    terraform -chdir=infra/terraform/backup-account init -backend-config=backend.hcl
    terraform -chdir=infra/terraform/backup-account apply -var source_account_id=<conta-de-producao>
    ```

4. Copie a saída `copy_vault_arn` para `settings.backup.copy_vault_arn` em `envs/prod/terraform.tfvars`.

O cofre recusa apagar cópias com menos de 35 dias, em modo de governança. O modo de conformidade não pode ser desfeito por ninguém. Não o ative sem o parecer do DPO.

## 3. Ambiente de produção

1. Rode o `bootstrap` da conta e crie `envs/prod/backend.hcl`.
2. Troque os valores marcados **A VALIDAR** em `envs/prod/terraform.tfvars`.
3. Aplique, com os e-mails dos alarmes fora do repositório:

    ```bash
    export TF_VAR_alert_emails='["<endereço>"]'
    terraform -chdir=infra/terraform/envs/prod init -backend-config=backend.hcl
    terraform -chdir=infra/terraform/envs/prod plan -out prod.tfplan
    terraform -chdir=infra/terraform/envs/prod apply prod.tfplan
    ```

4. Cada destinatário confirma a inscrição no e-mail da AWS. Sem isso, os alarmes não chegam.
5. Siga o [runbook de provisionamento](../infraestrutura/terraform.md#5-runbook-de-provisionamento): PgBouncer, usuário do banco e segredos. Gere segredos **novos**. Não reaproveite os de staging.
6. Guarde a cópia externa de `field-encryption-keys` e `pii-hmac-key`.

O plano de produção é recusado se faltar NAT por zona, banco Multi-AZ com 35 dias de recuperação pontual, logs por um ano, duas tarefas por serviço, destinatário de alarme ou a segunda cópia.

## 4. E-mail

O Terraform cria a identidade do domínio, o DKIM, o remetente e o DMARC. Falta o que só o console faz:

1. Espere a identidade ficar **verificada** no SES.
2. Peça a **saída da sandbox**, com o tipo de mensagem e o volume esperado. A resposta pode levar alguns dias, então peça cedo. Até lá, o envio só alcança endereços verificados, com 200 mensagens por dia.
3. Envie um convite de teste e confira, no cabeçalho recebido, `dkim=pass` e `dmarc=pass`.
4. O DMARC começa em `none`, que só observa. Endureça por `dmarc_policy` depois de confirmar que os demais e-mails do domínio também passam.

Os alarmes `email-devolucoes` e `email-spam` avisam antes de a AWS suspender o envio.

## 5. Publicar uma versão

**Uma vez por ambiente**, no GitHub: crie o ambiente (`dev`, `staging` ou `prod`) com as variáveis `AWS_DEPLOY_ROLE_ARN` (saída `deploy_role_arn`) e `BASE_DOMAIN`. Em `prod`, exija revisor e limite a branch à `main`. Se o plano do GitHub não oferecer revisores em repositório privado, a segunda pessoa confirma por escrito antes do acionamento.

**A cada versão:**

1. Confira se os workflows do commit passaram e se a versão já rodou em staging.
2. Leia as migrações. Remoção de coluna ou tabela só depois que a versão no ar deixou de usá-la.
3. Em **Actions > deploy > Run workflow**, escolha o ambiente e informe o SHA completo.
4. Acompanhe até o fim. O workflow confere a API de fora.
5. Entre em uma escola, abra o Início e uma turma. Olhe os alarmes por 30 minutos.

**Voltar à versão anterior:** o mesmo workflow, com o SHA anterior e **Não migrar o banco** marcado. O banco continua no formato novo, por isso a regra do item 2.

Evite publicar na chamada da manhã, no vencimento das parcelas e nos dias de rematrícula.

## 6. Quando o deploy falha

| Mensagem | O que aconteceu | O que fazer |
|---|---|---|
| "A migração falhou" | Nenhum serviço mudou | Leia o log `migrate`. As escolas já migradas ficam no formato novo, compatível com a versão no ar. Corrija e publique de novo |
| "A migração passou de 60 min" | Ela continua rodando | Não acione outro deploy. Acompanhe a tarefa no ECS |
| "não ficou saudável" | O ECS voltou aquele serviço à versão anterior | Leia o log do serviço. Se outros já mudaram, volte à versão anterior |
| "Não terminaram em 20 min" | Falta capacidade ou a verificação de saúde não passa | Veja os eventos do serviço no ECS |

## 7. Primeira escola

1. Crie a equipe da plataforma e os grupos.
2. Crie a escola no Console, com os módulos contratados.
3. Siga a [migração do legado](migracao-do-legado.md) e a [virada](virada-e-acompanhamento.md).
