# ADR-0017: Escolher o gateway de pagamento do MVP por critérios objetivos e spike técnico

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-18); fornecedor final registrado após o spike |
| Data | 2026-12-18 |
| Decisores | Arquitetura, Product Owner |
| Requisitos relacionados | RF-FIN-004, RF-FIN-005, RF-FIN-006, RN-FIN-006, decisão Q-07, ADR-0009, ADR-0013, AV-03 |

## Contexto

O MVP precisa emitir **boleto registrado e PIX com QR Code dinâmico** e receber a confirmação de pagamento por webhook (baixa automática idempotente). A decisão Q-07 fixou que **cada tenant contrata o gateway em seu próprio nome** e o ALVORVIA apenas integra, sem intermediar recursos (evitando o enquadramento regulatório tratado em AV-03). A arquitetura (ADR-0009) já isola o fornecedor atrás da porta `PaymentGateway`, de modo que a escolha afeta o prazo do MVP e a experiência de implantação, mas não o modelo de domínio.

Características, tarifas e limites dos fornecedores mudam com frequência. As afirmações sobre fornecedores abaixo vêm de conhecimento geral de mercado e **não foram verificadas na documentação vigente**. Por isso a decisão final depende de um spike técnico.

## Decisão

1. Adotar **um gateway (instituição de pagamento com API própria)** no MVP, e não a integração direta com APIs bancárias.
2. Selecionar o fornecedor pelos **critérios eliminatórios e classificatórios** abaixo, validados em um **spike técnico de 1 semana no ciclo C4** (antes do início do ciclo Financeiro).
3. **Candidato preferencial:** Asaas. **Segundo candidato:** Efí (ex-Gerencianet). Pagar.me e Iugu ficam como alternativas, caso os dois primeiros sejam eliminados.
4. Integração direta com bancos (CNAB/APIs bancárias) fica para a **R2**, como segundo adaptador, para instituições que exigirem o próprio banco.

### Critérios eliminatórios (todos obrigatórios)

| # | Critério | Motivo |
|---|---|---|
| E1 | Conta em nome da instituição, com credencial própria por conta | Decisão Q-07; ALVORVIA não intermedeia recursos |
| E2 | Boleto registrado e PIX com QR dinâmico (cobrança com vencimento) via API | RF-FIN-004 |
| E3 | Webhook de confirmação com mecanismo verificável (assinatura, token ou mTLS) e reenvio | RN-FIN-006; ADR-0009 §3 |
| E4 | Ambiente sandbox utilizável sem contrato comercial prévio | Testes de contrato e CI |
| E5 | Cancelamento e alteração de vencimento/valor via API | Renegociação e cancelamento de matrícula |
| E6 | Identificador externo (nosso `charge_id`) aceito e devolvido no webhook | Idempotência `(provider, external_id)` |

### Critérios classificatórios (peso)

| Critério | Peso |
|---|---|
| Custo por boleto/PIX liquidado para o perfil de escola de 300–1.500 alunos (**A VALIDAR** com propostas comerciais) | 25% |
| Simplicidade do onboarding da instituição (abertura de conta, KYC, prazo) | 20% |
| Qualidade da API e documentação (idempotência, paginação, erros, SDK) | 20% |
| Suporte a cartão recorrente e débito automático (prepara RF-FIN-007 na R2) | 15% |
| Disponibilidade publicada (SLA) e histórico de incidentes | 10% |
| Complexidade de credencial (chave de API simples × certificado mTLS por tenant) | 10% |

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Gateway / instituição de pagamento (Asaas, Efí, Pagar.me, Iugu)** | API única para boleto, PIX e cartão; webhook padronizado; onboarding digital | Tarifa por transação; dependência de terceiro (mitigada pela porta) |
| API bancária direta (Banco do Brasil, Itaú, Sicoob, Inter etc.) | Instituição mantém o banco atual; tarifas negociadas | Um adaptador por banco; homologação bancária lenta; credenciais com certificado; inviável para o prazo do MVP |
| CNAB remessa/retorno | Universal entre bancos | Baixa assíncrona por arquivo (não atende baixa em tempo real), operação manual |
| Subconta/split pelo ALVORVIA | Onboarding único, receita adicional | Intermediação de recursos (AV-03), rejeitada em Q-07 |

**Por que o Asaas como preferencial:** o modelo de conta por instituição com chave de API simplifica a credencial por tenant (critério de 10%), há forte presença no segmento de escolas privadas de pequeno e médio porte, e a mesma API cobre boleto, PIX e cartão recorrente. **Todos esses pontos devem ser confirmados no spike.** O Efí é o segundo candidato pela maturidade da API PIX; o uso de certificado por conta (mTLS) aumenta a complexidade operacional por tenant.

## Consequências

**Positivas**

- Caminho mais curto para o ciclo Financeiro do MVP.
- A troca ou a adição de fornecedor exige apenas um novo adaptador (ADR-0009).

**Negativas / custos**

- A instituição precisa abrir conta no gateway escolhido; isso entra no checklist de onboarding do piloto.
- Instituições que exigem o próprio banco só serão atendidas na R2.

**Ações decorrentes**

- Spike no ciclo C4: criar conta sandbox, emitir boleto e PIX, receber e verificar webhook, testar cancelamento e reemissão; registrar a pontuação e o fornecedor escolhido na seção "Resultado do spike" deste ADR (complemento permitido, pois não altera o mérito da decisão). Se nenhum candidato passar nos critérios eliminatórios, abrir novo ADR.
- Documentar o adaptador em `docs/arquitetura/integracoes/<provedor>.md` na entrega do ciclo Financeiro.
- O Product Owner solicita propostas comerciais para o perfil do piloto.

## Referências

- [integracoes.md](../arquitetura/integracoes.md)
- [finance.md](../dados/modulos/finance.md)
- Decisão Q-07 em [descoberta.md](../requisitos/descoberta.md)

## Resultado do spike

_Parcial (2026-12-24):_ o adaptador do Asaas foi escrito a partir da documentação pública ([asaas.md](../arquitetura/integracoes/asaas.md)). A validação em sandbox e a pontuação dependem da conta a ser aberta pelo Product Owner. A produção está bloqueada até lá.
