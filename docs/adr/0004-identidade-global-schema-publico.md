# ADR-0004: Manter identidade global no schema público e perfis no tenant

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Product Owner, Arquitetura |
| Requisitos relacionados | RF-IAM-004; RNF-SEG-04; RN-LGPD-001; decisão Q-04 |

## Contexto

Um responsável pode ter filhos em instituições clientes diferentes e deve ter um único login (decisão Q-04). Ao mesmo tempo, cada instituição é controladora dos seus dados e não pode ver dados de outra.

## Decisão

`identity.User` (e-mail, hash de senha, MFA, nome de exibição) e `TenantMembership` (usuário ↔ tenant, status) ficam no `public`. **Perfis, permissões e todos os dados pessoais do domínio** ficam no schema do tenant. Login por CPF usa `cpf_hmac` no `public` (HMAC-SHA256 com chave da plataforma), sem CPF em claro. Após o login, o usuário seleciona o tenant e recebe JWT com claim `tid`, válido apenas naquele tenant.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| Usuário por tenant | Isolamento total, simples | Responsável com N senhas; app único inviável |
| Provedor de identidade externo (Keycloak/Cognito) | Recursos prontos (SSO, MFA) | Mais um componente para operar; customização de fluxo por tenant; custo |
| **Identidade global mínima no public** | Login único, dados pessoais seguem no tenant | Ponto central sensível; e-mail compartilhado entre tenants |

## Consequências

**Positivas**

- Login único e seletor de instituição
- Dados pessoais permanecem sob o controlador correto

**Negativas / custos**

- Alteração de e-mail/senha afeta todos os vínculos do usuário (comportamento esperado, comunicado ao usuário)
- Necessário validar com jurídico o compartilhamento do e-mail entre controladores (AV-01)

**Ações decorrentes**

- Rotação da chave HMAC documentada (recalcular `cpf_hmac` em lote)
- Extração futura para serviço de identidade na arquitetura de células

## Referências

- [Multi-tenancy §3](../arquitetura/multi-tenancy.md)
