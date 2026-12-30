# Manual da Secretaria

Cadastro de pessoas, matrícula, rematrícula, movimentações e documentos.

## Cadastrar uma pessoa

O cadastro é único: a mesma pessoa pode ser aluno, responsável, professor e funcionário.

1. Abra **Secretaria > Pessoas** e busque pelo nome ou CPF, para não duplicar.
2. Se não encontrar, toque em **Nova pessoa**.
3. Preencha o **Nome civil** e os dados que tiver. O **Nome social**, quando informado, é o nome exibido.
4. Salve. Se o CPF já existir, o sistema mostra o cadastro existente. Se houver alguém com o mesmo nome, nascimento e mãe, ele pede confirmação.

![Cadastro de uma pessoa](imagens/pessoa.jpg)

As demais informações ficam nas abas **Contatos e endereços**, **Aluno**, **Saúde**, **Professor e funcionário**, **Documentos** e **Privacidade**.

## Vincular os responsáveis

1. Abra a pessoa e a aba **Aluno**.
2. Em responsáveis, toque em **Vincular responsável**, busque a pessoa e escolha o parentesco.
3. Marque se ele é responsável legal, pedagógico ou financeiro.
4. Toque em **Vincular**.

O aluno menor de idade precisa de um responsável legal. Sem ele, o cadastro fica incompleto e a matrícula não avança. Na mesma aba, registre quem está autorizado a buscar o aluno.

> Se houver restrição judicial, registre o motivo e anexe o documento. A pessoa com restrição não vê os dados do aluno no portal.

## Matricular um aluno

1. Abra **Secretaria > Matrículas** e toque em **Nova matrícula**.
2. Em **1. Aluno**, busque e escolha o aluno.
3. Em **2. Turma**, escolha a unidade, o período e a turma. A tela mostra as vagas livres.
4. Em **3. Responsável financeiro**, escolha quem paga.
5. Toque em **Registrar matrícula**.

A matrícula fica **pendente**, com a vaga reservada. Se a turma estiver lotada, só a Direção pode autorizar a vaga excedente.

![Nova matrícula, com as vagas de cada turma](imagens/mat-nova.jpg)

## Efetivar a matrícula

1. Abra a matrícula pendente. O aviso **Falta para efetivar** lista as pendências.
2. Em **Documentos exigidos**, envie e confira cada documento.
3. Em **Contrato**, gere o contrato para assinar em papel e registre a assinatura.
4. Quando não houver pendências, toque em **Efetivar matrícula**.

Ao efetivar, o aluno entra nos diários da turma e as parcelas são geradas, se a escola usa o Financeiro.

![Matrícula aguardando a assinatura do contrato](imagens/mat-contrato.jpg)

> A assinatura eletrônica depende de um provedor contratado e configurado. Enquanto isso, use o contrato em papel.

Se a escola usa a assinatura eletrônica, confira o e-mail mostrado antes de enviar. Se estiver errado, toque em **Trocar e-mail** e corrija em **Contatos e endereços**. Depois do envio, o destino não muda: cancele o contrato e gere outro.

## Acompanhar os documentos pendentes

**Secretaria > Documentos** reúne o que falta em todas as matrículas pendentes e ativas.

| Situação | O que fazer |
|---|---|
| Aguardando conferência | A família entregou. Abra e confira |
| Não entregue | Peça à família |
| Rejeitado | Peça outro arquivo ou foto |
| Vencido | Peça o documento atualizado |

1. Filtre por aluno, unidade, documento ou situação.
2. Toque no nome do documento. O cadastro da pessoa abre na aba **Documentos**.
3. Envie ou confira o arquivo. Ele sai da lista assim que for conferido.

**Impede efetivar** aparece nas matrículas pendentes. Nas ativas, a pendência não suspende o aluno: serve para você cobrar.

> Quando a Direção passa a exigir um documento novo, ele aparece como pendente para todos os alunos do curso.

## Atender as pré-matrículas da internet

A página pública de pré-matrícula é ligada por unidade, em **Parâmetros**.

1. Abra **Matrículas > Pré-matrículas** e escolha um pedido em análise.
2. Confira os dados e os documentos.
3. Converta em matrícula ou recuse. Se já houver um cadastro parecido, o sistema pede confirmação.

O pedido não reserva vaga antes da conversão. O motivo da recusa é interno e não aparece para a família.

## Abrir a rematrícula

1. Abra **Matrículas > Rematrícula** e crie a campanha.
2. Escolha a **Unidade**, os **Alunos do período** e o período em **Rematricular para**.
3. Informe **Abre em** e **Encerra em** e salve.

As famílias passam a pedir a rematrícula pelo portal. A campanha mostra quem não iniciou, quem pediu, quem foi efetivado e quem está bloqueado por débito, se a escola usa essa regra.

![Campanha de rematrícula](imagens/remat-det.jpg)

Para rematricular pelo balcão, use o atalho **Rematricular** na linha do aluno.

## Registrar uma movimentação

1. Abra a matrícula do aluno e toque em **Registrar movimentação**.
2. Escolha o **Tipo**, a **Data de efetivação** e o **Motivo**.
3. Confira o resumo e confirme.

| Tipo | O que acontece |
|---|---|
| Transferência interna | O aluno muda de turma ou de unidade, na mesma série |
| Trancamento | O aluno sai das aulas e a vaga continua reservada |
| Reingresso | O aluno volta para a mesma turma |
| Transferência para outra escola | A vaga é liberada e a **Declaração** fica disponível em PDF |
| Cancelamento | A vaga é liberada |

As parcelas são ajustadas conforme a regra do plano de pagamento. Uma saída pode ser agendada para uma data futura e desfeita até lá.

## Conferir as alterações pedidas pelas famílias

A família altera contatos e endereço direto no portal. Nome, nascimento, CPF, RG e filiação passam pela Secretaria.

1. Abra **Pessoas > Alterações pedidas**.
2. Compare o valor atual com o pedido e veja o comprovante.
3. Toque em **Aprovar e atualizar** ou **Recusar**, com o motivo.

## Montar o quadro de horários

Antes de começar, em **Pedagógico > Horários > Horários de aula**, cadastre o início e o fim das aulas de cada turno. O intervalo é o tempo entre uma aula e outra.

1. Em **Pedagógico > Horários**, abra a turma e toque em **Montar quadro**.
2. Escolha os **Horários de aula** e, se quiser, a data em que o quadro **começa a valer**.
3. Toque em cada horário e escolha a **Disciplina** e a **Sala**. O professor é o que está alocado na disciplina.
4. Resolva os conflitos mostrados em vermelho: professor ou sala em dois lugares na mesma hora.
5. Toque em **Publicar**. Professores, alunos e famílias passam a ver o horário.

Se a turma se separa em duas atividades no mesmo horário, toque em **Dividir a turma neste horário**.

Quadro publicado não é alterado. Para mudar, toque em **Nova versão**: ela já vem com as aulas atuais, e o quadro anterior vale até a véspera da nova data. O sistema não avisa a família da mudança; se for preciso, envie um comunicado.

Em **Por professor ou sala**, veja a semana de um professor ou de uma sala.

## Cuidar do almoxarifado

Este recurso aparece só se a escola contratou o Almoxarifado.

**Para começar:** em **Almoxarifado > Estoque**, abra **Locais** e cadastre onde o material fica guardado. Depois, em **Itens**, cadastre cada material e a unidade de medida.

**Para movimentar:**

1. Em **Almoxarifado > Estoque**, toque em **Movimentar**.
2. Escolha o **Tipo**: Entrada, Saída, Transferência ou Contagem.
3. Escolha o item, o local e a quantidade. Na saída, informe o destino.

Movimento registrado não é alterado. Se o saldo estiver errado, conte o material e registre uma **Contagem**, com o motivo.

**Para repor a tempo:** defina o **Estoque mínimo** do item. Quando o saldo chega a esse valor, o item aparece em **Itens a repor**.

## Atender requisições de material

1. Abra **Almoxarifado > Requisições**.
2. Toque em **Entregar**, escolha de onde sai o material e ajuste as quantidades, se faltar algo.
3. Toque em **Confirmar entrega**. O estoque é baixado e a requisição se encerra.

Se não puder atender, toque em **Recusar** e escreva o motivo. Quem pediu vai ler. O sistema ainda não avisa quando chega uma requisição: consulte a tela todos os dias.

## Emitir boletim e histórico

- **Boletim da turma:** em **Diários > Resultado final**, abra a turma, escolha a etapa e toque em **Baixar boletins da turma**.
- **Histórico escolar:** abra o aluno em **Pessoas** e toque em **Histórico escolar**. Inclua os anos cursados em outras escolas em **Ano de outra escola** e toque em **Emitir histórico**.

A inadimplência não bloqueia boletim nem histórico.

![Histórico escolar](imagens/historico.jpg)

## Importar alunos de outro sistema

1. Abra **Escola > Importação** e baixe o **Modelo XLSX** ou **Modelo CSV**.
2. Preencha uma linha por aluno, com até dois responsáveis.
3. Informe o **Sistema de origem**, escolha a **Planilha** e toque em **Enviar e validar**.
4. Leia o relatório. As linhas rejeitadas trazem o motivo.
5. Confirme. Só então os cadastros são gravados.

O limite é de 5 MB e 5.000 linhas por arquivo.

![Importação com validação antes de gravar](imagens/import.jpg)
