# Riscos Arquiteturais

Escala: Probabilidade/Impacto — Baixa, Média, Alta. Riscos de negócio da descoberta (R-01 a R-05) seguem em [descoberta.md](../requisitos/descoberta.md#6-riscos-identificados-nesta-etapa).

| ID | Risco | P | I | Mitigação | Gatilho de revisão |
|---|---|---|---|---|---|
| R-A01 | **Vazamento entre tenants** por consulta fora do contexto correto (tarefa sem schema, cache sem prefixo, arquivo sem prefixo) | Média | Alta | Schema por tenant; claim `tid`; `tenant-schemas-celery`; prefixos em cache/S3; teste de isolamento obrigatório por módulo; revisão de segurança por ciclo | Qualquer falha em teste de isolamento |
| R-A02 | **Migrações lentas** com muitos schemas, alongando deploys | Média | Média | Executor multiprocessing; expand/contract; migrações de dados assíncronas; medir tempo por tenant no CI | Janela > 30 min (RNF-DES-04) |
| R-A03 | **`search_path` incorreto com PgBouncer em modo transação** | Média | Alta | `ATOMIC_REQUESTS`, transação em tarefas, teste de concorrência via PgBouncer; plano B em modo sessão ([multi-tenancy §9.1](multi-tenancy.md#91-pool-de-conexoes-e-search_path)) | Falha no teste de concorrência |
| R-A04 | **Erosão das fronteiras** do monólito modular (imports diretos, models compartilhados) | Alta | Média | import-linter no CI; `interfaces.py`; revisão de código | Contrato do import-linter quebrado |
| R-A05 | **Inconsistência entre módulos** por eventos perdidos ou duplicados | Média | Alta | Outbox transacional; inbox idempotente; varredura de pendentes; alerta de eventos `failed` | Evento `failed` em produção |
| R-A06 | **Complexidade da identidade global** (usuário em vários tenants, LGPD entre controladores distintos) | Média | Alta | Dados pessoais apenas no tenant; `public` com mínimo de dados; HMAC para CPF; revisão jurídica (AV-01) | Parecer jurídico |
| R-A07 | **Acoplamento a fornecedores** (gateway, assinatura) | Alta | Média | Portas e adaptadores; fake; contrato por adaptador | Troca de fornecedor |
| R-A08 | **Desempenho de relatórios** pesados competindo com transações | Média | Média | Fila `reports` dedicada; réplica de leitura para BI; limites por plano | p95 acima do RNF-DES-01 |
| R-A09 | **Modelagem escola × universidade** rígida demais ou genérica demais | Média | Alta | Núcleo comum + extensões por tipo de unidade; validação com casos reais na Etapa 4 | Requisito do superior sem encaixe no modelo |
| R-A10 | **Limite de escala do schema por tenant** (> ~1.000 tenants por cluster) | Baixa (curto prazo) | Alta | Arquitetura de células prevista; diretório global; ADR específico antes de atingir 70% da meta | 700 tenants em um cluster |
| R-A11 | **Exposição de tokens no navegador** (XSS) | Média | Alta | BFF com cookies httpOnly; CSP estrita; sanitização no frontend | Achado de pentest |
| R-A12 | **Custos de infraestrutura** acima do previsto com Multi-AZ e observabilidade | Média | Média | Dimensionamento inicial enxuto; alarmes de orçamento; revisão mensal | Custo > orçamento definido na Etapa 5 |
