# ADR-0018: Escolher o provedor de assinatura eletrônica de contratos por critérios objetivos e spike técnico

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-18); fornecedor final registrado após o spike |
| Data | 2026-12-18 |
| Decisores | Arquitetura, Product Owner, Jurídico |
| Requisitos relacionados | RF-MAT-006, decisão Q-09, ADR-0009, ADR-0012, AV-05 |

## Contexto

O contrato de prestação de serviços educacionais é gerado na matrícula e precisa ser assinado pelo responsável financeiro (e, quando aplicável, pelo aluno maior e pela instituição). A decisão Q-09 definiu **assinatura eletrônica avançada via provedor externo**. A porta `SignatureProvider` (ADR-0009) isola o fornecedor.

**Ponto jurídico:** a Lei 14.063/2020 classifica as assinaturas em simples, avançada e qualificada para interações com entes públicos. Para contratos entre particulares, a MP 2.200-2/2001 (art. 10, §2º) admite outros meios de comprovação de autoria e integridade aceitos pelas partes. O **nível mínimo exigido** para contratos educacionais e a validade como título executivo continuam **A VALIDAR** com o jurídico (AV-05). A decisão abaixo não depende dessa resposta, porque todos os candidatos oferecem pelo menos a modalidade avançada com trilha de evidências.

As afirmações sobre fornecedores vêm de conhecimento geral de mercado e **não foram verificadas na documentação vigente**.

## Decisão

1. Adotar um **provedor nacional de assinatura eletrônica com API e webhook**, com conta em nome da instituição (credenciais por tenant, coerente com Q-07 e ADR-0009).
2. Selecionar pelos critérios abaixo em um **spike técnico de 3 dias no ciclo C3**, antes do ciclo Matrícula.
3. **Candidato preferencial:** ZapSign, por escolha do Product Owner em 2026-12-29 (ver a seção 4 do resultado do spike). **Segundo candidato:** Clicksign. D4Sign e DocuSign ficam como alternativas.
4. O documento assinado e o relatório de evidências são **copiados para o S3 do tenant** (ADR-0012), e a validade do contrato não depende da permanência do arquivo no provedor.

### Critérios eliminatórios

| # | Critério |
|---|---|
| E1 | API para criar envelope com múltiplos signatários e ordem de assinatura |
| E2 | Webhook de eventos (visualizado, assinado, recusado, expirado) com verificação de autenticidade |
| E3 | Autenticação do signatário além do e-mail (SMS, WhatsApp, selfie ou documento) para compor assinatura avançada |
| E4 | Download do PDF assinado e do log de evidências (IP, data/hora, hash) |
| E5 | Sandbox sem contrato prévio |
| E6 | Tratamento de dados no Brasil ou cláusula contratual compatível com a LGPD (**A VALIDAR** com DPO, AV-01) |

### Critérios classificatórios (peso)

| Critério | Peso |
|---|---|
| Custo por envelope no volume de rematrícula (pico concentrado em 4–8 semanas; **A VALIDAR** com propostas) | 30% |
| Experiência do signatário em celular, sem criar conta | 25% |
| Qualidade da API e da documentação | 20% |
| Suporte a assinatura qualificada ICP-Brasil (caso AV-05 a exija) | 15% |
| Disponibilidade e suporte | 10% |

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Provedor nacional (Clicksign, ZapSign, D4Sign)** | API em português, autenticação por WhatsApp/SMS, foco no mercado brasileiro | Tarifa por envelope |
| Provedor global (DocuSign) | Robustez, ampla adoção corporativa | Custo maior para o perfil escolar; experiência menos adaptada ao responsável brasileiro |
| Aceite eletrônico próprio (checkbox + log no portal) | Custo zero, sem dependência | Prova mais frágil; não atende a decisão Q-09 de assinatura avançada |
| Assinatura qualificada ICP-Brasil obrigatória | Máxima força probatória | Exige certificado digital do responsável; inviável para o público |

**Por que a Clicksign como preferencial:** presença consolidada no mercado educacional brasileiro, API madura com webhooks, autenticação do signatário por múltiplos canais e opção de certificado ICP-Brasil. A ZapSign é a segunda opção, com custo potencialmente menor. Ambos os pontos devem ser **confirmados no spike e nas propostas comerciais**.

## Consequências

**Positivas**

- Contrato assinado no celular do responsável, sem deslocamento à escola (ganho direto na rematrícula).
- A troca de fornecedor fica restrita ao adaptador; o histórico permanece no S3.

**Negativas / custos**

- Custo por envelope repassado à instituição (contrato próprio com o provedor).
- Se AV-05 exigir assinatura qualificada, será preciso rever o fluxo (o critério classificatório de 15% reduz esse risco).

**Ações decorrentes**

- Spike no ciclo C3; registrar a pontuação e o fornecedor escolhido na seção "Resultado do spike" deste ADR antes do ciclo Matrícula (C4). Se nenhum candidato passar nos critérios eliminatórios, abrir novo ADR.
- Fallback operacional: o contrato pode ser assinado em papel, digitalizado e registrado com `provider = "manual"` e status `signed` (regra acrescentada em [enrollment.md](../dados/modulos/enrollment.md)).

## Referências

- [integracoes.md](../arquitetura/integracoes.md)
- [enrollment.md](../dados/modulos/enrollment.md)
- Lei 14.063/2020; MP 2.200-2/2001

## Resultado do spike

Data: 2026-12-21 (ciclo C3.4). **Situação: parcial.** A parte técnica foi concluída; a escolha final do fornecedor depende de sandbox e de propostas comerciais.

### 1. Parte técnica (concluída)

A porta `SignatureProvider` e o adaptador `FakeSignatureProvider` ficam em `backend/apps/enrollment/adapters/signature.py` (movidos de `apps/core` na C4.2), com teste de contrato em `apps/enrollment/tests/test_signature.py`.

| Operação da porta | Critério coberto |
|---|---|
| `create_envelope` (signatários com ordem, métodos de autenticação e prazo; idempotente por `external_ref`) | E1, E3 |
| `parse_webhook` (HMAC-SHA256 com comparação em tempo constante; eventos visualizado, assinado, recusado, expirado e concluído) | E2 |
| `download` (PDF assinado e log de evidências com hash do documento) | E4 |
| `get_envelope` / `cancel_envelope` | Consulta e cancelamento |

```mermaid
sequenceDiagram
    participant M as Matrícula (C4)
    participant P as SignatureProvider
    participant F as Fornecedor
    participant W as Webhook
    M->>P: create_envelope(contrato, signatários em ordem)
    P->>F: cria envelope (tarefa Celery)
    F-->>W: eventos assinados (visualizado, assinado, concluído)
    W->>P: parse_webhook (verifica HMAC)
    P-->>M: evento de domínio
    M->>P: download()
    P-->>M: PDF assinado + evidências, copiados para o S3 do tenant
```

### 2. Comparação de fornecedores (A VALIDAR)

A pontuação abaixo é **preliminar**. Ela vem de conhecimento geral de mercado e **não foi conferida na documentação vigente nem em sandbox**: nenhuma conta foi criada e nenhuma API externa foi chamada neste spike. Cada célula precisa ser confirmada.

| Critério | Clicksign | ZapSign | D4Sign | DocuSign |
|---|---|---|---|---|
| E1 a E5 (API, webhook, autenticação extra, evidências, sandbox) | Provável | Provável | Provável | Provável |
| E6 (dados no Brasil / LGPD) | A VALIDAR (DPO) | A VALIDAR (DPO) | A VALIDAR (DPO) | A VALIDAR (DPO; provedor global) |
| Custo no pico de rematrícula (30%) | A VALIDAR (proposta) | A VALIDAR (proposta) | A VALIDAR (proposta) | Tende a ser maior |
| Experiência no celular sem conta (25%) | Alta (esperada) | Alta (esperada) | Média (esperada) | Média (esperada) |
| API e documentação (20%) | Alta (esperada) | Alta (esperada) | Média (esperada) | Alta (esperada) |
| ICP-Brasil (15%) | Oferece (a confirmar) | A confirmar | A confirmar | Oferece (a confirmar) |
| Disponibilidade e suporte (10%) | A VALIDAR | A VALIDAR | A VALIDAR | A VALIDAR |

**Recomendação:** manter a **Clicksign** como primeira opção e a **ZapSign** como segunda, como já previsto. A escolha definitiva fica para depois de três passos:

1. Abrir conta de sandbox nas duas, com credenciais da instituição piloto.
2. Rodar o teste de contrato do adaptador real contra cada sandbox.
3. Receber as propostas comerciais para o volume de rematrícula.

### 3. Pendências antes do C4

- Sandbox e propostas comerciais da Clicksign e da ZapSign (Product Owner).
- AV-05: nível mínimo de assinatura e validade como título executivo (Jurídico).
- AV-01 / E6: local de tratamento dos dados e cláusulas de LGPD (DPO).
- Implementar o adaptador real, depois do sandbox.

### 4. Situação na C4.2 (2026-12-23)

- **Pronto:** fluxo completo do contrato, webhook `/api/v1/webhooks/<provider>/<tenant_token>/`, varredura, novas tentativas e contingência em papel ([ADR-0033](0033-contrato-por-modelo-e-assinatura-assincrona.md)), exercitados com o adaptador falso.
- **Falta:** o adaptador real. Ele não foi escrito sem sandbox porque a API dos fornecedores não foi verificada.
- **Ao integrar:** registrar o adaptador em `adapters/registry.py`, rodar o teste de contrato contra o sandbox, conferir se o provedor devolve o hash do documento original (exigido por `_sync`) e criar a tela de credenciais.

### 4. ZapSign no ambiente de testes (2026-12-29 e 30)

O Product Owner abriu a conta na ZapSign, que passa a ser a primeira opção. A Clicksign fica como alternativa; trocar exige só outro adaptador.

| Critério | Resultado |
|---|---|
| E1 (envio, signatários e ordem) | Envio com um signatário confirmado; ordem entre vários não testada |
| E2 (avisos) | Adaptador pronto; aviso real exige endereço público |
| E3 (autenticação extra) | Confirmado: código por e-mail |
| E4 (PDF assinado e evidências) | Confirmado: hash do original igual ao enviado, PDF assinado e relatório com data, IP e código por e-mail |
| E5 (ambiente de testes) | Confirmado |
| E6 (LGPD) | **A VALIDAR** (DPO) |

Faltam a proposta comercial e a confirmação do plano que inclui a API. Detalhes: [zapsign.md](../arquitetura/integracoes/zapsign.md).
