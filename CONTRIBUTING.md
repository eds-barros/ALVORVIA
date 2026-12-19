# Como contribuir

1. **Branch** a partir de `main`: `feat/<modulo>-<assunto>`, `fix/...` ou `docs/...`.
2. **Regras de arquitetura** ([estrutura-apps](docs/arquitetura/estrutura-apps.md)):
   - um módulo só importa `interfaces` e `events.definitions` de outro;
   - regras de negócio ficam em `services/`;
   - publique eventos com `apps.core.events.publish` dentro de `transaction.atomic`.
3. **Dados pessoais:** todo model com dado pessoal declara `PERSONAL_DATA` para todos os campos. Campos de alto risco usam `EncryptedTextField`.
4. **Tarefas Celery** que tocam dados de tenant herdam `apps.core.tasks.TenantAtomicTask`.
5. **Testes obrigatórios por módulo:**
   - services;
   - API;
   - permissões;
   - isolamento entre tenants (`test_tenant_isolation.py`).
6. **Antes do PR**, rode as verificações da parte alterada e regenere o que for gerado:
   - backend: [fundacao.md §6](docs/modulos/fundacao.md#6-execucao), dicionário (`manage.py generate_data_dictionary`) e contrato (`manage.py spectacular --urlconf config.urls_openapi --file ../docs/api/openapi.yaml`);
   - frontend: [frontend-shell.md §7](docs/modulos/frontend-shell.md#7-verificacoes) e tipos da API (`pnpm gen:api`); toda story nova passa pelo axe automaticamente;
   - infraestrutura: [terraform.md §7](docs/infraestrutura/terraform.md#7-verificacoes) (`fmt`, `validate`, `test`, checkov).
7. **Decisão arquitetural nova** exige ADR no mesmo PR ([ADR-0001](docs/adr/0001-registro-de-decisoes-arquiteturais.md)).
8. **Documentação faz parte da entrega:**
   - `docs/modulos/<modulo>.md`;
   - CHANGELOG;
   - CONTEXTO.md;
   - rastreabilidade.
9. **Commits** em português, no imperativo e com escopo, ex.: `feat(audit): particiona audit_entry por mês`.
