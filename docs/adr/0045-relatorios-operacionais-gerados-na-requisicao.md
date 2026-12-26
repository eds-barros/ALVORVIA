# ADR-0045: Gerar os relatórios operacionais na própria requisição, com limite de linhas e sem guardar cópia

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-26) |
| Data | 2026-12-26 |
| Decisores | Arquitetura, Product Owner, Encarregado (DPO) |
| Requisitos relacionados | RF-BI-002, RNF-DES-05, RN-LGPD-001, RN-LGPD-006, ADR-0007, ADR-0010 |

## Contexto

A R1 pede cinco relatórios em Excel e PDF: lista de alunos, frequência por turma, ata de notas, inadimplentes e parcelas por período. O RNF-DES-05 manda gerar relatórios **pesados** de forma assíncrona e cita "exportações" como exemplo. Gerar de forma assíncrona exige guardar o arquivo até alguém baixar, e estes arquivos trazem nome, nascimento, notas e dívidas.

## Decisão

1. **O arquivo sai na própria requisição e não é guardado.** O limite é de 10.000 linhas no Excel e de 1.500 no PDF. Acima dele, a API recusa (409 `report_too_large`) e orienta a filtrar. Lemos o RNF-DES-05 como regra para o que passa desse limite.
2. **Cada módulo monta o seu relatório,** com os mesmos cálculos da tela. O `core.tabular` só formata, e a mesma estrutura gera os dois formatos.
3. **Exportar exige duas permissões:** a de exportação e a da consulta. Valem só as unidades em que a pessoa tem as duas. São três permissões de exportação: `enrollment.report.export`, `academic.report.export` e `finance.report.export`.
4. **Toda exportação fica na auditoria,** com relatório, formato, quantidade de linhas e filtros. O texto da busca não é gravado, porque costuma ser um nome e a trilha não pode ser alterada.
5. **Só entram os dados necessários.** CPF, contatos, dados de saúde, parecer descritivo e motivo do conselho ficam de fora.
6. **O arquivo diz quem emitiu, quando e com quais filtros.**

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Na requisição, com limite (escolhida)** | Resposta imediata; nenhum arquivo com dado pessoal guardado; menos telas e tarefas | Ocupa um processo da API por alguns segundos; não atende volumes acima do limite |
| Assíncrona, com arquivo temporário | Sem limite prático; segue o RNF-DES-05 ao pé da letra | Dado pessoal no armazenamento, com prazo, expurgo e download auditado; tela de espera para arquivos que levam segundos |
| Só pela planilha montada no navegador | Nenhuma carga no servidor | Sem auditoria; dados de todas as páginas trafegam para o navegador |

**Recomendação:** manter a escolhida na R1. A assíncrona entra com o app `reports` (R3), quando houver relatório acima do limite.

## Consequências

- Medido em 2026-12-26, na máquina de desenvolvimento, só a montagem do arquivo no limite: 3,3 s no PDF de 1.500 linhas e 2,3 s no Excel de 10.000. As consultas ao banco somam a esse tempo e serão medidas no teste de carga da Etapa 8.
- Relatório novo precisa de permissão de exportação, escopo por unidade, `export_report` e teste dos três.
- O arquivo baixado sai do controle do sistema. A guarda e o descarte dependem de orientação da escola (**A VALIDAR — DPO**).
