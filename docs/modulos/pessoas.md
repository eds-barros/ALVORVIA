# Cadastro de pessoas (ciclo C1C.2)

App `apps.people`, no schema do tenant. Esta entrega cobre só o backend; as telas entram no C1C.3, junto com os documentos.

- Requisitos: RF-CAD-001 a 010 e RF-CAD-016; RN-CAD-001 a 008; RN-LGPD-004.
- Histórias: HU-CAD-001 a 005 e HU-CAD-008.
- Modelo de dados: [dados/modulos/people.md](../dados/modulos/people.md).
- Dicionário: [dados/dicionario/people.md](../dados/dicionario/people.md).
- Decisão: [ADR-0028](../adr/0028-escopo-do-cadastro-unico-de-pessoas.md), escopo do cadastro único.

## 1. O que foi entregue

| Entrega | API (`/api/v1/people/`) | Requisitos |
|---|---|---|
| Pessoa única: dados civis, documentos, nome social, contatos e endereços | `/`, `/{id}/`, `/{id}/contacts/`, `/{id}/addresses/` | RF-CAD-001 |
| Duplicidade: CPF único (409 com a pessoa existente) e alerta por nome, nascimento e mãe, com confirmação | `POST /` com `confirm_duplicate`, `/duplicates/` | RF-CAD-002, RN-CAD-001 |
| Busca por nome, nome social, CPF ou RA, filtrável por papel | `GET /?q=&role=` | RF-CAD-001 |
| Busca geral do cabeçalho: alunos, responsáveis e equipe, turmas; cada grupo exige a permissão da própria tela, e a consulta por CPF é auditada | `POST /search/` | Arquitetura de informação §5 |
| Consulta de CEP (porta `AddressLookup`, ViaCEP com cache); a falha não bloqueia o cadastro | `/address-lookup/{cep}/` | integracoes.md |
| Aluno com RA gerado pela máscara da unidade, situação e escola anterior | `/{id}/student/`, `/students/`, `/students/{id}/` | RF-CAD-003 |
| Responsáveis: vínculo com papéis legal, pedagógico e financeiro, restrição judicial com documento | `/students/{id}/guardians/`, `/guardianships/{id}/`, `/{id}/wards/` | RF-CAD-004, RN-CAD-004, RN-CAD-005 |
| Menor exige responsável legal: cadastro incompleto e aluno não pode ficar ativo | `pending` no aluno | RF-CAD-005, RN-CAD-002, RN-CAD-003 |
| Rotina diária de maioridade: publica `StudentReachedMajority` | tarefa `majority_review_all_tenants` | RN-CAD-003, HU-CAD-002 |
| Saúde e necessidades especiais cifradas; leitura auditada | `/{id}/health/`, `/{id}/health/read/`, `/{id}/special-needs/` | RF-CAD-006, RF-CAD-007, RN-CAD-006 |
| Adaptações pedagógicas, visíveis ao Professor sem diagnóstico | `/students/{id}/accommodations/` | RF-CAD-007, HU-CAD-004 |
| Contatos de emergência e autorizados a buscar | `/{id}/emergency-contacts/`, `/students/{id}/pickups/` | RF-CAD-006, RF-CAD-008 |
| Professor (titulação, regime, formação) e funcionário (cargo, setor, lotação) na mesma pessoa | `/{id}/teacher/`, `/teachers/`, `/{id}/staff/`, `/staff/` | RF-CAD-009, RF-CAD-010, RN-CAD-008 |
| Alterações pedidas no portal: aprovação ou recusa (C8.1, [portal.md §7](portal.md#7-meus-dados-c81)) | `/change-requests/`, `/portal/` | RF-POR-006 |
| Anonimização, bloqueada por vínculo ativo | `/{id}/anonymize/` | RF-CAD-016, RN-CAD-007, RN-LGPD-004 |

## 2. Regras

```mermaid
flowchart TD
    A[POST pessoa] --> B{CPF informado?}
    B -- sim --> C{CPF válido?}
    C -- não --> E1[422 invalid_cpf]
    C -- sim --> D{CPF já existe?}
    D -- sim --> E2[409 person_cpf_exists + existing_person_id]
    D -- não --> OK[201 criada]
    B -- não --> F{mesmo nome + nascimento + mãe?}
    F -- sim, sem confirmação --> E3[409 person_possible_duplicate]
    F -- não ou confirmado --> OK
```

```mermaid
stateDiagram-v2
    [*] --> incompleto: aluno menor sem responsável legal
    incompleto --> completo: vínculo legal vigente
    completo --> incompleto: vínculo removido ou vencido
    completo --> ativo: status active
    incompleto --> ativo: bloqueado (student_incomplete)
```

- **Menoridade (RN-CAD-002):** menos de 18 anos na data corrente. Sem data de nascimento, o cadastro fica incompleto (`birth_date_missing`). Emancipação: **A VALIDAR**.
- **Responsável legal (RN-CAD-003):** o vínculo vale quando `is_legal_guardian` e está dentro de `valid_from`/`valid_until`. O aluno maior pode ser seu próprio responsável (`relationship=self`); o menor, não (`student_is_minor`).
- **Restrição (RN-CAD-005):** exige motivo (≥ 10 caracteres) e documento (`restriction_requires_document`); há também uma restrição no banco. O bloqueio no portal entra com o portal do responsável.
- **Saúde (RN-CAD-006):** alergias, medicamentos, restrições alimentares, observações clínicas, diagnóstico e CID ficam cifrados (ADR-0013). A leitura é um `POST` com justificativa no corpo, para que ela não apareça em URLs nem em logs. Cada leitura gera `view_sensitive` com os campos vistos. Quem não tem `people.health.manage` precisa justificar (`health_reason_required`).
- **Anonimização (RN-LGPD-004):** é bloqueada se houver aluno candidato ou ativo, professor ou funcionário ativo, ou se a pessoa for responsável por aluno ativo (`person_has_active_links`). Desde o C7.1, também bloqueiam pré-matrícula em análise, matrícula em andamento de que a pessoa é pagadora, parcela em aberto e pedido de titular em andamento ([privacidade.md §5](privacidade.md#5-eliminacao)). Eliminam-se contatos, endereços, contatos de emergência, saúde, necessidades, adaptações, autorizados, foto, e-mail, RG, filiação e naturalidade, e o vínculo com o usuário é desfeito. Nome civil, data de nascimento, CPF e documentos de identificação só ficam se houver registro a manter, como histórico escolar, contrato assinado ou pagamento; a pessoa some das listas e da busca. Campos mantidos e prazos: **A VALIDAR (AV-09)**.
- **Auditoria:** toda escrita grava as diferenças, com campos restritos e sensíveis mascarados. Contatos e endereços registram só que mudaram.

## 3. Busca e `pg_trgm`

A busca usa `ILIKE` (`icontains`). A migração cria o índice `person_name_trgm_idx` (GIN sobre `UPPER(full_name)`) só quando a extensão `pg_trgm` está disponível, como no CI e no RDS. No ambiente local, sem a extensão, a mesma consulta roda sem índice (decisão de 2026-12-19).

## 4. Desvios do modelo de dados

| Item | Modelo | Implementado | Motivo |
|---|---|---|---|
| Índice trigram | `GinIndex` no `Meta` sobre `Lower(full_name)` | `RunSQL` condicional sobre `UPPER(full_name)` | Funcionar sem `pg_trgm`; `icontains` gera `UPPER(...) LIKE` |
| Alergias, medicamentos, restrições alimentares | Texto simples | Cifrados | Dado sensível de saúde; não há busca por esses campos |
| `PersonDocument` | No `people` | No C1C.3 | Depende do módulo `documents` |
| `Address.zone` | Texto livre | Opções `urban`/`rural` | Valores do censo |

## 5. Pendências

- Telas de pessoas, aluno, responsáveis, saúde restrita, professores e funcionários: C1C.3.
- Consumidor de `StudentReachedMajority` (tarefa para a Secretaria): módulo de comunicação.
- Visão do Professor restrita às turmas e portal do Aluno e do Responsável: C2 e ciclo do portal.
- Validação de existência dos documentos referenciados (`restriction_document_id`, `report_document_id`): C1C.3.
