# ADR-0038: Apurar o resultado final por turma, aplicar o conselho sobre a apuração e emitir boletim e histórico a partir de dados congelados

| Campo | Valor |
|---|---|
| Status | Proposto |
| Data | 2026-12-24 |
| Decisores | Arquitetura, Product Owner, Coordenação pedagógica, Secretaria |
| Requisitos relacionados | RF-ACA-006 a RF-ACA-010, RF-POR-002, RN-ACA-001, RN-ACA-002, RN-ACA-004, HU-ACA-004, HU-ACA-005, ADR-0035, ADR-0036, ADR-0037 |

## Contexto

Com as etapas fechadas, a escola precisa dizer quem foi aprovado, registrar o que o conselho de classe decidiu, avisar as famílias e emitir boletim e histórico. O resultado não pode mudar sem rastro depois de divulgado. As regras do piloto ainda não foram confirmadas (AV-02).

## Decisão

1. **A apuração é por turma** (`ClassResult`: não apurado, apurado, publicado) e só começa com todos os diários fechados.
2. **Ordem fixa:** frequência, nota, recuperação final, conselho. Quem fica abaixo da frequência mínima é reprovado por frequência, qualquer que seja a nota.
3. **A frequência é truncada em duas casas**, nunca arredondada para cima: 74,999% não vira 75%.
4. **Educação Infantil não reprova:** o aluno sempre "Concluiu o período".
5. **A recuperação final é regra do sistema de avaliação**: não há, substitui se for maior, faz média ou sempre substitui, com nota mínima própria. Só quem ficou abaixo da média do ano recebe nota. A regra trava na primeira apuração feita com o sistema.
6. **O resultado soma as turmas pelas quais o aluno passou**, juntando as disciplinas pelo nome.
7. **O conselho delibera sobre a apuração**, e não sobre a nota: a nota final permanece. Aprovar exige motivo. A decisão só vale enquanto a situação apurada for a mesma da reunião. Reprovação por frequência só é alterada se o parâmetro `academic.council_overrides_attendance` permitir (padrão: não).
8. **Cada registro do conselho gera a ata em PDF**, como documento sensível; salvar de novo cria outra versão.
9. **Publicar recalcula, congela e avisa** só os alunos cuja situação mudou desde o último aviso. A mensagem não diz o resultado. Reabrir cabe à Direção, com justificativa. Com o resultado publicado, nenhuma etapa pode ser reaberta.
10. **O boletim é gerado na hora** e não é arquivado; só mostra etapas fechadas e só mostra o resultado final depois da publicação. **O histórico é arquivado** com versões, porque é documento oficial.
11. **Pendência financeira não bloqueia** boletim nem histórico.

```mermaid
stateDiagram-v2
    [*] --> NaoApurado
    NaoApurado --> Apurado: apurar (diários fechados)
    Apurado --> Apurado: recuperação final ou conselho
    Apurado --> Publicado: publicar (congela e avisa)
    Publicado --> Apurado: Direção reabre, com justificativa
```

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Apuração materializada por turma (escolhida)** | Momento único de divulgação; conselho e ata cobrem a turma inteira | Exige todos os diários da turma fechados |
| Calcular o resultado a cada leitura | Sem etapa extra | Resultado divulgado mudaria sem aviso nem rastro |
| Apuração por aluno | Atende casos isolados | O conselho e a publicação perdem a visão da turma |
| Conselho altera a nota | Um só número | Apaga a nota real do aluno e a origem da aprovação |
| Arquivar todo boletim | Cópia exata do que foi entregue | Muitos arquivos de um documento que o sistema refaz a qualquer momento |

## Consequências

- Um diário atrasado segura o resultado da turma inteira; a tela mostra qual falta.
- A rematrícula de aluno reprovado passa a propor a mesma série.
- O aluno que entra no meio do ano não tem as etapas anteriores na média. Na fórmula de soma, os pontos são projetados para o ano inteiro.
- O histórico de quem saiu no meio do ano mostra a situação da matrícula, sem notas.
- **A VALIDAR:** o resultado por conceito igual ao da última etapa; a média de quem entrou no meio do ano; o aluno que falta à recuperação final (o professor precisa lançar uma nota); se o conselho pode rever reprovação por frequência; quem participa do conselho e quem publica; o modelo do histórico de cada sistema de ensino e as assinaturas exigidas; dependência ou progressão parcial (não implementada); valores do piloto (AV-02).
- **Fora desta entrega:** coeficiente de rendimento (RN-ACA-010) e demais regras do ensino superior (R2); conselho por etapa; histórico em lote.
