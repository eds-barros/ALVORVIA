# Dicionário de Dados

## Estratégia

O dicionário detalhado (campo a campo) é **gerado a partir dos models** pelo comando `manage.py generate_data_dictionary` e versionado em `docs/dados/dicionario/<app>.md`, com verificação de sincronia no CI ([ADR-0016](../adr/0016-dicionario-gerado-dos-models.md)). A geração existe desde a Fundação (ciclo C1A.1): o resultado está em [dicionario/](dicionario/README.md). Para módulos ainda não implementados, a referência são os documentos de módulo em [modulos/](README.md#modelos-por-modulo).

Cada entrada gerada contém: tabela, descrição (`db_comment`), schema (public/tenant), campos (nome, coluna, tipo, nulidade, unicidade, padrão, classe de dado, cifrado, descrição), restrições e índices.

## Índice de entidades do R1

| App | Tabela | Descrição | Schema |
|---|---|---|---|
| core | `core_outbox_event` | Eventos de domínio a despachar | public + tenant |
| core | `core_inbox_record` | Controle de idempotência dos handlers | public + tenant |
| core | `core_integration_config` | Configuração e credenciais de integrações por tenant | tenant |
| platform | `platform_tenant` | Mantenedora contratante | public |
| platform | `platform_domain` | Domínios e subdomínios do tenant | public |
| platform | `platform_module` | Catálogo de módulos do produto | public |
| platform | `platform_plan` / `platform_plan_module` | Planos e módulos inclusos | public |
| platform | `platform_tenant_module` | Módulos habilitados por tenant | public |
| platform | `platform_tenant_branding` | Identidade visual do tenant | public |
| platform | `platform_support_access_grant` | Acesso temporário do suporte | public |
| platform | `platform_subscription_invoice` | Faturas da assinatura | public |
| identity | `identity_user` | Identidade global (credenciais) | public |
| identity | `identity_tenant_membership` | Vínculo usuário ↔ tenant | public |
| identity | `identity_totp_device` | Segundo fator TOTP | public |
| identity | `identity_recovery_code` | Códigos de recuperação de MFA | public |
| access | `access_permission` | Permissões atômicas | tenant |
| access | `access_role` / `access_role_permission` | Perfis e suas permissões | tenant |
| access | `access_role_assignment` | Perfis atribuídos a usuários por unidade | tenant |
| access | `access_user_access_state` | Versão das permissões do usuário (cache) | tenant |
| audit | `audit_entry` | Trilha de auditoria particionada | public + tenant |
| institution | `institution_unit` | Unidades, campi e polos | tenant |
| institution | `institution_academic_period` | Ano/semestre letivo | tenant |
| institution | `institution_grading_period` | Etapas avaliativas | tenant |
| institution | `institution_calendar_event` | Calendário acadêmico | tenant |
| institution | `institution_parameter_value` | Valores de parâmetros | tenant |
| institution | `institution_registration_sequence` | Sequência de RA | tenant |
| people | `people_person` | Pessoa (cadastro único) | tenant |
| people | `people_person_contact` / `people_address` | Contatos e endereços | tenant |
| people | `people_student` / `people_teacher` / `people_staff` | Papéis da pessoa | tenant |
| people | `people_teacher_qualification` | Titulação docente | tenant |
| people | `people_guardianship_link` | Vínculo aluno ↔ responsável | tenant |
| people | `people_health_record` / `people_emergency_contact` | Saúde e contatos de emergência | tenant |
| people | `people_special_need` / `people_pedagogical_accommodation` | Necessidades especiais e adaptações | tenant |
| people | `people_authorized_pickup` | Autorizados a buscar o aluno | tenant |
| people | `people_person_document` | Documentos da pessoa | tenant |
| curriculum | `curriculum_program` / `curriculum_program_unit` | Programas (etapa/curso) e unidades que os ofertam | tenant |
| curriculum | `curriculum_curriculum` / `curriculum_curriculum_level` | Matrizes e níveis (série/período) | tenant |
| curriculum | `curriculum_subject` / `curriculum_curriculum_component` | Disciplinas e componentes da matriz | tenant |
| curriculum | `curriculum_component_requisite` | Pré/correquisitos | tenant |
| curriculum | `curriculum_room` | Salas e laboratórios | tenant |
| curriculum | `curriculum_class_group` / `curriculum_section` | Turmas e turmas-disciplina | tenant |
| curriculum | `curriculum_teaching_assignment` | Alocação de professores | tenant |
| documents | `documents_document` / `documents_document_version` / `documents_document_template` | Arquivos, versões e modelos | tenant |
| enrollment, academic, finance, communication, privacy, imports | ver documentos de módulo | Definidos em nível de ER nesta etapa | tenant |
