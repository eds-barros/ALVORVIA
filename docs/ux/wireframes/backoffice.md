# Wireframes — Backoffice da instituição

## Padrão lista e detalhe

Toda tela de cadastro segue este padrão, e as telas sem wireframe próprio no [inventário](../inventario-de-telas.md) herdam dele.

- **Lista:** cabeçalho com título e ação principal; barra com busca, filtros e "Filtros salvos"; DataTable paginada no servidor; ações em lote; "Exportar" somente com permissão.
- **Detalhe:** PageHeader (nome, status e ações), abas, DescriptionList e Timeline de histórico.

## T-101 Início

Exemplo para o perfil Secretaria:

```text
┌ [logo] Colégio Exemplo ─ Unidade [Centro ▾] ─ Período [2027 ▾] ── 🔍 Ctrl+K ── 🔔 ─ [Joana ▾] ┐
│ ⌂ Início     │ Bom dia, Joana                                                                 │
│ 👥 Pessoas   │ ┌ Pendências ────────────────────┐ ┌ Rematrícula 2028 ⓵ ───────────────────┐   │
│ 📝 Matrículas│ │ 4 pré-matrículas a conferir  ▸ │ │ ████████████░░░░░ 68% (552 de 812)     │   │
│ 🎓 Acadêmico │ │ 3 contratos recusados        ▸ │ │ 41 bloqueadas por pendência          ▸ │   │
│ 💲 Financeiro│ │ 12 documentos pendentes      ▸ │ │ 19 aguardando confirmação            ▸ │   │
│ 📣 Comunic.  │ │ 2 importações concluídas     ▸ │ └───────────────────────────────────────┘   │
│ ⚙ Config.    │ └────────────────────────────────┘                                              │
│              │ ┌ Ações rápidas ─────────────────────────────────────────────────────────┐     │
│  ◀ recolher  │ │ [ + Novo aluno ] [ + Matrícula ] [ Emitir declaração (R2) ] [ Comunicado ]│     │
│              │ └─────────────────────────────────────────────────────────────────────────┘     │
└──────────────┴───────────────────────────────────────────────────────────────────────────────┘
```

1. ⓵ Os cartões dependem do perfil e da época: o cartão de rematrícula só aparece com uma campanha aberta. Para o Financeiro, o painel mostra recebimentos do dia, baixas pendentes e inadimplência; para a Coordenação, diários atrasados e fechamentos.

## T-110 Alunos

```text
│ Alunos                                                  [ Exportar ] [[ + Novo aluno ]] │
│ [Buscar nome, matrícula ou CPF completo____]  Série [Todas ▾] Turma [Todas ▾]           │
│ Situação [Ativos ▾]   [ + Filtro ]                          Filtros salvos [▾]           │
│ ┌──┬───────────────────────┬──────────┬────────┬────────────┬────────────┬───────────┐   │
│ │[ ]│ Nome                 │ Matrícula│ Turma  │ Responsável│ Situação   │ Pendências│   │
│ ├──┼───────────────────────┼──────────┼────────┼────────────┼────────────┼───────────┤   │
│ │[ ]│ Ana Beatriz Souza    │ 2027-0412│ 5º A   │ Maria Souza│ ● Ativo    │ 📄 1      │   │
│ │[ ]│ Bruno Lima           │ 2027-0413│ 5º A   │ Carlos Lima│ ● Ativo    │ —         │   │
│ └──┴───────────────────────┴──────────┴────────┴────────────┴────────────┴───────────┘   │
│ Selecionados: 0  [ Enviar comunicado ] [ Gerar relatório ▾ ]      ◀ 1 2 3 … 28 ▶         │
```

O CPF não aparece na lista (RESTRICTED). A busca por CPF exige o número completo e é auditada.

## T-111 Cadastro de aluno

```text
│ Novo aluno                                                   Rascunho salvo às 10:42 ✓  │
│ ⓵ Dados pessoais ─ ⓶ Família ─ ⓷ Contatos e endereço ─ ⓸ Saúde ─ ⓹ Documentos ─ Revisão │
│                                                                                         │
│ Nome completo           [_______________________________________]                       │
│ Nome social (opcional)  [_______________________________________]                       │
│ Data de nascimento      [__/__/____]   → 9 anos · menor de idade ⓐ                     │
│ CPF (opcional p/ menor) [___.___.___-__]  ⚠ CPF já cadastrado: Ana B. Souza  [Abrir] ⓑ │
│ Sexo                    [▾]        Cor/raça (opcional) [Não declarada ▾] ⓒ              │
│ Naturalidade            [Cidade ▾] [UF ▾]   Nacionalidade [Brasileira ▾]                │
│                                                                                         │
│ [ Cancelar ]                                                       [[ Próximo: Família ]] │
```

- ⓐ A idade é calculada na hora. Para menores, a etapa Família passa a exigir um responsável legal (HU-CAD-002).
- ⓑ A duplicidade é verificada ao sair do campo.
- ⓒ A ajuda contextual explica a finalidade do dado (censo) e que ele é opcional. A base legal está **A VALIDAR**.

## T-112 Ficha do aluno

```text
│ ◀ Alunos                                                                                │
│ [foto] Ana Beatriz Souza   ● Ativo · 5º A · Matrícula 2027-0412     [ Ações ▾ ]         │
│ Dados │ Família │ Saúde 🔒 │ Documentos │ Matrículas │ Financeiro │ Histórico │ Auditoria │
│─────────────────────────────────────────────────────────────────────────────────────────│
│ Dados pessoais                                    │ Contatos                             │
│ Nascimento   12/03/2018 (9 anos)                  │ ✉ ana***@***.com      [ Mostrar ] ⓵ │
│ CPF          ***.456.789-**       [ Mostrar ] ⓵   │ ☎ (11) *****-1234     [ Mostrar ]   │
│ Cor/raça     Não declarada                        │ Endereço  Bairro Centro, São Paulo/SP│
│                                                   │           [ Mostrar completo ]       │
│ Família                                                                                  │
│ Maria Souza · Mãe · Responsável legal · Responsável financeiro ★                        │
│ Carlos Souza · Pai · Responsável legal · 🚫 acesso restrito por decisão judicial ⓶       │
```

1. ⓵ "Mostrar" revela o dado por 60 segundos e registra a leitura na auditoria (HU-AUD-002).
2. ⓶ A restrição (RN-CAD-005) aparece apenas para os perfis que gerenciam vínculos e traz um link para o documento anexado.

Aba **Saúde 🔒**:

```text
│ ⚠ Dados sensíveis. Este acesso será registrado na auditoria.   [[ Ver dados de saúde ]] │
│ ── após confirmar ──                                                                   │
│ Alergias       Amendoim (grave)          Medicação contínua  —                         │
│ Necessidades especiais  TEA                   Laudo: 📄 anexado                        │
│ Adaptação pedagógica (visível ao professor) ⓐ                                          │
│   "Avaliações com tempo estendido; instruções curtas e por escrito."                   │
│ Contatos de emergência · Retirada autorizada                                            │
```

- ⓐ Somente o texto da adaptação aparece para o professor (T-306). O diagnóstico não aparece.

## T-121 Nova matrícula

```text
│ Nova matrícula · Ana Beatriz Souza                                          Etapa 1 de 5 │
│ ⓵ Turma ─ ⓶ Responsável financeiro ─ ⓷ Plano e descontos ─ ⓸ Documentos ─ ⓹ Revisão   │
│                                                                                         │
│ Período   [2028 ▾]     Unidade [Centro ▾]     Série [6º ano ▾]                          │
│ ┌──────────┬────────┬───────────────┬────────────┐                                      │
│ │ Turma    │ Turno  │ Vagas         │            │                                      │
│ ├──────────┼────────┼───────────────┼────────────┤                                      │
│ │ 6º A     │ Manhã  │ 3 de 30       │ (•)        │                                      │
│ │ 6º B     │ Manhã  │ 0 de 30 lotada│ ( ) desab. │                                      │
│ │ 6º C     │ Tarde  │ 12 de 30      │ ( )        │                                      │
│ └──────────┴────────┴───────────────┴────────────┘                                      │
│                                                         [[ Próximo ]]                   │
```

Etapa 5, Revisão:

```text
│ Turma 6º A · Manhã · 2028          Responsável financeiro: Maria Souza                  │
│ Plano: Anuidade 2028 em 12×                                                              │
│ Valor bruto R$ 24.000,00  Bolsa irmãos 10% −R$ 2.400,00  Pontualidade 5% (condicional)  │
│ Parcelas: 12 × R$ 1.800,00 · venc. dia 10 · 1ª em 10/01/2028   [ Ver todas ]            │
│ Contrato: modelo "Contrato 2028 — Ensino Fundamental"          [ Pré-visualizar PDF ]   │
│ Assinatura: enviar para Maria Souza por e-mail e WhatsApp ⓵                              │
│ ⚠ Desconto comercial de 15% acima da sua alçada: a matrícula ficará pendente de aprovação│
│ [ Voltar ]                                                   [[ Confirmar matrícula ]]   │
```

1. ⓵ Os canais dependem do provedor (ADR-0018).

## T-123 Campanha de rematrícula

```text
│ Rematrícula 2028                                      Status: ● Aberta até 30/11/2027    │
│ [ Editar campanha ] [ Enviar lembrete aos pendentes ]                                    │
│ Configuração: bloquear com débito [Sim] · confirmação [Automática ▾] ⓵ · planos [3]      │
│ ┌ Funil ────────────────────────────────────────────────────────────────────────────┐   │
│ │ Elegíveis 812 → Acessaram 640 → Concluíram 552 → Contrato assinado 530              │   │
│ │ Bloqueados: débito 33 · documentos 8           Não iniciaram: 172  [ Ver lista ]    │   │
│ └────────────────────────────────────────────────────────────────────────────────────┘   │
│ Por série:  1º ano ███████░░ 71%   2º ano ██████░░░ 64%   …                              │
│ [Tabela de alunos com status da rematrícula, filtros e ação "Rematricular pela secretaria"]│
```

1. ⓵ A confirmação automática ou manual ainda está **A VALIDAR** com o piloto ([fluxos F-04](../fluxos.md#f-04-rematricula-online-pelo-portal)).

## T-140 Acompanhamento de fechamento

```text
│ Fechamento · 1º bimestre 2028           Prazo: 20/04/2028   [ Lembrar professores ]     │
│ ┌────────┬──────────────┬──────────────┬─────────────┬──────────────┬─────────────────┐ │
│ │ Turma  │ Disciplina   │ Professor    │ Aulas s/ chamada│ Notas vazias │ Situação    │ │
│ ├────────┼──────────────┼──────────────┼─────────────┼──────────────┼─────────────────┤ │
│ │ 6º A   │ Matemática   │ R. Alves     │ 0           │ 0            │ ✓ Fechado [Reabrir]│
│ │ 6º A   │ História     │ C. Prado     │ 2           │ 5            │ ⚠ Pendente      │ │
│ └────────┴──────────────┴──────────────┴─────────────┴──────────────┴─────────────────┘ │
```

"Reabrir" pede uma justificativa obrigatória, que fica registrada na auditoria (RF-ACA-002).

## T-171 Sistema de avaliação

```text
│ Sistema de avaliação · Ensino Fundamental II · 2028                                      │
│ Escala        (•) Nota 0 a 10, 1 casa decimal  ( ) Conceito  ( ) Parecer descritivo      │
│ Etapas        4 bimestres  [ Editar etapas ]                                             │
│ Média etapa   (•) Média ponderada das avaliações   ( ) Soma                              │
│ Média anual   [ (B1 + B2 + B3 + B4) / 4 ]  ⓵ fórmula com validação e simulador          │
│ Aprovação     Média ≥ [6,0]   Frequência ≥ [75]% ⓶                                       │
│ Recuperação   [x] Paralela por etapa: substitui se maior  [x] Final: média ≥ [5,0]       │
│ [ Simular com notas de exemplo ]                                   [[ Salvar versão ]]   │
```

1. ⓵ Simulador: o usuário digita notas fictícias e vê o resultado. Evita configurar errado antes do fechamento.
2. ⓶ O valor padrão é exibido com o aviso "Confirme com as normas do seu sistema de ensino" (**AV-02**).

## T-181 Relatório de importação

```text
│ Importação · alunos_2027.xlsx · 1.240 linhas                       Validado às 14:03      │
│ ✓ 1.180 válidas    ⚠ 38 com aviso    ✕ 22 rejeitadas                                     │
│ [ Baixar rejeitadas com motivo (.xlsx) ]                                                 │
│ ┌──────┬─────────────────────┬──────────────────────────────────────────────┐            │
│ │Linha │ Campo               │ Problema                                     │            │
│ ├──────┼─────────────────────┼──────────────────────────────────────────────┤            │
│ │ 17   │ cpf                 │ ✕ CPF inválido (dígito verificador)          │            │
│ │ 52   │ responsavel_legal   │ ✕ Aluno menor sem responsável legal          │            │
│ │ 88   │ cep                 │ ⚠ CEP não encontrado; endereço mantido       │            │
│ └──────┴─────────────────────┴──────────────────────────────────────────────┘            │
│ [ Enviar arquivo corrigido ]                  [[ Importar 1.218 linhas (válidas + aviso) ]]│
```
