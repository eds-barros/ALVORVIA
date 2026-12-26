# Portal do aluno e do responsável (C3.2)

Shell PWA do portal (RF-POR-001, RF-POR-004, RNF-USA-02) e entrega de notificações push (RF-COM-002). Decisões de base: [ADR-0019](../adr/0019-pwa-offline-e-cache.md) (PWA) e [ADR-0030](../adr/0030-publico-de-comunicados-e-fila-de-email.md) (fila de entrega).

## 1. Quem usa e como entra

- O login é o mesmo do backoffice, no host da instituição.
- Usuários cujos perfis são **só** Aluno e/ou Responsável vão do `/app` para `/portal` (`isPortalOnly`).
- Quem também tem perfil de backoffice continua no `/app` e pode abrir `/portal`.
- O portal exige o módulo `portal` contratado. Os avisos e o push exigem também o módulo `communication`.

```mermaid
flowchart LR
    L[Login no host da instituição] --> A{/app}
    A -->|só aluno/responsável| P[/portal]
    A -->|algum perfil de backoffice| B[Backoffice]
    P --> C[GET /api/v1/portal/context/]
    C --> S[Seletor de aluno]
    C --> I[Seletor de instituição]
```

## 2. Alunos visíveis (HU-POR-001)

`GET /api/v1/portal/context/` lista os alunos que o usuário acompanha:

- o próprio aluno, se a pessoa do usuário for aluno (`relationship = self`);
- alunos com vínculo de responsável (`GuardianshipLink`) **vigente** na data;
- **exceto** vínculos com acesso restrito por decisão (RN-CAD-005) e pessoas anonimizadas.

`GET /api/v1/portal/students/{id}/` responde **404** para qualquer aluno fora dessa lista. O 404 não revela se o aluno existe.

O aluno escolhido fica no cookie `alvorvia_portal_student`, que é só uma preferência: cada página confere o vínculo de novo pelo contexto.

## 3. Seletor de instituição

- `context` devolve as instituições em que o usuário tem vínculo ativo, com o domínio principal.
- Trocar de instituição leva ao portal do outro host. Cada instituição tem sessão própria (ADR-0023), então pode ser preciso entrar de novo.

## 4. PWA (ADR-0019)

| Item | Implementação |
|---|---|
| Manifest | `src/app/manifest.ts`: `start_url=/portal`, `display=standalone`, ícones SVG (`any` e `maskable`) |
| Service worker | `public/sw.js`, registrado pelo layout do portal |
| Cache | Só o app shell estático (`/_next/static/`, `/icons/`), com *stale-while-revalidate* e versão por deploy |
| Sem rede | Navegação mostra `/offline.html`; a faixa `OfflineBanner` avisa no app aberto |
| Dados pessoais | Páginas e API **nunca** são cacheadas (`Cache-Control: no-store` no BFF e no `portal/context/`) |

## 5. Notificações push (RF-COM-002)

```mermaid
sequenceDiagram
    participant N as Navegador
    participant API as API (communication)
    participant W as Worker Celery
    participant PS as Serviço de push (FCM, Mozilla, Apple, WNS)
    N->>API: GET push/config/ (chave pública VAPID)
    N->>N: pushManager.subscribe
    N->>API: POST push/subscriptions/ (endpoint + chaves)
    API->>API: publicação gera PushDelivery (preferência push ativa)
    W->>PS: POST cifrado (aes128gcm) + VAPID
    PS-->>N: push
    N->>N: showNotification; toque abre /portal/avisos
```

- **Implementação** (`apps/communication/webpush.py`):
  - RFC 8291 (`aes128gcm`) e RFC 8292 (VAPID ES256), com `cryptography` e `PyJWT`, sem dependência nova;
  - o endpoint só é aceito se for HTTPS de um serviço de push conhecido (`ALLOWED_PUSH_HOSTS`), o que protege contra SSRF.
- **Conteúdo da notificação:** título e as primeiras 140 letras do texto. O toque só abre caminhos da própria origem.
- **Respostas do serviço de push:**
  - 404 ou 410 remove a assinatura;
  - outras falhas são reenviadas, até 5 tentativas;
  - sem chave VAPID configurada, o push fica desligado e as entregas são descartadas.
- **Chaves:** `manage.py generate_vapid_keys`. Em AWS, ficam no segredo `vapid-private-key` ([terraform.md](../infraestrutura/terraform.md)).

## 6. Telas

| Rota | Conteúdo |
|---|---|
| `/portal` | Aluno selecionado (parentesco, RA, unidade), frequência e última nota (C8.2, §8), rematrícula, próxima prova, próxima parcela e resumo de avisos |
| `/portal/academico` | Calendário de provas, notas, boletim e frequência ([academico.md](academico.md)) |
| `/portal/avisos` | Avisos com leitura e confirmação; ativar ou desativar notificações neste aparelho |
| `/portal/mais` | Acesso a Meus dados, instituições do usuário e preferências de notificação |
| `/portal/dados` | Meus dados: identificação, contatos, endereço e contatos de emergência (C8.1, §7) |
| `/portal/financeiro` | Parcelas, PIX e boleto. Só para o responsável financeiro (C6.3, [financeiro.md](financeiro.md)) |

A área Acadêmico aparece no menu quando o módulo está contratado; a área Financeiro, só para quem paga alguma matrícula.

## 7. Meus dados (C8.1)

Atende RF-POR-006 e HU-POR-003. Decisão: [ADR-0046](../adr/0046-meus-dados-direto-e-campos-criticos-com-aprovacao.md). O código fica no app `people` (`self_service.py`, `api/my_data_views.py`).

| Dado | Como muda |
|---|---|
| Contatos, endereço principal e contatos de emergência do aluno | Na hora, com auditoria |
| Nome civil, nome social, nascimento, CPF, RG e filiação | Pedido à Secretaria, com comprovante opcional |

**Quem edita:** a própria pessoa e, pelo aluno menor, o responsável legal. O aluno menor vê a orientação de pedir ao responsável. Para os demais, a API responde 404.

```mermaid
stateDiagram-v2
    [*] --> pending: família pede no portal
    pending --> approved: Secretaria aprova (ficha atualizada)
    pending --> rejected: Secretaria recusa, com motivo
    pending --> cancelled: quem pediu desiste (comprovante removido)
```

- Há um pedido pendente por pessoa. Os valores pedidos são apagados na decisão.
- Na aprovação valem as regras do cadastro. Se o CPF já for de outra pessoa, só a Secretaria vê esse aviso.
- Quem pediu recebe um aviso, na categoria "Privacidade e dados pessoais", sem os dados alterados.
- O endereço pode ser salvo de uma vez para os alunos de quem a pessoa cuida.
- O e-mail principal da lista de contatos também atualiza o e-mail da ficha. O e-mail de login não muda.
- A consulta de CEP no portal aceita 30 chamadas por minuto por usuário (`THROTTLE_ADDRESS_LOOKUP`).

| Rota da API (`/api/v1/people/`) | Uso |
|---|---|
| `portal/`, `portal/{id}/` | Pessoas que o usuário edita e os dados de cada uma |
| `portal/{id}/contacts/`, `address/`, `emergency-contacts/` | Alteração direta |
| `portal/{id}/changes/`, `portal/changes/{id}/cancel/` | Pedir e cancelar |
| `change-requests/`, `summary/`, `{id}/`, `{id}/approve/`, `{id}/reject/` | Fila da Secretaria (`people.person.manage`) |

No backoffice, a fila fica em **Pessoas > Alterações pedidas** (`/app/pessoas/alteracoes`), e o painel de início mostra quantos pedidos aguardam. O detalhe avisa quando quem pediu deixou de responder pelo aluno.

**A VALIDAR:** lista de campos críticos, inclusive o nome social (Product Owner); apagamento dos valores após a decisão (DPO); mudança de endereço e de contatos de emergência por um só responsável em disputa de guarda (Jurídico).

## 8. Resumo acadêmico no Início (C8.2)

Atende RF-POR-002 e a tela T-401. A API é `GET /api/v1/academic/portal/students/{id}/summary/`, com o mesmo vínculo exigido no boletim.

| Informação | Regra |
|---|---|
| Período | O da matrícula em andamento. Sem ela, o cartão mostra só o acesso a provas, notas e frequência. |
| Frequência | Presença até hoje. A partir de metade do limite de faltas, aparece o percentual já usado. |
| Última nota | A última etapa fechada, com disciplina e etapa. Nota parcial não aparece, como no boletim (UX-Q03). |
| Parecer descritivo | O Início diz só "Parecer", porque o texto pode citar saúde. O conteúdo fica no boletim. |

A escolha do plano de pagamento na rematrícula está em [matricula.md](matricula.md#9-rematricula-c43).
