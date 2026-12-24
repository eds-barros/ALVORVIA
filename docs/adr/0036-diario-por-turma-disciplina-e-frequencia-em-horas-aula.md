# ADR-0036: Manter o diário por turma-disciplina e apurar a frequência em horas-aula sobre o período letivo

| Campo | Valor |
|---|---|
| Status | Proposto |
| Data | 2026-12-24 |
| Decisores | Arquitetura, Product Owner, Coordenação pedagógica |
| Requisitos relacionados | RF-ACA-001, RF-ACA-018, RN-ACA-001, RN-ACA-006, RN-ACA-008, RN-ACA-009, HU-ACA-001, HU-ACA-006, ADR-0014, ADR-0035 |

## Contexto

O professor precisa registrar aula e chamada pelo celular em poucos toques. A escola precisa saber, durante o ano, quem se aproxima do limite de faltas. Não há grade horária no sistema (R2), a turma muda por transferência (ADR-0035) e as regras de frequência do piloto ainda não foram confirmadas (AV-02).

## Decisão

1. **O diário é a turma-disciplina** (`curriculum.Section`). O aluno na aula é o vínculo `SectionEnrollment`, no intervalo `[início, fim)`: quem saiu no dia não entra na chamada desse dia.
2. **O professor escreve onde está alocado na data da aula** e até o prazo de lançamento da etapa (RN-ACA-006). A Direção corrige em exceção, sempre com justificativa auditada. O Administrador também pode, porque só convida diretores e professores quem tem as permissões deles (RN-IAM-006). Etapa ou período fechado bloqueia todos.
3. **A data precisa ser dia letivo e pertencer a uma etapa.** Aula futura pode ser planejada; a chamada só abre no dia. O plano é um campo da aula, sem tabela própria.
4. **Todos começam presentes.** A falta justificada exige motivo e **continua contando como falta** (RN-ACA-008). O motivo é dado sensível: não vai para a auditoria e só aparece a quem escreve no diário.
5. **A frequência é contada em horas-aula.** O limite de faltas é a carga das disciplinas que contam para frequência × (100 − frequência mínima)%, sobre **todo o período letivo**.
6. **Alerta por percentual do limite** (50% e 80%, parametrizáveis), um por matrícula e percentual, em tarefa diária. O evento `AttendanceThresholdReached` avisa a Direção da unidade e a família. O push não leva o nome do aluno.
7. **Sem grade horária**, a tela "Hoje" lista as turmas do professor, e não um horário.

```mermaid
stateDiagram-v2
    [*] --> Planejada: data futura
    [*] --> SemChamada: data de hoje ou passada
    Planejada --> SemChamada: chega o dia
    SemChamada --> ChamadaFeita: salvar chamada
    ChamadaFeita --> ChamadaFeita: corrigir
```

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Limite sobre a carga do período (escolhida)** | Mostra cedo quanto resta; não oscila a cada aula | Depende da carga horária correta na matriz |
| Percentual só das aulas dadas | Simples | Uma falta na primeira semana já parece reprovação |
| Chamada única por dia na turma | Menos toques nos anos iniciais | Não serve aos anos finais nem ao superior; pode virar atalho depois |
| Alerta na hora da chamada | Imediato | Dispara com lançamento errado, antes da correção do professor |

## Consequências

- **Exige internet.** A fila offline do ADR-0019 não foi feita; sem conexão, a tela avisa que a chamada não foi salva.
- Disciplina sem carga horária ou marcada para não contar fica fora do limite.
- Movimentação com data retroativa não apaga chamada já feita: a presença anterior continua gravada e fora da conta do novo vínculo.
- **A VALIDAR:** frequência mínima e equivalência entre hora e hora-aula (AV-02, especialista pedagógico); percentuais de alerta; bloqueio de aula em dia não letivo (reposição exige evento no calendário); faltas justificadas sem abono automático, inclusive nos casos previstos em lei (Jurídico); quem lê o motivo da falta (DPO); prazo do professor.
