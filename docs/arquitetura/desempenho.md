# Desempenho com volume

| Campo | Valor |
|---|---|
| Ciclo | C9.1 |
| Data da medição | 2026-12-26 |
| Requisitos | RNF-DES-01, RNF-DES-03; go/no-go nº 2 do [roadmap](../roadmap.md) |

## 1. Resultado

Com três vezes o volume do piloto, das 135 leituras medidas na C9.1, 131 ficam dentro do limite de 300 ms (p95). Nenhuma passa de 800 ms (p99). As quatro exceções estão na seção 4. As gravações da chamada e das notas de uma turma ficam abaixo do limite de 600 ms.

O teste mostrou um defeito mais grave que a lentidão: **as listas paravam em um número fixo de linhas, sem aviso**. Uma escola com mais de 500 alunos não via todos os alunos, matrículas e diários, e o painel de início contava só o que recebia. A C9.1 corrigiu isso com páginas e contagens feitas no banco.

Esta medição é de **uma requisição por vez**. Ela mostra o custo de cada tela, não quantos usuários simultâneos o sistema suporta. O RNF-DES-02 (5.000 usuários) precisa do ambiente de staging na AWS e continua em aberto; veja o [ensaio local de carga](teste-de-carga.md).

## 2. Volume usado

O piloto previsto tem até 1.500 alunos (PR-03). A base de medição tem o triplo, e todos os dados são fictícios.

| Dado | Quantidade |
|---|---|
| Alunos, em 3 unidades | 4.500 |
| Turmas por ano e diários em andamento | 162 e 1.296 |
| Aulas e registros de presença | 129.600 e 3,6 milhões |
| Parcelas | 108.000 |
| Destinatários de comunicados | 202.000 |
| Registros de auditoria | 500.000 |

## 3. Antes e depois

Tempo p95 em milissegundos, no computador de desenvolvimento, com o mesmo banco.

| Leitura | Antes | Depois | O que mudou |
|---|---|---|---|
| Fechamento de etapa | 4.226 | 318 | Só as linhas da página são montadas; as etapas em aberto são filtradas no banco |
| Usuários e perfis | 1.938 | 19 | Página, com os perfis buscados em lote |
| Diários | 1.503 | 137 | Página; nomes, professores e contagens em lote |
| Resultado final por turma | 1.172 | 128 | Página; situação das turmas em lote |
| Busca de alunos | 693 | 23 | Página; busca por subconsulta |
| Lista de alunos | 618 | 32 | Página |
| Turmas para marcar provas | 524 | 142 | Consultas em lote |
| Campanhas de rematrícula | 405 | 212 | Colunas necessárias e turmas indexadas em memória |
| Uma campanha de rematrícula | 367 | 257 | O mesmo |
| Busca de matrículas | 340 | 41 | Página; busca por subconsulta |
| Lista de matrículas | 312 | 33 | Página |
| Destinatários de um comunicado | 178 | 11 | Página |
| Resumo acadêmico do início | não existia | 228 | Contagem no banco, no lugar de três listas; diários fechados e etapas lidos uma vez só |
| Gráficos acadêmicos do início | não existia | 20 | Resultado guardado por 15 minutos; o primeiro cálculo leva cerca de 2 s |
| Previsto e recebido por mês | não existia | 156 | Soma por mês feita no banco |
| Busca geral | não existia | 111 | Até seis itens por grupo; de 67 a 111 ms em cinco termos |

"Antes" devolvia a lista cortada no limite antigo; "depois" devolve uma página e o total real.

| Gravação | p50 | p95 | Limite |
|---|---|---|---|
| Chamada de 28 alunos | 81 ms | 86 ms | 600 ms |
| Notas de 28 alunos | 106 ms | 120 ms | 600 ms |

## 4. O que ainda passa ou chega perto do limite

| Leitura | p95 | Situação |
|---|---|---|
| Boletins da turma em PDF | 478 ms | Gera um arquivo com um boletim por aluno. Aceitável para uma ação esporádica |
| Lista de alunos em Excel | 438 ms | Gera um arquivo com 1.500 alunos. Aceitável pelo mesmo motivo |
| Fechamento de etapa | 318 ms | No limite: de 284 a 498 ms em seis rodadas, com mediana perto de 260 ms |
| Inadimplência em Excel | 309 ms | No limite: de 274 a 324 ms em seis rodadas |
| Documentos pendentes (C10.3) | 343 a 387 ms | No limite: mediana de 267 a 319 ms, medida no serviço com 4.500 matrículas, todas com pendência e cinco exigências. No porte do piloto, o volume é um terço disso |

O quadro de horários (C10.4) ficou dentro do limite, medido no serviço com 324 quadros e 7.290 aulas por semana: conflitos da escola inteira com mediana de 85 ms (máximo de 242 ms), conflitos de uma turma com 74 ms e semana de um professor com 47 ms.

O almoxarifado (C10.5) também ficou dentro do limite no uso comum, medido com 1.000 itens, 9.000 saldos, 100 mil movimentos e 20 mil requisições: estoque com p95 de 111 ms, movimentos com 69 ms (204 ms com busca) e requisições com 153 ms. A exceção é abrir direto uma página muito antiga dos movimentos: a página 1.000 leva 349 ms. É aceitável, porque os filtros de local, tipo e período chegam antes ao registro.

O primeiro cálculo dos gráficos acadêmicos soma a chamada do ano inteiro (3,6 milhões de linhas na base de medição). Por isso o resultado fica guardado por 15 minutos, por conjunto de unidades, e a página mostra o restante do Início sem esperar por ele.

Fechamento de etapa e inadimplência em Excel precisam ser medidas de novo no staging, onde o banco não divide o computador com a aplicação.

Limites que continuam, por serem listas curtas na prática:

| Lista | Limite |
|---|---|
| Comunicados | 500 mais recentes |
| Importações | 100 mais recentes |
| Campanhas de rematrícula | 50 mais recentes |
| Provas do calendário | 2.000 no período pedido |
| Cursos, disciplinas e salas | 500 a 1.000 |

A lista de campanhas calcula a situação de todos os alunos de cada campanha, então o tempo cresce com o número de campanhas. Com três campanhas, a lista leva 212 ms; com seis, a estimativa é passar do limite. A solução indicada é guardar o resumo ao encerrar a campanha (dívida técnica, antes da segunda rematrícula do piloto).

### Coleta de lixo do Python

Em 2026-12-27, o resumo acadêmico levava 549 ms, e não os 176 ms registrados antes. Havia duas causas:

- a lista de diários fechados era lida três vezes, e as etapas, nove. Agora são uma e três consultas;
- uma em cada quatro requisições pagava cerca de 150 ms pela coleta de lixo, que percorria tudo o que a aplicação carrega ao subir. O servidor de produção agora tira esses objetos da coleta (`backend/gunicorn.conf.py`), e `perf.measure` faz o mesmo.

Em três rodadas, o p95 ficou entre 203 e 228 ms. As outras leituras desta página foram medidas antes dessa mudança.

## 5. Regras para código novo

1. Lista que cresce com o número de alunos usa `core.api.pagination.paged`: 25 itens por padrão, 100 no máximo.
2. As linhas são montadas só para a página pedida. Dados de outro módulo vêm em lote, pela interface, nunca dentro do laço.
3. Contagem para o painel é feita no banco, em endpoint de resumo. O painel não baixa listas.
4. Busca por nome em outro módulo usa subconsulta (`people.interfaces.matching_students`), sem limite fixo.
5. Toda lista nova tem teste com `count_queries`: o número de consultas é o mesmo com 2 e com 25 linhas.

## 6. Como medir

A medição usa um banco próprio, `alvorvia_perf`, e recusa qualquer banco cujo nome não termine em `_perf`.

```bash
cd backend
export DJANGO_SETTINGS_MODULE=config.settings.perf
python -m perf.seed --students 4500      # recria o banco; cerca de 4 minutos e 1,3 GB
python -m perf.measure                   # todas as leituras do contrato; cerca de 90 segundos
python -m perf.measure --only closings --sql
python -m perf.measure --writes          # chamada e notas
```

Leituras sem registro na base (sala, pré-matrícula, importação, pedido de titular e alteração cadastral) aparecem como "sem medida".

## 7. A VALIDAR

- Volume real do piloto, quando a escola for identificada (PR-03).
- Carga simultânea no staging, com 3× o pico esperado (RNF-DES-02). O ensaio local e o roteiro estão em [teste-de-carga.md](teste-de-carga.md).
