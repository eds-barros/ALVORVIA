# ADR-0010: Registrar auditoria em tabela append-only por tenant, de forma síncrona

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Product Owner, Arquitetura |
| Requisitos relacionados | RF-AUD-001 a 005; RN-AUD-001 a 004 |

## Contexto

É preciso registrar escritas, leituras de dados sensíveis e eventos de autenticação, de forma imutável e consultável, sem perder registros de operações confirmadas.

## Decisão

App `audit` com `AuditEntry` no schema do tenant (e no `public` para ações de plataforma), escrita **na mesma transação** pelos services via `audit.record(...)`; leituras sensíveis registradas pelos selectors dedicados. Imutabilidade por trigger que rejeita UPDATE/DELETE (django-pgtrigger) e tabela particionada por mês. Valores sensíveis mascarados no diff.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| django-auditlog / django-simple-history | Prontos, automáticos por signal | Não registram leituras; histórico por model infla tabelas; sem contexto de perfil/justificativa |
| pghistory (triggers) | Captura tudo no banco | Não cobre leituras; contexto de aplicação limitado |
| Envio assíncrono para serviço de log | Não pesa na transação | Pode perder registro; consulta pelo tenant mais difícil |
| **Tabela própria append-only, síncrona** | Completa, consistente, consultável pelo Administrador | Custo de escrita adicional; disciplina nos services |

## Consequências

**Positivas**

- Trilha consistente com o dado
- Atende consulta por tenant e evidência LGPD

**Negativas / custos**

- Crescimento de volume (mitigado por partições e retenção RN-AUD-002)

**Ações decorrentes**

- Teste de auditoria por service que altera dado auditável
- Rotina de criação/expurgo de partições

## Referências

- [Segurança e LGPD §3](../arquitetura/seguranca-e-lgpd.md)
