# ADR-0041: Emitir uma cobrança por parcela no gateway, conferir o pagamento por consulta e baixar sozinho só o valor certo

| Campo | Valor |
|---|---|
| Status | Proposto |
| Data | 2026-12-24 |
| Decisores | Arquitetura, Product Owner, Financeiro, DPO |
| Requisitos relacionados | RF-FIN-004, RF-FIN-005, RF-POR-003, RN-FIN-006, RN-FIN-010, HU-FIN-002, HU-FIN-003, HU-POR-002, ADR-0009, ADR-0017, ADR-0040 |

## Contexto

A escola quer emitir boleto e PIX na própria conta do gateway e receber a baixa sem digitação (Q-07). A parcela muda depois de emitida (desconto, vencimento, saída do aluno), o aviso do gateway pode chegar repetido, atrasado ou nunca, e o valor pago pode divergir do devido. Os adaptadores reais ainda não foram testados em sandbox, porque a conta depende do Product Owner.

## Decisão

1. **Uma cobrança vigente por parcela**, com boleto e PIX juntos. O banco garante a unicidade.
2. **A cobrança acompanha a parcela.** Se valor, vencimento ou encargos mudam, a antiga é cancelada no gateway e só depois outra é emitida.
3. **A emissão é automática** `finance.charge_lead_days` dias antes do vencimento (10 por padrão) ou a pedido, pelo Financeiro ou pelo portal.
4. **Parcela vencida sem cobrança recebe só PIX**, com o valor do dia e validade no mesmo dia.
5. **O aviso (webhook) só acorda o sistema.** A situação e o valor são lidos no gateway, e uma consulta diária cobre avisos perdidos.
6. **A baixa automática exige o valor devido na data do pagamento**, com tolerância de 2 centavos por arredondamento. O resto vira "Pagamento a conferir": o Financeiro aceita ou dispensa, com motivo. Não há baixa parcial.
7. **Idempotência no banco:** identificador externo único por gateway e um pagamento por cobrança (RN-FIN-006).
8. **O gateway recebe só nome e CPF de quem paga.** O nome do aluno não é enviado.
9. **A chave fica cifrada por escola**, e só o Administrador a configura. A produção fica bloqueada (`PAYMENT_ALLOW_PRODUCTION`) até a homologação.
10. **O Financeiro do portal aparece só para o responsável financeiro da matrícula** que ainda tem acesso ao aluno.

```mermaid
stateDiagram-v2
    [*] --> Em_emissao
    Em_emissao --> Emitida
    Em_emissao --> Falha: dado recusado
    Falha --> Em_emissao: nova tentativa
    Emitida --> Paga: valor certo
    Emitida --> A_conferir: divergente, parcela fechada ou devolvida
    A_conferir --> Paga: aceito, com motivo
    A_conferir --> Dispensada: com motivo
    Emitida --> Cancelada: a parcela mudou
```

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Consultar o gateway depois do aviso (escolhida)** | Aviso falso, repetido ou fora de ordem não gera baixa errada | Uma chamada a mais por pagamento |
| Confiar no conteúdo do aviso | Mais rápido | Depende só do segredo do webhook e da ordem de chegada |
| Baixar qualquer valor recebido | Menos trabalho manual | Quita parcela paga a menor ou com desconto indevido |
| Emitir o carnê do ano inteiro | A família recebe tudo de uma vez | Cada desconto ou mudança reemite vários boletos |
| Alterar a cobrança no gateway | Mantém o mesmo boleto | Depende do fornecedor, e o boleto já impresso ficaria com o valor antigo |

## Consequências

- Um boleto já impresso deixa de valer quando a parcela muda. O portal mostra sempre o atual.
- O sistema não devolve dinheiro: a devolução é feita no gateway e aparece para conferência.
- Sem Celery e a agenda ativos, nada é emitido nem baixado sozinho.
- **A VALIDAR:** antecedência de 10 dias; tolerância de 2 centavos; vencimento em fim de semana pago na segunda-feira sem encargos (feriados vão para conferência); envio de nome e CPF ao gateway (DPO); por quanto tempo o boleto vencido segue pagável.
- **Pendente de sandbox:** tudo o que está em [asaas.md](../arquitetura/integracoes/asaas.md#3-a-confirmar-na-homologacao).
