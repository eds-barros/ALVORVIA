# ADR-0007: Implementar autorização com permissões atômicas (RBAC) e políticas ABAC em código

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Product Owner, Arquitetura |
| Requisitos relacionados | RF-IAM-005 a RF-IAM-007; RN-IAM-006 |

## Contexto

Perfis padrão e personalizáveis por tenant, escopo por unidade/turma/vínculo e restrições finas para dados sensíveis. O sistema `auth.Permission` do Django está ligado a models e ao schema onde o usuário vive (public), o que não serve ao modelo por tenant.

## Decisão

App `access` (tenant) com `Permission` (código `<modulo>.<recurso>.<acao>`, declarado em `permissions.py` de cada app), `Role`, `RolePermission` e `RoleAssignment(user_id, role, unit_scope)`. Políticas ABAC como **funções Python puras** em `policies.py` de cada módulo (`can_*` e `scope_*`). Permissões efetivas cacheadas por (`tid`, `user_id`, `roles_version`).

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| `django.contrib.auth` Permission/Group | Nativo, admin pronto | Acoplado a models; usuário no public; sem escopo |
| django-guardian (permissão por objeto) | Granularidade por objeto | Explosão de linhas; não expressa regras como “alunos das minhas turmas” |
| Motor de políticas externo (OPA/Cedar) | Políticas declarativas, auditáveis | Novo componente, latência, curva de aprendizado; prematuro |
| **RBAC em tabelas + ABAC em código** | Simples, testável, escopo aplicado no queryset | Políticas espalhadas por módulo (mitigado por convenção e testes) |

## Consequências

**Positivas**

- Perfis personalizáveis por tenant
- Escopo aplicado no banco (selectors), sem filtrar em memória

**Negativas / custos**

- Necessário manter catálogo de permissões sincronizado (migração de dados por app)

**Ações decorrentes**

- Matriz de permissões em `docs/seguranca/matriz-permissoes.md` gerada a partir do catálogo
- Reavaliar motor declarativo (Cedar/OPA) se as políticas crescerem muito

## Referências

- [Segurança e LGPD §2](../arquitetura/seguranca-e-lgpd.md)
