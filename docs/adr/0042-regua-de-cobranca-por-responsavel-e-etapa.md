# ADR-0042: Enviar uma mensagem de cobrança por responsável e etapa, só em horário de contato, com a trava de repetição no banco

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-25) |
| Data | 2026-12-25 |
| Decisores | Arquitetura, Product Owner, Financeiro, Jurídico, DPO |
| Requisitos relacionados | RF-FIN-008, RF-COM-003, RN-FIN-009, RN-CAD-005, HU-FIN-005, ADR-0030, ADR-0040 |

## Contexto

A escola quer lembrar as famílias antes e depois do vencimento sem digitar mensagens. O contato não pode constranger quem deve (RN-FIN-009). Uma família com três filhos não deve receber três mensagens no mesmo dia, e uma tarefa repetida não pode enviar duas vezes.

## Decisão

1. **A régua é uma só por escola:** até 10 etapas, de 30 dias antes a 90 dias depois do vencimento. Cada etapa tem assunto e texto próprios.
2. **Nada começa ligado.** A régua sugerida (3 dias antes, no dia e 5 dias depois) é criada desligada, para a escola conferir os textos.
3. **Uma mensagem por responsável e etapa,** com a lista de parcelas e o valor de hoje.
4. **O banco impede a repetição:** um só registro por parcela, etapa e vencimento. Se o vencimento muda, a régua recomeça.
5. **Horário de contato:** das 9h às 18h, de segunda a sexta, conforme três parâmetros. No fim de semana, o aviso de vencimento é antecipado, e o de atraso espera a segunda-feira.
6. **Tolerância de 3 dias** para a etapa que não saiu no dia. O aviso de "vai vencer" nunca sai depois do vencimento, e uma etapa antiga não sai depois da mais nova.
7. **O texto da notificação no celular é neutro.** Não diz que é cobrança nem cita aluno.
8. **Só recebe quem paga e ainda tem acesso ao aluno no portal.** Quem não tem acesso ou desligou a categoria "Lembretes de pagamento" fica registrado, para o Financeiro ligar.
9. **Parcela com pagamento em conferência não é cobrada.**
10. **O lembrete manual** junta as parcelas vencidas do responsável, respeita o horário e sai no máximo uma vez por dia.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Tarefa a cada hora com registro único no banco (escolhida)** | Retoma o que falhou; não repete | Consulta as parcelas da janela a cada hora |
| Evento `InstallmentOverdue` por parcela | Desacopla os módulos | Uma mensagem por parcela; não cobre o aviso antes do vencimento |
| Agendar cada envio na geração da parcela | Hora exata | Toda mudança de vencimento exige reagendar |
| Régua por unidade ou por plano | Mais flexível | Mais telas e dúvidas sobre qual régua vale; nenhuma escola pediu |

## Consequências

- O evento `InstallmentOverdue` não foi criado. O Financeiro chama a interface pública da Comunicação.
- Sem Celery e a agenda ativos, nenhum lembrete automático sai.
- **Limitação:** quem não tem acesso ao portal não recebe nem e-mail, porque o e-mail sai pelo usuário do sistema.
- Feriados não são considerados na janela de contato.
- **A VALIDAR (Jurídico):** horário, dias e textos à luz do CDC, art. 42. **A VALIDAR (DPO):** nome do aluno e valores no corpo do e-mail.
