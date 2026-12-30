# Registros de Decisão de Arquitetura (ADR)

Toda decisão arquitetural relevante é registrada aqui na mesma entrega que a implementa ([ADR-0001](0001-registro-de-decisoes-arquiteturais.md)). Use o [modelo](0000-modelo.md).

Ciclo de vida: **Proposto** → **Aceito** → (**Substituído por ADR-XXXX** | **Obsoleto**). ADRs aceitos não têm o mérito editado; uma nova decisão gera novo ADR.

| ADR | Título | Status | Data |
|---|---|---|---|
| [0001](0001-registro-de-decisoes-arquiteturais.md) | Registrar decisões arquiteturais em ADRs | Aceito | 2026-12-18 |
| [0002](0002-monolito-modular-django.md) | Adotar monólito modular em Django 5 + DRF | Aceito | 2026-12-18 |
| [0003](0003-multi-tenancy-schema-por-tenant.md) | Isolar tenants por schema PostgreSQL com django-tenants | Aceito | 2026-12-18 |
| [0004](0004-identidade-global-schema-publico.md) | Manter identidade global no schema público e perfis no tenant | Aceito | 2026-12-18 |
| [0005](0005-eventos-de-dominio-outbox.md) | Comunicar módulos por eventos de domínio com outbox transacional | Aceito | 2026-12-18 |
| [0006](0006-tenant-mantenedora-unidades.md) | Definir tenant como mantenedora e unidades dentro do schema | Aceito | 2026-12-18 |
| [0007](0007-autorizacao-rbac-abac.md) | Implementar autorização com permissões atômicas (RBAC) e políticas ABAC em código | Aceito | 2026-12-18 |
| [0008](0008-infraestrutura-aws-ecs.md) | Hospedar na AWS sa-east-1 com ECS Fargate | Aceito | 2026-12-18 |
| [0009](0009-integracoes-portas-adaptadores.md) | Integrar serviços externos por portas e adaptadores configurados por tenant | Aceito | 2026-12-18 |
| [0010](0010-auditoria-append-only.md) | Registrar auditoria em tabela append-only por tenant, de forma síncrona | Aceito | 2026-12-18 |
| [0011](0011-frontend-nextjs-bff.md) | Usar Next.js com BFF e tokens em cookies httpOnly | Aceito | 2026-12-18 |
| [0012](0012-armazenamento-arquivos-s3.md) | Armazenar arquivos em S3 com prefixo por tenant e URLs pré-assinadas | Aceito | 2026-12-18 |
| [0013](0013-criptografia-campos-sensiveis.md) | Criptografar campos sensíveis na aplicação com rotação de chaves | Aceito | 2026-12-18 |
| [0014](0014-modelo-academico-unificado.md) | Adotar modelo acadêmico unificado para escola e universidade | Aceito | 2026-12-18 |
| [0015](0015-django-52-uuidv7.md) | Usar Django 5.2 LTS, UUIDv7 e chave composta em tabelas particionadas | Aceito | 2026-12-18 |
| [0016](0016-dicionario-gerado-dos-models.md) | Gerar o dicionário de dados a partir dos models | Aceito | 2026-12-18 |
| [0017](0017-gateway-de-pagamento-mvp.md) | Escolher o gateway de pagamento do MVP por critérios objetivos e spike técnico | Aceito | 2026-12-18 |
| [0018](0018-provedor-assinatura-eletronica.md) | Escolher o provedor de assinatura eletrônica de contratos por critérios objetivos e spike técnico | Aceito | 2026-12-18 |
| [0019](0019-pwa-offline-e-cache.md) | Usar PWA com cache apenas do app shell e fila offline restrita à chamada do professor | Aceito | 2026-12-18 |
| [0020](0020-design-system-base.md) | Construir o design system sobre Radix UI, componentes no padrão shadcn/ui e Tailwind CSS | Aceito | 2026-12-18 |
| [0021](0021-infraestrutura-como-codigo-terraform.md) | Organizar a infraestrutura em Terraform com módulos locais, uma raiz por ambiente e PgBouncer no ECS | Aceito | 2026-12-18 |
| [0022](0022-frontend-nextjs16-seguranca-e-testes.md) | Implementar o frontend em Next.js 16 com proxy de segurança, CSP com nonce e testes de acessibilidade sobre as stories | Aceito | 2026-12-18 |
| [0023](0023-fluxo-de-autenticacao-e-tokens.md) | Autenticar em etapas com tokens assinados e emitir JWT vinculado ao contexto (tenant, suporte ou plataforma) | Aceito | 2026-12-18 |
| [0024](0024-portas-entre-apps-public-e-tenant.md) | Consultar o schema do tenant a partir de apps do public por portas registradas no core, e tornar a auditoria compartilhada | Aceito | 2026-12-18 |
| [0025](0025-sessao-no-bff-renovacao-e-ip-do-cliente.md) | Renovar a sessão no servidor Next.js com chamada única por refresh e calcular o IP do cliente por número de proxies confiáveis | Aceito | 2026-12-18 |
| [0026](0026-observabilidade-metricas-tracing-erros.md) | Instrumentar com OpenTelemetry, coletar pelo ADOT na AWS e capturar erros no Sentry, condicionado à validação de LGPD | Aceito | 2026-12-18 |
| [0027](0027-nao-sobreposicao-de-periodos-no-service.md) | Garantir a não sobreposição de períodos letivos no service, com bloqueio da unidade, em vez de restrição de exclusão no banco | Aceito | 2026-12-19 |
| [0028](0028-escopo-do-cadastro-unico-de-pessoas.md) | Cadastro único de pessoa visível em todo o tenant; escopo por unidade só nos papéis com unidade (aluno, funcionário) | Aceito | 2026-12-19 |
| [0029](0029-upload-pelo-backend-e-download-pre-assinado.md) | Enviar documentos pelo backend, baixar por URL pré-assinada e liberar só após a verificação antimalware | Aceito | 2026-12-19 |
| [0030](0030-publico-de-comunicados-e-fila-de-email.md) | Resolver o público na publicação e entregar e-mails por fila própria | Aceito | 2026-12-20 |
| [0031](0031-importacao-com-staging-e-gravacao-por-linha.md) | Importar cadastros por staging, validando no envio e gravando linha a linha | Aceito | 2026-12-20 |
| [0032](0032-vagas-e-ciclo-da-matricula.md) | Reservar vaga na matrícula pendente e efetivar com evento de domínio | Aceito | 2026-12-21 |
| [0033](0033-contrato-por-modelo-e-assinatura-assincrona.md) | Gerar o contrato de um modelo de texto versionado e tratar a assinatura de forma assíncrona | Aceito | 2026-12-23 |
| [0034](0034-pre-matricula-publica-e-rematricula-por-campanha.md) | Receber a pré-matrícula em página pública com protocolo e código, e a rematrícula por campanha no portal | Aceito | 2026-12-24 |
| [0035](0035-movimentacoes-da-matricula.md) | Registrar movimentações imutáveis com data de efetivação e manter a mesma matrícula na transferência interna | Aceito | 2026-12-24 |
| [0036](0036-diario-por-turma-disciplina-e-frequencia-em-horas-aula.md) | Manter o diário por turma-disciplina e apurar a frequência em horas-aula sobre o período letivo | Aceito | 2026-12-24 |
| [0037](0037-sistemas-de-avaliacao-e-fechamento-de-etapa.md) | Configurar a avaliação por matriz e série, calcular as médias no servidor e congelar o resultado no fechamento da etapa | Aceito | 2026-12-24 |
| [0038](0038-apuracao-do-resultado-final-conselho-e-documentos-escolares.md) | Apurar o resultado final por turma, aplicar o conselho sobre a apuração e emitir boletim e histórico a partir de dados congelados | Aceito | 2026-12-24 |
| [0039](0039-planos-de-pagamento-e-parcelas-recalculadas-pelo-historico.md) | Gerar as parcelas na efetivação da matrícula e recalculá-las pelo histórico de movimentações | Aceito | 2026-12-24 |
| [0040](0040-descontos-com-alcada-encargos-e-baixa-por-lancamento.md) | Conceder descontos com alçada sobre o total da matrícula, calcular encargos na data do pagamento e estornar por lançamento contrário | Aceito | 2026-12-24 |
| [0041](0041-cobranca-no-gateway-acompanha-a-parcela.md) | Emitir uma cobrança por parcela no gateway, conferir o pagamento por consulta e baixar sozinho só o valor certo | Aceito | 2026-12-24 |
| [0042](0042-regua-de-cobranca-por-responsavel-e-etapa.md) | Enviar uma mensagem de cobrança por responsável e etapa, só em horário de contato, com a trava de repetição no banco | Aceito | 2026-12-25 |
| [0043](0043-saldos-importados-como-parcelas-sem-matricula.md) | Importar saldos de outro sistema como parcelas sem matrícula e sem encargos novos | Aceito | 2026-12-25 |
| [0044](0044-direitos-do-titular-por-registro-de-fontes.md) | Atender os direitos do titular por um registro de fontes de dados, na mesma transação | Aceito | 2026-12-26 |
| [0045](0045-relatorios-operacionais-gerados-na-requisicao.md) | Gerar os relatórios operacionais na própria requisição, com limite de linhas e sem guardar cópia | Aceito | 2026-12-26 |
| [0046](0046-meus-dados-direto-e-campos-criticos-com-aprovacao.md) | Deixar a família mudar contatos e endereço direto, e enviar os campos críticos à Secretaria | Aceito | 2026-12-26 |
| [0047](0047-plano-principal-e-opcoes-escolhidas-na-rematricula.md) | Manter um plano principal por série e oferecer outros como opção na rematrícula | Aceito | 2026-12-26 |
| [0048](0048-copia-de-seguranca-em-outra-conta-no-brasil.md) | Guardar a segunda cópia de segurança em outra conta AWS, na mesma região do Brasil | Aceito | 2026-12-27 |
| [0049](0049-testes-de-ponta-a-ponta-com-playwright.md) | Testar os fluxos críticos com Playwright contra o build de produção e uma escola descartável | Aceito | 2026-12-27 |
| [0050](0050-matriculas-em-vigor-importadas-sem-contrato.md) | Importar as matrículas em vigor já ativas, sem contrato e sem parcelas | Aceito | 2026-12-27 |
| [0051](0051-deploy-manual-com-migracao-antes-e-volta-por-versao.md) | Publicar por acionamento manual, migrar antes e voltar republicando a versão anterior | Aceito | 2026-12-27 |
| [0052](0052-contas-a-pagar-com-alcada-por-lancamento.md) | Registrar contas a pagar com alçada sobre o lançamento inteiro e pagamento por lançamento imutável | Aceito | 2026-12-27 |
| [0053](0053-material-design-3-com-paleta-da-cor-da-escola.md) | Adotar o Material Design 3 nos componentes próprios, com a paleta gerada pela cor da escola | Aceito | 2026-12-27 |
| [0054](0054-ocorrencias-com-relato-interno-e-comunicacao-em-separado.md) | Separar o relato interno da ocorrência do texto comunicado à família | Aceito | 2026-12-27 |
| [0055](0055-pendencias-de-documentos-pelo-cadastro-de-hoje.md) | Medir as pendências de documentos pelo cadastro e pelas exigências de hoje | Aceito | 2026-12-28 |
| [0056](0056-quadro-de-horarios-por-versao-com-professor-da-alocacao.md) | Publicar o quadro de horários por versão, com o professor vindo da alocação | Aceito | 2026-12-28 |
| [0057](0057-almoxarifado-com-saldo-por-local-e-movimentos-imutaveis.md) | Controlar o almoxarifado por saldo em cada local, com movimentos que não se alteram | Proposto | 2026-12-29 |
| [0058](0058-homologacao-em-um-servidor-com-docker-compose.md) | Homologar e demonstrar em um único servidor com Docker Compose, só com dados fictícios | Proposto | 2026-12-30 |

## ADRs previstos

| Tema | Gatilho |
|---|---|
| Arquitetura de células e diretório global de tenants | 700 tenants em um cluster (R-A10) |
