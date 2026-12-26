# Wireframes — Financeiro (backoffice)

## T-150 Parcelas

```text
│ Parcelas                                   [ Exportar ] [ Baixa manual ] [[ Emitir cobranças ]] │
│ [Buscar aluno ou responsável____] Vencimento [01/03/2028 – 31/03/2028] Situação [Todas ▾]       │
│ ┌──┬────────────────┬───────────────┬──────┬────────────┬────────────┬──────────┬────────────┐ │
│ │[ ]│ Aluno          │ Resp. financeiro│ Parc.│ Vencimento │ Valor      │ Cobrança │ Situação   │ │
│ ├──┼────────────────┼───────────────┼──────┼────────────┼────────────┼──────────┼────────────┤ │
│ │[ ]│ Ana B. Souza   │ Maria Souza   │ 3/12 │ 10/03/2028 │ R$ 1.800,00│ PIX+Bol. │ ✓ Paga 08/03│ │
│ │[ ]│ Bruno Lima     │ Carlos Lima   │ 3/12 │ 10/03/2028 │ R$ 2.000,00│ PIX+Bol. │ ⚠ Vencida  │ │
│ │[ ]│ Caio Reis      │ Rita Reis     │ 3/12 │ 10/03/2028 │ R$ 1.800,00│ —  ⓵     │ ○ Aberta   │ │
│ └──┴────────────────┴───────────────┴──────┴────────────┴────────────┴──────────┴────────────┘ │
│ Totais do filtro: previsto R$ 1.452.000 · recebido R$ 1.210.300 · em aberto R$ 241.700         │
```

1. ⓵ "—" indica que a cobrança ainda não foi emitida no gateway. A emissão é feita em lote, com antecedência configurável.

O detalhe da parcela (drawer lateral) mostra a linha do tempo completa: gerada → cobrança emitida → visualizada → paga → baixada (webhook ou manual, com o usuário), além dos encargos calculados na data da consulta.

## T-151 Inadimplência

```text
│ Inadimplência · Unidade Centro                      Referência: hoje   [ Exportar ]       │
│ ┌ Resumo ───────────────────────────────────────────────────────────────────────────┐   │
│ │ Em atraso R$ 241.700 (4,2% do faturado)   Responsáveis 96   Parcelas 131           │   │
│ │ Faixas:  1–30 dias R$ 120 mil │ 31–60 R$ 61 mil │ 61–90 R$ 33 mil │ > 90 R$ 27 mil │   │
│ └────────────────────────────────────────────────────────────────────────────────────┘   │
│ [Agrupar por responsável ▾]                                                              │
│ Responsável    Alunos  Parcelas  Valor atualizado  Maior atraso  Último contato          │
│ Carlos Lima    1       2         R$ 4.130,00       38 dias       Lembrete 02/04 (e-mail) │
│ [ Enviar lembrete ] ⓵                                                                    │
```

1. ⓵ O lembrete usa os modelos da régua de cobrança (HU-FIN-005). Negociação de dívida é R2 (RF-FIN-009).

Na C6.4, a lista já vem agrupada por responsável, e a taxa compara o vencido com o que venceu em 12 meses. Desde a C7.2, os botões **Exportar em Excel** e **Exportar em PDF** usam os filtros aplicados (RF-BI-002).

## T-152 Plano de pagamento

Na C6.1, a tela traz também as regras de entrada e saída no meio do período. Desde a C6.2, traz multa, juros, pontualidade e acumulação. Os demais descontos são concedidos por matrícula (T-154); a correção monetária não foi implementada.

```text
│ Plano de pagamento · Anuidade 2028 — Fundamental II                                     │
│ Aplica-se a   Unidade [Centro ▾]  Séries [6º, 7º, 8º, 9º ▾]  Período [2028 ▾]            │
│ Valor anual   [R$ 24.000,00]                                                             │
│ Parcelamento  [12] parcelas · vencimento dia [10] · 1ª parcela [Janeiro ▾]               │
│ Matrícula     [x] 1ª parcela cobrada no ato da matrícula/rematrícula                     │
│ Encargos ⓵    Multa [2]%  Juros [1]% a.m. pro rata  Correção [Nenhuma ▾]                 │
│ Descontos     [x] Pontualidade [5]% até o vencimento  [x] Irmãos [10]%                   │
│               Acumulação [Maior desconto prevalece ▾] (RN-FIN-003)                       │
│ Prévia        12 × R$ 2.000,00                                                           │
│                                                                  [[ Salvar plano ]]      │
```

1. ⓵ Os valores de encargos são parâmetros da instituição. A tela mostra o aviso "Confirme os limites legais com sua assessoria jurídica" (**AV-08**) e não afirma nenhum limite legal.
