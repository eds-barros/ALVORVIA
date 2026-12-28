# ADR-0055: Medir as pendências de documentos pelo cadastro e pelas exigências de hoje

| Campo | Valor |
|---|---|
| Status | Proposto |
| Data | 2026-12-28 |
| Decisores | Arquitetura, Product Owner, Secretaria da escola piloto |
| Requisitos relacionados | RF-MAT-006, RN-MAT-006, HU-CAD-006; ADR-0033, ADR-0050 |

## Contexto

O Product Owner pediu uma tela única de documentos pendentes. Não há requisito próprio: ela amplia a conferência da matrícula. Até aqui, a pendência aparecia só dentro de cada matrícula pendente. Depois da efetivação, a matrícula guarda o retrato do que foi conferido, e ninguém percebia um documento que venceu, uma exigência criada mais tarde ou uma matrícula importada sem documentos.

## Decisão

1. **A lista é calculada na hora,** comparando as exigências em vigor com o cadastro das pessoas. Nada é gravado e não há tabela nova.
2. **Entram as matrículas pendentes e ativas de períodos não encerrados.** Trancadas, transferidas e canceladas ficam fora.
3. **O retrato da efetivação não muda.** A matrícula ativa com pendência continua ativa: a lista serve para cobrar, não para suspender. Só a matrícula pendente pode ser barrada (RN-MAT-006).
4. **A dispensa vale para aquela matrícula, pessoa e tipo de documento,** mesmo que a exigência seja removida e criada de novo.
5. **Uma linha por matrícula; os totais contam cada documento uma vez.** O CPF do responsável por dois irmãos aparece nas duas linhas e soma um.
6. **Não há permissão nova.** Vê a lista quem consulta matrículas, nas unidades do perfil. Abrir o documento continua exigindo `people.identity.view`.
7. **Laudo médico e decisão judicial não aparecem,** porque não podem ser exigidos na matrícula.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Calcular na hora (recomendada)** | Sempre atual; sem sincronização | O custo cresce com o número de alunos |
| Gravar as pendências em uma tabela | Consulta mais barata | Precisa reagir a cada documento, exigência, vencimento e matrícula |
| Usar só o retrato da efetivação | Nenhuma regra nova | Não mostra documento vencido nem matrícula importada |

## Consequências

**Positivas**

- A Secretaria vê em um lugar o que falta entregar, conferir, reenviar e renovar.
- O Início avisa quando há documento entregue à espera de conferência.

**Negativas / custos**

- Criar uma exigência faz aparecer pendência em todas as matrículas ativas do curso.
- Uma escola que importou matrículas começa com a lista cheia.

**A VALIDAR:** cobrar documentos de matrículas já ativas, inclusive as importadas (Product Owner e Secretaria); consulta pela Orientação (Product Owner); o que a escola pode fazer quando a família não entrega (Jurídico).

## Referências

- [Módulo de matrícula](../modulos/matricula.md#12-documentos-pendentes-c103)
