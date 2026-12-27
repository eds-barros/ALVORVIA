# Arquitetura — Índice

| Campo | Valor |
|---|---|
| Etapa | 3 — Arquitetura |
| Versão | 1.0.0 |
| Data | 2026-12-18 |
| Status | Aprovado em 2026-12-18 |
| Base | [Requisitos aprovados](../requisitos/README.md) |

| Documento | Conteúdo |
|---|---|
| [visao-geral.md](visao-geral.md) | Princípios, estilo arquitetural, camadas, decisões-chave e atendimento aos requisitos não funcionais |
| [c4.md](c4.md) | Diagramas C4: contexto, contêineres e componentes |
| [multi-tenancy.md](multi-tenancy.md) | Estratégia multi-tenant: schemas, identidade global, resolução de tenant, Celery, migrações e escala |
| [estrutura-apps.md](estrutura-apps.md) | Estrutura do repositório e dos apps Django, regras de dependência e convenções |
| [eventos-dominio.md](eventos-dominio.md) | Eventos de domínio, outbox transacional e catálogo inicial de eventos |
| [seguranca-e-lgpd.md](seguranca-e-lgpd.md) | Autenticação, autorização RBAC+ABAC, auditoria, criptografia e proteção de dados na arquitetura |
| [integracoes.md](integracoes.md) | Integrações externas via portas e adaptadores |
| [desempenho.md](desempenho.md) | Medição com três vezes o volume do piloto, limites e regras para listas (C9.1) |
| [teste-de-carga.md](teste-de-carga.md) | Uso simultâneo: ensaio local e roteiro do staging |
| [riscos.md](riscos.md) | Riscos arquiteturais e mitigação |
| [../adr/README.md](../adr/README.md) | Registros de Decisão de Arquitetura |

Convenção dos diagramas: Mermaid. Os diagramas C4 usam `flowchart` com a notação C4 (pessoa, sistema, contêiner, componente) em vez da sintaxe `C4Context`, que é experimental no Mermaid e tem renderização instável no MkDocs Material.
