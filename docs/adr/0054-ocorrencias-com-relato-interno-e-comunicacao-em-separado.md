# ADR-0054: Separar o relato interno da ocorrência do texto comunicado à família

| Campo | Valor |
|---|---|
| Status | Proposto |
| Data | 2026-12-27 |
| Decisores | Arquitetura, Product Owner, Direção e Orientação da escola piloto |
| Requisitos relacionados | RF-EAD-002, RF-POR-009 (em parte), RN-CAD-005; ADR-0007, ADR-0010, ADR-0044 |

## Contexto

O RF-EAD-002 pede ocorrências com tipo, medida e ciência do responsável. Estava previsto para a R2 e foi antecipado pelo Product Owner em 2026-12-27.

O registro envolve menores e costuma citar outros alunos. Mostrar à família o relato do professor exporia terceiros e textos escritos no calor do momento. Ao mesmo tempo, a escola precisa provar o que comunicou e quando a família soube.

## Decisão

1. **App próprio, `pedagogical`,** com `OccurrenceType`, `Occurrence` e `OccurrenceAcknowledgement`. As próximas entregas pedagógicas (PEI, atendimentos) ficam nele. O acesso segue o módulo contratado `academic`.
2. **Dois textos.** O relato (`description`) é interno e nunca vai ao portal. A Direção ou a Orientação escreve outro texto (`family_message`) e escolhe a medida.
3. **O professor registra, não decide.** Ele escolhe entre os alunos que ensina hoje e vê só os próprios registros. Quem analisa vê os das unidades do perfil.
4. **A ocorrência fica na unidade e na turma em que o aluno estuda** na data, e não na unidade do cadastro, que pode ser outra. Sem matrícula ativa, vale a do cadastro.
5. **Depois de comunicada, não muda.** Um erro é resolvido com o cancelamento: a família é avisada e continua vendo o registro como cancelado. O motivo do cancelamento é interno.
6. **No portal, lê e dá ciência o responsável legal do menor ou o aluno maior de idade,** sem restrição de acesso (RN-CAD-005). Os demais recebem 404.
7. **Uma ciência basta,** pelo portal ou presencial, com a explicação de como foi. A ciência é imutável e significa que a pessoa leu, não que concorda.
8. **A suspensão é só um registro.** Ela não altera a chamada nem as faltas.
9. **Avisos e auditoria sem conteúdo.** O e-mail e a notificação dizem que há uma ocorrência; a trilha guarda o passo, sem os textos.
10. **Nenhum tipo vem pronto.** Os tipos e as medidas aplicáveis dependem do regimento da escola.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Dois textos, com análise antes (recomendada)** | Protege outros alunos; a escola fala com uma só voz | Uma etapa a mais para a Direção |
| Um texto só, visível à família | Mais rápido | Expõe terceiros e relatos sem revisão |
| Usar comunicados com confirmação de leitura | Sem módulo novo | Sem histórico por aluno, medida, situação nem ciência presencial |
| Permitir editar depois de comunicada | Corrige erros sem cancelar | A família pode ter dado ciência de outro texto |
| Exigir a ciência de todos os responsáveis | Todos ficam sabendo | Uma pessoa sem acesso ao portal travaria o processo |

## Consequências

**Positivas**

- Fica registrado o que foi comunicado, quando, por quem e quem tomou ciência.
- O Início mostra as ocorrências em análise e as que passaram do prazo de ciência.

**Negativas / custos**

- O professor não vê registros de colegas sobre o mesmo aluno.
- O nome do tipo aparece no portal: a escola precisa escolher nomes adequados.
- O texto para a família é livre. O sistema orienta a não citar outros alunos, mas não impede.

**A VALIDAR:** prazo de ciência de 3 dias, medidas e quem pode aplicá-las, inclusive suspensão (regimento; Direção e Jurídico); Supervisão e Secretaria sem acesso, responsável pedagógico que não é o legal sem acesso e cobrança dentro do módulo acadêmico (Product Owner); aluno menor de idade não ver as próprias ocorrências (Direção); prazo de guarda e eliminação a pedido do titular (DPO e Jurídico).

## Referências

- [Módulo pedagógico](../modulos/pedagogico.md)
- [Matriz de permissões](../seguranca/matriz-permissoes.md)
