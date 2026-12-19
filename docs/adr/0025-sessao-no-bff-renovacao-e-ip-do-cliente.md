# ADR-0025: Renovar a sessão no servidor Next.js com chamada única por refresh e calcular o IP do cliente por número de proxies confiáveis

| Campo | Valor |
|---|---|
| Status | Proposto |
| Data | 2026-12-18 |
| Decisores | Arquitetura, Segurança |
| Requisitos relacionados | RF-IAM-001 a 004, RF-IAM-008, RN-IAM-002, RN-IAM-004, RF-AUD-003, RNF-SEG-03, RNF-SEG-04; ADR-0011, ADR-0022, ADR-0023 |

## Contexto

O ADR-0011 definiu que o navegador nunca recebe tokens. O ADR-0023 definiu access de 15 min, refresh rotativo de 7 dias e revogação do refresh anterior a cada rotação. Faltava decidir, no frontend (DT-07):

1. **Onde renovar o access.** Componentes de servidor, o proxy de navegação (`src/proxy.ts`) e o BFF genérico (`/api/bff/*`) chamam a API com o token do cookie. Se só o navegador renovasse, cada página exigiria uma ida e volta extra e o JavaScript precisaria saber da expiração.
2. **Renovações concorrentes.** Uma página dispara várias requisições ao mesmo tempo (navegação, *prefetch*, chamadas do BFF). Com rotação e revogação, duas renovações com o mesmo refresh fazem a segunda falhar e derrubam a sessão.
3. **Estado entre etapas do login.** O `preauth_token` (senha aceita, MFA pendente) não pode ficar no JavaScript.
4. **IP do cliente.** O IP alimenta o bloqueio por tentativas (RN-IAM-002), o *rate limiting* e a trilha (RF-AUD-003). Antes desta entrega, o backend usava o **primeiro** endereço do `X-Forwarded-For`, que o cliente pode forjar.
5. **Console.** O host do Console (`console.<domínio>`) só pode carregar sessão de plataforma. Uma sessão de instituição emitida ali ficaria com cookies `__Host-` presos ao host errado.

## Decisão

1. **Cookies.** Todos `__Host-`, httpOnly, `SameSite=Lax`, `Path=/` e `Secure` fora do desenvolvimento local:
    - `__Host-alv_at`: access, `Max-Age` = validade do token (no máximo 900 s);
    - `__Host-alv_rt`: refresh, `Max-Age` de 12 h, renovado a cada rotação. Na prática, 12 h sem uso encerram a sessão;
    - `__Host-alv_pa`: pré-autenticação do login, 300 s.
2. **Rotas de autenticação.** Uma rota dinâmica `/api/auth/[action]` atende a lista fechada de ações: `login`, `mfa-verify`, `select`, `mfa-setup`, `mfa-confirm`, `password-forgot`, `password-reset`, `invitation-accept`, `logout` e `logout-all`.
    - Corpo validado com zod, limite de 16 KB e a mesma proteção CSRF do BFF.
    - A rota lê a resposta da API, grava os tokens em cookies e devolve ao navegador só o status da etapa.
    - O BFF genérico bloqueia `auth/*`, exceto `GET auth/session` e `POST auth/password/change`.
3. **Renovação no servidor.** Acontece quando o access falta ou vence em menos de 30 s (leitura do `exp` sem verificar assinatura, que é papel da API).
    - **Proxy de navegação:** grava os cookies novos na resposta e reescreve o cabeçalho `Cookie` da requisição, para os componentes de servidor já lerem o token novo. Refresh recusado (4xx, exceto 429) apaga os cookies e leva ao login. API indisponível (5xx, 429 ou falha de rede) mantém a sessão e deixa a página tratar o erro.
    - **BFF genérico:** renova antes de encaminhar, e os `Set-Cookie` da renovação vêm antes dos da resposta. Refresh recusado segue sem token e **não** apaga cookies: a API responde 401 e o cliente leva ao login.
4. **Chamada única por refresh.** Um cache em memória do processo, por chave (tenant + refresh), guarda por 10 s a promessa da renovação em andamento. Chamadas concorrentes no mesmo processo recebem o mesmo resultado.
5. **IP do cliente por número de proxies confiáveis.** Vale nos dois lados: `TRUSTED_PROXY_COUNT` no Django e no Next.js.
    - Com N proxies, o IP do cliente é o N-ésimo endereço a partir do **fim** do `X-Forwarded-For`. Com N = 0, vale o endereço da conexão. O `NUM_PROXIES` do DRF usa o mesmo valor.
    - O BFF calcula o IP com o seu N e envia à API um `X-Forwarded-For` de um único endereço, mais o `User-Agent` (256 caracteres).
    - O `X-Forwarded-For` recebido do navegador nunca é repassado.
    - Na AWS, N = 1 na API (o BFF) e N = 1 no web (o ALB).
6. **Console.**
    - No host do Console, só o alvo `platform` é aceito na seleção.
    - As instituições do usuário aparecem como links para `<esquema>://<slug>.<domínio>/login` (`ALVORVIA_PUBLIC_SCHEME`).
    - Se a API emitir sessão de instituição no host do Console, o BFF a revoga (logout) e responde 403 `use_tenant_host`.

```mermaid
sequenceDiagram
    autonumber
    participant N as Navegador
    participant P as proxy.ts (Next.js)
    participant R as refreshTokens (cache por processo)
    participant A as API Django
    N->>P: GET /app/usuarios (cookies at vencido, rt)
    P->>R: renovar(tenant, rt)
    R->>A: POST /auth/token/refresh (X-Tenant, XFF de 1 endereço)
    A-->>R: 200 {access, refresh novo}
    R-->>P: tokens (outras chamadas concorrentes recebem os mesmos)
    P->>P: Set-Cookie at/rt + reescreve Cookie da requisição
    P-->>N: página renderizada com o token novo
    Note over P,A: 401 no refresh → apaga cookies → /login?next=…<br/>API fora → mantém sessão
```

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Renovar no servidor com chamada única por processo (escolhida)** | Transparente para as páginas; sem token no JavaScript; uma renovação por rajada de requisições | Não coordena processos diferentes (ver Consequências) |
| Renovar só no navegador, por `fetch` a `/api/auth/refresh` ao receber 401 | Implementação simples | Ida e volta extra a cada 15 min por aba; componentes de servidor ficam sem token até o cliente agir; abas concorrentes disputam a rotação |
| Lock distribuído no Redis por refresh | Coordena todas as tarefas do ECS | Mais uma dependência no caminho de toda navegação; latência; o problema residual é raro (ver Consequências) |
| Tolerância de reuso do refresh anterior no backend (janela de graça) | Resolve a concorrência na origem | O simplejwt não oferece; exigiria extensão própria da *blacklist* e reabriria a janela de reuso que a rotação fecha |
| IP pelo primeiro endereço do `X-Forwarded-For` (comportamento anterior) | Nenhuma configuração | O cliente forja o IP: contorna bloqueio e *rate limiting* e falsifica a trilha |

## Consequências

**Positivas**

- Páginas e BFF sempre chamam a API com access válido. O JavaScript não conhece tokens nem a validade deles.
- Rajadas de requisições no mesmo processo geram uma única rotação.
- Bloqueio, *rate limiting* e trilha passam a usar o IP real do cliente. A falha anterior (IP forjável) foi corrigida.
- Sessões de instituição não ficam presas ao host do Console.

**Negativas / custos**

- **Concorrência entre tarefas.** Duas tarefas do serviço web podem renovar o mesmo refresh ao mesmo tempo, se o ALB distribuir requisições simultâneas do mesmo navegador. A segunda renovação é recusada.
    - No BFF genérico, o cliente recebe 401 e volta ao login.
    - No proxy, a sessão é encerrada.
    - A probabilidade é baixa: exige requisições na mesma janela de milissegundos, no momento do vencimento. Será medida após a adoção de métricas (ADR-0026).
- `TRUSTED_PROXY_COUNT` precisa refletir a topologia real. Um valor alto demais volta a aceitar IP forjado; baixo demais registra o IP do proxy.
- A leitura do `exp` sem verificar assinatura serve só para decidir **quando** renovar; a autorização continua na API.

**Ações decorrentes**

- Medir recusas de refresh por concorrência. Se passarem de um limiar a definir, adotar o lock no Redis (alternativa 3).
- A VALIDAR: se o ECS Service Connect acrescenta endereço ao `X-Forwarded-For` entre web e API (se sim, N = 2 na API).
- A VALIDAR: limite absoluto de sessão (hoje só há inatividade de 12 h; o refresh rotativo não tem teto absoluto).

## Referências

- `frontend/src/proxy.ts`, `src/lib/auth/` (`actions.ts`, `refresh.ts`, `fresh-session.ts`, `jwt.ts`), `src/lib/session.ts`, `src/lib/client-ip.ts`
- `backend/apps/core/middleware.py::client_ip`, `config/settings/base.py` (`TRUSTED_PROXY_COUNT`, `NUM_PROXIES`)
- OWASP Session Management Cheat Sheet; RFC 7239 e documentação do `X-Forwarded-For` no ALB
