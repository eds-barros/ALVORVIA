# Dados — Índice

| Campo | Valor |
|---|---|
| Etapa | 4 — Modelagem de dados |
| Versão | 1.0.0 |
| Data | 2026-12-18 |
| Status | Aprovado em 2026-12-18 |
| Base | [Arquitetura aprovada](../arquitetura/README.md) |

## Documentos transversais

| Documento | Conteúdo |
|---|---|
| [convencoes.md](convencoes.md) | Base de models, nomenclatura, tipos, dinheiro, datas, índices, exclusão lógica, referências entre módulos |
| [visao-geral-er.md](visao-geral-er.md) | Mapa de entidades entre módulos e modelo acadêmico unificado |
| [classificacao-dados-pessoais.md](classificacao-dados-pessoais.md) | Classes de dados, regras por classe e classificação dos campos pessoais do R1 |
| [politica-de-migracoes.md](politica-de-migracoes.md) | Regras para migrações em ambiente multi-schema |
| [dicionario-de-dados.md](dicionario-de-dados.md) | Estratégia do dicionário de dados e índice de entidades |
| [dicionario/](dicionario/README.md) | Dicionário gerado a partir dos models implementados (ADR-0016) |

## Modelos por módulo

O nível de detalhe varia conforme a proximidade da implementação:

- **Ciclo 1 (Fundação + Núcleo + Cadastros)**: diagrama ER, descrição das entidades, **código Django completo** dos models, constraints, índices e justificativas.
- **Demais módulos do R1**: diagrama ER, entidades, atributos-chave, constraints e justificativas. O código é escrito na Parte B do ciclo de cada módulo (Etapa 7), partindo deste desenho.

| Módulo (app) | Schema | Ciclo | Documento |
|---|---|---|---|
| `core` | public + tenant | 1 | [core.md](modulos/core.md) |
| `platform` | public | 1 | [platform.md](modulos/platform.md) |
| `identity` | public | 1 | [identity.md](modulos/identity.md) |
| `access` | tenant | 1 | [access.md](modulos/access.md) |
| `audit` | public + tenant | 1 | [audit.md](modulos/audit.md) |
| `institution` | tenant | 1 | [institution.md](modulos/institution.md) |
| `people` | tenant | 1 | [people.md](modulos/people.md) |
| `curriculum` | tenant | 1 (escola) / R2 (superior) | [curriculum.md](modulos/curriculum.md) |
| `documents` | tenant | 1 (arquivos de pessoas) | [documents.md](modulos/documents.md) |
| `enrollment` | tenant | R1 | [enrollment.md](modulos/enrollment.md) |
| `academic` | tenant | R1 | [academic.md](modulos/academic.md) |
| `finance` | tenant | R1 | [finance.md](modulos/finance.md) |
| `communication` | tenant | R1 | [communication.md](modulos/communication.md) |
| `privacy` | tenant | R1 | [privacy.md](modulos/privacy.md) |
| `imports` | tenant | R1 | [imports.md](modulos/imports.md) |
| `pedagogical` | tenant | C10.2 (antecipado da R2) | [pedagogical.md](modulos/pedagogical.md) |
| `scheduling` | tenant | C10.4 (antecipado da R2) | [scheduling.md](modulos/scheduling.md) |
| `supplies` | tenant | C10.5 (antecipado da R3) | [supplies.md](modulos/supplies.md) |

`portal` não possui tabelas: compõe leituras dos demais módulos por meio de `interfaces.py`.

## ADRs desta etapa

- [ADR-0014 — Modelo acadêmico unificado para escola e universidade](../adr/0014-modelo-academico-unificado.md)
- [ADR-0015 — Django 5.2 LTS, UUIDv7 e chave composta em tabelas particionadas](../adr/0015-django-52-uuidv7.md)
- [ADR-0016 — Dicionário de dados gerado a partir dos models](../adr/0016-dicionario-gerado-dos-models.md)
