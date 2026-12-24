# ADR-0037: Configurar a avaliação por matriz e série, calcular as médias no servidor e congelar o resultado no fechamento da etapa

| Campo | Valor |
|---|---|
| Status | Proposto |
| Data | 2026-12-24 |
| Decisores | Arquitetura, Product Owner, Coordenação pedagógica |
| Requisitos relacionados | RF-ACA-002 a RF-ACA-006, RN-ACA-003, RN-ACA-005, RN-ACA-006, RN-ACA-007, HU-ACA-002, HU-ACA-003, ADR-0014, ADR-0036 |

## Contexto

Cada escola avalia de um jeito: nota, conceito ou parecer; média ponderada, simples ou soma de pontos; recuperação que substitui ou compõe. O professor precisa ver a média ao lançar. A escola precisa de um momento a partir do qual o resultado não muda sem justificativa e aviso à família. As regras do piloto ainda não foram confirmadas (AV-02).

## Decisão

1. **O sistema de avaliação (`GradingScheme`) reúne todas as regras** e vale para uma matriz inteira ou para uma série; a série prevalece. O tipo de avaliação da disciplina na matriz escolhe o sistema. Disciplina sem avaliação fecha só com a frequência.
2. **As médias são calculadas no servidor**, em funções puras (`calc.py`). A grade, o fechamento e o simulador usam a mesma conta. A tela nunca calcula.
3. **As regras travam no primeiro fechamento.** Depois disso, só o nome, a situação e as séries mudam. Para outra regra, cria-se outro sistema.
4. **A recuperação da etapa é uma avaliação** de tipo próprio, uma por etapa. O aluno dispensado de uma avaliação fica fora da conta dela.
5. **O fechamento é por turma-disciplina e etapa** (`DiaryClosure`). Só fecha sem pendências, grava o resultado (`StageResult`) e bloqueia aulas, chamadas, avaliações e notas para todos.
6. **Só a Direção reabre, com justificativa.** Reaberto, o professor corrige mesmo depois do prazo. Ao fechar de novo, cada resultado alterado vai para a auditoria (antes e depois) e o evento `StageGradesChanged` avisa o aluno e a família (RN-ACA-007). O push não leva o nome do aluno.
7. **O parecer é dado sensível.** O texto só aparece a quem escreve no diário e não entra na auditoria.

```mermaid
stateDiagram-v2
    [*] --> Aberto
    Aberto --> Fechado: fechar sem pendências
    Fechado --> Reaberto: Direção, com justificativa
    Reaberto --> Fechado: fechar de novo (audita e avisa quem mudou)
```

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Regras em campos e cálculo em código (escolhida)** | Previsível, testável e simples de configurar | Fórmula fora das opções exige desenvolvimento |
| Fórmula livre digitada pela escola | Cobre qualquer regra | Erros silenciosos na nota, difícil de testar e de explicar à família |
| Calcular na tela | Média instantânea | Duas implementações da mesma regra; divergência entre tela e boletim |
| Corrigir nota fechada sem reabrir | Menos passos | A família não teria um momento único de aviso; trilha mais confusa |

## Consequências

- A média aparece depois de salvar, não a cada tecla.
- As notas não acompanham o aluno que troca de turma no meio da etapa: o novo professor lança ou dispensa. A consolidação por disciplina entra na C5.3.
- Se duas pessoas lançarem a mesma célula ao mesmo tempo, vale a última gravação; as duas ficam na auditoria.
- A recuperação final e o exame entram na apuração do resultado (C5.3), assim como a exibição das notas no portal.
- Mudar as datas de uma etapa no período letivo não confere se já há notas.
- **A VALIDAR:** escala, notas mínimas, fórmula e recuperação do piloto (AV-02); quem pode fechar; se só faz recuperação quem ficou abaixo da nota mínima (hoje o sistema não impede os demais); reabertura restrita ao perfil Direção, embora a RN-ACA-007 cite a Coordenação; quem lê os pareceres (DPO).
