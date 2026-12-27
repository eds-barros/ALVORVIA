# Virada e acompanhamento

Guia do dia em que a escola passa a usar o ALVORVIA e das semanas seguintes. As datas estão no [roadmap §8](../roadmap.md#8-marcos-e-criterios-de-decisao).

## 1. Go/no-go

Reunião com Product Owner, liderança técnica, DPO e direção da escola, cinco dias úteis antes. **Um "não" adia a virada.** Situação em 2026-12-27:

| # | Critério | Evidência | Situação |
|---|---|---|---|
| 1 | Pentest sem achado crítico ou alto em aberto | Relatório do fornecedor | **Aberto.** Teste interno feito ([relatório](../seguranca/pentest-interno.md)); falta fornecedor |
| 2 | Carga simultânea dentro das metas | Medição em staging | **Aberto.** Ensaio local e roteiro prontos ([carga](../arquitetura/teste-de-carga.md)); falta staging |
| 3 | Ensaio nº 2 com 0 rejeição sem explicação | Saída do `migration_report` | Ferramenta pronta; falta o piloto |
| 4 | Backup e restauração testados | RPO e RTO medidos no RDS | **Aberto.** Recuperação pontual ensaiada fora da AWS ([resultados](backup-e-restauracao.md#perda-e-tempo-de-recuperacao)); falta o RDS |
| 5 | Runbooks, plantão e contatos | [Operação](README.md) | Faltam contatos, escala e prazos legais |
| 6 | Aceite formal do piloto | Ata assinada | **Aberto.** Roteiro e termo prontos ([aceite](aceite-do-piloto.md)); falta a escola |
| 7 | AV-01 respondido e contrato de tratamento de dados assinado | Contrato | **Aberto.** Minuta técnica pronta ([contrato](../seguranca/contrato-de-tratamento-de-dados.md)); faltam Jurídico, DPO e escola |
| 8 | Alarmes recebidos por uma pessoa | Alarme de teste | Falta o ambiente |
| 9 | E-mail fora da sandbox | Convite recebido fora da equipe | Falta o ambiente |
| 10 | PIX e boleto homologados | Cobrança paga no sandbox | Contas previstas para 28/12/2026 |
| 11 | Equipe treinada | Lista de presença e exercícios | Material pronto |

Os itens 1 a 7 são do roadmap. Os itens 8 a 11 foram acrescentados na C9.4 e estão **A VALIDAR** com o Product Owner.

## 2. Dia da virada

Comece em um dia sem aula e sem vencimento. O ensaio nº 2 dá a duração de cada passo.

| Passo | Quem |
|---|---|
| 1. Congelar o sistema anterior: só leitura a partir da hora combinada | Escola |
| 2. Emitir os quatro totais e gerar as planilhas | Escola |
| 3. Anotar a hora, para uma eventual restauração | Operação |
| 4. Importar alunos, matrículas e saldos | Administrador |
| 5. Rodar o `migration_report` e conferir vinte alunos | Operação e Secretaria |
| 6. **Decisão:** seguir ou voltar | Direção e Product Owner |
| 7. Convidar a equipe e conferir um login por perfil | Administrador |
| 8. Convidar as famílias | Secretaria |

O passo 8 é o ponto sem volta simples: depois dele, famílias veem dados e podem pagar.

## 3. Voltar atrás

**Volte** se, no passo 6, os totais não fecharem, houver aluno com responsável trocado ou o login de um perfil não funcionar, e a correção não couber no prazo combinado.

1. Reabra o sistema anterior para gravação. Ele ficou intacto.
2. Suspenda a escola no Console.
3. Avise a equipe com uma frase: o que muda para eles e quando sai a próxima notícia.
4. Marque nova data depois de entender a causa.

Depois do passo 8, corrija para a frente. Voltar exigiria levar pagamentos e lançamentos de volta à mão.

Mantenha o sistema anterior em leitura por **pelo menos um ano letivo**: o histórico dos alunos continua lá. O prazo legal de guarda é **A VALIDAR** com o Jurídico.

## 4. Acompanhamento

| Período | Ritmo |
|---|---|
| Semana 1 | Conversa diária de 15 minutos com a escola; saúde do sistema conferida de manhã e à tarde |
| Semanas 2 a 4 | Duas conversas por semana |
| Depois | Suporte normal, se a saída abaixo for atendida |

**Todo dia, confira:** alarmes, `health_report`, e-mails parados, baixas do dia contra o extrato do gateway, diários sem chamada e dúvidas repetidas. Uma dúvida repetida três vezes vira ajuste no manual ou na tela.

**Sai do acompanhamento** quando, por dez dias úteis seguidos, não houver incidente S1 ou S2, a cobrança bater com o extrato e nenhuma dúvida bloquear o trabalho.

Metas finais do piloto: [critérios de sucesso](../roadmap.md#8-marcos-e-criterios-de-decisao).
