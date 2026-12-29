# Manual do Financeiro

Planos de pagamento, parcelas, descontos, cobrança, inadimplência e contas a pagar.

## Criar um plano de pagamento

1. Abra **Financeiro > Parcelas e cobranças > Planos de pagamento** e toque em **Novo plano**.
2. Informe **Nome**, **Unidade** e **Período letivo**.
3. Em **Uso do plano**, escolha:
    - **principal:** vale para toda matrícula da série. Cada série tem um só;
    - **opção:** aparece ao lado do principal na rematrícula pelo portal, para a família escolher.
4. Defina o valor, o número de parcelas e o dia do vencimento.
5. Defina multa, juros, desconto de pontualidade e a regra para quem entra ou sai no meio do período.
6. Marque as séries, toque em **Simular parcelas** e confira.
7. Toque em **Salvar**.

Depois que o plano gera parcelas ou é escolhido por uma família, as condições não mudam mais. Para mudar o valor, crie outro plano.

> Confirme os limites de multa e juros e as regras de saída com a assessoria jurídica da escola.

![Planos de pagamento](imagens/fin-planos.jpg)

## Consultar parcelas

**Parcelas e cobranças** mostra todas as parcelas das suas unidades. Filtre por aluno, RA, responsável, situação ou vencimento. Os totais do alto acompanham o filtro.

![Parcelas e totais](imagens/fin.jpg)

As parcelas são criadas quando a matrícula é efetivada. Se a série não tinha plano nesse dia, a matrícula aparece em **Matrículas sem parcelas**, para você gerar.

## Registrar um pagamento recebido na escola

1. Na linha da parcela, toque no botão de registrar pagamento.
2. Informe a **Data do pagamento** e a **Forma**. O sistema calcula multa e juros até a data.
3. Para não cobrar os encargos, marque **Dispensar multa e juros** e escreva o motivo.
4. Toque em **Registrar**.

A baixa é sempre do valor integral. Para desfazer, use **Estornar o pagamento**, com o motivo. A parcela volta a ficar em aberto.

## Conceder um desconto ou bolsa

1. Crie os tipos usados pela escola em **Descontos > Tipos de desconto**.
2. Abra a matrícula do aluno e toque em **Conceder desconto**.
3. Escolha o **Tipo**, o **Percentual**, os meses e escreva a **Justificativa**.
4. Toque em **Conceder**.

Se o total de descontos passar do limite da escola (20% no padrão), o pedido espera a aprovação da Direção. Parcelas já pagas não mudam.

![Bolsas e descontos](imagens/fin-desc.jpg)

## Receber por PIX e boleto

Com o gateway de pagamento configurado, o sistema emite a cobrança antes do vencimento e dá baixa sozinho quando o valor pago está certo.

**Cobranças a resolver** reúne o que precisa de você:

- pagamento com valor diferente ou de parcela já fechada;
- cobrança que não foi emitida, por exemplo por falta do CPF de quem paga.

Uma parcela vencida sem cobrança aceita só PIX, com o valor do dia.

> O recebimento on-line depende da conta da escola no gateway e da homologação da integração.

## Acompanhar a inadimplência

**Financeiro > Inadimplência** agrupa as parcelas vencidas por quem paga, com o total, o valor com multa e juros, a taxa e as faixas de atraso.

![Inadimplência por responsável e tempo de atraso](imagens/fin-inad.jpg)

Toque em **Lembrar** para enviar um lembrete na hora. O sistema aceita um por dia para cada responsável, dentro do horário de contato.

## Configurar os lembretes automáticos

1. Abra **Financeiro > Régua de cobrança**.
2. Toque em **Usar a régua sugerida** ou em **Nova etapa**.
3. Confira **Quando enviar**, o **Assunto** e a **Mensagem**.
4. Marque a etapa como **Ativa**. Antes disso, nada é enviado.

A família recebe uma mensagem por etapa, com todas as parcelas dela. Quem não tem acesso ao portal ou desligou os lembretes não recebe, e a tela informa quantos são.

![Régua de cobrança](imagens/fin-regua.jpg)

## Trazer dívidas do sistema anterior

1. Importe os alunos antes, com a Secretaria.
2. Abra **Financeiro > Importar saldos** e baixe o modelo.
3. Preencha uma linha por título, envie e leia o relatório.
4. Confirme para gravar.

Os saldos entram pelo valor informado, sem multa nem juros novos.

## Lançar uma conta a pagar

1. Na primeira vez, cadastre os **Fornecedores** e as **Categorias** pelos botões de **Financeiro > Contas a pagar**.
2. Toque em **Nova conta**.
3. Preencha a descrição, o fornecedor, a categoria, a unidade, o valor e o vencimento.
4. Em **Quantos meses**, use 1 para uma conta só. Para mais meses, escolha:
    - **Repetir o valor todo mês:** aluguel, internet, contratos;
    - **Dividir o valor em parcelas:** uma compra paga em partes.
5. Toque em **Salvar**.

Se o total passar do limite da escola (R$ 1.000,00 no padrão), a conta fica **Aguardando aprovação** até a decisão da Direção. Se o número da nota já existir para o mesmo fornecedor, o sistema avisa antes de salvar.

![Contas a pagar](imagens/fin-pagar.jpg)

## Registrar o pagamento de uma conta

1. Pague no banco. O sistema não envia dinheiro.
2. Na linha da conta, toque no botão de registrar pagamento.
3. Informe a data, a forma e, se houver, o desconto ou a multa e os juros.
4. Toque em **Registrar**.

Para desfazer, use **Estornar o pagamento**, com o motivo. Para desistir de uma conta não paga, use **Cancelar a conta**; em contas repetidas, você pode cancelar também as seguintes.

Conta recusada pela Direção pode ser corrigida em **Editar**.

> Confirme com a contabilidade as retenções de tributos e o prazo para guardar os comprovantes.

## Ver o fluxo de caixa

**Financeiro > Fluxo de caixa** compara entradas e saídas de seis meses e mostra as despesas por categoria. O saldo previsto é só o do mês e não inclui o dinheiro que já estava no banco.

## Consultar o almoxarifado

Em **Almoxarifado > Estoque**, veja os saldos e, em **Movimentos**, as entradas com número da nota e custo por unidade. A entrada no estoque não cria a conta a pagar: lance a conta em **Contas a pagar**. O recurso aparece só se a escola contratou o Almoxarifado.

## Exportar

Use **Exportar em Excel** ou **Exportar em PDF** nas telas de parcelas, de inadimplência e de contas a pagar, ou abra **Relatórios**. Cada exportação fica registrada na auditoria.
