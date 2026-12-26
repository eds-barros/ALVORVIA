# ADR-0046: Deixar a família mudar contatos e endereço direto, e enviar os campos críticos à Secretaria

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-26) |
| Data | 2026-12-26 |
| Decisores | Arquitetura, Product Owner, Encarregado (DPO) |
| Requisitos relacionados | RF-POR-006, HU-POR-003, RN-CAD-001, RN-CAD-003, RN-CAD-005, RN-LGPD-001, ADR-0028, ADR-0044 |

## Contexto

O RF-POR-006 manda o titular atualizar os próprios dados no portal, com aprovação da Secretaria para os campos críticos. Ele não diz quais são esses campos, quem altera os dados do aluno menor, nem o que fazer com os valores pedidos depois da decisão.

## Decisão

1. **Contatos, endereço principal e contatos de emergência mudam na hora,** com auditoria. Quem edita os próprios dados deixa ao menos um telefone.
2. **São críticos os campos que valem para contrato e documentos escolares:** nome civil, nome social, nascimento, CPF, RG (número, órgão e UF) e filiação. A mudança vira um pedido, com comprovante opcional.
3. **Há um pedido pendente por pessoa.** Quem pediu pode cancelar, e o comprovante sai junto.
4. **Decide quem já altera o cadastro** (`people.person.manage`). A aprovação usa as mesmas regras do cadastro, e a recusa exige motivo, que a família lê no portal.
5. **Os valores pedidos são apagados na decisão.** Ficam os nomes dos campos, quem pediu, quem decidiu, a data e o motivo. O valor aprovado está na ficha.
6. **Edita a própria pessoa, se for maior, e o responsável legal do aluno menor.** É a mesma regra dos direitos do titular (ADR-0044). Para os demais, a API responde 404.
7. **CPF que já é de outra pessoa não é apontado no portal,** só à Secretaria. A mensagem no portal revelaria quem está no cadastro.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Pedido só para campo crítico (escolhida)** | Telefone e endereço ficam em dia sem fila; documento só muda com conferência | Duas formas de alterar na mesma tela |
| Tudo passa pela Secretaria | Uma regra só | Fila grande na rematrícula; o contato de emergência demora a valer |
| Tudo direto, com auditoria | Sem fila | Nome e CPF errados chegam ao contrato, à cobrança e ao histórico; não atende o RF-POR-006 |

**Recomendação:** manter a escolhida.

## Consequências

- Campo crítico novo entra em `CRITICAL_FIELDS`, que serve à API, à tela e ao relatório do titular.
- Com os valores apagados, um pedido recusado não mostra mais o que foi pedido. Se for preciso, a família pede de novo.
- Em disputa de guarda, um responsável legal pode mudar sozinho o endereço e os contatos de emergência do aluno. Quem tem o acesso restrito (RN-CAD-005) não edita. **A VALIDAR — Jurídico.**
- A lista de campos críticos e o apagamento dos valores dependem de confirmação (**A VALIDAR — Product Owner e DPO**).
