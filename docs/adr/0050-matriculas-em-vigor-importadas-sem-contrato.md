# ADR-0050: Importar as matrículas em vigor já ativas, sem contrato e sem parcelas

| Campo | Valor |
|---|---|
| Status | Proposto |
| Data | 2026-12-27 |
| Decisores | Arquitetura, Product Owner, Secretaria e Financeiro da escola piloto |
| Requisitos relacionados | RF-IMP-006, RF-IMP-007, RF-IMP-004; ADR-0031, ADR-0032, ADR-0034, ADR-0043 |

## Contexto

A importação trazia o aluno como candidato, sem matrícula. A campanha de rematrícula (ADR-0034) parte das matrículas do ano de origem; portanto, em uma escola recém-migrada ela não encontrava ninguém. A rematrícula online é o objetivo da Onda 1.

Refazer cada matrícula à mão exigiria documentos e um contrato novo para um ano já contratado no sistema anterior, e geraria parcelas em dobro.

## Decisão

1. **Novo tipo de lote, `current_enrollments`,** com o mesmo fluxo de staging, prévia e confirmação. Cada linha liga um aluno já importado a uma turma.
2. **A matrícula nasce ativa e marcada como importada.** Não exige documentos nem contrato: os dois ficaram no sistema anterior.
3. **Não gera parcelas,** nem pelo evento de confirmação nem pela geração manual. O que falta pagar entra pelos saldos em aberto (ADR-0043).
4. **Só o Administrador importa matrículas.** O atalho dispensa controles que a Secretaria precisa cumprir no dia a dia.
5. **A frequência conta a partir da data da importação,** não do início do ano: não há chamada anterior no sistema.
6. **Conferência por comando,** `migration_report`: compara os totais do sistema anterior com o que existe aqui e falha se houver linha rejeitada sem explicação.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Matrícula ativa e marcada (recomendada)** | Rematrícula, diário e turmas funcionam no primeiro dia; sem cobrança em dobro | Exceção às regras da efetivação, contida em uma função |
| Matrícula pendente, efetivada à mão | Nenhuma exceção | Documentos e contrato refeitos para cada aluno; parcelas em dobro |
| Campanha que aceita aluno sem matrícula | Sem matrícula importada | Turmas vazias, sem diário; a série de origem teria de vir de outro lugar |
| Migrar também contratos e parcelas pagas | Histórico financeiro completo | Muito mais dados pessoais e regras; sem requisito aprovado |

## Consequências

**Positivas**

- A escola migrada pode abrir a campanha de rematrícula no mesmo dia.
- O critério "0 rejeição não explicada" do go/no-go passa a ser verificado por comando.

**Negativas / custos**

- A matrícula importada não tem contrato no sistema. Quem precisar dele consulta o arquivo do sistema anterior.
- Notas e faltas anteriores à importação não vêm (RF-IMP-005, R2). Por isso, migrar no meio do ano deixa o resultado final incompleto. **A VALIDAR** com a escola a data de corte.

## Referências

- [Migração do legado](../operacao/migracao-do-legado.md)
- [Módulo de importação](../modulos/importacao.md)
