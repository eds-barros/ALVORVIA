# ALVORVIA Gestão Educacional

ERP educacional SaaS multi-tenant para escolas de educação básica e instituições de ensino superior.

**Estado atual:** Etapa 7 (implementação). Ciclo C1A.1 (fundação do backend) aprovado; C1A.2 (frontend, design system e Terraform) entregue para aprovação. Veja [CONTEXTO.md](CONTEXTO.md).

## Stack

Django 5.2 LTS + DRF · django-tenants (schema por tenant) · PostgreSQL 16 + PgBouncer · Redis · Celery · Next.js 16 (BFF) + Radix/shadcn/ui + Tailwind 4 + Storybook · Terraform na AWS sa-east-1 (ECS Fargate) · MkDocs Material.

## Estrutura

```text
backend/    API Django (apps em backend/apps/)
frontend/   Next.js: backoffice, área do professor, portal, console e BFF; design system e Storybook
infra/      Dockerfiles, Docker Compose e Terraform (dev e staging)
docs/       Documentação (requisitos, arquitetura, ADRs, dados, API, infraestrutura, roadmap, UX, módulos)
.github/    CI: backend, frontend, infraestrutura, segurança e documentação
```

## Início rápido

```bash
cp .env.example .env    # preencha FIELD_ENCRYPTION_KEYS e PII_HMAC_KEY
docker compose -f infra/compose/docker-compose.yml up --build
curl http://localhost:8010/healthz
# frontend: http://<slug>.alvorvia.localhost:3010 · console: http://console.alvorvia.localhost:3010
```

### Testar à mão sem Docker nem Redis

Precisa de um PostgreSQL 16 local. Com `ALVORVIA_LOCAL_INMEMORY=true` em `backend/.env`:

- o cache fica em memória;
- as tarefas Celery rodam na hora;
- os e-mails (convite, redefinição de senha) saem no console do `runserver`.

```bash
cd backend
python manage.py migrate_schemas --shared
python manage.py createsuperuser --email <e-mail> --display_name "<nome>"   # equipe da plataforma (Console)
# crie um plano no Console ou no shell e provisione uma instituição:
python manage.py provision_tenant --slug <slug> --name "<nome>" --legal-name "<razão social>"   --cnpj <cnpj> --plan <código> --contact-email <e-mail> --admin-email <e-mail> --admin-name "<nome>"
python manage.py runserver 127.0.0.1:8010
cd ../frontend && cp .env.example .env.local && pnpm dev   # porta 3010
```

Em `backend/.env`, use também `TENANT_HEADER_HOSTS=localhost`, `TRUSTED_PROXY_COUNT=1` e `ALVORVIA_PUBLIC_PORT=3010`. Esse modo usa um único processo: não reproduz filas nem concorrência. Para testar sem MFA, use `ALVORVIA_MFA_ENFORCED=false`; as configurações de produção ignoram essa variável.

Sem Docker e outros comandos: [backend](docs/modulos/fundacao.md#6-execucao) · [frontend](docs/modulos/frontend-shell.md#6-execucao) · [Terraform](docs/infraestrutura/terraform.md).

## Documentação

```bash
pip install -r docs/requirements.txt
mkdocs serve
```

Pontos de entrada: [requisitos](docs/requisitos/README.md) · [arquitetura](docs/arquitetura/README.md) · [ADRs](docs/adr/README.md) · [dados](docs/dados/README.md) · [roadmap](docs/roadmap.md) · [UX](docs/ux/README.md) · [módulos](docs/modulos/README.md) · [infraestrutura](docs/infraestrutura/README.md) · [API](docs/api/README.md).

## Contribuição e segurança

[CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) · [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) · [CHANGELOG.md](CHANGELOG.md)
