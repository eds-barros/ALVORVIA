# Backup e restauração

| Campo | Valor |
|---|---|
| Requisitos | RNF-DIS-02 (RPO de 15 min, RTO de 4 h), RNF-DIS-03 (35 dias, segunda cópia, teste trimestral) |
| Decisão | [ADR-0048](../adr/0048-copia-de-seguranca-em-outra-conta-no-brasil.md) |
| Código | `backend/ops/restore_drill.py`, `backend/ops/pitr_drill.py`, `infra/terraform/modules/backup` |

## 1. O que é copiado

| Dado | Como | Retenção | Para que serve |
|---|---|---|---|
| Banco | Recuperação pontual do RDS (contínua) | 7 dias em dev, 14 em staging; 35 em produção | Voltar a um minuto exato |
| Banco e arquivos | AWS Backup, diário, em cofre com trava | 35 dias | Perda da instância ou do bucket |
| Banco e arquivos | Cópia do cofre em outra conta | 35 dias | Conta comprometida ou apagada |
| Arquivos | Versões anteriores no S3 | 90 dias | Arquivo apagado ou trocado por engano |
| Chaves | Secrets Manager | — | **Sem `FIELD_ENCRYPTION_KEYS`, saúde e MFA não abrem** |

O Redis não é copiado. Guarda filas e cache; os eventos ainda não despachados estão no banco.

!!! danger "As chaves precisam de cópia própria"
    O backup do banco não traz as chaves. Guarde `field-encryption-keys` e `pii-hmac-key` também fora da conta, em cofre com acesso de duas pessoas. Quem e onde: **A VALIDAR**.

## 2. Qual restauração usar

| Situação | Caminho |
|---|---|
| Registro apagado ou alterado por engano em uma escola | Seção 3 e copiar só o que falta para o banco atual |
| Dados corrompidos em todas as escolas | Seção 3 e trocar o banco |
| Instância perdida | Seção 3, a partir do último instante disponível |
| Conta comprometida | Restaurar do cofre da outra conta |

## 3. Restaurar o banco a um instante

O RDS sempre cria uma instância **nova**; a atual não é tocada.

1. Anote o instante do incidente, com fuso, e escolha um ponto anterior.
2. Se os dados ainda estão sendo corrompidos, pare a API e os workers (`desired_count = 0`).
3. Restaure:

    ```bash
    aws rds restore-db-instance-to-point-in-time \
      --source-db-instance-identifier alvorvia-<amb> \
      --target-db-instance-identifier alvorvia-<amb>-restaurado \
      --restore-time 2027-03-01T17:00:00Z \
      --db-subnet-group-name alvorvia-<amb> \
      --vpc-security-group-ids <sg-do-postgres> \
      --db-parameter-group-name alvorvia-<amb>-pg16 \
      --no-publicly-accessible --multi-az
    ```

4. Confira o banco restaurado, em uma tarefa `migrate` avulsa com `DATABASE_URL` apontando para ele:

    ```bash
    python -m ops.restore_drill check --incident-at 2027-03-01T14:00:00-03:00
    ```

    A conferência só lê. Falha se faltar uma escola ou se as chaves atuais não abrirem os campos cifrados. Informa quantas migrações faltam e a perda máxima em minutos.
5. Se houver migrações a aplicar, rode `migrate_schemas` no banco restaurado.
6. Aponte `url` e `direct_url` do segredo `database-app` e o `DB_HOST` do PgBouncer para a nova instância, e reinicie PgBouncer, API, workers e beat.
7. Confira uma escola na tela, religue os serviços e avise as escolas do intervalo perdido.
8. **Depois da volta no tempo:** compare os pagamentos do intervalo no painel do gateway. Uma baixa recebida depois do ponto restaurado não está mais no banco.
9. Mantenha a instância antiga até o fim da análise. Alinhe o estado do Terraform antes do próximo `apply`.

## 4. Restaurar um arquivo

Com as versões do S3, remova o marcador de exclusão ou copie a versão anterior sobre a atual. Para o bucket inteiro, use a restauração do AWS Backup em um bucket novo e copie de volta.

## 5. Teste de restauração

Trimestral (RNF-DIS-03), no staging, e antes de cada go-live. Tem duas partes:

1. **Recuperação do RDS:** seções 3.3 e 3.4, com o tempo medido do pedido até o `check`. É a medida do RTO.
2. **Cópia lógica:** prova que nada se perde entre copiar e restaurar.

    ```bash
    DATABASE_URL=<banco> python -m ops.restore_drill drill --bin <pasta-do-postgresql>
    ```

    Restaura em `<banco>_restore` e compara, tabela por tabela, linhas e conteúdo, além de restrições, índices, gatilhos, funções e sequências. No fim, apaga a cópia e o banco que criou. Recusa-se a rodar se `<banco>_restore` já existir.

O mesmo ciclo roda no CI, sobre o banco de testes (`ops/tests/test_restore_drill.py`).

### Resultados

Teste de 2026-12-27, na máquina de desenvolvimento, com dados fictícios:

| Banco | Tamanho | Linhas | Cópia | Restauração | Conferência | Campos cifrados lidos | Resultado |
|---|---|---|---|---|---|---|---|
| Volume (4.500 alunos) | 1.285 MB | 5.375.920 | 34,5 s | 78,8 s | 19,4 s | 0 | Igual |
| Escola fictícia | 321 MB | 889.813 | 6,5 s | 13,8 s | 4,4 s | 0 | Igual |
| Desenvolvimento | 18 MB | 2.118 | 1,0 s | 5,2 s | 1,6 s | 4 | Igual |

Só o banco de desenvolvimento tem campos cifrados gravados; nos outros dois, as chaves não foram postas à prova.

### Perda e tempo de recuperação

Ensaio de 2026-12-27, em um PostgreSQL próprio na máquina de desenvolvimento, com o WAL arquivado como no RDS e um sinal gravado por segundo. Banco de 1.218 MB; cópia de base em 56,6 s.

| Cenário | Perda de dados | Recuperação | Conferência |
|---|---|---|---|
| Servidor derrubado sem aviso e dados descartados | 42,4 s | 57,3 s | 0,6 s, sem problemas |
| Volta ao instante anterior a um erro | 0,5 s antes do instante pedido; o erro não voltou | 56,4 s | 0,4 s, sem problemas |

A perda depende do intervalo de envio do WAL: no ensaio, 60 s; na pior hipótese, quase esse intervalo inteiro. O tempo cresce com o tamanho do banco e com o WAL a reaplicar.

```bash
DATABASE_URL=<banco de teste> python -m ops.pitr_drill --bin <pasta-do-postgresql> --archive-seconds 60
```

Leva cerca de 8 minutos, em pasta temporária própria, que apaga no fim.

!!! warning "O que estes testes não provam"
    Mostram que o procedimento funciona, não que a meta foi atingida. O RPO de 15 min e o RTO de 4 h dependem do RDS: envio do WAL pela AWS, criação da instância, troca do endereço e decisão das pessoas. Só podem ser medidos no staging, que ainda não existe. **O item 4 do go/no-go continua aberto até lá.**

**No staging, meça assim:** anote a hora, derrube o acesso à instância, siga a seção 3 até a escola abrir na tela e anote de novo. A diferença é o RTO. O RPO é a hora da queda menos o `LatestRestorableTime`, confirmado pela última linha da auditoria que o `check` mostra.

## 6. Se a cópia diária falhar

1. No AWS Backup, abra o trabalho e leia a mensagem.
2. Rode uma cópia sob demanda com o mesmo plano.
3. Falha de permissão na cópia externa costuma ser a política do cofre de destino ou da chave KMS.
4. Enquanto não resolver, confira se a recuperação pontual do RDS está em dia (`LatestRestorableTime`).
