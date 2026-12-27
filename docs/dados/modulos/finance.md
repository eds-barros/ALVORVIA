# Módulo `finance` — Financeiro essencial (R1)

Schema: **tenant**. Implementado na C6.1: `PaymentPlan`, `PaymentPlanLevel`, `EnrollmentAccount` e `Installment`; na C6.2: `DiscountType`, `DiscountGrant` e `Payment`; na C6.3: `Charge` (campos no [dicionário](../dicionario/finance.md)); o restante é desenho das próximas entregas. Requisitos: RF-FIN-001 a 006, RF-FIN-008, RF-FIN-014, RN-FIN-001 a 010.

## ER

```mermaid
erDiagram
    PAYMENT_PLAN ||--o{ PAYMENT_PLAN_LEVEL : "séries"
    PAYMENT_PLAN ||--o{ ENROLLMENT_ACCOUNT : "aplicado em"
    ENROLLMENT_ACCOUNT ||--o{ INSTALLMENT : ""
    DISCOUNT_TYPE ||--o{ DISCOUNT_GRANT : ""
    INSTALLMENT ||--o{ CHARGE : "cobrada por"
    INSTALLMENT ||--o{ PAYMENT : "paga por"
    CHARGE |o--o| PAYMENT : "baixada por"
    PAYMENT |o--o| PAYMENT : "estorna"
    DUNNING_RULE ||--o{ DUNNING_STEP : ""
    DUNNING_STEP ||--o{ DUNNING_EXECUTION : ""

    SUPPLIER ||--o{ PAYABLE : ""
    EXPENSE_CATEGORY ||--o{ PAYABLE : ""
    PAYABLE ||--o{ PAYABLE_PAYMENT : "paga por"
    PAYABLE_PAYMENT |o--o| PAYABLE_PAYMENT : "estorna"

    PAYMENT_PLAN { uuid id PK
        uuid unit_id
        uuid academic_period_id
        string name
        decimal total_amount
        int installments_count
        date first_month
        int due_day
        bool first_on_enrollment
        string late_entry
        string exit_policy
        string lock_policy
        decimal late_fee_pct
        decimal late_interest_pct
        decimal punctuality_pct
        string stacking
        bool is_active
        bool is_option }
    PAYMENT_PLAN_LEVEL { uuid id PK
        uuid plan_id FK
        uuid level_id
        bool is_active
        bool is_option }
    ENROLLMENT_ACCOUNT { uuid id PK
        uuid enrollment_id UK
        uuid student_id
        uuid payer_person_id
        uuid unit_id
        uuid plan_id FK
        decimal total_amount }
    INSTALLMENT { uuid id PK
        uuid account_id FK
        int sequence
        date competence
        date due_date
        decimal original_amount
        decimal amount
        decimal discount_amount
        string status
        date paid_on
        decimal paid_amount
        bool needs_review
        string cancel_source }
    DISCOUNT_TYPE { uuid id PK
        string name
        string kind
        decimal default_percent
        bool is_active }
    DISCOUNT_GRANT { uuid id PK
        uuid enrollment_id
        uuid student_id
        uuid unit_id
        uuid discount_type_id FK
        decimal percent
        date start_month
        date end_month
        string status
        uuid requested_by
        uuid decided_by }
    CHARGE { uuid id PK
        uuid installment_id FK
        string provider
        string external_id
        string status
        decimal amount
        date due_date
        bool is_day_only
        text pix_payload
        string digitable_line
        decimal received_amount
        date received_on
        string review_reason }
    PAYMENT { uuid id PK
        uuid installment_id FK
        uuid reverses_id UK
        uuid charge_id UK
        date paid_on
        string method
        decimal net_amount
        decimal punctuality_amount
        decimal fee_amount
        decimal interest_amount
        decimal amount
        decimal waived_charges
        decimal surplus_amount }
```

## Entidades

| Entidade | Finalidade | Constraints e índices principais |
|---|---|---|
| `PaymentPlan` | Plano por unidade e período, com valor, vencimento e regras de entrada e saída (RF-FIN-001) | Nome único por unidade e período; valores positivos; dia de 1 a 31 |
| `PaymentPlanLevel` | Séries do plano; repete unidade, período e situação para o banco garantir a regra | Um só plano principal ativo por (`unit_id`, `academic_period_id`, `level_id`); as opções (`is_option`) não têm limite (ADR-0047) |
| `EnrollmentAccount` | Conta da matrícula: plano aplicado e quem paga. Sem matrícula e sem plano nos saldos importados (C6.4) | `enrollment_id` único — garante a geração única (RN-FIN-002); matrícula e plano vêm juntos ou faltam juntos; uma conta importada por aluno, responsável e unidade |
| `Installment` | Título a receber (parcela) | Única por (`account`, `sequence`); índice `(status, due_date)`; "vencida" é calculada |
| `DiscountType` | Tipo de desconto: bolsa, irmãos, convênio ou comercial, com percentual sugerido (RF-FIN-003) | Percentual entre 0 e 100 |
| `DiscountGrant` | Desconto concedido a uma matrícula, com aprovação por alçada | Status `pending`, `approved`, `rejected`, `revoked`; percentual acima de 0 e até 100; justificativa obrigatória |
| `Charge` | Boleto com PIX, ou só PIX, emitido no gateway (RF-FIN-004) | Única por (`provider`, `external_id`); uma só cobrança vigente por parcela |
| `Payment` | Baixa manual (C6.2) ou pelo gateway (C6.3, RF-FIN-005) | Baixa positiva e estorno negativo; um só estorno por baixa (`reverses` único, RN-FIN-007); um pagamento por cobrança (`charge` único, RN-FIN-006). Sem usuário (`recorded_by` vazio) quando veio do gateway |
| `DunningStep` | Etapa da régua de cobrança (RF-FIN-008, C6.4) | Uma etapa por dia (`offset_days` único), de -30 a 90 |
| `DunningNotice` | Aviso de uma parcela: enviado, sem acesso ou desativado | Única por (`installment`, `offset_days`, `due_date`) — evita envio duplicado; sem `offset_days` no lembrete manual |

## Justificativas

- `EnrollmentAccount.payer_person_id` copia o responsável financeiro da matrícula no momento da geração, preservando o histórico se o responsável mudar.
- Valores em `Decimal(12,2)`; divisão com resto na última parcela (RN-FIN-008, HU-FIN-001).
- **Encargos não são persistidos antecipadamente**: multa e juros são calculados na data do pagamento a partir das condições do plano (RN-FIN-005); o valor cobrado fica em `Payment` (`fee_amount`, `interest_amount`).
- **O desconto da parcela é um valor só** (`Installment.discount_amount`), recalculado a partir dos descontos aprovados do mês. A tabela `InstallmentDiscount` do desenho inicial foi descartada: repetiria dados que já estão em `DiscountGrant`.
- Estorno por lançamento compensatório (nunca `UPDATE` destrutivo em `Payment`), para trilha contábil.
- Contas a pagar (C10.1, ADR-0052): `Supplier`, `ExpenseCategory`, `Payable` e `PayablePayment`. As contas lançadas juntas compartilham `series_id`; a alçada e a decisão valem para a série. `PayablePayment` nunca é alterado: o estorno é outra linha, negativa, em `reverses`.
- Conciliação, centros de custo e DRE (RF-FIN-010) entram no R2 (`BankAccount`, `BankStatementLine`, `CostCenter`, `LedgerEntry`).
