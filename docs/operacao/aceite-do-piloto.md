# Aceite do piloto

Roteiro e termo para a escola piloto dizer, por escrito, se o sistema atende. **Nenhum aceite ocorreu:** a escola ainda não foi definida (PR-03). A coluna "Resultado" fica vazia até a sessão.

## 1. Antes da sessão

- [ ] Staging no ar, com a mesma versão que irá para produção: [versão].
- [ ] Escola fictícia criada e ensaio de migração nº 2 conferido ([migração](migracao-do-legado.md)).
- [ ] [Contrato de tratamento de dados](../seguranca/contrato-de-tratamento-de-dados.md) assinado, se houver dado real.
- [ ] Um usuário por perfil, com acesso testado na véspera.
- [ ] Equipe treinada: quem aceita precisa saber usar.
- [ ] PIX, boleto e assinatura em sandbox, ou os itens 12 e 7 marcados como "não avaliado".

**Quem executa é a escola.** O fornecedor observa e anota, sem operar a tela. Duração prevista: duas sessões de duas horas (**A VALIDAR** com a escola).

## 2. Roteiro

Resultado: **A** (atende), **R** (atende com ressalva), **N** (não atende), **NA** (não avaliado, com o motivo).

| # | Perfil | O que fazer | Atende quando | Resultado |
|---|---|---|---|---|
| 1 | Administrador | Convidar um usuário e limitar o acesso a uma unidade | A pessoa entra e só vê essa unidade | |
| 2 | Administrador | Importar uma planilha com um erro proposital | A linha errada é explicada; as certas entram | |
| 3 | Secretaria | Cadastrar aluno e responsável, com documento | O cadastro aparece na busca | |
| 4 | Família | Enviar uma pré-matrícula pelo celular | O protocolo permite acompanhar o pedido | |
| 5 | Secretaria | Aprovar e efetivar a matrícula | O aluno entra na turma e a vaga é descontada | |
| 6 | Secretaria | Transferir um aluno de turma | O histórico mostra a mudança | |
| 7 | Família | Assinar o contrato | O documento assinado fica disponível para as duas partes | |
| 8 | Professor | Fazer a chamada e lançar notas pelo celular | A turma aparece correta e os dados são gravados | |
| 9 | Supervisão | Marcar uma prova e fechar uma etapa | A família vê a prova; a etapa não aceita mais alterações | |
| 10 | Família | Consultar notas, faltas e calendário | Os dados são só dos próprios filhos | |
| 11 | Financeiro | Dar baixa e estornar uma parcela | O saldo volta ao valor anterior e os dois registros ficam | |
| 12 | Família e Financeiro | Pagar uma cobrança por PIX | A parcela é baixada sem ação da escola | |
| 13 | Financeiro | Conferir a inadimplência com o sistema anterior | Os totais batem ou a diferença é explicada | |
| 14 | Direção | Ler o painel de início | Os números conferem com três consultas escolhidas pela Direção | |
| 15 | Direção | Publicar um comunicado com ciência | A lista mostra quem leu | |
| 16 | Encarregado de dados | Atender um pedido de acesso | O relatório é gerado e entregue no portal | |
| 17 | Direção | Emitir um relatório em Excel e em PDF | O arquivo abre e confere com a tela | |
| 18 | Todos | Tentar abrir algo que o perfil não permite | O sistema recusa | |

## 3. Regra de decisão

| Decisão | Condição |
|---|---|
| **Aceito** | Nenhum **N**, e nenhum **NA** nos itens 5, 8, 11 e 13 |
| **Aceito com ressalvas** | O mesmo, com **R** registrados com responsável e data |
| **Não aceito** | Qualquer **N**, ou **NA** em um desses itens |

A regra é uma proposta (**A VALIDAR** com o Product Owner e a escola). O aceite trata do uso; não substitui pentest, carga, restauração nem contrato, que são outros itens do [go/no-go](virada-e-acompanhamento.md#1-gono-go).

## 4. Pendências

| # | Item do roteiro | Descrição | Impede o uso? | Responsável | Data |
|---|---|---|---|---|---|
| | | | | | |

## 5. Termo de aceite

> **TERMO DE ACEITE DO PILOTO**
>
> A escola [razão social], CNPJ [número], por seus representantes, declara que executou em [datas] o roteiro de aceite do sistema ALVORVIA, versão [versão], no ambiente [staging], com o resultado:
>
> [ ] Aceito   [ ] Aceito com as ressalvas da seção 4   [ ] Não aceito
>
> Itens não avaliados e motivo: [preencher].
>
> Este termo autoriza a reunião de go/no-go. Não autoriza, sozinho, a entrada em produção, nem dispensa a correção das pendências.
>
> [Local e data]
>
> | Direção da escola | Responsável pela Secretaria | Responsável pelo Financeiro | Product Owner |
> |---|---|---|---|
> | Nome e assinatura | Nome e assinatura | Nome e assinatura | Nome e assinatura |

Validade jurídica e forma de assinatura do termo: **A VALIDAR** com o Jurídico (AV-05). Guarde a via assinada fora do repositório.
