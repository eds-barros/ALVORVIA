# ADR-0011: Usar Next.js com BFF e tokens em cookies httpOnly

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Product Owner, Arquitetura |
| Requisitos relacionados | RNF-SEG-03; RNF-USA-01/02; RF-POR-001 |

## Contexto

A stack define Next.js + TypeScript e JWT. Guardar JWT em `localStorage` expõe tokens a XSS; o portal será PWA e, depois, app React Native.

## Decisão

O Next.js atua como **BFF**: rotas de servidor recebem login, armazenam access/refresh em cookies `httpOnly`, `Secure`, `SameSite=Lax`, e repassam chamadas à API Django com `Authorization: Bearer`. O navegador nunca manipula tokens. O app nativo futuro usará a API diretamente com armazenamento seguro do dispositivo. Tipos TypeScript gerados a partir da OpenAPI.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| SPA com JWT em localStorage | Simples | Vulnerável a XSS |
| Sessão Django com cookie | Madura | Domínios múltiplos e app nativo mais complexos; mistura com JWT |
| **BFF Next.js + cookies httpOnly** | Tokens fora do JS, CSP estrita, mesma API para nativo | Camada de proxy a manter |

## Consequências

**Positivas**

- Redução do impacto de XSS
- Contrato tipado gerado da OpenAPI

**Negativas / custos**

- Latência de um salto adicional (mitigada por co-localização)

**Ações decorrentes**

- Gerar cliente TypeScript no CI a partir do schema OpenAPI

## Referências

- OWASP ASVS V3 (gestão de sessão)
