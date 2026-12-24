# Núcleo da instituição (ciclo C1C.1)

App `apps.institution`, no schema do tenant. Contém unidades, períodos letivos e etapas, calendário acadêmico, parâmetros e numeração de RA. A entrega inclui as telas do backoffice.

- Requisitos: RF-NUC-001 a 007 e RN-NUC-001 a 004.
- Histórias: HU-NUC-001 a 004.
- Modelo de dados: [dados/modulos/institution.md](../dados/modulos/institution.md).
- Dicionário: [dados/dicionario/institution.md](../dados/dicionario/institution.md).
- Decisão: [ADR-0027](../adr/0027-nao-sobreposicao-de-periodos-no-service.md), não sobreposição de períodos no service.

## 1. O que foi entregue

| Entrega | Telas | Requisitos |
|---|---|---|
| Unidades: cadastro e edição, tipo, níveis ofertados (básica, superior ou ambos), vínculo de polo, CNPJ, INEP, e-MEC, endereço. Desativar em vez de excluir. | `/app/unidades` | HU-NUC-001 |
| Períodos letivos: datas, periodicidade, dias da semana letivos, situação (planejado → em andamento → encerrado → reabertura) | `/app/periodos`, `/app/periodos/[id]` | HU-NUC-002; RN-NUC-001, RN-NUC-004 |
| Etapas avaliativas (bimestre, trimestre, N1/N2, recuperação final) dentro do período, com prazo de lançamento | detalhe do período | RF-NUC-003 |
| Calendário: feriados, recessos, dias não letivos, dias letivos extras, eventos e prazos; eventos internos ou públicos | `/app/calendario` | RF-NUC-004 |
| Dias letivos e carga prevista por período, com alerta de mínimo | detalhe do período | RF-NUC-005; RN-NUC-002, RN-NUC-003 |
| Parâmetros tipados por instituição ou unidade, com origem do valor e histórico na auditoria | `/app/parametros` | RF-NUC-006; HU-NUC-004 |
| Numeração de RA por unidade e ano, sem duplicidade sob concorrência | — (usada pela matrícula no C2) | RF-NUC-007 |
| Escopo de perfil por unidade validado contra as unidades cadastradas | — | RF-IAM-005 |

## 2. Regras

```mermaid
stateDiagram-v2
    [*] --> planned
    planned --> in_progress: Iniciar (único em andamento por unidade e nível)
    in_progress --> closed: Encerrar
    closed --> in_progress: Reabrir (Direção, justificativa ≥ 10 caracteres, auditada)
```

- **Sobreposição (RN-NUC-001):** períodos da mesma unidade e nível não se sobrepõem (`409 period_overlap`). O service bloqueia a linha da unidade antes de verificar (ADR-0027). "Um em andamento" é restrição única parcial no banco.
- **Período encerrado (RN-NUC-004):** não aceita edição, etapas nem eventos que mudem os dias letivos (`period_closed`). O bloqueio dos lançamentos acadêmicos entra no C3.
- **Nível ofertado (HU-NUC-001):** o período só pode ser de um nível que a unidade oferta (`unit_level_not_offered`). Uma unidade não deixa de ofertar um nível que já tem períodos (`unit_level_in_use`).
- **Etapas:** ficam dentro do período (`grading_period_outside`). O prazo de lançamento vem no fim da etapa ou depois. Etapas regulares não se sobrepõem. A recuperação final pode coincidir com outras.
- **Dias letivos (RN-NUC-002):** dia da semana letivo do período, ou dia coberto por "dia letivo extra", menos os dias de feriado, recesso ou dia não letivo. Quando há conflito, a suspensão prevalece. Valem os eventos da unidade sem período e os do próprio período. O efeito de cada evento decorre do tipo, e não há marcação manual.
- **Carga prevista:** dias letivos × horas por dia (parâmetro).
- **Alerta (RN-NUC-003):** comparação com os mínimos parametrizados, com o déficit em dias e em horas.
- **Precedência dos parâmetros (HU-NUC-004):** unidade → instituição → padrão do código. "Usar o valor da instituição" ou "Restaurar o padrão" removem a sobrescrita.

## 3. Parâmetros (registro em `apps/institution/parameters.py`)

| Código | Tipo | Padrão | Observação |
|---|---|---|---|
| `academic.min_attendance_pct` | decimal | 75 | LDB, art. 24, VI (básica). Superior conforme o regimento: **A VALIDAR** |
| `academic.council_overrides_attendance` | sim ou não | não | Conselho pode aprovar quem reprovou por frequência (RN-ACA-004). **A VALIDAR (AV-02)** |
| `calendar.basic_min_school_days` | inteiro | 200 | **A VALIDAR (AV-02)** |
| `calendar.basic_min_hours` | inteiro | 800 | **A VALIDAR (AV-02)**; Ensino Médio pode exigir mais |
| `calendar.basic_daily_hours` | decimal | 4 | Estimativa da carga prevista. **A VALIDAR (AV-02)** |
| `calendar.higher_min_school_days` | inteiro, opcional | vazio | Vazio = sem alerta. **A VALIDAR (AV-02)** |
| `calendar.higher_daily_hours` | decimal | 4 | **A VALIDAR (AV-02)** |
| `registration.number_mask` | texto | `{year}{unit_code}{seq:05d}` | Aceita só `year`, `unit_code` e `seq` (obrigatório) |

A máscara de RA virou parâmetro. Antes era o campo `RegistrationSequence.mask`. Com isso ganha precedência por unidade e histórico na auditoria sem tela própria.

## 4. API (`/api/v1/institution/`)

| Rota | Métodos | Permissão |
|---|---|---|
| `units/` | GET, POST | `institution.unit.view`, `institution.unit.manage` (POST exige escopo de todas as unidades) |
| `units/options/` | GET | `institution.calendar.view` (id, código, nome e níveis para seletores) |
| `units/{id}/` | GET, PUT | `institution.unit.view`, `institution.unit.manage` |
| `periods/` | GET (filtros `unit_id`, `education_level`, `status`, `year`), POST | `institution.calendar.view`, `institution.calendar.manage` |
| `periods/{id}/` | GET (com etapas), PUT | idem |
| `periods/{id}/status/` | POST `{status, reason}` | `institution.calendar.manage`; reabrir exige `institution.period.reopen` na unidade |
| `periods/{id}/school-days/` | GET | `institution.calendar.view` |
| `periods/{id}/grading-periods/`, `grading-periods/{id}/` | POST; PUT, DELETE | `institution.calendar.manage` |
| `events/` | GET (filtros `unit_id`, `academic_period_id`, `kind`, `date_from`, `date_to`; até 1000), POST | `institution.calendar.view`, `institution.calendar.manage` |
| `events/{id}/` | PUT, DELETE | `institution.calendar.manage` |
| `parameters/` | GET (`unit_id` opcional) | `institution.parameter.view` |
| `parameters/{code}/` | PUT `{unit_id, value}`, DELETE `?unit_id=` | `institution.parameter.manage` |

**ABAC:** listas filtradas pelas unidades do ator. Um objeto fora do escopo responde `404`. Criar em unidade fora do escopo responde `403 unit_out_of_scope`. Quem não tem `institution.calendar.manage` vê só os eventos públicos.

**Auditoria:** criação, alteração e exclusão gravam as diferenças campo a campo. A reabertura grava a justificativa em `reason`. O histórico dos parâmetros é a trilha com `entity_type = institution.ParameterValue`.

**Interface para outros módulos** (`apps/institution/interfaces.py`): `unit_exists`, `unit_names`, `resolve_parameter`, `next_registration_number`, `EducationLevel`.

## 5. Testes

- `apps/institution/tests/test_institution_unit.py`: dias letivos, conversão e limites dos parâmetros, máscara de RA, precedência.
- `apps/institution/tests/test_institution_api.py`: cenários das HU-NUC-001 a 004, transições e reabertura auditada, ABAC por unidade, isolamento entre tenants, RA sequencial, escopo de perfil com unidade inexistente.
- `backend/conftest.py`: os schemas de tenant dos testes são esvaziados e o catálogo é ressincronizado a cada teste. O `flush` do Django só alcança o `search_path` corrente, e os dados de um teste vazavam para o seguinte.
- Frontend: `src/lib/__tests__/institution.test.ts`, `src/components/__tests__/institution.test.tsx`, `institution-forms.test.tsx` (com axe no formulário de unidade).
- Verificação visual nos temas claro e escuro: períodos, detalhe do período, calendário e parâmetros.

## 6. Pendências

- Calendário no portal (aluno e responsável) e na área do professor: C7 (portal) e C3 (professor). A API já filtra os eventos públicos.
- Bloqueio de lançamentos em período encerrado e uso do prazo da etapa (RN-ACA-006): C3.
- Uso de `next_registration_number` na matrícula: C2.
- Parâmetros de outros módulos entram no registro, por grupo, no ciclo de cada módulo.
