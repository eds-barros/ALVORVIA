# Segurança e LGPD na Arquitetura

Este documento descreve os mecanismos arquiteturais. Ver também o [modelo de ameaças](../seguranca/modelo-de-ameacas.md), a [verificação ASVS](../seguranca/verificacao-asvs.md) e o [escopo do pentest](../seguranca/escopo-do-pentest.md).

## 1. Autenticação

| Item | Decisão |
|---|---|
| Credenciais | `identity.User` no `public`; hash Argon2id (`django[argon2]`) |
| Tokens | SimpleJWT: access 15 min com claims `sub`, `ctx`, `tid`, `amr` e `sid`; refresh 7 dias, rotativo, com blacklist; a saída encerra a sessão inteira (RN-IAM-004, [ADR-0023](../adr/0023-fluxo-de-autenticacao-e-tokens.md)) |
| Armazenamento no cliente | Cookies `httpOnly`, `Secure`, `SameSite=Lax` gerenciados pelo BFF Next.js; tokens nunca expostos ao JavaScript do navegador ([ADR-0011](../adr/0011-frontend-nextjs-bff.md)) |
| CSRF | Proteção no BFF (conferência de `Origin` + `SameSite`); a API Django só aceita chamadas do BFF ou clientes com `Authorization` explícito (futuro app nativo) |
| MFA | TOTP (RFC 6238) com `django-otp`; segredo criptografado (ADR-0013); 10 códigos de recuperação com hash; obrigatório por perfil (RN-IAM-003) |
| Bloqueio | Contadores no Redis por conta e por IP (RN-IAM-002) |
| django-allauth | Usado para convite, verificação de e-mail, recuperação de senha e, na R3, SSO (Google/Microsoft); a emissão de tokens permanece no SimpleJWT |

## 2. Autorização (RBAC + ABAC)

Decisão: [ADR-0007](../adr/0007-autorizacao-rbac-abac.md).

```mermaid
flowchart LR
    R[Requisição] --> P1{Permissão atômica?<br/>RBAC}
    P1 -- não --> X[403]
    P1 -- sim --> P2{Política ABAC<br/>do recurso}
    P2 -- não --> X
    P2 -- sim --> S[Service / Selector<br/>com escopo aplicado]
    X --> A[(Auditoria de negação<br/>para dados sensíveis)]
```

- **Permissão atômica**: `<modulo>.<recurso>.<acao>` (ex.: `people.health.view`), declarada em `permissions.py` de cada app e sincronizada no banco do tenant por migração de dados.
- **Perfil (Role)**: conjunto de permissões; atribuição `RoleAssignment(user, role, unit_scope)`.
- **Políticas ABAC** (`policies.py`): funções puras `can_<acao>(actor, resource) -> bool` e **filtros de escopo** `scope_<recurso>(actor, queryset) -> queryset`, aplicados nos selectors. Ex.: professor → apenas turmas alocadas; responsável → apenas alunos com vínculo ativo e sem restrição judicial.
- **Defesa em profundidade**: a view verifica permissão; o selector aplica escopo; o service revalida políticas em operações de escrita.
- Acesso a objeto fora do escopo retorna **404** (não revela existência), exceto quando a regra exigir 403 explícito.

## 3. Auditoria

Decisão: [ADR-0010](../adr/0010-auditoria-append-only.md).

- `audit.record(action, entity, before, after, sensitive_fields_viewed=None, reason=None)` chamado pelos services; leitura sensível registrada pelos selectors de dados sensíveis.
- Escrita **síncrona na mesma transação** para operações de escrita (o registro não se perde se a operação for confirmada); leituras sensíveis também síncronas.
- Imutabilidade: gatilho `BEFORE UPDATE OR DELETE` que lança exceção (SQL na migração do app `audit`) + usuário de banco da aplicação sem privilégio de `TRUNCATE` na tabela.
- Particionamento por mês (`PARTITION BY RANGE (occurred_at)`) para retenção e desempenho.
- Middleware fornece contexto (`request_id`, IP, user-agent, perfil ativo) via `contextvars`.

## 4. Proteção de dados pessoais

| Mecanismo | Aplicação |
|---|---|
| Classificação no model | Metadado por campo: `PUBLIC`, `PERSONAL`, `SENSITIVE`, `CHILD` (dado de menor) |
| Criptografia em nível de campo | Campos `SENSITIVE` de alto risco (diagnóstico/CID, laudos, segredos TOTP, credenciais de gateway) — [ADR-0013](../adr/0013-criptografia-campos-sensiveis.md) |
| Busca por CPF | Coluna `cpf_hash` (HMAC-SHA256) para busca/unicidade; CPF em claro apenas onde necessário à operação |
| Mascaramento | Serializers exibem CPF mascarado por padrão (`***.982.247-**`) salvo permissão `people.document.view_full` |
| Logs | Processador do structlog remove/mascara campos classificados |
| Ambientes não produtivos | Somente dados sintéticos (factories) ou anonimizados por comando dedicado |
| Exclusão/anonimização | `privacy` decide e `core.personal_data` executa em todos os módulos na mesma transação (RN-LGPD-004, [ADR-0044](../adr/0044-direitos-do-titular-por-registro-de-fontes.md)) |
| Consentimentos | `privacy.Consent` versionado por termo (RN-LGPD-003) |
| Suporte da plataforma | Sem acesso a dados de tenant, salvo `SupportAccessGrant` temporário e auditado (RF-PLT-008) |

## 5. Segurança de infraestrutura (resumo)

WAF (regras gerenciadas OWASP), TLS no edge e interno, segredos no AWS Secrets Manager injetados como variáveis no ECS, rede privada para RDS/Redis, KMS por ambiente, varredura de imagens no ECR, SAST/SCA no CI (RNF-SEG-05/07).
