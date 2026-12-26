# Requisitos Não Funcionais

Metas mensuráveis. Valores marcados com (*) são propostas a confirmar na Etapa 3, após dimensionamento.

## Segurança (SEG)

| ID | Requisito |
|---|---|
| RNF-SEG-01 | TLS 1.2+ em todo tráfego externo; HSTS habilitado. |
| RNF-SEG-02 | Criptografia em repouso: RDS e S3 com KMS; campos altamente sensíveis (credenciais de gateway, segredos TOTP) com criptografia em nível de aplicação. |
| RNF-SEG-03 | Mitigação do OWASP Top 10 e ASVS nível 2 como referência de verificação. |
| RNF-SEG-04 | Isolamento entre tenants garantido por schema e verificado por teste automatizado em cada módulo. |
| RNF-SEG-05 | Segredos apenas em variáveis de ambiente/gerenciador de segredos; varredura de segredos no CI. |
| RNF-SEG-06 | Rate limiting por IP e por usuário em autenticação e APIs públicas. |
| RNF-SEG-07 | Varredura de dependências (SCA) e SAST no CI; vulnerabilidades críticas bloqueiam o merge. |

## LGPD (LGPD)

| ID | Requisito |
|---|---|
| RNF-LGPD-01 | Campos pessoais classificados (comum, sensível, menor) no model e no dicionário de dados. |
| RNF-LGPD-02 | Mascaramento de dados sensíveis em logs, trilhas e ambientes não produtivos. |
| RNF-LGPD-03 | Dados de produção nunca copiados para ambientes de desenvolvimento sem anonimização. |

## Desempenho e escala (DES)

| ID | Requisito |
|---|---|
| RNF-DES-01 | API: p95 ≤ 300 ms e p99 ≤ 800 ms em leituras paginadas; p95 ≤ 600 ms em escritas (*). |
| RNF-DES-02 | Suportar 5.000 usuários simultâneos na plataforma com picos de 3× em rematrícula e divulgação de notas (*). |
| RNF-DES-03 | Paginação obrigatória em listagens (padrão 25, máximo 100 itens). |
| RNF-DES-04 | Até ~1.000 tenants por cluster PostgreSQL; migrações de todos os tenants em janela ≤ 30 min (*). |
| RNF-DES-05 | Geração de relatórios pesados (PDF em lote, exportações) sempre assíncrona. Os relatórios operacionais da R1 saem na requisição, até um limite de linhas ([ADR-0045](../adr/0045-relatorios-operacionais-gerados-na-requisicao.md), proposto). |

## Disponibilidade e recuperação (DIS)

| ID | Requisito |
|---|---|
| RNF-DIS-01 | Disponibilidade mensal ≥ 99,9% (excluídas janelas programadas comunicadas). |
| RNF-DIS-02 | RPO ≤ 15 min (backup contínuo/PITR); RTO ≤ 4 h (*). |
| RNF-DIS-03 | Backups com retenção de 35 dias e cópia em conta/região secundária; teste de restauração trimestral. |
| RNF-DIS-04 | Deploy sem indisponibilidade (rolling/blue-green) e migrações compatíveis com versão anterior. |

## Usabilidade e acessibilidade (USA)

| ID | Requisito |
|---|---|
| RNF-USA-01 | WCAG 2.1 nível AA em portal e área administrativa. |
| RNF-USA-02 | Responsivo de 360 px a desktop; portal como PWA instalável. |
| RNF-USA-03 | i18n com pt-BR padrão; datas, números e moeda no formato brasileiro. |

## Observabilidade (OBS)

| ID | Requisito |
|---|---|
| RNF-OBS-01 | Logs estruturados JSON com `tenant`, `user_id`, `request_id` e `trace_id`, sem dados pessoais em claro. |
| RNF-OBS-02 | Métricas Prometheus (latência, erros, filas Celery) e tracing OpenTelemetry. |
| RNF-OBS-03 | Erros capturados no Sentry com escopo de tenant; alertas para SLO violado. |

## Qualidade e manutenibilidade (QUA)

| ID | Requisito |
|---|---|
| RNF-QUA-01 | Cobertura ≥ 80% nos serviços de cada módulo e ≥ 90% nas regras críticas (financeiro, notas, matrícula). |
| RNF-QUA-02 | ruff e mypy (strict nos módulos novos) sem erros como gate de CI. |
| RNF-QUA-03 | OpenAPI gerada, válida e sincronizada com o código, verificada no CI. |
| RNF-QUA-04 | Documentação atualizada na mesma entrega do código; links verificados no CI. |
| RNF-QUA-05 | Migrações reversíveis e sem perda de dados. |
