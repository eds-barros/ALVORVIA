# ADR-0016: Gerar o dicionário de dados a partir dos models

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Arquitetura, Engenharia de Dados |
| Requisitos relacionados | Seção 7 do prompt-mestre (docs/dados); RNF-LGPD-01; RNF-QUA-04 |

## Contexto

Um dicionário de dados mantido à mão diverge do código em poucas semanas. A classificação de dados pessoais precisa ser verificável e coerente com o que o banco realmente armazena.

## Decisão

O código dos models é a fonte da verdade. Cada model declara:

- `verbose_name` e `db_comment` por campo e por tabela;
- `PERSONAL_DATA: ClassVar[dict[str, DataClass]]` classificando **todos** os campos de models que contêm dados pessoais (ver [classificação](../dados/classificacao-dados-pessoais.md)).

O comando `manage.py generate_data_dictionary` gera `docs/dados/dicionario/<app>.md` (tabelas, campos, tipos, nulidade, descrição, classificação, constraints e índices). O CI:

1. falha se o dicionário gerado diferir do versionado;
2. falha (system check `core.E001`) se um model marcado com dados pessoais tiver campo sem classificação.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| Planilha ou Markdown manual | Livre | Diverge do código |
| Ferramenta externa de catálogo (ex.: DataHub) | Recursos ricos | Infraestrutura extra; prematuro |
| **Geração a partir dos models + verificação no CI** | Sempre atualizado; classificação obrigatória | Exige disciplina de `db_comment` (verificada no CI) |

## Consequências

**Positivas**

- Dicionário e classificação LGPD sempre coerentes com o código.
- `db_comment` também documenta o banco para o BI (Metabase lê comentários).

**Negativas / custos**

- Desenvolvimento do comando na Fundação.

**Ações decorrentes**

- Implementar `generate_data_dictionary` e o system check no ciclo 0.

## Referências

- [Dicionário de dados](../dados/dicionario-de-dados.md)
