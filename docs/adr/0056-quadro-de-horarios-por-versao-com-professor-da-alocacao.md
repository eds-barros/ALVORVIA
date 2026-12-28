# ADR-0056: Publicar o quadro de horários por versão, com o professor vindo da alocação

| Campo | Valor |
|---|---|
| Status | Proposto |
| Data | 2026-12-28 |
| Decisores | Arquitetura, Product Owner, Direção e Secretaria da escola piloto |
| Requisitos relacionados | RF-ACA-012, RN-ACA-011; ADR-0006, ADR-0014, ADR-0036 |

## Contexto

O quadro de horários estava previsto para a R2 e foi antecipado pelo Product Owner. A RN-ACA-011 proíbe professor, sala e turma em duas aulas ao mesmo tempo, salvo subdivisão da turma. O quadro muda durante o ano, e o sistema já sabe quem leciona cada disciplina, desde quando e até quando (`TeachingAssignment`).

## Decisão

1. **App próprio, `scheduling`,** já previsto na estrutura de apps. Faz parte do módulo contratado `academic`.
2. **Um quadro por turma, com versões e vigência.** O rascunho é editável; o publicado, não. Mudar é publicar uma nova versão, que encerra a anterior na véspera. A versão que começaria no mesmo dia ou depois fica como substituída.
3. **O professor não é gravado no quadro.** Ele vem da alocação da turma-disciplina. Trocar o professor não exige refazer o quadro.
4. **Os horários de aula são um cadastro da unidade** ("Manhã", "Fundamental 2"). Depois de usados em um quadro publicado, não mudam: duplica-se o conjunto.
5. **O conflito é medido pela hora e pelas datas,** e não pelo número da aula. Vale entre turnos, conjuntos de horários e unidades. Professor alocado em intervalos que não se cruzam não conflita.
6. **O rascunho aceita conflito; a publicação, não.** As publicações da escola são feitas uma por vez, para duas simultâneas não passarem sem se ver.
7. **Mais de uma disciplina no mesmo horário é turma dividida,** a exceção da RN-ACA-011. As partes podem usar a mesma sala, mas não o mesmo professor.
8. **O quadro não cria aulas no diário.** O professor continua registrando a aula dada (ADR-0036).

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Versão por turma e professor da alocação (recomendada)** | Histórico fiel; substituição sem retrabalho; uma só fonte para o professor | Alocar depois de publicar pode criar conflito, que só é avisado |
| Quadro único, alterado no lugar | Mais simples | A família perde a referência, e não se sabe o que valia em cada data |
| Gravar o professor em cada aula | Permite dividir a disciplina entre professores | Duas fontes; o quadro fica errado a cada troca de alocação |
| Gerar o quadro automaticamente | Poupa a montagem | Exige disponibilidade e preferências de cada professor, que a escola ainda não definiu |

## Consequências

**Positivas**

- Professor, aluno e família veem o horário vigente ou o próximo, com a data em que começa.
- A gestão consulta a semana de um professor ou de uma sala.

**Negativas / custos**

- Uma alocação criada depois da publicação pode gerar conflito. A lista de turmas mostra, mas ninguém é avisado (DT-21).
- Duas turmas juntas na mesma aula, com o mesmo professor, contam como conflito e não podem ser publicadas.
- Todos os alocados na disciplina contam como presentes, inclusive o auxiliar.

**A VALIDAR:** quem monta e quem consulta; auxiliar contar no conflito; turmas juntas na mesma aula (Direção e Secretaria); nome do professor no horário do portal (Product Owner e DPO); aviso à família quando o quadro muda (Product Owner).

## Referências

- [Módulo de quadro de horários](../modulos/horarios.md)
