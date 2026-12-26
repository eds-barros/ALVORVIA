# Classificação de Dados Pessoais

Este documento define as classes técnicas de dados usadas nos models e as regras de tratamento associadas. Bases legais, finalidades e prazos de retenção serão detalhados no inventário LGPD (`docs/lgpd/`, Etapa 8) e dependem dos itens **AV-01** e **AV-09**.

## 1. Classes

| Classe (`DataClass`) | Definição | Exemplos |
|---|---|---|
| `NON_PERSONAL` | Não identifica pessoa natural | Nome da sala, código da disciplina, valor do plano |
| `PERSONAL` | Dado pessoal comum (LGPD, art. 5º, I) | Nome, e-mail, telefone, data de nascimento, notas, frequência |
| `RESTRICTED` | Dado pessoal comum com maior risco de dano ou fraude | CPF, RG, endereço, dados financeiros individuais, filiação, restrição judicial de guarda |
| `SENSITIVE` | Dado pessoal sensível (LGPD, art. 5º, II) | Saúde, deficiência, laudos, cor/raça, biometria |

**Dados de crianças e adolescentes** não são uma classe de campo, e sim uma condição do titular: qualquer dado de titular menor de 18 anos recebe o tratamento da sua classe **mais** as regras da seção 3. O sistema determina essa condição pela data de nascimento (RN-CAD-002).

## 2. Regras por classe

| Regra | NON_PERSONAL | PERSONAL | RESTRICTED | SENSITIVE |
|---|---|---|---|---|
| Permissão específica para leitura | — | Permissão do recurso | Permissão do recurso; valor completo exige `*.view_full` | Permissão dedicada (`people.health.view`, etc.) |
| Mascaramento padrão na API | — | — | Sim (ex.: CPF `***.982.247-**`) | Campo omitido sem permissão |
| Auditoria de leitura | — | — | Visualização do valor completo e exportação em massa | **Toda** leitura, com justificativa quando exigido (RF-AUD-002) |
| Logs e traces | Livre | Mascarado | Removido | Removido |
| Criptografia em nível de campo | — | — | Credenciais e segredos | Diagnóstico, CID, descrições clínicas ([ADR-0013](../adr/0013-criptografia-campos-sensiveis.md)) |
| Ambientes não produtivos | Livre | Sintético/anonimizado | Sintético | Sintético |
| Exportação em massa | Livre | Permissão de exportação | Permissão + auditoria (RN-LGPD-006) | Proibida, salvo pedido do titular ou ordem legal |
| Anonimização (RN-LGPD-004) | Mantém | Substitui/elimina | Elimina | Elimina |

## 3. Regras adicionais para titulares menores

1. Todo aluno menor tem responsável legal vinculado (RN-CAD-003).
2. Consentimentos, quando aplicáveis, são dados pelo responsável legal (RN-LGPD-002; **A VALIDAR — AV-01**).
3. Foto e imagem do aluno menor só aparecem fora da área administrativa (comunicados, mural) com consentimento de uso de imagem vigente (RN-LGPD-003).
4. O portal do responsável mostra dados do menor somente com vínculo ativo e sem restrição de acesso (RN-CAD-005).

## 4. Implementação

```python
# apps/core/data_classification.py
class DataClass(models.TextChoices):
    NON_PERSONAL = "non_personal", "Não pessoal"
    PERSONAL = "personal", "Pessoal"
    RESTRICTED = "restricted", "Pessoal restrito"
    SENSITIVE = "sensitive", "Pessoal sensível"
```

Models que contêm dados pessoais declaram `PERSONAL_DATA: ClassVar[dict[str, DataClass]]` cobrindo **todos** os seus campos. O system check `core.E001` falha se algum campo ficar sem classificação; o dicionário de dados é gerado a partir dessa declaração ([ADR-0016](../adr/0016-dicionario-gerado-dos-models.md)). Os serializers base, o processador de logs e o serviço de auditoria leem essa mesma declaração.

## 5. Campos pessoais do ciclo 1

Campos técnicos (`id`, `created_at`, `updated_at`, `created_by`, `updated_by`, `deleted_*`) são `NON_PERSONAL` em todos os models e foram omitidos.

### platform (public)

| Model.campo | Classe | Observação |
|---|---|---|
| `Tenant.contact_email` | PERSONAL | Pode ser o e-mail de uma pessoa (ex.: diretor); demais campos do `Tenant` são `NON_PERSONAL` (dados da pessoa jurídica) |

### identity (public)

| Model.campo | Classe | Observação |
|---|---|---|
| `User.email` | PERSONAL | Identificador de login |
| `User.display_name` | PERSONAL | |
| `User.cpf_hmac` | RESTRICTED | Hash; não reversível sem a chave da plataforma |
| `User.password` | RESTRICTED | Hash Argon2id |
| `User.last_login` | PERSONAL | |
| `TotpDevice.encrypted_secret` | RESTRICTED | Criptografado |
| `RecoveryCode.code_hash` | RESTRICTED | Hash |
| `TenantMembership.*` | PERSONAL | Revela vínculo do usuário com a instituição |

### people (tenant)

| Model.campo | Classe | Observação |
|---|---|---|
| `Person.full_name`, `social_name`, `birth_date`, `sex`, `nationality`, `birth_city_ibge`, `birth_state`, `email`, `photo_document_id` | PERSONAL | `social_name` prevalece na exibição |
| `Person.cpf`, `rg_number`, `rg_issuer`, `rg_state`, `mother_name`, `father_name` | RESTRICTED | Filiação é RESTRICTED por uso em fraude de identidade |
| `Person.race_color` | SENSITIVE | Origem racial (art. 5º, II); coletado para fins censitários — base legal **A VALIDAR** |
| `PersonContact.value` | PERSONAL | |
| `Address.*` | RESTRICTED | |
| `Student.registration_number`, `status`, `previous_school`, `inep_student_code` | PERSONAL | |
| `GuardianshipLink.relationship`, papéis (`is_legal_guardian` etc.) | PERSONAL | |
| `GuardianshipLink.access_restricted`, `restriction_reason`, `restriction_document_id` | RESTRICTED | Pode revelar litígio familiar |
| `Teacher.*`, `TeacherQualification.*`, `Staff.*` | PERSONAL | |
| `HealthRecord.*` | SENSITIVE | `clinical_notes` criptografado |
| `EmergencyContact.*` | PERSONAL | Dado de terceiro |
| `SpecialNeed.category`, `has_medical_report`, `report_document_id` | SENSITIVE | |
| `SpecialNeed.diagnosis_description`, `cid_code` | SENSITIVE | Criptografados |
| `PedagogicalAccommodation.description` | SENSITIVE | Visível ao professor (perfis.md, nota 3); redigido sem diagnóstico |
| `AuthorizedPickup.*` | RESTRICTED | Dado de terceiro com documento |
| `PersonChangeRequest.changes` | RESTRICTED | Valores pedidos no portal; apagados na decisão |
| `PersonChangeRequest.person`, `requester`, `document`, `rejection_reason` | PERSONAL | |
| `PersonDocument.number` | RESTRICTED | |
| `PersonDocument.*` (demais) | PERSONAL | Documentos de laudo herdam SENSITIVE pela categoria |

### Demais módulos do ciclo 1

| Model.campo | Classe |
|---|---|
| `access.RoleAssignment.*` | PERSONAL |
| `audit.AuditEntry.ip_address`, `user_agent`, `actor_id`, `changes` | PERSONAL (com `changes` mascarado conforme a classe do campo de origem) |
| `institution.*` | NON_PERSONAL (dados da instituição; `Unit.phone/email` institucionais) |
| `curriculum.TeachingAssignment.teacher_id` | PERSONAL |
| `documents.DocumentVersion.*` | Herda a classe da categoria do documento |
