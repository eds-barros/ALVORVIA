# ADR-0001: Registrar decisões arquiteturais em ADRs

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Product Owner, Arquitetura |
| Requisitos relacionados | RNF-QUA-04; seção 7 do prompt-mestre |

## Contexto

O projeto será construído em etapas, por várias pessoas e com apoio de IA. Decisões não registradas se perdem, são rediscutidas ou contrariadas sem perceber.

## Decisão

Toda decisão arquitetural relevante é registrada como ADR em `docs/adr/`, em Markdown, no formato de [0000-modelo.md](0000-modelo.md), numerada sequencialmente, na **mesma entrega** do código que a implementa. ADRs aceitos não são editados no mérito; mudanças geram novo ADR que substitui o anterior.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| Wiki externa | Edição fácil | Desacoplada do código, sem revisão em PR |
| Comentários no código | Próximo da implementação | Sem visão global, sem alternativas registradas |
| **ADR no repositório** | Versionado, revisado em PR, publicado no MkDocs | Exige disciplina |

## Consequências

**Positivas**

- Histórico auditável das decisões
- Contexto disponível para novos membros e para IA (CONTEXTO.md referencia os ADRs)

**Negativas / custos**

- Pequeno custo de escrita por decisão

**Ações decorrentes**

- Template criado
- Índice em [README.md](README.md) atualizado a cada ADR
- Revisão de PR verifica se mudança arquitetural tem ADR

## Referências

- Michael Nygard, *Documenting Architecture Decisions* (2011)
