# Comunicação (C3.1)

App `communication` (schema do tenant): comunicados segmentados, confirmação de leitura, notificação por e-mail, modelos de mensagem e preferências de notificação (RF-COM-001 a 003). Decisão de arquitetura: [ADR-0030](../adr/0030-publico-de-comunicados-e-fila-de-email.md).

## 1. Ciclo de vida do comunicado

```mermaid
stateDiagram-v2
    [*] --> draft: criar
    draft --> draft: editar
    draft --> [*]: excluir
    draft --> published: publicar (resolve o público)
    published --> archived: arquivar
```

- **Rascunho:** pode ser editado e excluído.
- **Publicado:** o público é gravado em `AnnouncementRecipient` e os e-mails entram na fila. O comunicado não muda mais.
- **Arquivado:** sai das caixas de entrada. As leituras e confirmações são mantidas.
- O campo **Visível até** (`expires_on`) também retira o comunicado da caixa de entrada após a data.

## 2. Público

| Filtro | Vazio | Preenchido |
|---|---|---|
| Unidades | Todas as unidades | Atribuições na unidade ou sem unidade (todas) |
| Perfis | Todos os perfis (exceto Suporte) | Atribuições vigentes desses perfis |
| Turmas | Sem restrição | Só professores com alocação vigente nas turmas; as unidades passam a ser as das turmas |

Só membros **ativos** do tenant recebem. Alunos e responsáveis entram quando houver matrícula (C4) e portal (C3.2). A contagem prévia está em `POST /audience-preview/`.

## 3. E-mail e preferências

- **Modelo de mensagem.** A publicação usa o modelo `announcement.published`, semeado na migração `0002` e editável em `/app/comunicacao/modelos`. As variáveis são `${name}`, `${title}` e `${body}`. Sem modelo ativo, vale o texto padrão.
- **Preferências.** Ficam por usuário, categoria e canal, e a ausência de registro equivale a ativo. Quem desliga o e-mail continua vendo o comunicado em `/app/comunicados`.
- **Lembretes de pagamento (C6.4).** A categoria `billing` é separada de `payments` (confirmações): dá para desligar os lembretes e manter o aviso de pagamento recebido.
- **Calendário de provas.** A categoria `exams` avisa quando uma prova é publicada, alterada ou retirada ([academico.md §10](academico.md#10-calendario-de-provas)).
- **Privacidade e dados pessoais (C7.1).** A categoria `privacy` avisa o Encarregado de um pedido novo e o titular da resposta, só com o protocolo ([privacidade.md](privacidade.md)).
- **Ocorrências (C10.2).** A categoria `occurrences` avisa quem responde pelo aluno quando uma ocorrência é comunicada ou cancelada, sem o conteúdo ([pedagogico.md](pedagogico.md)).
- **Canal push (C3.2).** O navegador inscrito recebe a notificação na publicação. Detalhes em [portal.md §5](portal.md#5-notificacoes-push-rf-com-002).
- **Envio.** Detalhes no ADR-0030:
  - `EmailDelivery` em fila;
  - tarefa `send_pending_emails` após o commit, mais a varredura `send_pending_emails_all_tenants` (60 s);
  - até 5 tentativas;
  - endereço lido no envio.

## 4. API (`/api/v1/communication/`)

| Rota | Métodos | Permissão |
|---|---|---|
| `announcements/` | GET, POST | `announcement.view` / `announcement.manage` |
| `announcements/{id}/` | GET, PUT, DELETE | idem |
| `announcements/{id}/publish/`, `archive/` | POST | `announcement.manage` |
| `announcements/{id}/recipients/` | GET | `announcement.view` |
| `audience-preview/`, `audience-options/` | POST, GET | `announcement.manage` |
| `inbox/`, `inbox/summary/`, `inbox/{id}/read/`, `inbox/{id}/acknowledge/` | GET, POST | próprio usuário |
| `preferences/` | GET, PUT | próprio usuário |
| `push/config/`, `push/subscriptions/` | GET, POST, DELETE | próprio usuário (C3.2) |
| `templates/`, `templates/{id}/` | GET, POST, PUT | `template.manage` |

Todas exigem o módulo `communication` contratado (`module_not_enabled`, 403). Escopo por unidade: ver [matriz de permissões](../seguranca/matriz-permissoes.md).

Erros de domínio (422):

| Código | Situação |
|---|---|
| `announcement_not_draft` | Alterar ou publicar o que já foi publicado |
| `announcement_not_published` | Arquivar o que não está publicado |
| `audience_empty` | Ninguém corresponde ao público |
| `audience_too_large` | Público acima de 20.000 |
| `ack_not_required` | Confirmar comunicado que não pede confirmação |
| `duplicate_code` | Código de modelo já usado |
| `code_immutable` | Alterar o código de um modelo |
| `template_syntax` | Variável mal formada no modelo |
| `push_endpoint_not_allowed` | Endpoint de push fora dos serviços conhecidos |
| `push_keys_invalid` | Chaves da assinatura com tamanho inválido |

## 5. Telas

- `/app/comunicacao`: lista com filtro por situação, criação e acompanhamento de leitura.
- `/app/comunicacao/{id}`: dados do comunicado, publicação (com a contagem de destinatários), arquivamento e leitura por destinatário.
- `/app/comunicacao/modelos`: modelos de mensagem.
- `/app/comunicados`: caixa de entrada de qualquer usuário, com confirmação de leitura e preferências.

## 6. Interfaces novas de outros módulos

| Módulo | Função |
|---|---|
| `access` | `users_with_roles(role_codes, unit_ids, on)`, `visible_roles()` |
| `identity` | `active_member_contacts(tenant_id, user_ids)` |
| `curriculum` | `class_group_units`, `class_group_teacher_ids`, `open_class_groups` |
| `people` | `teacher_user_ids` |
| `institution` | `active_units` |

## 7. Desvios do modelo de dados

| Modelo de dados (R1) | Implementado | Motivo |
|---|---|---|
| `Announcement.audience` (jsonb) | `unit_ids`, `role_codes`, `class_group_ids` (arrays) | Filtro e índice por unidade no escopo ABAC |
| `NotificationTemplate` versionado | `MessageTemplate` com código estável, sem versões | O envio grava o texto já renderizado em `EmailDelivery` |
| `Notification` (todos os canais) | `EmailDelivery` e `PushDelivery` (C3.2) | Uma fila por canal; o push guarda só título, resumo e caminho |
| `AnnouncementRecipient.student_id` | Ausente | Depende de matrícula e portal |
