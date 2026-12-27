<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `finance`

Schema: **tenant** · App: `apps.finance`

## `finance_charge` — Charge

Cobranças emitidas no gateway de pagamento

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `installment` | `installment_id` | FK → finance.Installment | não | não | — | Pessoal | não | Parcela |
| `provider` | `provider` | CharField(60) | não | não | — | Pessoal | não | Adaptador do gateway |
| `external_id` | `external_id` | CharField(100) | não | não | — | Pessoal | não | Identificador da cobrança no gateway |
| `status` | `status` | CharField(10) | não | não | `Charge.Status.QUEUED` | Pessoal | não | Situação |
| `amount` | `amount` | DecimalField | não | não | — | Pessoal | não | Valor enviado, até o vencimento |
| `due_date` | `due_date` | DateField | não | não | — | Pessoal | não | Vencimento enviado |
| `late_fee_pct` | `late_fee_pct` | DecimalField | não | não | — | Pessoal | não | Multa enviada, em percentual |
| `late_interest_pct` | `late_interest_pct` | DecimalField | não | não | — | Pessoal | não | Juros por mês enviados |
| `punctuality_pct` | `punctuality_pct` | DecimalField | não | não | — | Pessoal | não | Pontualidade enviada |
| `is_day_only` | `is_day_only` | BooleanField | não | não | `False` | Pessoal | não | PIX de parcela vencida, com os encargos do dia; vale só na data de vencimento |
| `pix_payload` | `pix_payload` | TextField | não | não | — | Pessoal | não | PIX copia e cola |
| `digitable_line` | `digitable_line` | CharField(80) | não | não | — | Pessoal | não | Linha digitável do boleto |
| `bank_slip_url` | `bank_slip_url` | CharField(500) | não | não | — | Pessoal | não | PDF do boleto no gateway |
| `issued_at` | `issued_at` | DateTimeField | sim | não | — | Pessoal | não | Data da emissão no gateway |
| `received_on` | `received_on` | DateField | sim | não | — | Pessoal | não | Data do pagamento informada pelo gateway |
| `received_amount` | `received_amount` | DecimalField | sim | não | — | Pessoal | não | Valor pago informado pelo gateway |
| `received_method` | `received_method` | CharField(10) | não | não | — | Pessoal | não | Forma de pagamento usada |
| `review_reason` | `review_reason` | CharField(10) | não | não | — | Pessoal | não | Por que precisa de conferência |
| `resolution` | `resolution` | CharField(1000) | não | não | — | Pessoal | não | Justificativa da conferência |
| `attempts` | `attempts` | PositiveSmallIntegerField | não | não | `0` | Pessoal | não | Tentativas seguidas com falha |
| `next_attempt_at` | `next_attempt_at` | DateTimeField | sim | não | — | Pessoal | não | Próxima ação da varredura |
| `provider_cancel_pending` | `provider_cancel_pending` | BooleanField | não | não | `False` | Pessoal | não | Falta cancelar no gateway |
| `last_error` | `last_error` | CharField(60) | não | não | — | Pessoal | não | Código do último erro, sem dados pessoais |

**Restrições e índices**

- Restrição `charge_external_id_uniq` (UniqueConstraint): provider, external_id — condição: `(NOT (AND: ('external_id', '')))`
- Restrição `charge_one_current_uniq` (UniqueConstraint): installment — condição: `(AND: ('status__in', ['queued', 'issued', 'failed']))`
- Restrição `charge_amount_positive` (CheckConstraint):  — condição: `(AND: ('amount__gt', 0))`
- Índice `charge_status_idx`: status

## `finance_discount_grant` — DiscountGrant

Bolsas e descontos concedidos às matrículas

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `enrollment_id` | `enrollment_id` | UUIDField | não | não | — | Pessoal | não | enrollment.Enrollment, mesmo antes da efetivação |
| `student_id` | `student_id` | UUIDField | não | não | — | Pessoal | não | people.Student |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Pessoal | não | institution.Unit atual da matrícula |
| `discount_type` | `discount_type_id` | FK → finance.DiscountType | não | não | — | Pessoal | não | Tipo de desconto |
| `percent` | `percent` | DecimalField | não | não | — | Pessoal | não | Percentual concedido |
| `start_month` | `start_month` | DateField | sim | não | — | Pessoal | não | Primeiro mês de competência (vazio: todos) |
| `end_month` | `end_month` | DateField | sim | não | — | Pessoal | não | Último mês de competência (vazio: todos) |
| `status` | `status` | CharField(10) | não | não | — | Pessoal | não | Situação |
| `reason` | `reason` | CharField(1000) | não | não | — | Pessoal | não | Justificativa da concessão |
| `requested_by` | `requested_by` | UUIDField | não | não | — | Pessoal | não | identity.User que concedeu ou pediu |
| `decided_by` | `decided_by` | UUIDField | sim | não | — | Pessoal | não | identity.User que aprovou ou recusou |
| `decided_at` | `decided_at` | DateTimeField | sim | não | — | Pessoal | não | Data da decisão |
| `decision_reason` | `decision_reason` | CharField(1000) | não | não | — | Pessoal | não | Motivo da recusa ou do encerramento |

**Restrições e índices**

- Restrição `discount_grant_percent` (CheckConstraint):  — condição: `(AND: ('percent__gt', 0), ('percent__lte', 100))`
- Restrição `discount_grant_reason_required` (CheckConstraint):  — condição: `(NOT (AND: ('reason', '')))`
- Índice `discount_grant_status_idx`: status, unit_id

## `finance_discount_type` — DiscountType

Tipos de bolsa e desconto

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `name` | `name` | CharField(80) | não | sim | — | Não pessoal | não | Nome |
| `kind` | `kind` | CharField(15) | não | não | — | Não pessoal | não | Categoria |
| `default_percent` | `default_percent` | DecimalField | não | não | — | Não pessoal | não | Percentual sugerido |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Disponível para novas concessões |

**Restrições e índices**

- Restrição `discount_type_percent` (CheckConstraint):  — condição: `(AND: ('default_percent__gt', 0), ('default_percent__lte', 100))`

## `finance_dunning_notice` — DunningNotice

Lembretes de pagamento, por parcela

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `step` | `step_id` | FK → finance.DunningStep | sim | não | — | Pessoal | não | Etapa; vazia no lembrete manual ou se a etapa foi excluída |
| `offset_days` | `offset_days` | SmallIntegerField | sim | não | — | Pessoal | não | Dias da etapa no envio (cópia); vazio no lembrete manual |
| `installment` | `installment_id` | FK → finance.Installment | não | não | — | Pessoal | não | Parcela |
| `due_date` | `due_date` | DateField | não | não | — | Pessoal | não | Vencimento no envio; se mudar, a régua recomeça |
| `batch_id` | `batch_id` | UUIDField | não | não | — | Pessoal | não | Mensagem que reuniu as parcelas do mesmo responsável |
| `outcome` | `outcome` | CharField(10) | não | não | — | Pessoal | não | Resultado |
| `sent_on` | `sent_on` | DateField | não | não | — | Pessoal | não | Dia do lembrete |
| `requested_by` | `requested_by` | UUIDField | sim | não | — | Pessoal | não | identity.User; vazio na régua automática |

**Restrições e índices**

- Restrição `dunning_notice_once_uniq` (UniqueConstraint): installment, offset_days, due_date — condição: `(AND: ('offset_days__isnull', False))`
- Índice `dunning_notice_day_idx`: sent_on

## `finance_dunning_step` — DunningStep

Etapas da régua de cobrança

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `offset_days` | `offset_days` | SmallIntegerField | não | sim | — | Não pessoal | não | Dias em relação ao vencimento: negativo antes, zero no dia, positivo depois |
| `subject` | `subject` | CharField(120) | não | não | — | Não pessoal | não | Assunto do e-mail |
| `message` | `message` | CharField(1000) | não | não | — | Não pessoal | não | Texto da escola, antes da lista de parcelas |
| `is_active` | `is_active` | BooleanField | não | não | `False` | Não pessoal | não | Envia sozinha |

## `finance_enrollment_account` — EnrollmentAccount

Conta financeira de cada matrícula

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `enrollment_id` | `enrollment_id` | UUIDField | sim | sim | — | Pessoal | não | enrollment.Enrollment; vazio nos saldos importados |
| `student_id` | `student_id` | UUIDField | não | não | — | Pessoal | não | people.Student |
| `payer_person_id` | `payer_person_id` | UUIDField | não | não | — | Pessoal | não | people.Person responsável financeiro |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Pessoal | não | institution.Unit atual da matrícula |
| `plan` | `plan_id` | FK → finance.PaymentPlan | sim | não | — | Pessoal | não | Plano; vazio nos saldos importados |
| `total_amount` | `total_amount` | DecimalField | não | não | — | Pessoal | não | Soma das parcelas geradas |

**Restrições e índices**

- Restrição `account_enrollment_with_plan` (CheckConstraint):  — condição: `(OR: (AND: ('enrollment_id__isnull', False), ('plan__isnull', False)), (AND: ('enrollment_id__isnull', True), ('plan__isnull', True)))`
- Restrição `account_imported_uniq` (UniqueConstraint): student_id, payer_person_id, unit_id — condição: `(AND: ('enrollment_id__isnull', True))`

## `finance_expense_category` — ExpenseCategory

Categorias de despesa

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `name` | `name` | CharField(80) | não | sim | — | Não pessoal | não | Nome da categoria |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Disponível para novas contas |

## `finance_installment` — Installment

Parcelas a receber

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `account` | `account_id` | FK → finance.EnrollmentAccount | não | não | — | Pessoal | não | Conta da matrícula |
| `sequence` | `sequence` | PositiveSmallIntegerField | não | não | — | Pessoal | não | Número da parcela no plano |
| `description` | `description` | CharField(120) | não | não | — | Pessoal | não | Descrição do saldo importado; vazia nas parcelas do plano |
| `competence` | `competence` | DateField | não | não | — | Pessoal | não | Mês de competência (dia 1) |
| `due_date` | `due_date` | DateField | não | não | — | Pessoal | não | Vencimento |
| `original_amount` | `original_amount` | DecimalField | não | não | — | Pessoal | não | Valor na geração |
| `amount` | `amount` | DecimalField | não | não | — | Pessoal | não | Valor atual, sem descontos e encargos |
| `discount_amount` | `discount_amount` | DecimalField | não | não | `0` | Pessoal | não | Bolsas e descontos concedidos, sem o de pontualidade |
| `paid_on` | `paid_on` | DateField | sim | não | — | Pessoal | não | Data do pagamento vigente |
| `paid_amount` | `paid_amount` | DecimalField | sim | não | — | Pessoal | não | Valor do pagamento vigente |
| `needs_review` | `needs_review` | BooleanField | não | não | `False` | Pessoal | não | Paga, mas uma movimentação reduziu ou cancelou o que era devido |
| `status` | `status` | CharField(10) | não | não | `Installment.Status.OPEN` | Pessoal | não | Situação |
| `cancel_source` | `cancel_source` | CharField(10) | não | não | — | Pessoal | não | Origem do cancelamento |
| `cancel_reason` | `cancel_reason` | CharField(1000) | não | não | — | Pessoal | não | Motivo do cancelamento |

**Restrições e índices**

- Restrição `installment_sequence_uniq` (UniqueConstraint): account, sequence
- Restrição `installment_amounts` (CheckConstraint):  — condição: `(AND: ('amount__gte', 0), ('original_amount__gte', 0))`
- Restrição `installment_discount_within_amount` (CheckConstraint):  — condição: `(AND: ('discount_amount__gte', 0), ('discount_amount__lte', F(amount)))`
- Índice `installment_status_due_idx`: status, due_date

## `finance_payable` — Payable

Contas a pagar

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Não pessoal | não | institution.Unit que assume a despesa |
| `supplier` | `supplier_id` | FK → finance.Supplier | não | não | — | Pessoal | não | Fornecedor |
| `category` | `category_id` | FK → finance.ExpenseCategory | não | não | — | Não pessoal | não | Categoria de despesa |
| `description` | `description` | CharField(200) | não | não | — | Pessoal | não | Do que se trata |
| `document_number` | `document_number` | CharField(60) | não | não | — | Não pessoal | não | Número da nota ou do boleto |
| `competence` | `competence` | DateField | não | não | — | Não pessoal | não | Mês da despesa (dia 1) |
| `due_date` | `due_date` | DateField | não | não | — | Não pessoal | não | Vencimento |
| `amount` | `amount` | DecimalField | não | não | — | Não pessoal | não | Valor da conta |
| `status` | `status` | CharField(10) | não | não | — | Não pessoal | não | Situação |
| `series_id` | `series_id` | UUIDField | não | não | — | Não pessoal | não | Contas lançadas juntas; a decisão vale para todas |
| `sequence` | `sequence` | PositiveSmallIntegerField | não | não | `1` | Não pessoal | não | Número da conta no lançamento |
| `series_count` | `series_count` | PositiveSmallIntegerField | não | não | `1` | Não pessoal | não | Quantas contas o lançamento gerou |
| `requested_by` | `requested_by` | UUIDField | não | não | — | Pessoal | não | identity.User que lançou ou mudou o valor |
| `decided_by` | `decided_by` | UUIDField | sim | não | — | Pessoal | não | identity.User que aprovou ou recusou |
| `decided_at` | `decided_at` | DateTimeField | sim | não | — | Não pessoal | não | Momento da decisão |
| `status_reason` | `status_reason` | CharField(1000) | não | não | — | Pessoal | não | Motivo da recusa ou do cancelamento |

**Restrições e índices**

- Restrição `payable_amount_positive` (CheckConstraint):  — condição: `(AND: ('amount__gt', 0))`
- Restrição `payable_series_uniq` (UniqueConstraint): series_id, sequence
- Índice `payable_status_due_idx`: status, due_date

## `finance_payable_payment` — PayablePayment

Pagamentos e estornos das contas a pagar

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `payable` | `payable_id` | FK → finance.Payable | não | não | — | Não pessoal | não | Conta |
| `reverses` | `reverses_id` | FK → finance.PayablePayment | sim | sim | — | Não pessoal | não | Pagamento estornado; vazio nos pagamentos |
| `paid_on` | `paid_on` | DateField | não | não | — | Não pessoal | não | Data do pagamento ou do estorno |
| `method` | `method` | CharField(10) | não | não | — | Não pessoal | não | Forma de pagamento |
| `discount_amount` | `discount_amount` | DecimalField | não | não | — | Não pessoal | não | Desconto obtido |
| `charges_amount` | `charges_amount` | DecimalField | não | não | — | Não pessoal | não | Multa e juros pagos |
| `amount` | `amount` | DecimalField | não | não | — | Não pessoal | não | Total pago; negativo no estorno |
| `note` | `note` | CharField(1000) | não | não | — | Pessoal | não | Observação ou motivo do estorno |
| `recorded_by` | `recorded_by` | UUIDField | não | não | — | Pessoal | não | identity.User |

**Restrições e índices**

- Restrição `payable_payment_sign` (CheckConstraint):  — condição: `(OR: (AND: ('amount__gt', 0), ('reverses__isnull', True)), (AND: ('amount__lt', 0), ('reverses__isnull', False)))`

## `finance_payment` — Payment

Pagamentos e estornos das parcelas

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `installment` | `installment_id` | FK → finance.Installment | não | não | — | Pessoal | não | Parcela |
| `reverses` | `reverses_id` | FK → finance.Payment | sim | sim | — | Pessoal | não | Pagamento estornado; vazio nas baixas |
| `charge` | `charge_id` | FK → finance.Charge | sim | sim | — | Pessoal | não | Cobrança paga no gateway; uma cobrança gera no máximo uma baixa (RN-FIN-006) |
| `paid_on` | `paid_on` | DateField | não | não | — | Pessoal | não | Data do pagamento ou do estorno |
| `method` | `method` | CharField(10) | não | não | — | Pessoal | não | Forma de pagamento |
| `net_amount` | `net_amount` | DecimalField | não | não | — | Pessoal | não | Parcela já com bolsas e descontos |
| `punctuality_amount` | `punctuality_amount` | DecimalField | não | não | — | Pessoal | não | Desconto de pontualidade |
| `fee_amount` | `fee_amount` | DecimalField | não | não | — | Pessoal | não | Multa |
| `interest_amount` | `interest_amount` | DecimalField | não | não | — | Pessoal | não | Juros |
| `amount` | `amount` | DecimalField | não | não | — | Pessoal | não | Total; negativo no estorno |
| `waived_charges` | `waived_charges` | DecimalField | não | não | `0` | Pessoal | não | Multa e juros dispensados |
| `surplus_amount` | `surplus_amount` | DecimalField | não | não | `0` | Pessoal | não | Recebido a mais no gateway, a devolver |
| `note` | `note` | CharField(1000) | não | não | — | Pessoal | não | Observação, motivo da dispensa ou do estorno |
| `recorded_by` | `recorded_by` | UUIDField | sim | não | — | Pessoal | não | identity.User; vazio na baixa automática |

**Restrições e índices**

- Restrição `payment_sign` (CheckConstraint):  — condição: `(OR: (AND: ('amount__gt', 0), ('reverses__isnull', True)), (AND: ('amount__lt', 0), ('reverses__isnull', False)))`

## `finance_payment_plan` — PaymentPlan

Planos de pagamento por unidade, período e série

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Não pessoal | não | institution.Unit |
| `academic_period_id` | `academic_period_id` | UUIDField | não | não | — | Não pessoal | não | institution.AcademicPeriod |
| `name` | `name` | CharField(100) | não | não | — | Não pessoal | não | Nome do plano |
| `total_amount` | `total_amount` | DecimalField | não | não | — | Não pessoal | não | Anuidade ou semestralidade |
| `installments_count` | `installments_count` | PositiveSmallIntegerField | não | não | — | Não pessoal | não | Número de parcelas |
| `first_month` | `first_month` | DateField | não | não | — | Não pessoal | não | Mês da primeira parcela (dia 1) |
| `due_day` | `due_day` | PositiveSmallIntegerField | não | não | — | Não pessoal | não | Dia do vencimento |
| `first_on_enrollment` | `first_on_enrollment` | BooleanField | não | não | `False` | Não pessoal | não | A primeira parcela vence na efetivação da matrícula |
| `late_entry` | `late_entry` | CharField(10) | não | não | `PaymentPlan.LateEntry.REMAINING` | Não pessoal | não | Cobrança de quem entra depois do início |
| `exit_policy` | `exit_policy` | CharField(15) | não | não | `ChangePolicy.CANCEL_FUTURE` | Não pessoal | não | Parcelas no cancelamento e na transferência externa |
| `lock_policy` | `lock_policy` | CharField(15) | não | não | `ChangePolicy.CANCEL_FUTURE` | Não pessoal | não | Parcelas no trancamento |
| `late_fee_pct` | `late_fee_pct` | DecimalField | não | não | `0` | Não pessoal | não | Multa por atraso, em percentual |
| `late_interest_pct` | `late_interest_pct` | DecimalField | não | não | `0` | Não pessoal | não | Juros por mês de atraso, cobrados por dia, em percentual |
| `punctuality_pct` | `punctuality_pct` | DecimalField | não | não | `0` | Não pessoal | não | Desconto para pagamento até o vencimento, em percentual |
| `stacking` | `stacking` | CharField(10) | não | não | `Stacking.HIGHEST` | Não pessoal | não | Acumulação dos descontos |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Usado nas novas matrículas |
| `is_option` | `is_option` | BooleanField | não | não | `False` | Não pessoal | não | Opção que a família escolhe na rematrícula; não vale sem escolha |

**Restrições e índices**

- Restrição `payment_plan_name_uniq` (UniqueConstraint): unit_id, academic_period_id, name
- Restrição `payment_plan_total_positive` (CheckConstraint):  — condição: `(AND: ('total_amount__gt', 0))`
- Restrição `payment_plan_count_positive` (CheckConstraint):  — condição: `(AND: ('installments_count__gte', 1))`
- Restrição `payment_plan_due_day` (CheckConstraint):  — condição: `(AND: ('due_day__gte', 1), ('due_day__lte', 31))`
- Restrição `payment_plan_percents` (CheckConstraint):  — condição: `(AND: ('late_fee_pct__range', (0, 100)), ('late_interest_pct__range', (0, 100)), ('punctuality_pct__gte', 0), ('punctuality_pct__lt', 100))`

## `finance_payment_plan_level` — PaymentPlanLevel

Séries de cada plano de pagamento

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `plan` | `plan_id` | FK → finance.PaymentPlan | não | não | — | Não pessoal | não | Plano |
| `level_id` | `level_id` | UUIDField | não | não | — | Não pessoal | não | curriculum.CurriculumLevel |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Não pessoal | não | institution.Unit (cópia) |
| `academic_period_id` | `academic_period_id` | UUIDField | não | não | — | Não pessoal | não | institution.AcademicPeriod (cópia) |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Situação do plano (cópia) |
| `is_option` | `is_option` | BooleanField | não | não | `False` | Não pessoal | não | Opção da rematrícula (cópia) |

**Restrições e índices**

- Restrição `payment_plan_level_uniq` (UniqueConstraint): plan, level_id
- Restrição `payment_plan_one_active_uniq` (UniqueConstraint): unit_id, academic_period_id, level_id — condição: `(AND: ('is_active', True), ('is_option', False))`

## `finance_supplier` — Supplier

Fornecedores e prestadores

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `name` | `name` | CharField(150) | não | não | — | Pessoal | não | Nome ou razão social |
| `document` | `document` | CharField(14) | não | não | — | Pessoal | não | CNPJ ou CPF, sem máscara |
| `email` | `email` | CharField(254) | não | não | — | Pessoal | não | E-mail de contato |
| `phone` | `phone` | CharField(20) | não | não | — | Pessoal | não | Telefone de contato |
| `note` | `note` | CharField(500) | não | não | — | Pessoal | não | Observação |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Disponível para novas contas |

**Restrições e índices**

- Restrição `supplier_document_uniq` (UniqueConstraint): document — condição: `(NOT (AND: ('document', '')))`
