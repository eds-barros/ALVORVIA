# Runbooks de incidente

Gravidade e papéis: [Operação](README.md). Em todos os casos: abra o registro do incidente, anote o horário, verifique se houve deploy ou mudança recente e só então altere algo.

## 1. Sistema fora do ar

1. Veja o que falhou: `https://api.<domínio>/healthz` responde sem usar o banco; `/readyz` testa o banco.

    | `healthz` | `readyz` | Causa provável |
    |---|---|---|
    | 200 | 200 | `web`, DNS, certificado ou WAF |
    | 200 | 503 | Banco ou PgBouncer |
    | Sem resposta | — | Tarefas da API paradas, ou ALB |

2. No ECS, veja os eventos do serviço e o motivo da parada das tarefas (falta de memória, segredo ausente, imagem inexistente).
3. **Houve deploy na última hora?** Volte primeiro, investigue depois: [falha no deploy](#7-falha-no-deploy).
4. **Banco:** confira o estado do RDS. Em Multi-AZ, a troca de instância leva cerca de um a dois minutos e se resolve sozinha.
5. **PgBouncer:** reinicie o serviço se o banco responde e a API não conecta.
6. **Só uma escola fora:** confira no Console se está suspensa e se o domínio existe. Filtre os logs por `tenant_schema`.

## 2. Lentidão

1. Use a consulta de rotas mais lentas ([monitoramento §3](monitoramento.md#3-consultas-uteis)). Uma rota ou todas?
2. **Uma rota:** compare com [desempenho.md](../arquitetura/desempenho.md) e procure a consulta no Performance Insights. O RDS registra as que passam de 500 ms.
3. **Todas:** veja CPU e conexões do banco. Consulta presa:

    ```sql
    SELECT pid, now() - query_start AS tempo, state, wait_event_type, left(query, 120)
    FROM pg_stat_activity WHERE state <> 'idle' ORDER BY tempo DESC LIMIT 10;
    -- Primeiro cancele; só encerre a conexão se o cancelamento não bastar.
    SELECT pg_cancel_backend(<pid>);
    ```

4. API com CPU alta e banco tranquilo: aumente `desired_count` da `api`.
5. Muitas requisições de poucos endereços: veja os bloqueios do WAF.

## 3. Tarefas paradas

Afeta e-mails, cobranças, contratos, webhooks e avisos. As telas seguem funcionando, e nada se perde: os eventos ficam no banco até o despacho.

1. Rode `python manage.py health_report`.
2. Confira os serviços `beat` (exatamente **uma** tarefa) e `worker`. Reinicie o que estiver parado.
3. Redis fora ou sem memória: a fila não anda. Depois que voltar, a varredura periódica reenvia os eventos pendentes.
4. Fila longa com workers saudáveis: aumente `desired_count` do `worker`. Nunca aumente o do `beat`, ou os agendamentos se repetem.
5. Só e-mails parados: procure o erro do provedor nos logs do worker.

## 4. Evento com falha

O evento esgotou as tentativas. O efeito dele (parcela, aviso, baixa) não aconteceu.

1. Ache a escola em `affected` e o motivo nos logs (`outbox.handler_failed`).
2. Corrija a causa antes de reenviar.
3. Reenvie no schema da escola. A repetição é segura: cada tratamento já concluído é pulado.

    ```sql
    SELECT id, event_type, last_error, occurred_at FROM "<schema>".core_outbox_event WHERE status = 'failed';
    UPDATE "<schema>".core_outbox_event
    SET status = 'pending', attempts = 0, last_error = '' WHERE id = '<id>';
    ```

4. Confirme o efeito na tela.

## 5. Partição da auditoria

Os registros foram gravados, mas fora da partição do mês. Nada se perdeu.

1. Rode `python manage.py ensure_audit_partitions` para criar as próximas.
2. Se o mês atual continuar faltando, é porque já há linhas dele na partição padrão. Movê-las exige janela de manutenção e revisão de duas pessoas, porque a tabela só aceita inserção.

## 6. Banco sem espaço

1. O RDS aumenta o disco sozinho até o limite (`max_allocated_storage_gb`, 200 GB). Se o limite foi atingido, aumente-o pelo Terraform.
2. Procure o que cresceu:

    ```sql
    SELECT schemaname, relname, pg_size_pretty(pg_total_relation_size(relid))
    FROM pg_stat_user_tables ORDER BY pg_total_relation_size(relid) DESC LIMIT 20;
    ```

3. Não apague auditoria nem dados de escola para liberar espaço.

## 7. Falha no deploy

1. O ECS volta sozinho quando as tarefas novas não ficam saudáveis.
2. Para voltar à mão, rode o workflow `deploy` com o SHA anterior e **Não migrar o banco** marcado. As mensagens de erro estão em [implantação §6](implantacao-em-producao.md#6-quando-o-deploy-falha).
3. **Migração:** volte só o código. As migrações precisam ser compatíveis com a versão anterior (RNF-DIS-04). Não reverta migração em produção sem testar em uma cópia restaurada.
4. Migração que falhou no meio: cada escola é migrada à parte. Corrija e rode de novo; as concluídas são puladas.

## 8. Gateway de pagamento fora

1. Confira a página de situação do provedor e os erros nos logs do worker.
2. As telas continuam. Boletos e PIX já emitidos seguem pagáveis; os novos aguardam nova tentativa.
3. **Avisos de pagamento:** repetidos ou fora de ordem não geram baixa em dobro, porque a situação é sempre lida no provedor. Um aviso perdido precisa ser reenviado pelo painel dele.
4. Oriente o Financeiro a **não** fazer baixa manual de pagamento feito pelo gateway durante a falha.
5. Depois, confira os recebimentos do período com o painel do provedor.

## 9. Suspeita de vazamento ou acesso indevido

**Sempre S1.** Acione DPO e Jurídico na primeira hora, mesmo sem confirmação.

1. **Contenha sem destruir provas:**
    - conta de usuário: desative-a em Usuários; o acesso cai na requisição seguinte;
    - chave exposta: [rotação de chaves](rotacao-de-chaves.md);
    - falha entre escolas: tire do ar a função afetada ou o sistema inteiro.
2. **Preserve:** não apague logs nem recrie o banco. Faça uma cópia sob demanda no AWS Backup e exporte os logs do período.
3. **Meça o alcance:** quais escolas, titulares, categorias de dado e intervalo. A tela de Auditoria mostra quem consultou e alterou; os logs mostram as rotas por `actor_id`.
4. **Dados de crianças e adolescentes ou de saúde** aumentam a gravidade. Informe isso ao DPO de início.
5. **Comunicação:**
    - a escola é a controladora, e o ALVORVIA, o operador (AV-01, **A VALIDAR**). A escola é avisada primeiro;
    - o aviso à ANPD e aos titulares é decisão da controladora com o DPO. Prazo, conteúdo e canal: **A VALIDAR** com DPO e Jurídico **antes do go-live**;
    - ninguém da equipe técnica fala com famílias ou imprensa.
6. **Encerramento:** causa corrigida, teste que impede a volta e relatório entregue ao DPO.
