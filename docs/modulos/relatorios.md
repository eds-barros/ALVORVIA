# Relatórios operacionais (ciclo C7.2)

Não há app próprio: cada módulo monta os seus relatórios, e o `core` formata. O app `reports` continua reservado para o BI da R3.

- Requisito: RF-BI-002. Regras: RN-LGPD-006, RNF-DES-05.
- Telas: T-195 (`/app/relatorios`) e botões em T-142, T-150 e T-151.
- Decisão: [ADR-0045](../adr/0045-relatorios-operacionais-gerados-na-requisicao.md).

## 1. O que foi entregue

| Relatório | API (`/api/v1/`) | Filtros | Permissões (as duas) |
|---|---|---|---|
| Lista de alunos | `enrollment/reports/students/` | Período (obrigatório), turma, situação | `enrollment.report.export` + `enrollment.enrollment.view` |
| Frequência por turma | `academic/reports/classes/{id}/frequency/` | Turma | `academic.report.export` + `academic.diary.view` |
| Ata de notas da etapa | `academic/reports/classes/{id}/grades/?stage_id=` | Turma e etapa | Idem |
| Ata de resultados finais | `academic/reports/classes/{id}/grades/` | Turma | Idem |
| Inadimplência | `finance/reports/delinquency/` | Unidade, busca | `finance.report.export` + `finance.delinquency.view` |
| Parcelas por período | `finance/reports/installments/` | Unidade, busca, situação, vencimento | `finance.report.export` + `finance.installment.view` |

`file_format` aceita `xlsx` (padrão) e `pdf`. Cada módulo tem `reports/options/`, com o que o perfil pode escolher nos filtros.

## 2. Regras

- **Os números são os da tela.** A frequência vem de `frequency.frequencies`; a ata da etapa, das notas fechadas do boletim; a ata final, da última apuração; a inadimplência, de `delinquency.report`.
- **Quem saiu da turma** continua na frequência e na ata da etapa, com a situação da matrícula na frequência. Quem trocou de turma na mesma escola aparece só na turma atual.
- **Resultado não publicado** pode ser exportado, e o arquivo avisa que ele ainda pode mudar.
- **Total das parcelas:** não soma as canceladas nem as isentas.
- **Limite:** 10.000 linhas no Excel e 1.500 no PDF (409 `report_too_large`). Sem dados, a resposta é 409 `report_empty`.
- **O que não sai:** CPF, contatos, dados de saúde, parecer descritivo (aparece só "Parecer") e motivo do conselho.
- **Assinaturas:** as atas em PDF têm linhas para Secretaria e Direção. O conteúdo exigido de cada ata pela rede de ensino está **A VALIDAR (Jurídico/Regulatório)**.

## 3. Segurança

- Só saem dados das unidades em que a pessoa consulta **e** exporta (`access.interfaces.common_units`).
- As três permissões são marcadas como sensíveis. O MFA segue o perfil: obrigatório para Administrador, Secretaria e Financeiro; opcional para Direção e Supervisão (**A VALIDAR**).
- A auditoria registra a ação `export` com relatório, formato, linhas e filtros. O texto da busca vira só "houve busca".
- O Excel neutraliza fórmulas (CWE-1236), e a resposta sai com `Cache-Control: no-store`.
- O acesso do suporte não exporta.

## 4. Como criar um relatório

1. Monte um `TableReport` (`apps.core.tabular`) no módulo dono dos dados, com os valores crus: data, decimal e texto.
2. Na view, use `common_units` com a permissão de exportação e a da consulta; chame `ensure_exportable` antes de montar listas grandes.
3. Devolva `export_report(...)`, de `apps.audit.interfaces`. Não passe nome de pessoa em `filters`.
4. Teste conteúdo, escopo, permissão e auditoria.

Coluna com `excel_only=True` não vai para o PDF. A partir de 11 colunas, o PDF usa letra menor.

## 5. Limitações conhecidas

- A frequência e a inadimplência mostram a posição de hoje; não há corte por data.
- Não há agendamento nem envio por e-mail.
