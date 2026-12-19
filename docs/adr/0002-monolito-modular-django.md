# ADR-0002: Adotar monólito modular em Django 5 + DRF

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Product Owner, Arquitetura |
| Requisitos relacionados | Seção 3 e 9.2 do prompt-mestre; RNF-DIS-01 |

## Contexto

O produto tem ~25 domínios, forte necessidade de consistência transacional (matrícula ↔ financeiro ↔ acadêmico), time inicial pequeno e meta de 99,9% de disponibilidade. Os módulos devem evoluir com fronteiras claras.

## Decisão

Uma única base de código e implantação Django 5 + DRF, organizada em **um app por domínio** com camadas `services/`, `selectors/`, `api/`, `events/`, `tasks/` e contrato público em `interfaces.py`. Fronteiras verificadas por `import-linter` no CI. Comunicação entre módulos por interfaces síncronas ou eventos de domínio (ADR-0005).

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| Microsserviços desde o início | Escala e implantação independentes | Custo operacional alto, transações distribuídas, prematuro para o time |
| Monólito sem fronteiras | Mais rápido no início | Acoplamento crescente, difícil extrair módulos |
| **Monólito modular** | Transações locais, operação simples, fronteiras preparadas para extração | Exige disciplina de fronteiras (mitigada por import-linter) |

## Consequências

**Positivas**

- Transações ACID entre agregados do mesmo tenant
- Um pipeline de CI/CD, um artefato
- Módulos extraíveis no futuro graças a interfaces e eventos

**Negativas / custos**

- Escala horizontal do conjunto, não por módulo
- Builds e testes crescem com o código (mitigar com testes por módulo em paralelo)

**Ações decorrentes**

- Configurar import-linter na Fundação
- Documentar estrutura em [estrutura-apps.md](../arquitetura/estrutura-apps.md)

## Referências

- [Visão geral](../arquitetura/visao-geral.md)
