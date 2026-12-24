# Validação com usuários

## 1. Objetivo

Validar os fluxos de maior risco **antes** de implementá-los, com usuários reais do piloto (ou de escolas parceiras, se o piloto ainda não estiver definido; ver R-RM02 do [roadmap](../roadmap.md#13-riscos-do-roadmap)).

## 2. Rodadas

| Rodada | Quando | Material | Fluxos | Participantes |
|---|---|---|---|---|
| R-UX1 | Antes do C1C (mar/2027) | Wireframes navegáveis em média fidelidade, gerados destes documentos | F-02 Cadastro de aluno; F-03 Matrícula | 3 da secretaria, 1 do financeiro |
| R-UX2 | Antes do C4 (mai/2027) | Protótipo clicável do portal no celular | F-04 Rematrícula online; F-07 2ª via e PIX | 6 a 8 responsáveis, com perfis variados de idade e familiaridade com tecnologia |
| R-UX3 | Antes do C5 (jun/2027) | Protótipo da área do professor no celular real, na sala de aula | F-05 Chamada (inclusive sem rede); F-06 Notas e fechamento | 4 a 5 professores (fundamental I e II), 1 coordenação |
| R-UX4 | Staging, antes de cada onda | Sistema real com dados sintéticos | Tarefas de ponta a ponta da onda | Usuários-chave do piloto |

## 3. Tarefas e métricas

| Fluxo | Tarefa | Métrica de sucesso |
|---|---|---|
| F-04 | "Faça a rematrícula da sua filha para 2028 e assine o contrato" | ≥ 80% concluem sem ajuda; mediana ≤ 5 min |
| F-07 | "Pague a parcela de novembro com PIX" | ≥ 90% copiam o código sem ajuda em ≤ 1 min |
| F-05 | "Faça a chamada do 6º A; dois alunos faltaram" | Mediana ≤ 60 s para turma de 30 alunos |
| F-06 | "Lance as notas da Prova 2 e feche o bimestre" | Zero erro de lançamento não percebido |
| F-03 | "Matricule este aluno no 6º A com bolsa de irmãos" | ≥ 80% sem ajuda; mediana ≤ 4 min (com o cadastro já existente) |

Em todas as rodadas também são coletados a escala SUS (meta ≥ 75) e os comentários espontâneos. Responsáveis participam com dados fictícios, e nenhum dado real de aluno é usado nos testes.

## 4. Questões em aberto para validar com o piloto

| ID | Questão | Telas afetadas |
|---|---|---|
| UX-Q01 | A rematrícula online é confirmada automaticamente ou depende de aprovação da secretaria? | T-123, T-424 |
| UX-Q02 | O responsável escolhe turma ou turno, ou a escola define? | T-422 |
| UX-Q03 | Notas parciais (antes do fechamento da etapa) aparecem no portal? Implementado (C5.3): não | T-403 |
| UX-Q04 | O aluno menor tem acesso próprio ao portal? A partir de qual idade ou série? | T-401, IAM |
| UX-Q05 | A 1ª parcela é cobrada no ato da rematrícula? | T-152, T-423 |
| UX-Q06 | Professores usam celular próprio em sala? É permitido pela escola? | T-301, T-302 (ADR-0019) |
| UX-Q07 | Quais canais de autenticação da assinatura (SMS, WhatsApp, e-mail) o público prefere? | T-423 (ADR-0018) |

As respostas viram parâmetros da instituição sempre que possível (padrão da [§9 do roadmap](../roadmap.md#9-validacoes-a-validar-e-datas-limite)), para evitar retrabalho quando a próxima escola tiver outra prática.
