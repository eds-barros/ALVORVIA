# Adaptador ZapSign

Implementa a porta `SignatureProvider` (`apps/enrollment/adapters/zapsign.py`). Decisões: [ADR-0018](../../adr/0018-provedor-assinatura-eletronica.md) e [ADR-0033](../../adr/0033-contrato-por-modelo-e-assinatura-assincrona.md).

!!! warning "Homologação em andamento"
    O ciclo completo foi conferido no ambiente de testes em 2026-12-30: envio, assinatura por uma pessoa com código por e-mail, consulta, PDF assinado, repetição e cancelamento. Falta receber um aviso real. Até lá, a produção fica bloqueada (`SIGNATURE_ALLOW_PRODUCTION=False`).

## 1. Fluxo

```mermaid
sequenceDiagram
    participant M as enrollment (Celery)
    participant Z as ZapSign
    participant R as Responsável
    M->>Z: PDF, prazo e signatário
    Z->>R: e-mail com o link
    R->>Z: assina na tela, com código recebido por e-mail
    Z->>M: aviso (só o identificador é usado)
    M->>Z: consulta e baixa o PDF assinado
    M->>M: confere o hash do original e arquiva
```

Sem o aviso, a varredura consulta o contrato de hora em hora.

## 2. O que usamos

| Item | Valor |
|---|---|
| Testes / produção | `https://sandbox.api.zapsign.com.br/api/v1` / `https://api.zapsign.com.br/api/v1` |
| Autenticação | `Authorization: Bearer`, com a chave da conta da escola |
| Signatário | Assinatura na tela mais código por e-mail (`assinaturaTela-tokenEmail`); nome e e-mail travados |
| Aviso | `POST /api/v1/webhooks/zapsign/<token>/`, com o segredo no cabeçalho `X-Webhook-Token` |
| Cadastro do aviso | `POST /user/company/webhook/`, com todos os eventos e o cabeçalho; troca de chave usa `DELETE /user/company/webhook/delete/` |
| Resposta ao aviso | Só HTTP 200 conta; qualquer outra gera reenvio |
| Evidências guardadas | Hash do original e, por signatário, nome, e-mail, autenticação, data e IP |
| Limite | 500 requisições por minuto |

## 3. Diferenças entre a documentação e o ambiente de testes

| Ponto | Documentação | Observado |
|---|---|---|
| Situação após cancelar | `rejected` | `recusado`, igual à recusa do signatário |
| Prazo vencido | Evento `doc_expired` | O documento segue `pending`. O sistema encerra o contrato e cancela o documento |
| Hash do original | Não citado | `original_file_hash`, SHA-256 igual ao do arquivo enviado |
| Busca por `external_id` | Não citada | O filtro é ignorado; buscamos por e-mail e comparamos a referência |
| Listagem | Cache de 60 segundos | Confirmado: repetir antes disso duplica o documento. A nova tentativa espera ao menos 2 minutos |

## 4. Configurar

A chave fica em uma variável de ambiente, nunca na linha de comando:

`manage.py configure_signature --schema <schema> --provider zapsign --token-env ZAPSIGN_SANDBOX_TOKEN`

O comando gera o segredo e cadastra o aviso na conta da escola. Ao trocar a configuração, apaga o aviso anterior, que passaria a receber 404. Se a ZapSign recusar o cadastro, nada muda no sistema. Em endereço local (`http`), o aviso não é cadastrado e vale a varredura.

A tela de configuração ainda não existe.

## 5. A confirmar

- O PDF assinado traz, na última página, o relatório da ZapSign: e-mail, telefone, IP, dispositivo e **localização aproximada** do signatário. A coleta desses dados precisa constar do aviso de privacidade: **A VALIDAR** (DPO).
- A trilha separada (`signer-log`) respondeu 403 nesta conta. Não é usada: o relatório do PDF basta.
- Aviso real, em um endereço público.
- Plano que inclui a API em produção e custo do código por e-mail (comercial da ZapSign).
- Nível de assinatura exigido, AV-05 (Jurídico). Local de tratamento dos dados, AV-01 (DPO): os arquivos do ambiente de testes ficam na Amazon S3, em região não informada.
