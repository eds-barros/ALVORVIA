# Rotação de chaves

| Chave | Troca de rotina | Efeito da troca |
|---|---|---|
| `field-encryption-keys` | Anual (**A VALIDAR**) | Nenhum, se seguir a seção 1 |
| `jwt-signing-key` | Anual (**A VALIDAR**) | Todos precisam entrar de novo |
| `django-secret-key` | Em suspeita | Links de redefinição de senha pendentes deixam de valer |
| `database-app` | Anual (**A VALIDAR**) | Reinício do PgBouncer, da API e dos workers |
| `vapid-private-key` | Só em suspeita | As famílias precisam reativar as notificações |
| `pii-hmac-key` | **Não troque** | Seção 2 |
| Chaves KMS | Automática, anual | Nenhum |

Em suspeita de exposição, troque de imediato e siga o [runbook de vazamento](incidentes.md#9-suspeita-de-vazamento-ou-acesso-indevido).

## 1. Campos cifrados

Protege dados de saúde e segredos de MFA (ADR-0013). `FIELD_ENCRYPTION_KEYS` é uma lista: a primeira chave cifra, e todas abrem.

1. Gere a chave nova em máquina segura:

    ```bash
    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    ```

2. Grave no segredo a lista `<nova>,<antiga>` e reinicie API, workers e beat. Espere **todas** as tarefas antigas saírem.
3. Recifre e confira:

    ```bash
    python manage.py rotate_field_keys
    python manage.py rotate_field_keys --check
    ```

    O comando pode ser interrompido e repetido.
4. Com o `--check` sem pendências, grave só `<nova>` e reinicie de novo.
5. **Guarde a chave antiga por 35 dias.** As cópias de segurança desse período só abrem com ela.

!!! danger "Nunca remova a chave antiga antes do passo 3"
    O que ainda depender dela fica ilegível, sem recuperação.

## 2. HMAC de CPF

O login por CPF compara códigos gerados com `pii-hmac-key`. Com outra chave, nenhum CPF já gravado é encontrado, e não há comando para recalcular. Se a chave vazar, trate como incidente: quem tiver a chave **e** o banco consegue testar CPFs. A troca exige desenvolver o recálculo antes.
