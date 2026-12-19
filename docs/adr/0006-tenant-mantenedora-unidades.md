# ADR-0006: Definir tenant como mantenedora e unidades dentro do schema

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Product Owner, Arquitetura |
| Requisitos relacionados | RF-NUC-001; decisão Q-03 |

## Contexto

Grupos educacionais possuem várias escolas/campi e precisam de visão consolidada; uma mesma mantenedora pode ter escola e faculdade.

## Decisão

O tenant representa a **mantenedora**. `institution.Unit` (escola, campus, polo) existe dentro do schema, com `education_levels` (básico, superior ou ambos). O escopo ABAC por unidade restringe usuários. `Unit` é entidade de referência estável e pode receber **FK física** de qualquer app de tenant (exceção à regra de referências por UUID entre módulos).

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| Tenant por unidade | Isolamento por escola | Consolidação entre unidades exige consultas cross-schema; pessoa duplicada entre unidades do mesmo grupo |
| **Tenant por mantenedora** | Consolidação nativa, cadastro único de pessoas no grupo | Isolamento entre unidades depende de ABAC |

## Consequências

**Positivas**

- Relatórios consolidados do grupo sem cross-schema
- Transferência interna entre unidades simples

**Negativas / custos**

- Escopo por unidade deve ser aplicado em todos os selectors (coberto por testes de política)

**Ações decorrentes**

- Filtro de escopo por unidade padrão em `access.policies`

## Referências

- [Perfis](../requisitos/perfis.md)
