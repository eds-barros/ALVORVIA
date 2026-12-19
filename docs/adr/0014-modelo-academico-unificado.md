# ADR-0014: Adotar modelo acadêmico unificado para escola e universidade

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Product Owner, Arquitetura, Análise de Negócios |
| Requisitos relacionados | RF-NUC-001 a 003; RF-CAD-013; RF-CAD-014; RF-MAT-005; RF-MAT-008; RF-ACA-001 a 010; decisão Q-01 |

## Contexto

A educação básica organiza-se em **série → turma → bimestre**, com o aluno matriculado em uma turma e cursando todos os componentes dela. A educação superior organiza-se em **curso → matriz → período/semestre → disciplinas com créditos**, com o aluno matriculado no curso e escolhendo ofertas de disciplinas a cada período. O MVP começa pela escola (Q-01), mas o modelo deve aceitar o superior sem reescrita, e uma mantenedora pode ter ambos (ADR-0006).

## Decisão

Um **núcleo comum de conceitos**, com variações por nível de ensino expressas por **dados e regras**, não por tabelas paralelas:

| Conceito comum | Escola (básica) | Universidade (superior) |
|---|---|---|
| `Program` (programa) | Etapa/segmento (ex.: Ensino Fundamental — Anos Iniciais) | Curso (ex.: Bacharelado em Administração) |
| `Curriculum` (matriz versionada) | Matriz curricular da etapa | Matriz curricular do curso |
| `CurriculumLevel` (nível) | Série/ano (5º ano) | Período/semestre ideal (3º período) |
| `CurriculumComponent` | Componente curricular da série | Disciplina da matriz, com créditos e pré-requisitos |
| `AcademicPeriod` | Ano letivo | Semestre/período letivo |
| `GradingPeriod` | Bimestre/trimestre | Etapa avaliativa (N1, N2…) |
| `ClassGroup` (turma-base) | Turma (5º A — Manhã) — **obrigatória** | Opcional (turmas de ingresso/coortes) |
| `Section` (turma-disciplina) | Gerada automaticamente: 1 por componente da turma | Oferta criada pela coordenação, independente de turma |
| `Enrollment` (matrícula no período) | Aluno + período + nível + turma | Aluno + período + curso/matriz |
| `SectionEnrollment` | Gerada automaticamente para todas as seções da turma | Escolhida pelo aluno/secretaria com validação de pré-requisitos, choques e créditos |

Pontos centrais:

1. **Diário, frequência, avaliações e notas sempre se ligam a `Section` e `SectionEnrollment`**, nos dois segmentos. As regras de cálculo são uma só, parametrizadas pelo `GradingScheme`.
2. O comportamento é dirigido por `Program.education_level` e pela unidade (`Unit.offers_basic` / `offers_higher`); services específicos (`enroll_in_class_group` × `enroll_in_sections`) usam as mesmas entidades.
3. Campos exclusivos de um segmento são opcionais e validados por `CheckConstraint`/service conforme o nível (ex.: `credits` relevante só no superior).

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| Modelos separados por segmento (apps `basic_academic` e `higher_academic`) | Cada modelo é simples e fiel ao seu domínio | Duplicação de diário/notas/frequência, relatórios e portal; mantenedora com ambos fica com dois sistemas |
| Modelo genérico “EAV” (atributos dinâmicos) | Flexibilidade máxima | Sem integridade, consultas lentas, regras opacas |
| **Núcleo comum com `Section` como unidade de diário** | Uma única implementação de diário, notas e portal; escola e superior na mesma mantenedora | Alguns campos opcionais por segmento; escola gera seções automaticamente (mais linhas) |

## Consequências

**Positivas**

- Diário, notas, boletim/histórico, portal e BI implementados uma vez.
- Habilitar o superior (R2) exige novos services e telas, não novo modelo de dados.

**Negativas / custos**

- Na escola, cada turma gera N seções (uma por componente); volume aceitável (ex.: 40 turmas × 12 componentes = 480 seções/ano por unidade).
- Mudança na composição da turma exige sincronizar seções e matrículas em seções (service dedicado, idempotente).

**Ações decorrentes**

- Validar o modelo com cenários reais de escola e de faculdade antes da Parte B do módulo `curriculum` (risco R-A09).
- Regras de equivalência, aproveitamento e dependência (R2) entram como entidades adicionais sobre `CurriculumComponent` e `SectionEnrollment`.

## Referências

- [Visão geral ER](../dados/visao-geral-er.md)
- [curriculum.md](../dados/modulos/curriculum.md)
