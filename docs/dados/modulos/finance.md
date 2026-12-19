# Módulo `finance` — Financeiro essencial (R1)

Schema: **tenant**. Nível de detalhe: ER (código na Parte B do ciclo do módulo). Requisitos: RF-FIN-001 a 006, RF-FIN-008, RF-FIN-014, RN-FIN-001 a 010.

## ER

```mermaid
erDiagram
    PAYMENT_PLAN ||--o{ PAYMENT_PLAN_INSTALLMENT : "modelo de parcelas"
    DISCOUNT_POLICY ||--o{ DISCOUNT_GRANT : ""
    INSTALLMENT ||--o{ INSTALLMENT_DISCOUNT : ""
    DISCOUNT_GRANT ||--o{ INSTALLMENT_DISCOUNT : ""
    INSTALLMENT ||--o{ CHARGE : "cobrada por"
    INSTALLMENT ||--o{ PAYMENT : "paga por"
    DUNNING_RULE ||--o{ DUNNING_STEP : ""
    DUNNING_STEP ||--o{ DUNNING_EXECUTION : ""

    PAYMENT_PLAN { uuid id PK
        uuid unit_id FK
        uuid academic_period_id
        uuid level_id
        string name
        decimal total_amount
        int installments_count
        int due_day }
    INSTALLMENT { uuid id PK
        uuid enrollment_id
        uuid student_id
        uuid payer_person_id
        int sequence
        date competence
        date due_date
        decimal original_amount
        decimal discount_amount
        decimal paid_amount
        string status }
    DISCOUNT_GRANT { uuid id PK
        uuid enrollment_id
        uuid policy_id FK
        decimal percent
        decimal amount
        string approval_status
        uuid approved_by }
    CHARGE { uuid id PK
        uuid installment_id FK
        string method
        string provider
        string external_id
        text pix_payload
        string barcode
        string status
        date expires_on }
    PAYMENT { uuid id PK
        uuid installment_id FK
        decimal amount
        timestamptz paid_at
        string source
        string external_transaction_id UK
        bool reconciled }
```

## Entidades

| Entidade | Finalidade | Constraints e índices principais |
|---|---|---|
| `PaymentPlan` / `PaymentPlanInstallment` | Plano por série/curso e período com valores e vencimentos (RF-FIN-001) | Soma das parcelas modelo = `total_amount` (validado no service) |
| `Installment` | Título a receber (parcela) | Única por (`enrollment_id`, `sequence`) — garante idempotência da geração (RN-FIN-002); índices `(payer_person_id, status)`, `(due_date, status)` |
| `DiscountPolicy` | Tipo de desconto: pontualidade, irmãos, convênio, bolsa, comercial; ordem e acumulação (RN-FIN-003) | `percent` entre 0 e 100 |
| `DiscountGrant` | Desconto concedido a uma matrícula, com aprovação por alçada | Status `pending_approval`, `approved`, `rejected`, `revoked` |
| `InstallmentDiscount` | Desconto aplicado a uma parcela (materializado) | `amount >= 0`; condicional (pontualidade) marcado como `conditional=True` (RN-FIN-004) |
| `Charge` | Boleto/PIX emitido no gateway (RF-FIN-004) | Única por (`provider`, `external_id`); apenas uma cobrança ativa por parcela e método |
| `Payment` | Baixa (webhook ou manual) (RF-FIN-005) | `external_transaction_id` único quando presente (RN-FIN-006); estorno via registro negativo com justificativa (RN-FIN-007) |
| `DunningRule` / `DunningStep` / `DunningExecution` | Régua de cobrança (RF-FIN-008) | Única por (`step`, `installment`) — evita envio duplicado |

## Justificativas

- `Installment.payer_person_id` copia o responsável financeiro da matrícula no momento da geração, preservando o histórico se o responsável mudar.
- Valores em `Decimal(12,2)`; divisão com resto na última parcela (RN-FIN-008, HU-FIN-001).
- **Encargos não são persistidos antecipadamente**: multa e juros são calculados na data do pagamento a partir dos parâmetros vigentes no contrato (RN-FIN-005); o valor efetivamente cobrado fica em `Payment` (`fine_amount`, `interest_amount`).
- Estorno por lançamento compensatório (nunca `UPDATE` destrutivo em `Payment`), para trilha contábil.
- Contas a pagar, conciliação, centros de custo e DRE (RF-FIN-010) entram no R2 como entidades adicionais (`Payable`, `BankAccount`, `BankStatementLine`, `CostCenter`, `LedgerEntry`).
