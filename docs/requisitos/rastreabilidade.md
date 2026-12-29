# Matriz de Rastreabilidade

Rastreia **história → requisitos/regras → código → teste**. As colunas de código e teste são preenchidas na Etapa 7 (Parte I de cada ciclo), com caminhos no formato `apps/<modulo>/services/<arquivo>.py::<função>` e `apps/<modulo>/tests/<arquivo>.py::<teste>`.

Status possíveis: Especificada → Em desenvolvimento → Implementada → Verificada (testes passando no CI).

## 1. Histórias da R1

| História | Título | Requisitos e regras | Código | Testes | Status |
|---|---|---|---|---|---|
| HU-PLT-001 | Provisionar nova instituição | RF-PLT-001, RF-PLT-002, RN-PLT-005 | `apps/platform/services/tenants.py::create_tenant`, `::provision_tenant`, `::change_status`; `apps/platform/tasks.py::provision_tenant_task`; comando `provision_tenant` | `apps/platform/tests/test_provisioning.py` (5 testes) | Implementada |
| HU-PLT-002 | Habilitar módulos por tenant | RF-PLT-004, RN-PLT-003 | `apps/platform/services/catalog.py::set_plan_modules`, `::set_tenant_module`; `apps/platform/interfaces.py::is_module_enabled`; `apps/core` `ModuleEnabled` | `test_resolution.py::test_effective_modules_follow_plan_and_overrides`, `test_console_api.py::test_superadmin_manages_tenants_modules_and_invoices` | Implementada |
| HU-PLT-003 | Limite de alunos do plano | RF-PLT-007, RN-PLT-001, RN-PLT-002 | _pendente_ | _pendente_ | Especificada |
| HU-PLT-004 | Personalizar marca | RF-PLT-005 | `institution/parameters.py` (`appearance.brand_color`), `components/theme/brand-menu.tsx` | `test_branding_is_public_and_validated`, `brand-menu.test.tsx`, `brand.test.ts` | Parcial: cor implementada; logo pendente |
| HU-PLT-005 | Acesso temporário do suporte | RF-PLT-008, RN-AUD-001 | `apps/access/members.py::grant_support`, `::revoke_support`; `apps/platform/services/catalog.py::grant_support_access`; `apps/access/permissions.py::HasPermission` (somente leitura) | `test_rbac.py::test_support_access_requires_grant_and_is_read_only`, `::test_support_grant_duration_is_limited` | Implementada (escopo e duração A VALIDAR) |
| HU-IAM-001 | Login com JWT | RF-IAM-001, RF-IAM-008, RN-IAM-002, RN-IAM-004 | `apps/identity/services/auth.py::login`, `::refresh_session`, `::logout`; `apps/identity/services/lockout.py`; `apps/identity/authentication.py::TenantJWTAuthentication` | `test_auth_flow.py::test_login_without_mfa_role_issues_tenant_tokens`, `::test_lockout_after_five_failures_notifies_owner`, `::test_refresh_rotates_and_old_refresh_is_revoked`, `::test_login_by_cpf` | Implementada |
| HU-IAM-002 | MFA TOTP | RF-IAM-002, RN-IAM-003 | `apps/identity/services/mfa.py::start_setup`, `::confirm_setup`, `::verify`; `apps/identity/services/auth.py::verify_mfa` | `test_auth_flow.py::test_mfa_required_role_forces_setup_then_verify`, `::test_recovery_code_is_single_use`, `::test_platform_staff_needs_mfa_for_console` | Implementada |
| HU-IAM-003 | Recuperar senha | RF-IAM-003, RN-IAM-001, RN-IAM-004 | `apps/identity/services/accounts.py::request_password_reset`, `::reset_password`, `::change_password` | `test_auth_flow.py::test_password_reset_flow`, `::test_password_reset_expired_token_is_distinguished`, `::test_weak_password_is_rejected_on_change` | Implementada (HIBP pendente, DT-17) |
| HU-IAM-004 | Selecionar instituição | RF-IAM-004 | `apps/identity/services/auth.py::select_context`, `::context_options`, `::assert_token_context` | `test_auth_flow.py::test_public_login_offers_tenant_selection`, `::test_token_from_other_tenant_is_rejected`, `::test_x_tenant_header_on_internal_host_is_bound_to_token` | Implementada |
| HU-IAM-005 | Atribuir perfis com escopo | RF-IAM-005, RF-IAM-007, RN-IAM-006, RN-IAM-007 | `apps/access/services.py::assign_role`, `::revoke_assignment`; `apps/access/policies.py::EffectiveAccess` (escopo por unidade) | `test_rbac.py::test_admin_invites_user_with_role`, `::test_cannot_change_own_roles`, `::test_cannot_grant_permissions_not_owned`, `::test_admin_assigns_counselor_without_holding_health_write`; `test_abac_unit.py` | Implementada (escopo por turma/vínculo nos módulos acadêmicos) |
| HU-IAM-006 | Perfis personalizados | RF-IAM-006 | `apps/access/services.py::create_role`, `::update_role`, `::delete_role`; `apps/access/catalog.py::sync_catalog` | `test_rbac.py::test_custom_role_crud`, `::test_system_roles_are_immutable`, `::test_catalog_and_default_roles_are_seeded` | Implementada |
| HU-NUC-001 | Cadastrar unidades | RF-NUC-001 | `apps/institution/services.py::create_unit`, `::update_unit`; telas `/app/unidades` | `apps/institution/tests/test_institution_api.py::test_admin_creates_and_updates_unit`, `::test_unit_validation`, `::test_unit_level_in_use_and_parent_cycle`, `::test_period_requires_level_offered_by_unit` | Implementada |
| HU-NUC-002 | Período letivo | RF-NUC-002, RF-NUC-003, RN-NUC-001, RN-NUC-004 | `apps/institution/services.py::create_period`, `::update_period`, `::change_period_status`, `::create_grading_period`; telas `/app/periodos` | `apps/institution/tests/test_institution_api.py::test_period_overlap_and_grading_outside`, `::test_status_flow_and_reopen_with_justification` | Implementada (bloqueio dos lançamentos acadêmicos no C3) |
| HU-NUC-003 | Calendário acadêmico | RF-NUC-004, RF-NUC-005, RN-NUC-002, RN-NUC-003 | `apps/institution/services.py::create_event`; `apps/institution/selectors.py::school_dates`, `::school_days_summary`; tela `/app/calendario` | `apps/institution/tests/test_institution_api.py::test_school_days_alert_and_event_flags`, `::test_private_events_hidden_from_viewers`; `test_institution_unit.py::test_school_dates_*` | Implementada (mínimos A VALIDAR, AV-02) |
| HU-NUC-004 | Parâmetros da instituição | RF-NUC-006 | `apps/institution/parameters.py::REGISTRY`; `apps/institution/selectors.py::resolve_parameter`; `apps/institution/services.py::set_parameter`, `::clear_parameter`; tela `/app/parametros` | `apps/institution/tests/test_institution_api.py::test_parameter_precedence_via_api`, `::test_director_cannot_change_parameters`; `test_institution_unit.py::test_precedence_unit_then_institution_then_default` | Implementada |
| HU-AUD-001 | Trilha de alterações | RF-AUD-001, RF-AUD-004, RF-AUD-005, RN-AUD-003, RN-AUD-004 | `apps/audit/services.py::record`, `::compute_changes`; `apps/audit/api/views.py` (consulta e CSV) | `test_audit_db.py`, `test_audit_unit.py`, `test_audit_api.py` | Implementada (tela `/app/auditoria` no C1B.2) |
| HU-AUD-002 | Registro de consulta a dados sensíveis | RF-AUD-002, RN-CAD-006 | Base: `apps/audit/services.py::record` (`VIEW_SENSITIVE`, `fields_viewed`); uso pelos módulos a partir do C1C | `apps/audit/tests/test_audit_db.py::test_record_uses_context_and_lands_in_monthly_partition` | Em desenvolvimento |
| HU-CAD-001 | Cadastrar aluno | RF-CAD-001, RF-CAD-002, RF-CAD-003, RN-CAD-001 | `apps/people/services.py::create_person`, `::possible_duplicates`, `::set_contacts`, `::set_addresses`, `::create_student`; `apps/people/address_lookup.py` | `apps/people/tests/test_people_api.py::test_cpf_duplicate_proposes_existing_person`, `::test_invalid_cpf`, `::test_possible_duplicate_without_cpf_requires_confirmation`, `::test_contacts_addresses_and_cep_lookup` | Implementada (backend e telas) |
| HU-CAD-002 | Responsável legal obrigatório para menor | RF-CAD-004, RF-CAD-005, RN-CAD-002, RN-CAD-003 | `apps/people/services.py::completeness_issues`, `::update_student`, `::publish_majority_reached`; `apps/people/tasks.py` | `apps/people/tests/test_people_api.py::test_minor_student_requires_legal_guardian`, `::test_adult_student_is_complete_without_guardian`; `test_people_unit.py::test_majority_routine_publishes_event` | Implementada (backend; consumidor do evento no módulo de comunicação; emancipação A VALIDAR) |
| HU-CAD-003 | Vínculos familiares e responsável financeiro | RF-CAD-004, RN-CAD-004, RN-CAD-005, RN-CAD-008 | `apps/people/services.py::link_guardian`, `::update_link`, `::remove_link`; `/people/{id}/wards/` | `apps/people/tests/test_people_api.py::test_same_guardian_for_siblings`, `::test_restriction_requires_document_and_self_link_rules` | Implementada (backend; bloqueio no portal com o portal) |
| HU-CAD-004 | Dados de saúde e necessidades especiais | RF-CAD-006, RF-CAD-007, RN-CAD-006 | `apps/people/services.py::set_health_record`, `::add_special_need`, `::add_accommodation`; `apps/people/selectors.py::read_health` | `apps/people/tests/test_people_api.py::test_health_is_audited_and_teacher_sees_only_accommodations`, `::test_director_needs_reason_to_read_health` | Implementada (backend) |
| HU-CAD-005 | Professores e funcionários | RF-CAD-009, RF-CAD-010, RN-CAD-008 | `apps/people/services.py::create_teacher`, `::create_staff` | `apps/people/tests/test_people_api.py::test_guardian_becomes_teacher_and_staff` | Implementada (backend; perfis de acesso do usuário vinculados no C1C.3) |
| HU-CAD-006 | Documentos digitalizados | RF-CAD-011 | `apps/documents/services.py::create_document`, `::add_version`, `::download_url`; `apps/people/services.py::add_person_document`, `::review_document`, `::set_photo` | `apps/people/tests/test_people_documents.py` | Implementada (S3 e GuardDuty fora do Terraform) |
| HU-CAD-007 | Estrutura acadêmica da escola | RF-CAD-013, RF-CAD-015 | `apps/curriculum/services.py::create_program`, `::create_curriculum`, `::add_level`, `::add_component`, `::activate_curriculum`, `::create_room` | `apps/curriculum/tests/test_curriculum_api.py::test_curriculum_lifecycle_and_versions`, `::test_rooms_follow_unit_scope` | Implementada parcialmente (turmas no C2.2) |
| HU-CAD-008 | Anonimização a pedido do titular | RF-CAD-016, RN-CAD-007, RN-LGPD-004 | `apps/core/personal_data.py::erase`; `apps/privacy/services.py::erase`; `apps/people/services.py::anonymize_person`; tela `/app/privacidade/{id}` | `test_privacy_api.py::test_eliminacao_completa_e_fim_do_acesso`, `::test_eliminacao_impedida_e_guarda_da_identificacao`; `test_people_api.py::test_anonymization_blocked_by_active_link_then_applied`; `privacy.test.tsx` | Implementada (C7.1; prazos AV-09) |
| HU-MAT-001 | Pré-matrícula online | RF-MAT-004 | _pendente_ | _pendente_ | Especificada |
| HU-MAT-002 | Efetivar matrícula | RF-MAT-005, RF-MAT-012, RN-MAT-001, RN-MAT-006, RN-MAT-008 | `apps/enrollment` (C4.1; RN-MAT-006 na C4.2) | `apps/enrollment/tests/test_enrollment_api.py`, `test_contracts_api.py`, `test_review_c41.py` | Em revisão |
| HU-MAT-003 | Contrato com assinatura eletrônica | RF-MAT-006 | `apps/enrollment/contracts.py` (C4.2) | `apps/enrollment/tests/test_contracts_api.py` | Em revisão; parcial (falta o adaptador real) |
| HU-MAT-004 | Rematrícula online | RF-MAT-007, RF-POR-005, RN-MAT-003, RN-MAT-004 | `apps/enrollment/re_enrollments.py`, `apps/finance/offers.py`; `/portal/rematricula`, `/app/matriculas/rematricula` (§28) | `test_re_enrollment_api.py`; `enrollment-online.test.tsx` | Implementada (C4.3 e C8.2; assinatura real depende do provedor) |
| HU-MAT-005 | Transferência, trancamento e cancelamento | RF-MAT-009, RF-MAT-010, RF-FIN-014, RN-MAT-005 | `apps/enrollment/movements.py`, `apps/finance/installments.py` | `test_movements_api.py`, `test_finance_api.py` | Implementada (C4.4 e C6.1) |
| HU-MAT-006 | Bolsas e descontos na matrícula | RF-MAT-011, RF-FIN-003, RN-FIN-003 | `apps/finance/discounts.py` | `test_payments_api.py` | Implementada (C6.2) |
| HU-ACA-001 | Registrar aula e frequência | RF-ACA-001, RN-ACA-006, RN-ACA-008 | `apps/academic/diary.py` | `test_diary_api.py` | Implementada (C5.1) |
| HU-ACA-002 | Configurar sistema de avaliação | RF-ACA-003, RF-ACA-004, RN-ACA-003 | `apps/academic/schemes.py`, `calc.py` | `test_grading_api.py`, `test_calc.py` | Implementada (C5.2) |
| HU-ACA-003 | Lançar notas e recuperação | RF-ACA-005, RF-ACA-006, RN-ACA-005, RN-ACA-007 | `apps/academic/grading.py` | `test_grading_api.py` | Implementada (C5.2 e C5.3) |
| HU-ACA-004 | Apurar resultado final | RF-ACA-007, RF-ACA-008, RN-ACA-001, RN-ACA-004 | `apps/academic/results.py`, `council.py` | `test_results_api.py` | Implementada (C5.3) |
| HU-ACA-005 | Boletim | RF-ACA-009, RF-POR-002 | `apps/academic/report_cards.py` | `test_results_api.py` | Implementada (C5.3) |
| HU-ACA-006 | Alerta de frequência | RF-ACA-018, RN-ACA-009 | `apps/academic/frequency.py` | `test_diary_api.py` | Implementada (C5.1) |
| HU-ACA-007 | Calendário de provas | RF-ACA-019, RF-POR-002 | `apps/academic/exams.py`; telas `/app/calendario`, `/portal/academico` | `test_exams_api.py`; `exams.test.tsx` | Implementada |
| HU-FIN-001 | Planos de pagamento | RF-FIN-001, RN-FIN-001, RN-FIN-008 | `apps/finance/plans.py`, `calc.py` | `test_finance_api.py`, `test_calc.py` | Implementada (C6.1) |
| HU-FIN-002 | Emitir boleto e PIX | RF-FIN-004, RN-FIN-010 | `apps/finance/charges.py`, `adapters/` | `test_charges_api.py`, `test_gateway.py` | Implementada (C6.3); sandbox pendente |
| HU-FIN-003 | Baixa automática | RF-FIN-005, RN-FIN-006 | `apps/finance/settlement.py` | `test_charges_api.py` | Implementada (C6.3); sandbox pendente |
| HU-FIN-004 | Encargos e descontos | RF-FIN-003, RF-FIN-006, RN-FIN-004, RN-FIN-005 | `apps/finance/calc.py`, `payments.py` | `test_calc.py`, `test_payments_api.py` | Implementada (C6.2) |
| HU-FIN-005 | Régua de cobrança | RF-FIN-008, RN-FIN-009 | `apps/finance/dunning.py`, `delinquency.py`; telas `/app/financeiro/regua`, `/app/financeiro/inadimplencia` | `test_dunning_api.py`; `finance-dunning.test.tsx` | Implementada (C6.4) |
| HU-POR-001 | Visão de vários filhos | RF-POR-001 | `apps/portal` (§12) | `apps/portal/tests/test_portal_api.py` | Implementada (C3.2) |
| HU-POR-002 | Financeiro no portal | RF-POR-003 | `api/charge_views.py`, `/portal/financeiro` | `test_charges_api.py`, `finance-charges.test.tsx` | Implementada (C6.3) |
| HU-POR-003 | Atualizar dados cadastrais | RF-POR-006 | `apps/people/self_service.py`; `/portal/dados`, `/app/pessoas/alteracoes` | `test_my_data_api.py`; `my-data.test.tsx` | Implementada (C8.1) |
| HU-POR-004 | Direitos do titular | RF-POR-011, RN-LGPD-007 | `apps/privacy`; `/portal/privacidade`, `/app/privacidade` | `test_privacy_api.py`, `test_report.py`; `privacy.test.tsx` | Implementada (C7.1; prazo AV-01) |
| HU-COM-001 | Comunicado segmentado | RF-COM-001, RF-COM-002, RF-COM-003 | `apps/communication` (§11) | `apps/communication/tests/test_communication_api.py` | Implementada (C3.1; push no C3.2) |
| HU-IMP-001 | Importar cadastros legados | RF-IMP-001, RF-IMP-002, RF-IMP-004 | `apps/imports` (§13) | `apps/imports/tests/test_imports_api.py` | Implementada (C3.3) |
| HU-IMP-002 | Importar saldos em aberto | RF-IMP-003, RF-IMP-004 | `apps/imports/balances.py`, `apps/finance/receivables.py`; tela `/app/financeiro/saldos` | `test_balances_api.py`; `imports.test.tsx` | Implementada (C6.4) |
| HU-IMP-003 | Importar matrículas em vigor | RF-IMP-006, RF-IMP-007 | `apps/imports/enrollments.py`, `reconciliation.py`; tela `/app/importacao/matriculas` (§32) | `test_migration.py`; `imports.test.tsx` | Implementada (C9.4) |

## 2. Requisitos da R1 ainda sem história detalhada

Requisitos de R1 que serão detalhados em histórias na Parte A do ciclo do respectivo módulo (RF-PLT-003, RF-PLT-010, RF-IAM-009, RF-IAM-010 e RF-AUD-003 foram atendidos no C1B.1, §6):

RF-NUC-007, RF-CAD-008, RF-POR-004

## 3. Regras transversais

| Regra | Verificação prevista |
|---|---|
| RNF-SEG-04 (isolamento entre tenants) | Teste de isolamento obrigatório em cada módulo (`tests/test_tenant_isolation.py`) |
| RN-AUD-001 (auditoria) | Teste de auditoria por serviço que altera dados auditáveis |
| RNF-QUA-01 (cobertura) | Relatório de cobertura no CI, gate por módulo |

## 4. Requisitos não funcionais atendidos pela fundação (ciclo C1A.1)

| Requisito | Código | Testes / verificação | Status |
|---|---|---|---|
| RNF-SEG-02 (criptografia de campos) | `apps/core/crypto.py`, `apps/core/fields.py::EncryptedTextField` | `apps/core/tests/test_crypto.py` | Implementada |
| RNF-SEG-04 (isolamento entre tenants) | `config/settings/base.py` (django-tenants, `ATOMIC_REQUESTS`, `TENANT_LIMIT_SET_CALLS`), `apps/core/tasks.py::TenantAtomicTask` | `apps/core/tests/test_tenancy.py` (direto e via PgBouncer no CI) | Implementada; via PgBouncer pendente da 1ª execução do CI |
| RNF-SEG-05 (segredos) | `.env.example`, `config/settings/base.py` (somente variáveis de ambiente) | `.github/workflows/security.yml` (gitleaks) | Implementada; pendente da 1ª execução do CI |
| RNF-SEG-07 (SCA e SAST) | `backend/pyproject.toml` (regras `S` do ruff) | `.github/workflows/security.yml` (pip-audit, ruff S); pip-audit local sem achados | Implementada |
| RNF-LGPD-01 (classificação de campos) | `apps/core/data_classification.py`, `apps/core/checks.py` (`core.E001`/`E002`), `apps/core/data_dictionary.py` | `apps/core/tests/test_foundation_unit.py` (checks e dicionário) | Implementada |
| RNF-LGPD-02 (mascaramento em logs e trilhas) | `apps/core/logging.py::redact_pii`, `apps/audit/services.py::compute_changes` | `test_foundation_unit.py::test_log_redaction_masks_keys_cpf_and_email`, `test_audit_unit.py` | Implementada |
| RNF-OBS-01 (logs estruturados) | `apps/core/logging.py`, `apps/core/middleware.py::RequestContextMiddleware` | `test_foundation_unit.py::test_request_context_middleware_propagates_safe_request_id`, `::test_request_context_middleware_logs_route_status_and_duration` | Implementada: `actor_id` (C1B.1), `http_request` (C1B.2), `trace_id` e logs sem a busca digitada (C9.2) |
| RNF-OBS-02 (métricas e tracing) | `apps/core/telemetry.py`, `gunicorn.conf.py`, `config/celery.py` | `test_telemetry.py` | Parcial: pronto no backend, desligado até haver coletor na AWS; Next.js pendente |
| RNF-OBS-03 (erros e alertas) | `apps/core/health_report.py`, `modules/monitoring` | `apps/communication/tests/test_health_report.py`, `plan.tftest.hcl` | Parcial: alarmes em código; Sentry depende do DPO e os SLOs estão A VALIDAR |
| RNF-DES-03 (paginação) | `apps/core/api/pagination.py::StandardPagination` | `test_people_api.py::test_lists_reach_every_row_with_constant_queries` e testes de API de cada módulo (§29) | Implementada; aplicada a todas as listas que crescem com os alunos na C9.1 |
| ADR-0005 (outbox/inbox) | `apps/core/events/`, `apps/core/tasks.py` | `apps/core/tests/test_outbox.py` | Implementada |
| ADR-0010 (auditoria append-only) | `apps/audit/migrations/0001_initial.py`, `apps/audit/partitions.py` | `test_audit_db.py::test_audit_entries_cannot_be_updated_or_deleted`, `test_audit_maintenance.py` | Implementada |

## 5. Requisitos atendidos pelo shell do frontend e pela IaC (ciclo C1A.2)

| Requisito | Código | Testes / verificação | Status |
|---|---|---|---|
| RNF-SEG-01 (TLS e HSTS) | `infra/terraform/modules/alb` (TLS 1.2/1.3, HTTP → HTTPS), `modules/database` (`rds.force_ssl`), `modules/cache` (TLS em trânsito), `frontend/src/lib/csp.ts` (`upgrade-insecure-requests`) | `terraform validate`; checkov | Implementada em código; sem `apply` |
| RNF-SEG-02 (criptografia em repouso) | `modules/kms`, RDS, ElastiCache, S3, ECR e logs com KMS | checkov (0 falhas) | Implementada em código; sem `apply` |
| RNF-SEG-03 (OWASP: XSS, CSRF, redirecionamento aberto) | `frontend/src/proxy.ts`, `src/lib/csp.ts`, `src/lib/bff/`, `src/lib/routing.ts::safeNextPath` | `proxy.test.ts`, `bff.test.ts`, `routing.test.ts` | Implementada |
| RNF-SEG-04 (isolamento entre tenants no navegador) | Cookies `__Host-` (`src/lib/session.ts`), resolução de host (`src/lib/tenant.ts`) | `tenant.test.ts`, `proxy.test.ts`, `e2e/seguranca.spec.ts` | Implementada; conferência `X-Tenant` × `tid` no backend implementada no C1B.1 (DT-09) |
| RNF-SEG-05 (segredos) | `modules/secrets` (valores fora do estado), `modules/github-oidc` (sem chaves estáticas), `manage_master_user_password` | checkov; gitleaks | Implementada em código |
| RNF-SEG-07 (SCA e SAST) | `.github/workflows/security.yml` (`pnpm audit`), `infra.yml` (checkov) | `pnpm audit` e checkov locais sem achados | Implementada |
| RNF-USA-01 (WCAG 2.1 AA) | `frontend/src/components`, `src/lib/brand.ts` (contraste de marca) | `components/__tests__/a11y.test.tsx` (axe em todas as stories), `brand.test.ts` | Parcial: contraste em navegador real na C9.3 (`e2e/aparencia.spec.ts`); leitor de tela segue no checklist manual |
| RNF-USA-02 (responsivo a partir de 360 px) | `src/components/layout/app-shell.tsx` (barra lateral, gaveta, barra inferior) | `behavior.test.tsx`; checklist manual | Implementada no shell; PWA no C3 |
| RNF-DIS-01/02 (disponibilidade, PITR) | Multi-AZ e backup ≥ 7 dias obrigatórios fora de dev (`modules/environment/variables.tf`), autoscaling, *circuit breaker* | `modules/environment/tests/plan.tftest.hcl` | Implementada em código (staging); RPO e RTO a medir no RDS |
| RNF-DIS-03 (35 dias, segunda cópia, teste) | `modules/backup`, `backend/ops/restore_drill.py` (ADR-0048) | `ops/tests/test_restore_drill.py`, `plan.tftest.hcl` | Parcial: restauração testada localmente; falta a conta secundária |
| RNF-DIS-04 (deploy sem indisponibilidade) | `modules/ecs-service` (rolling 100/200%, rollback automático), tarefa `migrate` separada | `terraform test` | Parcial: pipeline de deploy na Etapa 8 |
| RNF-QUA-02 (lint e tipos como portão) | ESLint sem avisos, TypeScript estrito | `frontend.yml` | Implementada |
| RNF-QUA-03 (OpenAPI sincronizada) | `docs/api/openapi.yaml`, `pnpm gen:api` | `backend.yml` e `frontend.yml` (diff obrigatório) | Implementada |
| HU-PLT-004 (marca por tenant), base | `src/lib/brand.ts`, tokens `--brand-primary`, `src/lib/server/branding.ts` | `brand.test.ts`; story "Fundamentos/Tokens" | Parcial: cor por tenant implementada; logo pendente (DT-10) |

## 6. Requisitos atendidos por identidade, acesso e plataforma (ciclo C1B.1)

| Requisito | Código | Testes / verificação | Status |
|---|---|---|---|
| RF-PLT-003 (planos e módulos) | `apps/platform/services/catalog.py::set_plan_modules`; migração `0003_seed_module_catalog` | `test_console_api.py::test_superadmin_manages_tenants_modules_and_invoices` | Parcial: limites do plano (HU-PLT-003) no C1C; preços A VALIDAR |
| RF-PLT-010 (faturas manuais) | `apps/platform/services/catalog.py::create_invoice`, `::set_invoice_status` | `test_console_api.py::test_superadmin_manages_tenants_modules_and_invoices` | Implementada (R1) |
| RF-IAM-009 (convite por e-mail) | `apps/identity/services/accounts.py::invite_user`, `::accept_invitation`; `apps/access/members.py::invite_member` | `test_auth_flow.py::test_invitation_acceptance_activates_membership`, `test_rbac.py::test_invite_is_all_or_nothing` | Implementada (validade de 7 dias A VALIDAR) |
| RF-IAM-010 (logout global) | `apps/identity/services/auth.py::logout_all`; `tokens_valid_after` | `test_auth_flow.py::test_logout_all_invalidates_access_tokens`, `::test_membership_suspension_revokes_sessions_immediately` | Implementada |
| RF-AUD-003 (eventos de autenticação) | `apps/identity/services/auth.py`, `accounts.py`, `mfa.py` (chamadas a `audit.record`) | `test_auth_flow.py::test_invalid_password_is_generic_and_audited`, `test_audit_api.py::test_tenant_trail_lists_auth_events` | Implementada |
| RN-PLT-003 (módulo desabilitado → 403) | `ModuleEnabled` (`required_module`) | `test_rbac.py::test_me_lists_permissions_and_modules`, `test_resolution.py::test_effective_modules_follow_plan_and_overrides` | Implementada |
| RN-PLT-004 (tenant suspenso) | `apps/platform/middleware.py::TenantResolutionMiddleware` | `test_resolution.py::test_blocked_statuses`, `::test_suspended_tenant_is_read_only_except_auth`, `::test_suspended_tenant_only_admin_can_enter` | Implementada |
| RNF-SEG-04 (isolamento: token × tenant) | `apps/identity/authentication.py`, `apps/identity/services/auth.py::assert_token_context` | `test_auth_flow.py::test_token_from_other_tenant_is_rejected`, `test_rbac.py::test_role_data_is_isolated_between_tenants`, `test_resolution.py::test_x_tenant_is_ignored_on_public_hosts` | Implementada |

## 7. Telas e BFF de autenticação, acesso e Console (ciclo C1B.2)

Código do frontend em `frontend/src/`. Testes em `src/lib/__tests__/` e `src/components/__tests__/`; acessibilidade pelo axe em todas as stories.

| Requisito / tela | Código | Testes / verificação | Status |
|---|---|---|---|
| HU-IAM-001; T-001 (login) | `app/login/page.tsx`, `components/auth/login-flow.tsx`, `lib/auth/actions.ts` (`login`) | `auth-actions.test.ts` ("login"), `auth-flow.test.tsx::credenciais inválidas mostram a mensagem genérica (RN-IAM-002)` | Implementada |
| HU-IAM-002; T-002, T-005 (MFA) | `components/auth/login-flow.tsx`, `mfa-setup.tsx`, `recovery-codes.tsx`; ações `mfa-verify`, `mfa-setup`, `mfa-confirm` | `auth-actions.test.ts` ("MFA"), `auth-flow.test.tsx::perfil que exige MFA: configura, mostra os códigos e só conclui após confirmar` | Implementada |
| HU-IAM-003; T-004 (recuperar senha) | `app/esqueci-senha`, `app/redefinir-senha`, `components/auth/password-forms.tsx` | `auth-flow.test.tsx` ("formulários de senha"), `auth-actions.test.ts::pedido de redefinição é sempre aceito` | Implementada (HIBP A VALIDAR, DT-17) |
| HU-IAM-004; T-003 (escolher instituição) | Ação `select`; `mapOptions` com links por host no Console | `auth-actions.test.ts` ("Console"), `auth-flow.test.tsx::escolha de contexto` | Implementada |
| RF-IAM-009 (aceite de convite) | `app/convite`, `InvitationForm`, ação `invitation-accept` | `auth-flow.test.tsx::convite mostra o erro da política de senha no campo` | Implementada |
| RF-IAM-008, RF-IAM-010; RN-IAM-004 (sessão, troca de senha, logout global) | `proxy.ts`, `lib/auth/refresh.ts`, `fresh-session.ts`, `components/auth/account-security.tsx` | `proxy.test.ts` (renovação), `bff.test.ts` ("sessão"), `admin.test.tsx::troca de senha encerra a sessão e volta ao login` | Implementada |
| HU-IAM-005 (usuários e perfis atribuídos) | `app/(backoffice)/usuarios`, `components/access/invite-user-dialog.tsx`, `member-actions.tsx` | `admin.test.tsx` ("usuários") | Implementada |
| HU-IAM-006 (perfis personalizados) | `app/(backoffice)/perfis`, `components/access/role-form.tsx` | `admin.test.tsx` ("perfis") | Implementada |
| HU-PLT-005 (autorizar suporte) | `app/(backoffice)/suporte`, `components/access/support-grants.tsx`, `layout/support-banner.tsx` | `admin.test.tsx::autorização do suporte converte o horário de Brasília`, `admin-extra.test.tsx::revogação do suporte pede confirmação` | Implementada (prazo A VALIDAR) |
| HU-AUD-001, RF-AUD-003 (consulta da trilha) | `app/(backoffice)/auditoria`, `app/console/auditoria`, `components/audit/audit-trail.tsx`, `lib/server/audit.ts` | `admin.test.tsx` ("auditoria"), `server.test.ts` ("auditoria e parâmetros") | Implementada |
| HU-PLT-001; T-050, T-051 (instituições e provisionamento) | `app/console/instituicoes`, `components/console/tenant-create-form.tsx`, `tenant-actions.tsx` | `admin-extra.test.tsx` ("Console: planos, faturas e provisionamento"), `admin.test.tsx::cancelamento exige justificativa e data de retenção` | Implementada (formulário único em vez de assistente) |
| HU-PLT-002, RF-PLT-003 (módulos e planos) | `components/console/tenant-modules.tsx`, `plan-modules.tsx`, `app/console/planos` | `admin.test.tsx::exceção de módulo`, `admin-extra.test.tsx::módulos do plano` | Implementada |
| RF-PLT-010; T-052 (faturas manuais) | `components/console/invoices.tsx` | `admin.test.tsx::fatura manual usa o primeiro dia do mês e ponto decimal`, `admin-extra.test.tsx::baixa e cancelamento de fatura pedem confirmação` | Implementada |
| T-053 (acessos de suporte ativos) | — | — | Pendente: sem endpoint |
| DT-16 (navegação por permissão) | `lib/navigation.ts`, `lib/server/session.ts` | `navigation.test.ts`, `server.test.ts::requirePermission só passa com a permissão` | Implementada |
| RNF-SEG-03 (CSRF, redirecionamento aberto, IP forjado) | `lib/auth/actions.ts` (CSRF, zod, 16 KB), `lib/client-ip.ts`; backend `apps/core/middleware.py::client_ip` | `auth-actions.test.ts::rejeita ação desconhecida, método, CSRF e corpo inválido`, `auth-utils.test.ts`, `apps/core/tests/test_client_ip.py` | Implementada (ADR-0025) |

## 8. Núcleo da instituição (ciclo C1C.1)

| Requisito | Implementação | Testes |
|---|---|---|
| RF-NUC-007 (numeração de RA) | `apps/institution/services.py::next_registration_number` (`SELECT ... FOR UPDATE`); máscara no parâmetro `registration.number_mask` | `apps/institution/tests/test_institution_api.py::test_registration_numbers_are_sequential` |
| RF-IAM-005 (escopo de perfil por unidade) | `apps/access/services.py::assign_role` valida a unidade por `apps/institution/interfaces.py::unit_exists` | `apps/institution/tests/test_institution_api.py::test_role_assignment_requires_existing_unit` |
| RF-IAM-007 (ABAC por unidade) nos recursos do núcleo | `apps/institution/api/views.py` (`scope_queryset`, `_require_unit`; fora do escopo responde 404) | `apps/institution/tests/test_institution_api.py::test_unit_scope_restricts_periods` |
| Isolamento entre tenants | Schemas separados (ADR-0002) | `apps/institution/tests/test_institution_api.py::test_tenant_isolation` |


## 9. Cadastro de pessoas (ciclo C1C.2)

| Requisito | Implementação | Testes |
|---|---|---|
| RF-CAD-008 (autorizados a buscar) | `apps/people/services.py::add_pickup`, `::delete_pickup` | `apps/people/tests/test_people_api.py::test_emergency_contacts_and_pickups` |
| RF-CAD-006 (contatos de emergência) | `apps/people/services.py::set_emergency_contacts` | `apps/people/tests/test_people_api.py::test_emergency_contacts_and_pickups` |
| RN-CAD-006 / RF-AUD-002 (leitura auditada de saúde) | `apps/people/selectors.py::read_health` (`view_sensitive`) | `apps/people/tests/test_people_api.py::test_director_needs_reason_to_read_health` |
| RF-IAM-007 (ABAC por unidade) em aluno e funcionário; ADR-0028 | `apps/people/api/views.py` (`scope_queryset`, `_require_unit`) | `apps/people/tests/test_people_api.py::test_student_unit_scope` |
| Máscara de CPF e RG sem `people.identity.view` | `apps/people/api/serializers.py`; `apps/people/selectors.py::mask_document` | `apps/people/tests/test_people_api.py::test_search_by_name_cpf_and_identity_mask` |
| Isolamento entre tenants | Schemas separados (ADR-0002) | `apps/people/tests/test_people_api.py::test_tenant_isolation` |

## 10. Estrutura acadêmica (ciclo C2.1)

| Requisito | Implementação | Testes |
|---|---|---|
| RF-CAD-013 (curso, níveis, disciplinas da escola) | `apps/curriculum/services.py::create_program`, `::set_program_units`, `::add_level`, `::add_component` | `apps/curriculum/tests/test_curriculum_api.py::test_program_level_fields_and_code`, `::test_program_units_require_level_and_scope` |
| RF-CAD-014 (matriz versionada, créditos, requisitos) | `apps/curriculum/services.py::new_version`, `::activate_curriculum`, `::add_requisite` | `apps/curriculum/tests/test_curriculum_api.py::test_curriculum_lifecycle_and_versions`, `::test_higher_requisites_and_cycles` |
| RF-CAD-015 (salas e espaços) | `apps/curriculum/services.py::create_room`, `::update_room`, `::delete_room` | `apps/curriculum/tests/test_curriculum_api.py::test_rooms_follow_unit_scope`; `test_curriculum_unit.py::test_room_validation_and_interfaces` |
| Catálogo de disciplinas | `apps/curriculum/services.py::create_subject`, `::delete_subject` | `apps/curriculum/tests/test_curriculum_api.py::test_subject_crud_and_in_use` |
| RF-IAM-006/007 (RBAC e ABAC) | `apps/curriculum/api/views.py` (`permission_map`, `scope_queryset`, `_require_unit`) | `apps/curriculum/tests/test_curriculum_api.py::test_teacher_reads_but_cannot_manage`, `::test_rooms_follow_unit_scope` |
| Isolamento entre tenants | Schemas separados (ADR-0002) | `apps/curriculum/tests/test_curriculum_api.py::test_tenant_isolation` |

### 10.1 Turmas e alocação docente (ciclo C2.2)

| Requisito | Implementação | Testes |
|---|---|---|
| HU-CAD-007 (turmas a partir da matriz) | `apps/curriculum/class_services.py::create_class_group` (gera turma-disciplina por disciplina do nível), `::set_class_group_status`, `::delete_class_group` | `apps/curriculum/tests/test_class_api.py::test_class_group_generates_sections_and_lifecycle`, `::test_delete_planned_group_removes_sections` |
| ADR-0014 (turma-disciplina; oferta direta no superior) | `apps/curriculum/class_services.py::create_section`, `::set_section_status` | `apps/curriculum/tests/test_class_api.py::test_higher_sections`, `::test_school_section_only_cancels` |
| RN-MAT-001 (capacidade) | `Section.capacity`/`ClassGroup.capacity`; `class_services._room` (limite da sala, A VALIDAR). A verificação na matrícula entra no C4 | `apps/curriculum/tests/test_class_api.py::test_class_group_generates_sections_and_lifecycle` |
| RN-ACA-006 (escopo do professor) | `apps/curriculum/class_services.py::assign_teacher`, `::teacher_sections`; `api/class_views.py::MySectionsView`; `interfaces.teacher_section_ids` | `apps/curriculum/tests/test_class_api.py::test_assignments_rules_and_teacher_scope` |
| RF-IAM-006/007 (RBAC e ABAC por unidade) | `apps/curriculum/api/class_views.py` (`scope_queryset`, `_require_unit`) | `apps/curriculum/tests/test_class_api.py::test_unit_scope` |
| Sala em uso não é excluída | `apps/curriculum/services.py::delete_room` → `class_services.room_in_use` | `apps/curriculum/tests/test_class_api.py::test_class_group_generates_sections_and_lifecycle` |

## 11. Comunicação (ciclo C3.1)

| Requisito | Implementação | Testes |
|---|---|---|
| RF-COM-001 (comunicado segmentado com confirmação de leitura) | `apps/communication/services.py::create_announcement`, `::resolve_audience`, `::publish_announcement`, `::mark_read`, `::acknowledge`, `::archive_announcement` | `apps/communication/tests/test_communication_api.py::test_publish_segments_by_role_and_unit_and_sends_email`, `::test_class_group_audience_reaches_only_allocated_teachers` |
| RF-COM-002 (e-mail; push no C3.2) | `services._queue_emails` (modelo `announcement.published`), `tasks.py::send_batch`, `email.py::DjangoEmailProvider` (SES por SMTP) | `::test_templates_drive_the_email`, `::test_email_batch_skips_inactive_members_and_retries_failures` |
| RF-COM-003 (preferências) | `services.py::preferences`, `::set_preference`, `::disabled_users` | `::test_email_preference_is_respected` |
| RF-IAM-006/007 (RBAC e ABAC por unidade) | `apps/communication/api/views.py` (`_scoped`, `_require_targets`) | `::test_unit_scope_and_validation` |
| RF-PLT-004 (módulo contratado) | `ModuleEnabled` com `required_module = "communication"` | `::test_module_must_be_enabled` |

## 12. Portal PWA e Web Push (ciclo C3.2)

| Requisito | Implementação | Testes |
|---|---|---|
| RF-POR-001 / HU-POR-001 (somente filhos vinculados; 404 para outro aluno) | `apps/people/interfaces.py::portal_students`; `apps/portal/api/views.py` | `apps/portal/tests/test_portal_api.py::test_guardian_sees_only_linked_children`, `::test_adult_student_sees_self` |
| RN-CAD-005 (acesso restrito) | `portal_students` exclui `access_restricted` e vínculos fora da vigência | `::test_guardian_sees_only_linked_children` |
| RF-POR-001 (seletor de instituição) | `identity.active_tenant_ids`, `platform.primary_domains`; `InstitutionSwitcher` | `::test_guardian_sees_only_linked_children`; `frontend/.../portal.test.tsx` |
| RF-POR-004 (avisos no portal) | `/portal/avisos` (caixa de entrada da comunicação) | `frontend/src/components/__tests__/portal.test.tsx` |
| RF-COM-002 (push) | `apps/communication/webpush.py`, `services._queue_push`, `tasks.send_push_batch`, `public/sw.js` | `apps/communication/tests/test_webpush.py`; `test_communication_api.py::test_push_subscription_and_delivery`, `::test_push_failures_retry_and_respect_preference` |
| RNF-USA-02 / ADR-0019 (PWA, cache só do shell) | `src/app/manifest.ts`, `public/sw.js`, `components/portal/pwa.tsx` | `portal.test.tsx` (`pwa`) |
| RF-PLT-004 (módulo `portal`) | `PortalView.required_module`; `requireModule` no layout | `test_portal_api.py::test_portal_module_required` |

## 13. Importação de cadastros legados (ciclo C3.3)

| Requisito | Implementação | Testes |
|---|---|---|
| RF-IMP-001 (pessoas, alunos, responsáveis e vínculos por CSV/Excel com modelo) | `apps/imports/spreadsheet.py`; `people.interfaces.import_person`, `import_student`, `import_guardianship` | `test_imports_api.py::test_confirm_imports_ready_rows_and_tracks_origin`; `test_spreadsheet.py` |
| RF-IMP-002 / HU-IMP-001 (staging, prévia, rejeições, nada gravado antes da confirmação) | `apps/imports/validation.py`, `services.create_job`, `confirm`, `cancel` | `::test_staging_preview_and_report_without_writing`, `::test_rejections_export_template_and_cancel` |
| RF-IMP-004 (origem: sistema e identificador legado; reimportação idempotente) | `ExternalReference`; `services._reference` | `::test_confirm_imports_ready_rows_and_tracks_origin` |
| RN-CAD-001 (possível duplicidade) e RN-CAD-004 (menor com responsável legal) | `validation._student`, `validation._row` | `::test_staging_preview_and_report_without_writing` |
| Falha isolada por linha | `services.run_import` | `::test_row_failure_does_not_stop_the_batch` |
| RN-LGPD-001 (expurgo do staging) | `services.purge_expired`; tarefa `imports-purge-expired` | `::test_purge_expired` |
| RF-PLT-004 (módulo `imports`) e permissão | `ImportsView` | `::test_permission_and_module` |
| Telas T-180 e T-181 | `/app/importacao`, `/app/importacao/{id}`; `components/imports/imports.tsx` | `frontend/src/components/__tests__/imports.test.tsx` |

## 14. Matrícula (ciclo C4.1)

| Requisito | Implementação | Testes |
|---|---|---|
| RF-MAT-005 (matrícula em período, unidade e turma) | `apps/enrollment/services.create_enrollment`; `curriculum.interfaces.class_group_info` | `test_enrollment_api.py::test_fluxo_matricula_vagas_efetivacao_e_evento` |
| RN-MAT-001 (vagas; exceção com permissão e justificativa) | `services.seats_taken`, `lock_class_group`, `enrollment.capacity.override` | `::test_vaga_excedente_exige_permissao_e_justificativa` |
| RN-MAT-008 (uma matrícula vigente) | índice `enrollment_one_current_uniq` e checagem no service | `::test_fluxo_matricula_vagas_efetivacao_e_evento` |
| RF-MAT-012 (`EnrollmentConfirmed`) | `services.confirm_enrollment` (outbox) | `::test_fluxo_matricula_vagas_efetivacao_e_evento` |
| RN-CAD-003/004 (cadastro completo; responsável financeiro) | `people.interfaces.financial_guardian_options` | `::test_validacoes_do_cadastro` |
| Escopo por unidade e módulo `enrollment` | `EnrollmentView`, `scope_queryset` | `::test_escopo_por_unidade_e_modulo` |
| Telas | `/app/matriculas`, `/nova`, `/{id}`; `components/enrollment/*` | `frontend/src/components/__tests__/enrollment.test.tsx` |

## 15. Documentos e contrato da matrícula (ciclo C4.2)

| Requisito | Implementação | Testes (`apps/enrollment/tests/`) |
|---|---|---|
| RN-MAT-006 (documentos conferidos ou dispensados) | `requirements.situation`, `::ensure_met`, `::waive_document` | `test_contracts_api.py::test_documentos_exigidos_conferidos_ou_dispensados`, `::test_aluno_adulto_responde_por_si_uma_vez` |
| RF-MAT-006, HU-MAT-003 "Contrato assinado" | `contracts.receive_webhook`, `::_sync`, `::_finish` | `::test_assinatura_eletronica_pelo_webhook`, `::test_simulacao_recusa_e_efetivacao`, `::test_varredura_consulta_quando_o_aviso_se_perde` |
| HU-MAT-003 "Provedor indisponível" | `contracts._send`, `::_backoff`; painel de início | `::test_provedor_fora_do_ar_tenta_de_novo_e_avisa` |
| Contingência em papel (ADR-0018) | `contracts.sign_on_paper` | `::test_papel_exige_arquivo_e_cancelamentos` |
| Modelo versionado e PDF (ADR-0033) | `documents.publish_template`, `contract_text` | `::test_modelo_e_dados_obrigatorios`, `test_contract_text.py` |
| Escopo e permissões | `EnrollmentView`, `permissions.py` | `::test_escopo_e_permissoes` |
| Webhook acessível na borda | `infra/terraform/modules/alb` | `modules/environment/tests/plan.tftest.hcl` |
| Revisão da C4.1 (escopo do aluno, nova conferência ao efetivar, filtro inválido) | `api/views.py`, `services.confirm_enrollment` | `test_review_c41.py` |
| Telas | `/app/matriculas/{id}`, `/app/matriculas/configuracao` | `frontend/src/components/__tests__/enrollment-requirements.test.tsx` |

## 16. Pré-matrícula online e rematrícula (ciclo C4.3)

| Requisito | Implementação | Testes (`apps/enrollment/tests/`) |
|---|---|---|
| RF-MAT-004, HU-MAT-001 (envio com documentos e protocolo) | `pre_enrollments.py`, `api/online_views.py` | `test_pre_enrollment_api.py` |
| Conversão em matrícula sem alterar cadastro existente | `pre_enrollments.convert`, `people.interfaces.person_matches`, `adopt_document` | `::test_conversao_cria_cadastros_documentos_e_matricula`, `::test_cadastro_existente_exige_confirmacao_e_nao_e_alterado` |
| CPF mascarado sem `people.identity.view` | `online_views._pre_detail` | `::test_cpf_mascarado_sem_permissao_de_identidade` |
| RF-MAT-007, HU-MAT-004 (campanha e pedido no portal) | `re_enrollments.py` | `test_re_enrollment_api.py` |
| RN-MAT-003 (bloqueio por débito, efetivo desde a C6.2) | `core.ports.FinancialStandingPort`, `finance.payments.FinancialStanding`, `enrollment.block_re_enrollment_with_debt` | `test_re_enrollment_api.py` |
| Telas | `/pre-matricula`, `/app/matriculas/pre-matriculas`, `/app/matriculas/rematricula`, `/portal/rematricula` | `frontend/src/components/__tests__/enrollment-online.test.tsx` |

## 17. Movimentações da matrícula (ciclo C4.4)

| Requisito | Implementação | Testes (`apps/enrollment/tests/test_movements_api.py`) |
|---|---|---|
| RF-MAT-009 (transferência interna) | `movements.register`, `transfer_options` | `::test_transferencia_interna_troca_turma_e_disciplinas`, `::test_transferencia_entre_unidades_leva_o_vinculo_principal`, `::test_transferencia_respeita_vagas_serie_e_escopo` |
| RF-MAT-009 (transferência externa e documento) | `movements.transfer_statement` | `::test_transferencia_externa_emite_declaracao_e_guarda_contrato` |
| RF-MAT-010 (trancamento e reingresso) | `movements.register` | `::test_trancar_mantem_a_vaga_e_reingressar` |
| HU-MAT-005 "Cancelamento" com data futura | `movements.apply_due`, `tasks.apply_movements_all_tenants` | `::test_cancelamento_agendado_aplica_na_data`, `::test_falha_em_uma_movimentacao_nao_impede_as_demais` |
| RN-MAT-005 (evento com data de efetivação) | `EnrollmentTransferred`, `EnrollmentLocked`, `EnrollmentResumed`, `EnrollmentCancelled`; política de parcelas no plano de pagamento (§21) | os testes acima |
| Telas (T-125) | `/app/matriculas/movimentacoes`, `/app/matriculas/{id}` | `frontend/src/components/__tests__/enrollment-movements.test.tsx` |

## 18. Diário e frequência (ciclo C5.1)

| Requisito | Implementação | Testes (`apps/academic/tests/test_diary_api.py`) |
|---|---|---|
| RF-ACA-001, HU-ACA-001 (aula e chamada) | `diary.create_lesson`, `diary.take_attendance` | `::test_chamada_com_todos_presentes_por_padrao`, `::test_mudar_a_carga_ajusta_as_faltas_e_data_fica_travada` |
| RN-ACA-006 (escopo do professor, prazo e exceção) | `diary._authorize` | `::test_professor_so_alcanca_as_proprias_turmas`, `::test_datas_prazo_e_calendario`, `::test_direcao_corrige_com_justificativa_e_secretaria_so_consulta` |
| Aluno na turma conforme a movimentação (ADR-0035) | `enrollment.interfaces.section_members` | `::test_aluno_transferido_nao_aparece_depois_da_saida` |
| RF-ACA-018, RN-ACA-009, HU-ACA-006 (alerta) | `frequency.raise_alerts`, `communication/handlers.py` | `::test_alerta_de_faltas_avisa_familia_e_direcao_uma_vez` |
| Telas (T-301, T-302, T-303, T-140 parcial, T-404 parcial) | `/app/professor`, `/app/academico`, `/portal/academico` | `frontend/src/components/__tests__/academic.test.tsx` |

## 19. Avaliação, notas e fechamento (ciclo C5.2)

| Requisito | Implementação | Testes (`apps/academic/tests/`) |
|---|---|---|
| RF-ACA-003, HU-ACA-002 (sistema por matriz e série) | `schemes.save_scheme`, `schemes.schemes_for` | `test_grading_api.py::test_sistema_por_serie_conflito_e_simulador` |
| RN-ACA-003 (fórmulas e arredondamento) | `calc.py` | `test_calc.py::test_media_da_etapa`, `::test_media_ponderada_do_ano`, `::test_arredondamento` |
| RF-ACA-004 (parecer) e conceitos | `grading._save_records` | `test_grading_api.py::test_parecer_e_conceito` |
| RF-ACA-005, HU-ACA-003 (notas e médias) | `grading.save_grades`, `grading.sheets` | `test_grading_api.py::test_lancar_fechar_reabrir_e_avisar` |
| RF-ACA-006, RN-ACA-005 (recuperação da etapa) | `calc.with_recovery` | `test_calc.py::test_recuperacao` |
| RF-ACA-002, RN-ACA-007 (fechamento, reabertura e aviso) | `grading.close_stage`, `reopen_stage`; `communication/handlers.py` | `test_grading_api.py::test_lancar_fechar_reabrir_e_avisar` |
| RN-ACA-006 (prazo da etapa) e acompanhamento | `diary.authorize_stage`, `grading_views.ClosingListView` | `test_grading_api.py::test_prazo_vencido_e_acompanhamento` |
| Telas (T-140, T-171, T-304, T-305) | `/app/professor/turmas/{id}/notas`, `/app/academico/fechamento`, `/app/academico/avaliacao` | `frontend/src/components/__tests__/grades.test.tsx` |

## 20. Resultado final, conselho, boletim e histórico (ciclo C5.3)

| Requisito | Implementação | Testes (`apps/academic/tests/test_results_api.py`) |
|---|---|---|
| RF-ACA-006 (recuperação final) | `results.save_exams`, `calc.py` | `test_calc.py::test_recuperacao_final`, `::test_recuperacao_final_muda_ate_a_primeira_apuracao` |
| RF-ACA-007, HU-ACA-004 (apurar, publicar e reabrir) | `results.compute`, `publish_result`, `reopen_result` | `::test_apurar_recuperar_deliberar_e_publicar`, `::test_pendencias_e_acompanhamento` |
| RN-ACA-001 (frequência mínima) | `results.compute` | `::test_frequencia_minima_nao_arredonda` |
| RF-ACA-008, RN-ACA-004 (conselho e ata) | `council.save_council` | `::test_apurar_recuperar_deliberar_e_publicar`, `::test_quem_entrou_depois_infantil_e_conselho_por_frequencia` |
| RF-ACA-009, RF-POR-002, HU-ACA-005 (boletim) | `report_cards.py`, `pdf.py` | `::test_boletim_no_portal_e_na_secretaria`, `::test_boletim_avisado_quando_a_ultima_disciplina_fecha` |
| RF-ACA-010 (histórico escolar) | `transcripts.py` | `::test_historico_escolar` |
| Reprovado repete a série na rematrícula | `enrollment/re_enrollments.py`, `core.ports.AcademicOutcomePort` | `apps/enrollment/tests/` `::test_reprovado_repete_a_serie` |
| Telas (T-141, T-142, T-403) | `/app/academico/resultados`, `/app/academico/historico/{aluno}`, `/portal/academico` | `frontend/src/components/__tests__/results.test.tsx` |

## 21. Planos de pagamento e parcelas (ciclo C6.1)

| Requisito | Implementação | Testes (`apps/finance/tests/test_finance_api.py`) |
|---|---|---|
| RF-FIN-001, RN-FIN-001, HU-FIN-001 (planos) | `plans.save_plan`, `delete_plan` | `::test_plano_criar_simular_editar_e_excluir`, `::test_plano_invalido`, `::test_banco_garante_um_plano_ativo_por_serie` |
| RN-FIN-008 (divisão com resto) | `calc.split` | `test_calc.py::test_divisao_leva_a_diferenca_para_a_ultima`, `::test_soma_das_parcelas_e_sempre_o_total` |
| RF-FIN-002, RN-FIN-002 (geração idempotente) | `handlers.generate_installments`, `installments.generate` | `::test_matricula_efetivada_gera_as_parcelas_uma_vez`, `::test_sem_plano_fica_pendente_e_gera_depois`, `::test_modulo_desligado_nao_gera` |
| RF-FIN-014, RN-MAT-005 (ajuste nas movimentações) | `calc.after_moves`, `installments.sync` | `test_calc.py::test_saida_conforme_a_politica`, `::test_trancamento_e_retorno`; `::test_cancelamento_da_matricula_cancela_as_seguintes`, `::test_trancamento_proporcional`, `::test_transferencia_interna_leva_a_conta` |
| Consulta, vencimento, cancelamento e escopo | `api/views.py`, `installments.change_due_date`, `cancel` | `::test_lista_filtros_totais_e_vencimento`, `::test_permissoes_e_escopo` |
| Telas (T-150, T-152) | `/app/financeiro`, `/app/financeiro/planos`, `/app/financeiro/pendentes` | `frontend/src/components/__tests__/finance.test.tsx` |

## 22. Descontos, encargos e baixa manual (ciclo C6.2)

| Requisito | Implementação | Testes (`apps/finance/tests/test_payments_api.py`) |
|---|---|---|
| RF-MAT-011, HU-MAT-006 (alçada) | `discounts.grant_discount`, `decide` | `::test_desconto_dentro_da_alcada_vale_na_hora`, `::test_desconto_acima_da_alcada_espera_a_direcao`, `::test_quem_pede_nao_aprova` |
| RF-FIN-003, RN-FIN-003 (acumulação) | `calc.combined_pct`, `discounts.total_with` | `test_calc.py::test_acumulacao_dos_descontos`; `::test_regra_do_maior_nao_esconde_desconto_acima_do_limite`, `::test_bolsa_integral_isenta`, `::test_desconto_antes_da_efetivacao_e_validacoes` |
| RF-FIN-006, RN-FIN-004, RN-FIN-005, HU-FIN-004 (encargos e pontualidade) | `calc.quote` | `test_calc.py::test_encargos_e_pontualidade` |
| RF-FIN-005 (parte manual), RN-FIN-007 (baixa e estorno) | `payments.receive`, `reverse` | `::test_baixa_em_dia_em_atraso_e_estorno`, `::test_parcela_paga_vai_para_revisao_se_o_aluno_sai` |
| RN-MAT-003 (débito) | `payments.FinancialStanding` | `::test_situacao_financeira_do_aluno` |
| Permissões e escopo | `api/views.py` | `::test_permissoes_de_pagamento_e_desconto` |
| Telas (T-152, T-153, T-154) | `/app/financeiro`, `/app/financeiro/descontos`, `/app/matriculas/{id}` | `frontend/src/components/__tests__/finance-payments.test.tsx` |

## 23. Gateway, baixa automática e portal (ciclo C6.3)

| Requisito | Implementação | Testes (`apps/finance/tests/test_charges_api.py`) |
|---|---|---|
| RF-FIN-004, HU-FIN-002 (emissão) | `charges.issue_upcoming`, `request_charge`, `settlement.process` | `::test_emissao_automatica_com_antecedencia`, `::test_vencida_sem_cobranca_ganha_pix_do_dia`, `::test_recusa_e_pagador_sem_cpf`, `::test_gateway_fora_do_ar` |
| RN-FIN-010 (a cobrança acompanha a parcela) | `charges.follow` | `::test_parcela_muda_e_a_cobranca_acompanha` |
| RF-FIN-005, RN-FIN-006, HU-FIN-003 (baixa única) | `settlement.receive_webhook`, `_settle` | `::test_webhook_da_baixa_uma_vez`, `::test_aviso_perdido_e_coberto_pela_varredura`, `::test_pagou_duas_vezes` |
| Conferência | `settlement.match`, `resolve` | `::test_valor_divergente_vai_para_conferencia`, `::test_valor_menor_nao_vira_baixa_parcial`, `::test_devolvido_no_gateway_estorna`; `test_gateway.py::test_valor_devido` |
| Adaptador Asaas | `adapters/asaas.py` | `test_gateway.py` (respostas simuladas) |
| RF-POR-003, HU-POR-002 (portal) | `api/charge_views.py` | `::test_portal_de_quem_paga`, `::test_portal_de_quem_nao_paga`, `::test_portal_mostra_falha_e_conferencia` |
| Telas (T-150, T-155, T-156, T-410, T-411) | `/app/financeiro/cobrancas`, `/app/financeiro/gateway`, `/portal/financeiro` | `frontend/src/components/__tests__/finance-charges.test.tsx` |

## 24. Calendário de provas

| Requisito | Implementação | Testes (`apps/academic/tests/test_exams_api.py`) |
|---|---|---|
| RF-ACA-019, HU-ACA-007 (marcar, alterar e publicar) | `exams.create_exams`, `update_exam`, `publish_exams` | `::test_secretaria_monta_publica_e_altera`, `::test_data_precisa_ser_letiva_e_o_lote_e_atomico` |
| Permissões e escopo | `api/exam_views.py` | `::test_quem_ve_e_quem_altera`, `::test_supervisao_marca_provas_e_nao_configura_o_calendario` |
| Aviso à família (RF-COM-002) | `exams.ExamCalendarChanged`, `communication/handlers.py::exam_calendar_changed` | `::test_familia_e_avisada_ao_publicar_alterar_e_retirar`, `::test_quem_nao_recebe_aviso_de_prova` |
| RF-POR-002, RN-CAD-005 (portal) | `exams.student_exams` | `::test_responsavel_ve_so_as_provas_publicadas_do_aluno`, `::test_vinculo_restrito_nao_ve_provas` |
| Telas (T-170, T-401, T-404) | `/app/calendario`, `/portal`, `/portal/academico` | `frontend/src/components/__tests__/exams.test.tsx`, `month-calendar.test.tsx` |

## 25. Privacidade (ciclo C7.1)

| Requisito | Implementação | Testes (`apps/privacy/tests/`) |
|---|---|---|
| RN-LGPD-002 (quem pede pelo menor) | `people.interfaces.titulars_for_user`; `privacy.services._titular` | `test_privacy_api.py::test_quem_pode_pedir_e_vinculo_que_muda` |
| RN-LGPD-003 (consentimento versionado e revogável) | `services.publish_term`, `grant_consent`, `revoke_from_portal`, `revoke_by_school` | `::test_consentimentos_por_versao_e_revogacao` |
| RN-LGPD-004 (eliminação com guarda) | `core.personal_data.erase`; `personal_data.py` de cada módulo | `::test_eliminacao_completa_e_fim_do_acesso`, `::test_eliminacao_impedida_e_guarda_da_identificacao` |
| RN-LGPD-006 (exportação com permissão e auditoria) | `services._file`; ação `export` | `::test_pedido_de_acesso_do_protocolo_ao_relatorio` |
| RN-LGPD-007 (prazo, protocolo e trilha) | `services._open`, `DataSubjectRequestEvent` | `::test_pedido_de_acesso_do_protocolo_ao_relatorio`, `::test_historico_nao_muda` |
| Arquivos por tempo limitado | `services.close_expired`; tarefa `privacy-close-expired` | `::test_arquivos_vencidos_somem_do_armazenamento` |
| Permissão em todas as unidades | `PrivacyView.check_permissions` | `::test_permissoes_e_escopo` |
| Telas T-190 e T-430 | `components/privacy/*`, `lib/privacy.ts` | `frontend/src/components/__tests__/privacy.test.tsx` |

## 26. Relatórios operacionais (ciclo C7.2)

| Requisito | Implementação | Testes |
|---|---|---|
| RF-BI-002 (lista de alunos) | `enrollment/api/report_views.py` | `apps/enrollment/tests/test_reports_api.py` |
| RF-BI-002 (frequência e atas de notas) | `academic/reports.py`, `academic/api/report_views.py` | `apps/academic/tests/test_reports_api.py` |
| RF-BI-002 (inadimplência e parcelas) | `finance/api/report_views.py` | `apps/finance/tests/test_reports_api.py` |
| RN-LGPD-006 (permissão específica e auditoria) | `audit/exports.py`, `access.interfaces.common_units` | `::test_lista_de_alunos_e_auditoria`, `::test_inadimplentes`, `::test_exporta_so_onde_consulta` |
| RNF-DES-05 (limite do que sai na requisição) | `core/tabular.py::ensure_exportable` | `apps/core/tests/test_tabular.py`, `::test_limite_de_linhas` |
| Telas (T-195, T-142, T-150, T-151) | `/app/relatorios`, `components/reports/*`, `lib/reports.ts` | `frontend/src/components/__tests__/reports.test.tsx` |

## 27. Meus dados no portal (ciclo C8.1)

| Requisito | Implementação | Testes (`apps/people/tests/test_my_data_api.py`) |
|---|---|---|
| RF-POR-006 (quem altera) | `people.interfaces.titulars_for_user`; `self_service.titular` | `::test_quem_altera_os_dados_de_quem` |
| RF-POR-006 (alteração direta) | `self_service.save_contacts`, `save_address`, `save_emergency_contacts` | `::test_contatos_mudam_na_hora_com_auditoria`, `::test_endereco_da_familia_de_uma_vez`, `::test_contato_de_emergencia_e_cep` |
| HU-POR-003 (campo crítico pendente) | `request_change`, `approve_change` | `::test_campo_critico_espera_a_secretaria` |
| Recusa e desistência | `reject_change`, `cancel_change` | `::test_recusa_com_motivo_e_cancelamento` |
| RN-CAD-001 (CPF único, sem expor o cadastro) | `approve_change` → `services.update_person` | `::test_cpf_de_outra_pessoa_so_aparece_para_a_secretaria` |
| RN-CAD-005, RN-LGPD-007 (guarda que mudou; relatório do titular) | `requester_is_entitled`; `personal_data.py` | `::test_guarda_que_mudou_e_dados_do_titular` |
| Telas (T-114, T-406) | `/app/pessoas/alteracoes`, `/portal/dados` | `frontend/src/components/__tests__/my-data.test.tsx` |

## 28. Plano na rematrícula e resumo acadêmico (ciclo C8.2)

| Requisito | Implementação | Testes |
|---|---|---|
| RF-POR-005 (planos oferecidos e escolha) | `finance/offers.py::PaymentPlans`, `re_enrollments._chosen_plan` | `test_re_enrollment_api.py::test_familia_escolhe_o_plano_e_ele_gera_as_parcelas`, `::test_sem_financeiro_ou_sem_plano_o_pedido_segue_sem_escolha` |
| RF-POR-005 (condições que mudaram) | `PlanOffer.version`, `PaymentPlanPort.lock` | `::test_condicoes_que_mudaram_nao_sao_aceitas` |
| RN-FIN-001 (plano escolhido trava) | `plans.used_plans`, `enrollment.interfaces.chosen_plans` | `::test_familia_escolhe_o_plano_e_ele_gera_as_parcelas`, `::test_contrato_cita_e_fixa_o_plano` |
| ADR-0047 (um principal por série) | `payment_plan_one_active_uniq`, `plans.plan_for` | `::test_sem_escolha_vale_o_plano_principal`, `test_finance_api.py::test_plano_criar_simular_editar_e_excluir` |
| RF-MAT-006 (plano no contrato) | `contract_text.plan_values`, `contracts._fixed_plan` | `::test_contrato_cita_e_fixa_o_plano`, `test_contract_text.py::test_campos_do_plano` |
| RF-POR-002 (resumo no Início) | `report_cards.latest_grade`, `PortalAcademicSummaryView` | `test_results_api.py::test_resumo_no_inicio_do_portal` |
| Telas (T-152, T-401, T-422) | `plan-form.tsx`, `portal-summary.tsx`, `plan-choice.tsx` | `finance.test.tsx`, `academic.test.tsx`, `enrollment-online.test.tsx` |

## 29. Desempenho com volume (ciclo C9.1)

| Requisito | Implementação | Testes |
|---|---|---|
| RNF-DES-03 (páginas em listas que crescem com os alunos) | `core/api/pagination.py::paged`, `MappedQuery`; `lib/server/params.ts` | `test_people_api.py::test_lists_reach_every_row_with_constant_queries`, `test_enrollment_api.py::test_lista_completa_e_resumo_do_painel` |
| RNF-DES-01 (consultas não crescem com as linhas) | `people.selectors.with_roles`, `frequency.lesson_summaries`, `results.pending_by_group` | `test_diary_api.py::test_volume_nao_muda_as_consultas_e_painel_conta_aulas` e os dois acima |
| RNF-DES-01 (medição com piloto × 3) | `perf/seed.py`, `perf/measure.py` | Resultado em [desempenho.md](../arquitetura/desempenho.md) |
| Painel com contagens do servidor | `academic/overview.py`, `EnrollmentSummaryView`; `lib/dashboard.ts` | `::test_lista_completa_e_resumo_do_painel`, `test_grading_api.py::test_prazo_vencido_e_acompanhamento`, `test_results_api.py::test_apurar_recuperar_deliberar_e_publicar`; `home-dashboard.test.tsx` |

## 30. Gráficos do Início e busca geral

| Requisito | Implementação | Testes |
|---|---|---|
| Gráficos acadêmicos (antecipa parte do RF-BI-001) | `academic/overview.py::charts`; `components/dashboard/charts.tsx` | `test_diary_api.py::test_graficos_do_painel`; `charts.test.tsx` |
| Previsto e recebido por mês (antecipa parte do RF-BI-001) | `finance/delinquency.py::monthly` | `test_dunning_api.py::test_previsto_e_recebido_por_mes`; `charts.test.tsx` |
| Busca geral (arquitetura de informação §5) | `people/api/search.py`; `global-search.tsx` | `test_search_api.py`; `global-search.test.tsx` |
| Sino que abre o painel de notificações | `notification-bell.tsx` | `global-search.test.tsx` |

## 31. Segurança e testes de ponta a ponta (ciclo C9.3)

| Requisito | Implementação | Testes |
|---|---|---|
| RNF-SEG-03 (ASVS nível 2) | [Verificação ASVS](../seguranca/verificacao-asvs.md), [modelo de ameaças](../seguranca/modelo-de-ameacas.md) | `config/tests/test_security_sweep.py`, `e2e/seguranca.spec.ts` |
| RNF-SEG-04 (toda rota recusa sessão de outra escola) | `identity/authentication.py` | `test_security_sweep.py::test_sessao_de_uma_escola_nao_vale_em_outra` |
| HU-CAD-004 (professor só vê adaptações dos seus alunos) | `people/api/views.py::_require_own_student` | `test_diary_api.py::test_professor_so_ve_adaptacoes_dos_seus_alunos` |
| RN-IAM-004 (a saída encerra a sessão) | `identity/tokens.py::end_session` | `test_auth_flow.py::test_logout_ends_every_token_of_that_session_only` |
| RNF-SEG-01 (HSTS no site) | `frontend/next.config.ts` | `e2e/seguranca.spec.ts` |
| Fluxos críticos na tela | `frontend/e2e`, `backend/perf/e2e.py` (ADR-0049) | `matricula-e-financeiro`, `professor`, `familia` |
| RNF-USA-01 e 02 (contraste e celular em navegador real) | `ui/scroll-region.tsx`, nomes dos botões | `e2e/aparencia.spec.ts` |

## 32. Produção, migração do legado e treinamento (ciclo C9.4)

| Item | Implementação | Evidência |
|---|---|---|
| RF-IMP-006 (matrícula ativa, sem contrato nem parcelas, visível na rematrícula) | `imports/enrollments.py`; `enrollment.services.import_current_enrollment`; `finance/installments.py` | `test_migration.py::test_matricula_importada_entra_ativa_sem_parcelas_e_chega_a_rematricula` |
| RF-IMP-006 (vaga, período e cadastro incompleto) | `imports/enrollments.py` | `::test_rejeita_turma_lotada_periodo_e_cadastro_incompleto` |
| Só o Administrador importa matrículas | `imports/permissions.py`, `api/views.py` | `::test_so_o_administrador_importa_matriculas` |
| RF-IMP-007 (totais e rejeições explicadas) | `imports/reconciliation.py`, comando `migration_report` | `::test_conferencia_so_fecha_com_totais_iguais_e_rejeicoes_explicadas` |
| RF-COM-002 em produção (DT-18) | `communication/ses.py`; módulo Terraform `email` | `communication/tests/test_ses.py`; envio real pendente da AWS |
| RNF-DIS-04, DT-14 (deploy e volta) | `ops/deploy.py`, `.github/workflows/deploy.yml` | `ops/tests/test_deploy.py`, contra ECS simulado; execução real pendente da AWS |
| RNF-DIS-03 em produção (35 dias e segunda conta) | `envs/prod`, `backup-account`, módulo `kms` | `modules/environment/tests/plan.tftest.hcl`; restauração real pendente da AWS |
| Treinamento por perfil | `material-cliente/4-treinamento` | Planilhas de treino importadas na escola fictícia |

## 33. Preparo do go/no-go (2026-12-27)

| Requisito | Implementação | Evidência |
|---|---|---|
| RNF-SEG-03 (teste de intrusão) | `perf/intrusion.py`; `core/middleware.py::RequestHardeningMiddleware` | [Teste interno](../seguranca/pentest-interno.md); `test_foundation_unit.py`, `test_audit_api.py::test_filtro_invalido_e_recusado`. Pentest independente pendente |
| RNF-DES-02 (carga simultânea) | `perf/load.py` | [Ensaio local](../arquitetura/teste-de-carga.md); staging pendente |
| RNF-DIS-02 (RPO e RTO) | `ops/pitr_drill.py` | [Ensaio local](../operacao/backup-e-restauracao.md#perda-e-tempo-de-recuperacao); RDS pendente |
| AV-01 (contrato de tratamento de dados) | — | [Minuta](../seguranca/contrato-de-tratamento-de-dados.md), sem revisão jurídica |
| Aceite do piloto | — | [Roteiro e termo](../operacao/aceite-do-piloto.md), sem escola definida |

## 34. Logotipo e telas de acesso (2026-12-27)

| Requisito | Implementação | Testes |
|---|---|---|
| HU-PLT-004 (logotipo) | `institution/branding.py`, `LogoView`; `theme/logo-field.tsx`, `theme/school-logo.tsx` | `test_institution_api.py::test_logotipo_e_publico_e_so_o_administrador_troca`; `brand-menu.test.tsx` |
| T-001 a T-005 (visual) | `auth/auth-card.tsx`, `auth/tile-wall.tsx` | `auth-flow.test.tsx`; `e2e/aparencia.spec.ts` |

## 35. Contas a pagar e fluxo de caixa (ciclo C10.1)

| Requisito | Implementação | Testes (`apps/finance/tests/test_payables_api.py`) |
|---|---|---|
| RF-FIN-010 (lançar, repetir e parcelar) | `payables.create`, `update`, `cancel` | `::test_repetir_e_cancelar_as_seguintes`, `::test_lancamento_invalido`, `::test_lista_filtros_e_totais` |
| Alçada pelo total do lançamento (ADR-0052) | `payables.create`, `update`, `decide` | `::test_alcada_soma_o_lancamento_inteiro`, `::test_mudar_o_valor_refaz_a_aprovacao`, `::test_quem_pede_nao_decide`, `::test_decisao_nao_alcanca_outra_unidade` |
| Nota lançada em dobro | `payables._check_duplicate` | `::test_documento_repetido_pede_confirmacao` |
| RN-FIN-007 (pagamento e estorno) | `payables.pay`, `reverse` | `::test_conta_dentro_do_limite_paga_e_estorna`, `::test_banco_recusa_valor_e_sinal_invalidos` |
| Fornecedores e categorias | `payables.save_supplier`, `save_category` | `::test_fornecedor_e_categoria`, `::test_cadastro_simultaneo_vira_erro_de_validacao` |
| RF-FIN-010 (fluxo de caixa) | `cashflow.flow` | `::test_fluxo_de_caixa` |
| RF-BI-002, RN-LGPD-006 (exportação) | `api/payable_views.py::PayableReportView` | `::test_exportacao` |
| Permissões e escopo | `api/payable_views.py` | `::test_permissoes_e_escopo`; `config/tests/test_security_sweep.py` |
| Telas | `/app/financeiro/contas-a-pagar`, `/app/financeiro/fluxo-de-caixa`, `/app` | `frontend/src/components/__tests__/finance-payables.test.tsx`; `e2e/aparencia.spec.ts` |

Conciliação bancária, centros de custo, orçamento e DRE seguem na R2.

## 36. Ocorrências (ciclo C10.2)

| Requisito | Implementação | Testes (`apps/pedagogical/tests/test_occurrences_api.py`) |
|---|---|---|
| RF-EAD-002 (registro, análise e ciência) | `services.register`, `publish_occurrence`, `acknowledge_portal` | `::test_do_registro_do_professor_a_ciencia_da_mae` |
| Tipificação | `services.save_type` | `::test_tipos` |
| Medidas e suspensão | `services.publish_occurrence` | `::test_validacoes_do_registro_e_da_medida` |
| Arquivar e cancelar (ADR-0054) | `services.dismiss`, `cancel` | `::test_arquivar_e_cancelar` |
| Ciência presencial, prazo e pendências | `services.acknowledge_in_person`, `awaiting`, `late_since` | `::test_ciencia_presencial_prazo_e_filtros` |
| Escopo do professor e da unidade | `services.student_places`; `api/views.py` | `::test_professor_so_registra_dos_seus_alunos_e_ve_os_proprios`, `::test_direcao_de_outra_unidade_nao_alcanca`, `::test_vale_a_unidade_da_matricula_e_nao_a_do_cadastro`; `config/tests/test_security_sweep.py` |
| RF-POR-009 (ocorrências), RN-CAD-005 | `PortalOccurrencesView`, `PortalAcknowledgeView` | `::test_portal_so_para_quem_responde_pelo_aluno` |
| Avisos sem conteúdo | `communication/handlers.py` | `::test_avisos_nao_levam_o_teor` |
| RN-LGPD-004 e 007 | `pedagogical/personal_data.py` | `::test_relatorio_e_eliminacao_dos_dados` |
| Telas | `/app/ocorrencias`, `/app/professor/ocorrencias`, `/portal/ocorrencias`, `/app` | `frontend/src/components/__tests__/occurrences.test.tsx`; `e2e/aparencia.spec.ts` |

Autorizações e agendamento de reuniões (RF-POR-009) seguem na R2.

## 37. Documentos pendentes (ciclo C10.3)

Sem requisito próprio: amplia a conferência do RF-MAT-006.

| Item | Implementação | Testes (`apps/enrollment/tests/test_pending_documents_api.py`) |
|---|---|---|
| Situação de hoje nas matrículas pendentes e ativas (ADR-0055) | `pending_documents.py` | `::test_lista_pendentes_e_ativas_com_a_situacao_de_hoje` |
| Filtros, páginas e totais | `api/pending_views.py` | `::test_filtros_mantem_os_totais_e_recusam_opcao_invalida`, `::test_documento_em_duas_matriculas_conta_uma_vez` |
| RN-MAT-006 (dispensa e parâmetro) | `pending_documents.py` | `::test_dispensa_encerramento_e_parametro` |
| Escopo da unidade e permissão | `api/pending_views.py` | `::test_escopo_por_unidade_e_permissao`; `config/tests/test_security_sweep.py` |
| Desempenho | consultas em lote | `::test_consultas_nao_crescem_com_a_lista` |
| Telas | `/app/matriculas/documentos`, `/app` | `frontend/src/components/__tests__/pending-documents.test.tsx`; `e2e/aparencia.spec.ts` |

## 38. Quadro de horários (ciclo C10.4)

| Requisito | Implementação | Testes (`apps/scheduling/tests/test_timetable_api.py`) |
|---|---|---|
| RF-ACA-012 (quadro por turma, com versões) | `services.py` | `::test_monta_publica_e_troca_de_versao`, `::test_validacoes_da_aula_e_da_vigencia` |
| RF-ACA-012 (horários de aula) | `services.py::create_bell_schedule`, `::update_bell_schedule` | `::test_conjunto_de_horarios` |
| RN-ACA-011 (professor) | `board.py::find_conflicts` | `::test_professor_nao_da_duas_aulas_ao_mesmo_tempo` |
| RN-ACA-011 (sala e turma dividida) | `board.py::find_conflicts` | `::test_sala_nao_recebe_duas_turmas_e_turma_dividida` |
| RF-IAM-006/007 (perfil e unidade) | `api/views.py` | `::test_escopo_da_unidade_e_do_perfil`; `config/tests/test_security_sweep.py` |
| RN-CAD-005 e RN-ACA-006 (portal e professor) | `api/views.py::PortalWeekView`, `::MyWeekView` | `::test_horario_do_professor_do_aluno_e_da_sala` |
| Desempenho | consultas em lote | `::test_quadro_futuro_mostra_a_data_e_consultas_nao_crescem` |
| Telas | `/app/academico/horarios`, `/app/professor/horario`, `/portal/academico` | `frontend/src/components/__tests__/timetable.test.tsx`; `e2e/aparencia.spec.ts` |

## 39. Almoxarifado (ciclo C10.5)

| Requisito | Implementação | Testes (`apps/supplies/tests/test_stock_api.py`) |
|---|---|---|
| RF-SUP-001 (itens e locais) | `services.py::save_item`, `::save_location` | `::test_cadastro_de_itens_e_locais` |
| RF-SUP-001 (entradas, saídas, transferência e contagem) | `services.py::move` | `::test_entrada_saida_transferencia_e_contagem` |
| RF-SUP-001 (estoque mínimo) | `services.py::set_minimum` | `::test_minimo_filtros_e_totais` |
| RF-SUP-001 (requisições) | `services.py::create_request`, `::deliver`, `::reject`, `::cancel` | `::test_requisicao_entrega_parcial`, `::test_requisicao_recusada_cancelada_e_alheia` |
| ADR-0057 (saldo nunca negativo) | trava dos saldos e restrição do banco | `::test_saidas_simultaneas_nao_deixam_saldo_negativo` |
| RF-IAM-006/007 (perfil, unidade e módulo) | `api/views.py` | `::test_alcance_da_unidade_do_perfil_e_do_modulo`; `config/tests/test_security_sweep.py` |
| Desempenho | consultas em lote e índices | `::test_consultas_nao_crescem_com_a_lista` |
| Telas | `/app/almoxarifado`, `/app/professor/material` | `frontend/src/components/__tests__/supplies.test.tsx`; `e2e/aparencia.spec.ts` |
