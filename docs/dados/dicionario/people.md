<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `people`

Schema: **tenant** · App: `apps.people`

## `people_address` — Address

Endereços das pessoas

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `person` | `person_id` | FK → people.Person | não | não | — | Pessoal restrito | não | Pessoa |
| `kind` | `kind` | CharField(12) | não | não | `Address.Kind.RESIDENTIAL` | Pessoal restrito | não | Tipo |
| `postal_code` | `postal_code` | CharField(8) | não | não | — | Pessoal restrito | não | CEP (somente dígitos) |
| `street` | `street` | CharField(150) | não | não | — | Pessoal restrito | não | Logradouro |
| `number` | `number` | CharField(20) | não | não | — | Pessoal restrito | não | Número |
| `complement` | `complement` | CharField(80) | não | não | — | Pessoal restrito | não | Complemento |
| `district` | `district` | CharField(80) | não | não | — | Pessoal restrito | não | Bairro |
| `city_ibge_code` | `city_ibge_code` | CharField(7) | não | não | — | Pessoal restrito | não | Município (IBGE) |
| `city_name` | `city_name` | CharField(80) | não | não | — | Pessoal restrito | não | Município |
| `state` | `state` | CharField(2) | não | não | — | Pessoal restrito | não | UF |
| `zone` | `zone` | CharField(10) | não | não | — | Pessoal restrito | não | Zona (censo) |
| `is_primary` | `is_primary` | BooleanField | não | não | `False` | Pessoal restrito | não | Endereço principal |

**Restrições e índices**

- Restrição `address_one_primary` (UniqueConstraint): person — condição: `(AND: ('is_primary', True))`

## `people_authorized_pickup` — AuthorizedPickup

Autorizados a buscar o aluno

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `student` | `student_id` | FK → people.Student | não | não | — | Pessoal restrito | não | Aluno |
| `name` | `name` | CharField(150) | não | não | — | Pessoal restrito | não | Nome |
| `document_number` | `document_number` | CharField(30) | não | não | — | Pessoal restrito | não | Documento de identificação |
| `relationship` | `relationship` | CharField(60) | não | não | — | Pessoal restrito | não | Relação com o aluno |
| `photo_document_id` | `photo_document_id` | UUIDField | sim | não | — | Pessoal restrito | não | documents.Document da foto |
| `valid_until` | `valid_until` | DateField | sim | não | — | Pessoal restrito | não | Validade da autorização |

## `people_emergency_contact` — EmergencyContact

Contatos de emergência

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `person` | `person_id` | FK → people.Person | não | não | — | Pessoal | não | Pessoa |
| `name` | `name` | CharField(150) | não | não | — | Pessoal | não | Nome |
| `relationship` | `relationship` | CharField(60) | não | não | — | Pessoal | não | Relação com a pessoa |
| `phone` | `phone` | CharField(20) | não | não | — | Pessoal | não | Telefone |
| `priority` | `priority` | PositiveSmallIntegerField | não | não | `1` | Pessoal | não | Ordem de acionamento |

**Restrições e índices**

- Restrição `emergency_contact_priority_uniq` (UniqueConstraint): person, priority

## `people_guardianship_link` — GuardianshipLink

Vínculos entre alunos e responsáveis

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `deleted_at` | `deleted_at` | DateTimeField | sim | não | — | Não pessoal | não | Data/hora da exclusão lógica |
| `deleted_by` | `deleted_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que excluiu |
| `student` | `student_id` | FK → people.Student | não | não | — | Pessoal | não | Aluno |
| `guardian` | `guardian_id` | FK → people.Person | não | não | — | Pessoal | não | Pessoa responsável |
| `relationship` | `relationship` | CharField(20) | não | não | — | Pessoal | não | Parentesco |
| `is_legal_guardian` | `is_legal_guardian` | BooleanField | não | não | `False` | Pessoal | não | Responsável legal |
| `is_pedagogical` | `is_pedagogical` | BooleanField | não | não | `True` | Pessoal | não | Responsável pedagógico |
| `is_financial` | `is_financial` | BooleanField | não | não | `False` | Pessoal | não | Responsável financeiro padrão sugerido na matrícula |
| `lives_with_student` | `lives_with_student` | BooleanField | não | não | `False` | Pessoal | não | Reside com o aluno |
| `access_restricted` | `access_restricted` | BooleanField | não | não | `False` | Pessoal restrito | não | Acesso restrito por decisão (RN-CAD-005) |
| `restriction_reason` | `restriction_reason` | TextField | não | não | — | Pessoal restrito | não | Motivo da restrição |
| `restriction_document_id` | `restriction_document_id` | UUIDField | sim | não | — | Pessoal restrito | não | Documento da decisão |
| `valid_from` | `valid_from` | DateField | sim | não | — | Pessoal | não | Início do vínculo |
| `valid_until` | `valid_until` | DateField | sim | não | — | Pessoal | não | Fim do vínculo |

**Restrições e índices**

- Restrição `guardianship_uniq` (UniqueConstraint): student, guardian — condição: `(AND: ('deleted_at__isnull', True))`
- Restrição `guardianship_restriction_requires_document` (CheckConstraint):  — condição: `(OR: ('access_restricted', False), ('restriction_document_id__isnull', False))`
- Índice `guardianship_guardian_idx`: guardian

## `people_health_record` — HealthRecord

Fichas de saúde (dado sensível)

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `person` | `person_id` | FK → people.Person | não | sim | — | Pessoal sensível | não | Pessoa |
| `blood_type` | `blood_type` | CharField(3) | não | não | — | Pessoal sensível | não | Tipo sanguíneo |
| `allergies` | `allergies` | EncryptedTextField | não | não | — | Pessoal sensível | sim | Alergias, cifradas |
| `continuous_medications` | `continuous_medications` | EncryptedTextField | não | não | — | Pessoal sensível | sim | Medicamentos de uso contínuo, cifrados |
| `dietary_restrictions` | `dietary_restrictions` | EncryptedTextField | não | não | — | Pessoal sensível | sim | Restrições alimentares, cifradas |
| `health_plan_name` | `health_plan_name` | CharField(100) | não | não | — | Pessoal sensível | não | Plano de saúde |
| `health_plan_number` | `health_plan_number` | CharField(40) | não | não | — | Pessoal sensível | não | Número da carteirinha |
| `clinical_notes` | `clinical_notes` | EncryptedTextField | não | não | — | Pessoal sensível | sim | Observações clínicas, cifradas |

## `people_pedagogical_accommodation` — PedagogicalAccommodation

Adaptações pedagógicas

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `student` | `student_id` | FK → people.Student | não | não | — | Pessoal sensível | não | Aluno |
| `description` | `description` | TextField | não | não | — | Pessoal sensível | não | Adaptação, sem diagnóstico |
| `applies_to` | `applies_to` | CharField(12) | não | não | `PedagogicalAccommodation.AppliesTo.BOTH` | Pessoal sensível | não | Onde se aplica |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Adaptação vigente |

## `people_person` — Person

Cadastro único de pessoas do tenant

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `deleted_at` | `deleted_at` | DateTimeField | sim | não | — | Não pessoal | não | Data/hora da exclusão lógica |
| `deleted_by` | `deleted_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que excluiu |
| `full_name` | `full_name` | CharField(200) | não | não | — | Pessoal | não | Nome civil |
| `social_name` | `social_name` | CharField(200) | não | não | — | Pessoal | não | Nome social; prevalece na exibição |
| `birth_date` | `birth_date` | DateField | sim | não | — | Pessoal | não | Data de nascimento |
| `sex` | `sex` | CharField(15) | não | não | `Person.Sex.NOT_INFORMED` | Pessoal | não | Sexo |
| `race_color` | `race_color` | CharField(15) | não | não | `Person.RaceColor.NOT_DECLARED` | Pessoal sensível | não | Cor/raça (IBGE) |
| `nationality` | `nationality` | CharField(2) | não | não | `'BR'` | Pessoal | não | Nacionalidade (ISO 3166-1 alfa-2) |
| `birth_city_ibge` | `birth_city_ibge` | CharField(7) | não | não | — | Pessoal | não | Município de nascimento (IBGE) |
| `birth_state` | `birth_state` | CharField(2) | não | não | — | Pessoal | não | UF de nascimento |
| `cpf` | `cpf` | CharField(11) | sim | não | — | Pessoal restrito | não | CPF (somente dígitos) |
| `rg_number` | `rg_number` | CharField(20) | não | não | — | Pessoal restrito | não | Número do RG |
| `rg_issuer` | `rg_issuer` | CharField(20) | não | não | — | Pessoal restrito | não | Órgão emissor do RG |
| `rg_state` | `rg_state` | CharField(2) | não | não | — | Pessoal restrito | não | UF do RG |
| `mother_name` | `mother_name` | CharField(200) | não | não | — | Pessoal restrito | não | Nome da mãe |
| `father_name` | `father_name` | CharField(200) | não | não | — | Pessoal restrito | não | Nome do pai |
| `email` | `email` | CharField(254) | não | não | — | Pessoal | não | E-mail pessoal |
| `photo_document_id` | `photo_document_id` | UUIDField | sim | não | — | Pessoal | não | documents.Document da foto |
| `user` | `user_id` | FK → identity.User | sim | sim | — | Pessoal | não | Identidade global vinculada (ADR-0004) |
| `anonymized_at` | `anonymized_at` | DateTimeField | sim | não | — | Não pessoal | não | Data da anonimização (RN-LGPD-004) |

**Restrições e índices**

- Restrição `person_cpf_uniq` (UniqueConstraint): cpf — condição: `(AND: ('cpf__isnull', False), ('deleted_at__isnull', True))`
- Índice `person_birth_date_idx`: birth_date

## `people_person_change_request` — PersonChangeRequest

Alterações cadastrais pedidas no portal

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `person` | `person_id` | FK → people.Person | não | não | — | Pessoal | não | Pessoa a alterar |
| `requester` | `requester_id` | FK → people.Person | não | não | — | Pessoal | não | Quem pediu: a própria pessoa ou o responsável |
| `field_names` | `field_names` | JSONField | não | não | `list()` | Não pessoal | não | Campos pedidos |
| `changes` | `changes` | JSONField | não | não | `dict()` | Pessoal restrito | não | Valores pedidos; esvaziado na decisão |
| `document` | `document_id` | FK → people.PersonDocument | sim | não | — | Pessoal | não | Comprovante |
| `status` | `status` | CharField(10) | não | não | `PersonChangeRequest.Status.PENDING` | Não pessoal | não | Situação |
| `decided_by` | `decided_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que decidiu ou cancelou |
| `decided_at` | `decided_at` | DateTimeField | sim | não | — | Não pessoal | não | Data da decisão |
| `rejection_reason` | `rejection_reason` | CharField(500) | não | não | — | Pessoal | não | Motivo da recusa, visível a quem pediu |

**Restrições e índices**

- Restrição `person_change_one_pending` (UniqueConstraint): person — condição: `(AND: ('status', 'pending'))`
- Índice `person_change_status_idx`: status, created_at

## `people_person_contact` — PersonContact

Contatos das pessoas

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `person` | `person_id` | FK → people.Person | não | não | — | Pessoal | não | Pessoa |
| `kind` | `kind` | CharField(10) | não | não | — | Não pessoal | não | Tipo de contato |
| `value` | `value` | CharField(254) | não | não | — | Pessoal | não | Número ou endereço |
| `is_primary` | `is_primary` | BooleanField | não | não | `False` | Não pessoal | não | Principal do tipo |

**Restrições e índices**

- Restrição `contact_one_primary_per_kind` (UniqueConstraint): person, kind — condição: `(AND: ('is_primary', True))`

## `people_person_document` — PersonDocument

Documentos digitalizados das pessoas

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `person` | `person_id` | FK → people.Person | não | não | — | Pessoal | não | Pessoa |
| `kind` | `kind` | CharField(20) | não | não | — | Pessoal | não | Tipo de documento |
| `number` | `number` | CharField(40) | não | não | — | Pessoal restrito | não | Número do documento |
| `document_id` | `document_id` | UUIDField | não | não | — | Pessoal | não | documents.Document (arquivo versionado) |
| `issued_on` | `issued_on` | DateField | sim | não | — | Pessoal | não | Data de emissão |
| `expires_on` | `expires_on` | DateField | sim | não | — | Pessoal | não | Validade |
| `status` | `status` | CharField(10) | não | não | `PersonDocument.Status.PENDING` | Não pessoal | não | Conferência |
| `verified_by` | `verified_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que conferiu |
| `verified_at` | `verified_at` | DateTimeField | sim | não | — | Não pessoal | não | Data da conferência |
| `rejection_reason` | `rejection_reason` | CharField(300) | não | não | — | Pessoal | não | Motivo da rejeição |

**Restrições e índices**

- Índice `person_document_kind_idx`: person, kind

## `people_special_need` — SpecialNeed

Necessidades especiais (dado sensível)

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `person` | `person_id` | FK → people.Person | não | não | — | Pessoal sensível | não | Pessoa |
| `category` | `category` | CharField(15) | não | não | — | Pessoal sensível | não | Categoria |
| `diagnosis_description` | `diagnosis_description` | EncryptedTextField | não | não | — | Pessoal sensível | sim | Descrição do diagnóstico, cifrada |
| `cid_code` | `cid_code` | EncryptedTextField | não | não | — | Pessoal sensível | sim | CID, cifrado |
| `has_medical_report` | `has_medical_report` | BooleanField | não | não | `False` | Pessoal sensível | não | Possui laudo |
| `report_document_id` | `report_document_id` | UUIDField | sim | não | — | Pessoal sensível | não | documents.Document do laudo |

## `people_staff` — Staff

Papel de funcionário

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `deleted_at` | `deleted_at` | DateTimeField | sim | não | — | Não pessoal | não | Data/hora da exclusão lógica |
| `deleted_by` | `deleted_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que excluiu |
| `person` | `person_id` | FK → people.Person | não | sim | — | Pessoal | não | Pessoa |
| `unit` | `unit_id` | FK → institution.Unit | não | não | — | Pessoal | não | Unidade de lotação |
| `job_title` | `job_title` | CharField(100) | não | não | — | Pessoal | não | Cargo |
| `department` | `department` | CharField(100) | não | não | — | Pessoal | não | Setor |
| `hired_on` | `hired_on` | DateField | sim | não | — | Pessoal | não | Data de admissão |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Funcionário em atividade |

## `people_student` — Student

Papel de aluno

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `deleted_at` | `deleted_at` | DateTimeField | sim | não | — | Não pessoal | não | Data/hora da exclusão lógica |
| `deleted_by` | `deleted_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que excluiu |
| `person` | `person_id` | FK → people.Person | não | sim | — | Pessoal | não | Pessoa |
| `registration_number` | `registration_number` | CharField(30) | não | não | — | Pessoal | não | RA |
| `unit` | `unit_id` | FK → institution.Unit | não | não | — | Pessoal | não | Unidade de vínculo principal |
| `status` | `status` | CharField(12) | não | não | `Student.Status.PROSPECT` | Pessoal | não | Situação |
| `is_complete` | `is_complete` | BooleanField | não | não | `False` | Não pessoal | não | Cadastro completo (inclui responsável legal se menor — RN-CAD-003) |
| `previous_school` | `previous_school` | CharField(200) | não | não | — | Pessoal | não | Escola anterior |
| `inep_student_code` | `inep_student_code` | CharField(12) | não | não | — | Pessoal | não | ID do aluno no Educacenso |

**Restrições e índices**

- Restrição `student_registration_uniq` (UniqueConstraint): registration_number — condição: `(AND: ('deleted_at__isnull', True))`
- Índice `student_unit_status_idx`: unit, status

## `people_teacher` — Teacher

Papel de professor

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `deleted_at` | `deleted_at` | DateTimeField | sim | não | — | Não pessoal | não | Data/hora da exclusão lógica |
| `deleted_by` | `deleted_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que excluiu |
| `person` | `person_id` | FK → people.Person | não | sim | — | Pessoal | não | Pessoa |
| `highest_degree` | `highest_degree` | CharField(12) | não | não | — | Pessoal | não | Maior titulação |
| `regime` | `regime` | CharField(10) | não | não | — | Pessoal | não | Regime de trabalho |
| `contracted_weekly_hours` | `contracted_weekly_hours` | DecimalField | sim | não | — | Pessoal | não | Carga horária semanal contratada |
| `lattes_url` | `lattes_url` | CharField(200) | não | não | — | Pessoal | não | Currículo Lattes |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Professor em atividade |

## `people_teacher_qualification` — TeacherQualification

Formação dos professores

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `teacher` | `teacher_id` | FK → people.Teacher | não | não | — | Pessoal | não | Professor |
| `degree` | `degree` | CharField(12) | não | não | — | Pessoal | não | Nível |
| `course_name` | `course_name` | CharField(150) | não | não | — | Pessoal | não | Curso |
| `institution_name` | `institution_name` | CharField(150) | não | não | — | Pessoal | não | Instituição |
| `completion_year` | `completion_year` | PositiveSmallIntegerField | sim | não | — | Pessoal | não | Ano de conclusão |
| `certificate_document_id` | `certificate_document_id` | UUIDField | sim | não | — | Pessoal | não | documents.Document do diploma |
