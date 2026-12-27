# Teste de carga simultânea

| Campo | Valor |
|---|---|
| Requisito | RNF-DES-02; go/no-go nº 2 do [roadmap](../roadmap.md) |
| Situação | **Ensaio local feito em 2026-12-27. O teste em staging não foi feito: o ambiente não existe** |
| Código | `backend/perf/load.py` |

A [medição por tela](desempenho.md) diz quanto custa cada consulta sozinha. Este teste diz o que acontece quando muita gente usa ao mesmo tempo.

## 1. Resultado do ensaio local

Escola fictícia com 4.500 alunos (três vezes o piloto), 20 segundos por degrau, API e banco no mesmo computador.

| Processos da API | Requisições por segundo | Leitura p50 | Leitura p95 | Leitura p99 | Gravação p95 | Erros | Na meta |
|---|---|---|---|---|---|---|---|
| 4 | 10 | 81 ms | 214 ms | 369 ms | 235 ms | 0 | Sim |
| 4 | 20 | 80 ms | 225 ms | 383 ms | 247 ms | 0 | Sim |
| 4 | 25 | 81 ms | 261 ms | 456 ms | 518 ms | 0 | Sim |
| 8 | 20 | 77 ms | 204 ms | 348 ms | 306 ms | 0 | Sim |
| 8 | 40 | 83 ms | 240 ms | 469 ms | 341 ms | 0 | Sim |
| 8 | 50 | 120 ms | 466 ms | 728 ms | 515 ms | 0 | **Não** |

Metas: leitura p95 até 300 ms e p99 até 800 ms; gravação p95 até 600 ms; até 0,1% de erros.

O que se aprende:

- **A capacidade cresce com o número de processos:** cerca de 5 a 6 requisições por segundo por processo, dentro da meta, neste computador.
- **Acima do limite o sistema fica lento, mas não quebra.** Em uma medição preliminar com 4 processos, a 40 e 60 requisições por segundo, a API atendeu cerca de 33 por segundo, com espera de vários segundos e nenhum erro.
- **Duas telas do Financeiro passam de 300 ms** mesmo com pouca carga: inadimplência (385 a 417 ms até 20 por segundo) e parcelas (348 a 409 ms). A meta é do conjunto, mas elas são as primeiras a otimizar.

!!! warning "O que este ensaio não prova"
    Nenhum destes números vale para a produção. Lá, cada tarefa da API tem 1 vCPU e 3 processos, o banco fica em outra máquina, e há PgBouncer, Redis, WAF e o BFF no caminho. **O go/no-go nº 2 continua aberto.**

## 2. Como o teste funciona

- **Ritmo fixo.** As requisições saem na hora marcada, com ou sem resposta da anterior, e o tempo conta desde a hora marcada. Um servidor travado aparece no resultado.
- **Aquecimento.** Cada tela é aberta uma vez em cada processo antes de medir. A primeira visita depois de um deploy é mais lenta que isto.
- **Fila comum.** No ensaio local, o pedido vai para o processo menos ocupado, como no gunicorn.
- **Mistura de perfis** (suposição, **A VALIDAR** com o piloto):

| Perfil | Peso | Telas |
|---|---|---|
| Família | 60% | Início, notas, frequência, boletim, parcelas, comunicados |
| Professor | 25% | Diários, notas e gravação da chamada |
| Secretaria | 8% | Alunos, busca, matrículas |
| Financeiro | 4% | Parcelas, vencidas, inadimplência |
| Direção | 3% | Painel e gráficos |

Ficam fora: login (Argon2id é lento de propósito e tem limite de tentativas), relatórios em arquivo, envio de documentos e o BFF.

## 3. Quanto pedir ao staging

O RNF-DES-02 fala em 5.000 usuários simultâneos na plataforma e pico de 3 vezes. Para virar requisições por segundo, falta saber quantas cada pessoa gera. Exemplo, **não medido**: uma tela a cada 30 segundos, com duas requisições por tela, dá 1 requisição por segundo a cada 15 pessoas.

| Cenário | Pessoas | Requisições por segundo |
|---|---|---|
| Piloto × 3: 10% de 4.500 famílias ao mesmo tempo | 450 | 30 |
| Plataforma | 5.000 | 333 |
| Pico da plataforma | 15.000 | 1.000 |

O go/no-go do piloto usa a primeira linha. As outras decidem a escala antes de crescer. A conta será refeita com o uso real.

## 4. Roteiro no staging

A API não atende uma escola pelo endereço público: só dentro da rede, com o cabeçalho `X-Tenant`. Por isso o gerador roda como **tarefa avulsa do ECS**, com a imagem da API. O teste passa pela API, pelo PgBouncer, pelo Redis e pelo RDS. Não passa pelo WAF, pelo balanceador nem pelo BFF, que precisam de um teste curto à parte, pelas telas.

**Antes:** staging criado, janela combinada e orçamento avisado. Na janela, a API do staging aponta para um banco próprio, `alvorvia_perf`, criado com `perf.seed`, que recusa outro nome. O MFA fica desligado só nesse banco fictício.

1. Meça a base, com pouco tráfego:

    ```bash
    python -m perf.load --url http://api:8000 --tenant perf --rates 5 --seconds 60
    ```

2. Suba em degraus até 30 por segundo e continue até sair da meta:

    ```bash
    python -m perf.load --url http://api:8000 --tenant perf --rates 10,20,30,45,60 --seconds 120 --people 200
    ```

3. Repita o último degrau dentro da meta por 30 minutos e observe memória, conexões do PgBouncer, CPU do banco e número de tarefas.
4. Encerre uma tarefa da API durante o teste e veja quanto o erro dura.
5. Volte a API ao banco do staging e apague `alvorvia_perf`.

**Aprovado** se, a 30 por segundo durante 30 minutos, todas as metas forem atendidas sem intervenção.

A ferramenta recusa a produção: aceita só endereço com marca de teste ou, dentro da rede, os ambientes `dev` e `staging`.

## 5. Repetir o ensaio local

```bash
cd backend
export DJANGO_SETTINGS_MODULE=config.settings.perf
python -m perf.seed --students 4500
python -m perf.load --serve 4 --rates 10,20,25 --seconds 20
```

Feche outros programas: o resultado depende do computador livre.
