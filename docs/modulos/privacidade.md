# Privacidade (ciclo C7.1)

App `apps.privacy`, no schema do tenant. Faz parte do núcleo: não depende de módulo contratado, exceto a parte do portal, que exige `portal`.

- Requisitos: RF-CAD-016, RF-POR-011; RN-CAD-007, RN-LGPD-002 a 004, 006 e 007.
- Histórias: HU-CAD-008 e HU-POR-004. Telas: T-190 e T-430. Fluxo: [F-10](../ux/fluxos.md#f-10-direitos-do-titular-lgpd).
- Modelo de dados: [dados/modulos/privacy.md](../dados/modulos/privacy.md). Dicionário: [dados/dicionario/privacy.md](../dados/dicionario/privacy.md).
- Decisão: [ADR-0044](../adr/0044-direitos-do-titular-por-registro-de-fontes.md).

## 1. O que foi entregue

| Entrega | API (`/api/v1/privacy/`) | Tela |
|---|---|---|
| Fila de pedidos por prazo; registro de pedido recebido fora do portal | `requests/`, `requests/summary/` | `/app/privacidade` |
| Atendimento: relatório, eliminação, resposta, recusa e histórico | `requests/{id}/`, `/start/`, `/report/`, `/files/{pdf\|json}/`, `/erase/`, `/answer/`, `/reject/` | `/app/privacidade/{id}` |
| Termos por finalidade e versão; quem autorizou; revogação pela escola | `terms/`, `terms/{id}/retire/`, `terms/{id}/consents/`, `consents/{id}/revoke/` | `/app/privacidade/termos` |
| Portal: autorizações, pedidos, resposta e arquivos | `portal/`, `portal/requests/`, `portal/requests/{id}/files/{pdf\|json}/`, `portal/consents/`, `portal/consents/{id}/revoke/` | `/portal/privacidade` |
| Aviso de pedido em aberto ou fora do prazo | `requests/summary/` | Painel de início |

## 2. Atendimento de um pedido

```mermaid
stateDiagram-v2
    [*] --> open: titular pede ou a escola registra
    open --> in_progress: início, relatório ou eliminação
    in_progress --> answered: resposta
    open --> answered: resposta (correção e informação)
    open --> rejected: recusa com motivo
    in_progress --> rejected: recusa com motivo
    answered --> [*]: arquivos apagados no prazo
```

| Tipo | Antes de responder |
|---|---|
| Acesso e portabilidade | Gerar o relatório |
| Eliminação | Eliminar os dados |
| Correção e informação | Nada; o titular precisa explicar o que quer |

- **Prazo:** `privacy.request_days`, 15 dias (**A VALIDAR — AV-01**). O pedido guarda o prazo do dia em que foi aberto.
- **Um pedido por vez:** o mesmo titular não abre dois pedidos do mesmo tipo ao mesmo tempo (409 `privacy_request_running`).
- **Avisos:** o Encarregado é avisado do pedido; sem ninguém nesse perfil, o Administrador. O titular é avisado da resposta. As mensagens levam só o protocolo.
- **Histórico:** cada passo é gravado e não muda.

## 3. Quem pode pedir

O titular maior de idade pede por si. Pelo menor, pede o responsável **legal** com vínculo vigente e sem restrição de acesso; o menor não pede sozinho. Fora disso, a API responde 404.

O direito é conferido de novo no relatório, na resposta e em cada download. Se o vínculo mudou, a escola recusa e explica (409 `privacy_requester_not_entitled`).

O vínculo familiar com acesso restrito por decisão judicial não entra no relatório de ninguém. Quem atende vê um aviso para consultar o Jurídico.

## 4. Relatório

PDF para leitura e JSON para outro sistema, com o mesmo conteúdo, reunido das fontes registradas em `apps.core.personal_data`: cadastro, acesso, matrícula, diário e notas, financeiro, comunicação, importação e privacidade. Os arquivos somem `privacy.report_days` depois da resposta (15 dias, **A VALIDAR — AV-09**), pela tarefa diária `privacy-close-expired`. Geração e download ficam na auditoria.

## 5. Eliminação

Impedem a eliminação:

| Código | Situação |
|---|---|
| `active_student`, `active_teacher`, `active_staff` | Vínculo ativo com a escola |
| `guardian_of_active_student` | Responsável por aluno ativo |
| `open_pre_enrollment` | Pré-matrícula em análise |
| `payer_of_active_enrollment` | Paga matrícula em andamento |
| `open_installments` | Parcela em aberto |
| `open_privacy_request` | Outro pedido em andamento |

Sem impedimento, todos os módulos eliminam na mesma transação. Nome, nascimento, CPF e documentos de identificação só ficam se algum módulo declarar registro a manter. O resultado aparece no pedido, dividido em eliminado e mantido.

Quem pediu a eliminação dos próprios dados mantém o acesso ao portal até o fim do prazo do relatório, para ler a resposta. Depois, o acesso à escola é encerrado. Quem também trabalha na escola não perde o acesso por essa rotina.

A anonimização pelo cadastro (`/people/{id}/anonymize/`) usa o mesmo registro e as mesmas regras.

## 6. Consentimentos

- Um termo por finalidade, por exemplo uso de imagem. Texto novo cria a próxima versão, e a família decide de novo.
- O aceite guarda data, versão, canal, IP, navegador e o hash do texto.
- Revogar vale para a finalidade inteira, a qualquer tempo, no portal ou pela escola (com o motivo).
- O sistema registra a autorização; ainda não impede o uso da imagem em comunicados. **A VALIDAR** com o DPO quais usos dependem de consentimento.

## 7. Como incluir um módulo novo

Crie `apps/<app>/personal_data.py` com uma `PersonalDataSource` e registre-a no `ready()` do app com `register_personal_data`. Implemente `collect` e `erase`; `blockers`, `retentions` e `review_notes` são opcionais. Todo campo classificado como dado pessoal deve aparecer em `collect` ou ter o motivo da ausência explicado na revisão.

## 8. Limites e riscos

- A trilha de auditoria não é apagada e pode citar valores antigos gravados antes desta entrega. **A VALIDAR (AV-01).**
- A conta global (e-mail de login) permanece, porque pode servir a outra escola (ADR-0004). **A VALIDAR.**
- Mensagens já enviadas a responsáveis que citam o aluno não são apagadas.
- No S3 com versionamento, a versão antiga do arquivo expira em 90 dias.
- A eliminação dos dados de uma escola inteira (RN-LGPD-005) não faz parte desta entrega.
