# Wireframes — Portal do aluno e do responsável

PWA instalável, a partir de 360 px.

## T-401 Início

```text
┌──────────────────────────────┐
│ [logo]           🔔3   [M ▾] │
│ ┌──────────────────────────┐ │
│ │ (A) Ana Beatriz · 5º A ▾ │ │ ⓵
│ └──────────────────────────┘ │
│ ┌ Rematrícula 2028 ────────┐ │
│ │ Aberta até 30/11         │ │ ⓶
│ │ [[ Fazer rematrícula ]]  │ │
│ └──────────────────────────┘ │
│ ┌ Próxima parcela ─────────┐ │
│ │ R$ 1.800,00 · vence 10/11│ │
│ │ [ Copiar PIX ] [ Boleto ]│ │
│ └──────────────────────────┘ │
│ ┌ Acadêmico ───────────────┐ │
│ │ Frequência 96%  ✓        │ │
│ │ Última nota: Mat. 8,5    │ │
│ └──────────────────────────┘ │
│ Avisos                       │
│ • Reunião de pais 14/11   ▸ │
├──────────────────────────────┤
│ ⌂ Início 🎓 Acad. 💲 Fin. ⋯ │
└──────────────────────────────┘
```

1. ⓵ **T-402, seletor de aluno:** abre um bottom sheet com os filhos vinculados e as fotos ou iniciais. Só aparece quando há mais de um aluno. Responsável sem guarda com restrição judicial (RN-CAD-005) não vê o aluno restrito.
2. "Última nota" é a última etapa fechada; nota parcial não aparece (UX-Q03). O aviso de faltas surge a partir de metade do limite.
3. ⓶ Os cartões são contextuais. O de rematrícula aparece durante a campanha e apenas para o responsável financeiro. O financeiro também aparece só para o responsável financeiro.

## T-403 Notas e boletim

```text
┌──────────────────────────────┐
│ ◀ Acadêmico · Ana Beatriz    │
│ [1º bim][2º bim][3º][4º][Ano]│
│──────────────────────────────│
│ Matemática         8,0  ✓    │
│ Português          7,5  ✓    │
│ História           5,5  ⚠ ⓵  │
│   Recuperação paralela 20/09 │
│ Ciências           —  ⓶      │
│──────────────────────────────│
│ Frequência no bimestre 96%   │
│ [ Baixar boletim (PDF) ]     │
└──────────────────────────────┘
```

1. ⓵ O ícone de alerta vem sempre acompanhado de texto explicativo, nunca só de cor.
2. ⓶ "—" indica etapa ainda não fechada. Na C5.3, notas parciais não aparecem no portal (padrão de UX-Q03, **A VALIDAR** com o piloto).

## T-410 Financeiro

```text
┌──────────────────────────────┐
│ ◀ Financeiro                 │
│ Ana Beatriz · 2027           │
│ [Em aberto] [Pagas] [Todas]  │
│──────────────────────────────│
│ ⚠ Out/27  R$ 1.843,20 ⓵    ▸ │
│   Vencida há 12 dias         │
│ ○ Nov/27  R$ 1.800,00      ▸ │
│   Vence em 10/11             │
│ ○ Dez/27  R$ 1.800,00      ▸ │
│──────────────────────────────│
│ Informe de pagamentos (R2)   │
└──────────────────────────────┘
```

1. ⓵ O valor de parcela vencida já inclui os encargos calculados na data de hoje.

## T-411 Parcela

```text
┌──────────────────────────────┐
│ ◀ Parcela Nov/2027           │
│ R$ 1.800,00                  │
│ Vencimento 10/11/2027        │
│ Pagando até o vencimento:    │
│ desconto de R$ 90,00 ⓵       │
│──────────────────────────────│
│ PIX                          │
│   ┌────────┐                 │
│   │ QR     │                 │
│   └────────┘                 │
│ [[ Copiar código PIX ]] ⓶    │
│──────────────────────────────│
│ Boleto                       │
│ 23790.00000 00000.000000 ... │
│ [ Copiar linha ] [ Baixar PDF]│
└──────────────────────────────┘
```

1. ⓵ Desconto de pontualidade (RN-FIN-003), se houver.
2. ⓶ Após copiar, aparece o toast "Código copiado. Cole no app do seu banco", anunciado por `aria-live`.

## T-406 Meus dados

```text
┌──────────────────────────────┐
│ Meus dados                   │
│ [Maria (você)] [Ana Beatriz] │
│──────────────────────────────│
│ Identificação                │
│ ! Aguardando a Secretaria ⓵  │
│   Nome civil: Maria S. Lima  │
│   [ Cancelar pedido ]        │
│ Nome civil   Maria Souza     │
│ CPF          000.000.000-00  │
│ [ ✎ Pedir alteração ]        │
│──────────────────────────────│
│ Contatos                     │
│ Celular (11) 90000-0000      │
│ [ + Adicionar ] [[ Salvar ]] │
│──────────────────────────────│
│ Endereço                     │
│ CEP, rua, número, bairro     │
│ [x] Usar para Ana Beatriz ⓶  │
│ [[ Salvar endereço ]]        │
└──────────────────────────────┘
```

1. ⓵ Com um pedido aguardando, "Pedir alteração" some. Depois de uma recusa, o motivo aparece aqui.
2. ⓶ Só aparece para quem é responsável legal de aluno menor. O aluno tem ainda os contatos de emergência.

## T-420 a T-424 Rematrícula

```text
T-420 Verificação              T-421 Confirmar dados          T-422 Turma e plano
┌──────────────────────────┐   ┌──────────────────────────┐   ┌──────────────────────────┐
│ Rematrícula 2028   1/4   │   │ Confirme os dados   2/4  │   │ 2028 · 6º ano      3/4   │
│ Ana Beatriz · 6º ano     │   │ Aluno                    │   │ Turno de preferência ⓵   │
│ ✓ Documentos em dia      │   │ Ana Beatriz Souza   ✎    │   │ (•) Manhã ( ) Tarde      │
│ ✕ 1 parcela em aberto    │   │ Responsáveis             │   │ Plano de pagamento       │
│   Out/27 R$ 1.843,20     │   │ Maria Souza (financ.) ✎  │   │ (•) 12× R$ 2.000,00      │
│   [[ Pagar com PIX ]]    │   │ Endereço                 │   │ ( ) À vista R$ 22.800,00 │
│ Após o pagamento, a      │   │ Rua …, Centro        ✎ ⓶ │   │ Desconto irmãos 10% ✓    │
│ rematrícula é liberada   │   │ [x] Os dados estão certos│   │                          │
│ em alguns minutos.       │   │ [[ Continuar ]]          │   │ [[ Continuar ]]          │
└──────────────────────────┘   └──────────────────────────┘   └──────────────────────────┘

T-423 Resumo e contrato        T-424 Concluído
┌──────────────────────────┐   ┌──────────────────────────┐
│ Resumo             4/4   │   │        ✓                 │
│ 6º ano · Manhã · 2028    │   │ Rematrícula enviada!     │
│ 12× R$ 1.800,00          │   │ Contrato assinado em     │
│ 1ª parcela: hoje ⓷       │   │ 05/10 às 19:42.          │
│ 📄 Contrato 2028 (PDF)   │   │ Status: aguardando       │
│ [x] Li e aceito o        │   │ confirmação da escola ⓸  │
│     contrato             │   │ [ Baixar contrato ]      │
│ [[ Assinar contrato ]]   │   │ [ Pagar 1ª parcela ]     │
│ Você receberá um código  │   │ [ Voltar ao início ]     │
│ por SMS/WhatsApp.        │   └──────────────────────────┘
└──────────────────────────┘
```

No C8.2, turma e plano ficam na mesma tela do pedido. Cada plano mostra o valor da parcela, o total, o primeiro vencimento e a lista de parcelas; bolsas e descontos não entram no valor mostrado.

1. ⓵ A escolha da turma ou do turno pelo responsável depende da configuração da campanha (**A VALIDAR** com o piloto).
2. ⓶ Alterações em campos críticos (nome, nascimento, CPF, RG, filiação) vão para aprovação da secretaria (RF-POR-006). O endereço é atualizado direto, com auditoria. Desde o C8.1, a rematrícula leva a Meus dados (T-406); responsáveis só mudam na secretaria.
3. ⓷ A cobrança da 1ª parcela no ato segue a configuração do plano.
4. ⓸ Ou "Rematrícula confirmada", se a campanha usa confirmação automática.

A assinatura acontece na tela do provedor (redirecionamento ou componente embutido, conforme o spike do ADR-0018). No retorno, o portal consulta o status, e o webhook confirma de forma assíncrona.
