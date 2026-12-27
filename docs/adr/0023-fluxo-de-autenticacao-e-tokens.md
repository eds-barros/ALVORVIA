# ADR-0023: Autenticar em etapas com tokens assinados e emitir JWT vinculado ao contexto (tenant, suporte ou plataforma)

| Campo | Valor |
|---|---|
| Status | Aceito |
| Data | 2026-12-18 |
| Decisores | Arquitetura, Segurança |
| Requisitos relacionados | RF-IAM-001 a 004, RF-IAM-008 a 010, RN-IAM-002 a 005, RN-IAM-007, RF-PLT-008, RF-AUD-003, RNF-SEG-04, RNF-SEG-06; ADR-0004, ADR-0007, ADR-0011 |

## Contexto

O ADR-0004 definiu a identidade global no `public` e os perfis no schema do tenant. O ADR-0011 definiu o BFF com tokens em cookies httpOnly. Faltava decidir:

1. **Etapas do login.** Senha, MFA, escolha da instituição e ativação obrigatória do MFA precisam de estado entre requisições, sem sessão no servidor.
2. **Vínculo do token ao tenant.** O BFF chama a API por um host interno (`http://api:8000`) e envia o tenant em `X-Tenant` (DT-09). O cabeçalho não pode ser confiável sozinho.
3. **Revogação.** RN-IAM-004 exige revogação em troca de senha e logout global. RN-IAM-007 exige efeito imediato ao desativar um vínculo.
4. **Suporte da plataforma.** O acesso do suporte a um tenant (RF-PLT-008) precisa de autorização vigente, MFA, trilha e restrição de escrita.
5. **Bloqueio.** RN-IAM-002 pede bloqueio por tentativas sem revelar se a conta existe.

## Decisão

1. **Biblioteca:** djangorestframework-simplejwt 5.5, com o app `token_blacklist` no `public`.
    - HS256 com chave própria (`JWT_SIGNING_KEY`), separada da `SECRET_KEY`.
    - `aud` e `iss` fixos e `leeway` de 5 s.
    - Access de 15 min e refresh de 7 dias, rotativo, com o anterior revogado (RN-IAM-004).
    - O texto do refresh não é gravado no banco; só o `jti`.
2. **Claims de contexto** em access e refresh:
    - `ctx`: `tenant`, `support` ou `platform`;
    - `tid`: id do tenant, ausente em `platform`;
    - `amr`: `pwd`, `otp` ou `rec`;
    - `sid`: a sessão, igual em todas as renovações (acrescentado em 2026-12-27, C9.3). A saída marca o `sid` como encerrado no cache global até o último token de acesso vencer. Antes disso, um token copiado valia por até 15 min depois do "Sair". Se o cache perder a marca, volta a valer esse limite.

    **Não** há lista de permissões nem `roles_version` no token: as permissões são resolvidas no servidor a cada requisição, com cache invalidado por versão (ver "Desvio do desenho" abaixo).
3. **Etapas do login** com tokens de pré-autenticação assinados (`django.core.signing`):
    - cada token carrega etapa, `amr`, origem (`public` ou id do tenant do host) e alvo;
    - validade de 5 min;
    - uso único, com o `nonce` gravado no cache global.

    As respostas indicam a próxima etapa em `status`: `mfa_required`, `select_tenant`, `mfa_setup_required` ou `authenticated`.
4. **Escolha do contexto:**
    - Login iniciado no host de um tenant: o contexto é esse tenant. Exige vínculo ativo e ao menos um perfil vigente (RN-IAM-005).
    - Equipe da plataforma com autorização vigente no tenant (RF-PLT-008): o contexto é `support`. Exige MFA, e a escrita é recusada (somente leitura, A VALIDAR).
    - Login no Console (`public`):
        - as opções são os vínculos ativos e, para a equipe, o Console;
        - com uma única opção, a seleção é automática;
        - o Console sempre exige MFA (RN-IAM-003).
5. **MFA obrigatório:**
    - Exigido quando algum perfil vigente do usuário no tenant tem `requires_mfa`.
    - Sem TOTP ativo, o fluxo para em `mfa_setup_required`. O mesmo token de pré-autenticação permite ativar e confirmar o TOTP e concluir o login.
    - O TOTP é próprio:
        - pyotp, com segredo cifrado (ADR-0013);
        - antirreplay por `last_used_step`;
        - 10 códigos de recuperação com HMAC.
6. **Autenticação por requisição** (`TenantJWTAuthentication`):
    - valida assinatura, validade, `aud` e `iss`;
    - confere `ctx`/`tid` com o tenant resolvido pelo middleware; divergência gera **401 `token_tenant_mismatch`**;
    - confere `iat` com `User.tokens_valid_after` (logout global e troca de senha);
    - confere vínculo ativo, autorização de suporte vigente ou equipe da plataforma (cache de 60 s, invalidado por sinal: efeito imediato, RN-IAM-007);
    - grava o ator no contexto da requisição, para auditoria.
7. **Resolução do tenant** (`TenantResolutionMiddleware`, substitui o `TenantMainMiddleware`):
    - por `Domain`;
    - por `X-Tenant` **somente** nos hosts de `TENANT_HEADER_HOSTS` (hosts internos);
    - pelo `public` no host do Console.

    Tenants em `provisioning`, `failed` ou `cancelled` recebem 403. Tenants `suspended` aceitam somente leitura e autenticação, e só o Administrador entra (RN-PLT-004).
8. **Bloqueio (RN-IAM-002):**
    - contadores no cache global (Redis), por usuário ou pelo HMAC do identificador informado;
    - 5 falhas em 15 min bloqueiam por 15 min, com e-mail ao titular;
    - hash fictício para contas inexistentes, para não revelar a existência da conta;
    - códigos de MFA errados contam para o bloqueio;
    - além disso, throttle por IP nos endpoints públicos (`auth` 20/min, `auth_sensitive` 5/min, RNF-SEG-06).
9. **Auditoria das falhas:** o tratador de `DomainError` não desfaz a transação da requisição. Assim, falhas de login, MFA e negativas de permissão ficam na trilha (RF-AUD-003). Os services que alteram dados usam `transaction.atomic` próprio e desfazem as alterações ao falhar.

### Desvio do desenho da Etapa 3

O documento de multi-tenancy previa a claim `roles_version` no access token. Ela foi descartada:

- um token com versão antiga continuaria válido por até 15 min após uma mudança de perfis;
- a consulta da versão atual custa uma leitura indexada por requisição.

As permissões efetivas ficam em cache por (usuário, versão atual, época do catálogo, data), no cache prefixado pelo schema.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **simplejwt + tokens de etapa assinados (escolhida)** | Padrão do ecossistema DRF; revogação por `jti`; etapas sem estado no servidor; testável | Lógica de etapas própria; `jti` consultado no refresh |
| Sessão Django (cookie de sessão) no backend | Revogação trivial | O BFF já guarda a sessão; dupla sessão; não serve ao app móvel (Q-04) |
| django-allauth headless + MFA | Fluxos prontos | Acopla a identidade ao modelo do allauth; multi-tenant por schema exigiria adaptações; MFA guarda o segredo sem a nossa criptografia |
| Provedor externo (Cognito, Keycloak) | MFA e políticas gerenciadas | Custo e operação; identidade global com vínculos por tenant exigiria sincronização; latência; dados de identidade fora do nosso controle de LGPD |
| `roles_version` no token | Evita uma leitura por requisição | Atraso de até 15 min para revogar permissões |
| django-otp (`TOTPDevice`) | Pronto | Segredo em hexadecimal sem criptografia (contraria o ADR-0013) |

## Consequências

**Positivas**

- O cabeçalho `X-Tenant` só tem efeito em hosts internos, e o token é inútil fora do seu tenant (RNF-SEG-04).
- Revogação imediata de vínculo, logout global e troca de senha.
- Login, MFA, seleção e ativação do MFA formam um fluxo único, consumível pelo BFF e pelo app móvel.

**Negativas / custos**

- Cada requisição autenticada faz:
    - uma consulta de usuário;
    - uma de vínculo (em cache);
    - uma de versão de perfis.
- A tabela `OutstandingToken` cresce. Exige limpeza periódica (`flushexpiredtokens`, a agendar no beat).
- O e-mail transacional depende do SES (DT-18).

**Ações decorrentes**

- C1B.2: rotas do BFF para login, MFA, seleção e refresh, e telas correspondentes (DT-07).
- Agendar `flushexpiredtokens` diariamente (Etapa 8).
- Lista de senhas vazadas (HIBP com k-anonimato) além da lista comum do Django (DT-17, A VALIDAR).

## Referências

- [multi-tenancy §2 e §3](../arquitetura/multi-tenancy.md), [identidade-e-acesso.md](../modulos/identidade-e-acesso.md)
- RFC 6238 (TOTP), RFC 8176 (valores de `amr`), NIST SP 800-63B §5.1.4 e §5.2.2
