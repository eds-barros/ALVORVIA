# Contrato da API

`openapi.yaml` é o contrato OpenAPI 3 da API, **gerado** pelo backend (drf-spectacular) e versionado no repositório ([ADR-0022](../adr/0022-frontend-nextjs16-seguranca-e-testes.md)).

| Ação | Comando |
|---|---|
| Regerar o contrato | `cd backend && python manage.py spectacular --urlconf config.urls_openapi --file ../docs/api/openapi.yaml --validate --fail-on-warn` |
| Regerar os tipos do frontend | `cd frontend && pnpm gen:api` |

O CI falha se o contrato ou os tipos estiverem desatualizados (workflows `backend` e `frontend`). Mudança de contrato aparece no diff do PR e é revisada junto com o código (RNF-QUA-03).

Situação em 2026-12-18: o contrato ainda não tem rotas públicas; as primeiras chegam com o ciclo C1B (autenticação e plataforma).
