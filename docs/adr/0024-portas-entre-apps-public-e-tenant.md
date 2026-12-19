# ADR-0024: Consultar o schema do tenant a partir de apps do public por portas registradas no core, e tornar a auditoria compartilhada

| Campo | Valor |
|---|---|
| Status | Aceito |
| Data | 2026-12-18 |
| Decisores | Arquitetura |
| Requisitos relacionados | RF-PLT-002, RN-IAM-003, RN-IAM-005, RF-AUD-003, RN-AUD-001; ADR-0002, ADR-0004, ADR-0010 |

## Contexto

A regra 3 de dependências ([estrutura-apps §4](../arquitetura/estrutura-apps.md#4-regras-de-dependencia)) proíbe que apps do `public` (`platform`, `identity`) importem apps de tenant. No C1B, dois fluxos do `public` precisam de dados do tenant:

- o **provisionamento** (`platform`) cria os perfis padrão e atribui o perfil Administrador (`access`);
- o **login** (`identity`) precisa saber se os perfis do usuário no tenant exigem MFA (RN-IAM-003) e se há perfil vigente (RN-IAM-005).

Além disso, o ADR-0010 prevê trilha da plataforma no `public` (DT-01). O app `audit` estava só em `TENANT_APPS`.

## Decisão

1. **Porta `TenantAccessPort`** em `apps/core/ports.py`, um `Protocol` com:
    - `seed_tenant`;
    - `grant_admin_role`;
    - `requires_mfa`;
    - `has_active_role`;
    - `is_admin`;
    - `revoke_all_roles`.

    O app `access` registra a implementação no `ready()`. `identity` e `platform` chamam `tenant_access()` dentro de `schema_context` do tenant.
    - Sem implementação registrada, a chamada falha com `ImproperlyConfigured`. Não existe resposta permissiva por omissão.
2. **`audit` compartilhado:** entra em `SHARED_APPS` e em `TENANT_APPS`.
    - Cada schema tem sua tabela `audit_entry`, e o `record()` grava no schema corrente.
    - Eventos do Console e falhas de login no Console ficam no `public`; eventos de um tenant ficam no tenant.
    - As partições são criadas com nomes qualificados pelo schema. Sem isso, `to_regclass` acharia a partição do `public` pelo `search_path`.
3. **Contratos do import-linter:**
    - `platform` e `identity` não importam `access`;
    - `core` não importa nenhum app de negócio;
    - os módulos só se importam por `interfaces` e `events.definitions`, com curinga recursivo (`apps.**`);
    - testes estão isentos.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Porta registrada no core (escolhida)** | Mantém a regra 3; contrato tipado e testável (substituível por dublê); falha explícita | Indireção a mais; a implementação só é verificada em execução |
| Importar `access.interfaces` direto de `identity` e `platform` | Simples | Quebra a regra 3 e a separação `public` × tenant; ciclo `identity` ↔ `access` |
| Eventos de domínio (outbox) | Desacoplado | O login precisa de resposta síncrona; o provisionamento precisa terminar antes de o tenant ficar `onboarding` |
| Mover o login para um app de tenant | Sem porta | A identidade é global (ADR-0004); a seleção de instituição no Console não tem tenant |
| Trilha da plataforma em tabela própria em `platform` | Sem tocar no `audit` | Duplica estrutura, particionamento e append-only; duas APIs de consulta |

## Consequências

**Positivas**

- A regra de dependências continua verificada no CI.
- O login decide sobre MFA com os perfis reais do tenant.
- Uma única implementação de auditoria serve à plataforma e aos tenants (DT-01 resolvido).

**Negativas / custos**

- `audit_entry` também existe no `public`. O beat passa a manter as partições do `public`.
- Tabelas de tenant têm FK para `identity_user` no `public`. O `flush` dos testes exige `TRUNCATE ... CASCADE` (ajuste no `conftest.py`).

**Ações decorrentes**

- Novas necessidades do `public` sobre dados do tenant devem entrar como métodos da porta, com ADR quando mudarem o contrato.

## Referências

- [estrutura-apps §4](../arquitetura/estrutura-apps.md#4-regras-de-dependencia), [ADR-0010](0010-auditoria-append-only.md), [identidade-e-acesso.md](../modulos/identidade-e-acesso.md)
