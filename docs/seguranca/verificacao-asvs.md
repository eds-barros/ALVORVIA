# Verificação de segurança pelo OWASP ASVS

Autoavaliação de 2026-12-27 (ciclo C9.3), por capítulo do OWASP ASVS 5.0, tendo o nível 2 como referência (RNF-SEG-03). Prepara o pentest: mostra o que já tem prova automatizada e o que falta. **Não é certificação** e não substitui a conferência item a item por um avaliador independente.

Situação: **Atende** (com teste ou configuração verificável), **Parcial** (falta algo descrito na linha), **Não se aplica**.

| Capítulo | Situação | Como é feito | Prova |
|---|---|---|---|
| V1 Codificação e sanitização | Atende | ORM parametrizado; React escapa o texto; sem HTML vindo de usuário; planilhas neutralizam fórmulas | `seguranca.spec.ts` (texto com HTML), `core/tests/test_tabular.py`, `audit/tests/test_audit_api.py` |
| V2 Validação e regra de negócio | Atende | Validação no serializer e no service; valores de pagamento conferidos no servidor; limites de tentativas | Testes de cada módulo |
| V3 Frontend | Atende | CSP com nonce por resposta, sem `unsafe` em scripts; HSTS; cookies `__Host-`; conferência de origem em toda escrita | `seguranca.spec.ts` |
| V4 API | Atende | Contrato OpenAPI validado no CI; navegador só fala com o BFF; webhooks com segredo no endereço e assinatura | `config/tests/test_security_sweep.py`, `finance/tests/test_charges_api.py` |
| V5 Arquivos | Parcial | Tipo pelo conteúdo, tamanho máximo, bucket privado, URL curta, download só depois do antimalware | `people/tests/test_people_documents.py`. A varredura do GuardDuty só pode ser exercitada na AWS |
| V6 Autenticação | Parcial | Argon2id, bloqueio por tentativas, TOTP com antirreplay, mesma resposta para conta inexistente | `identity/tests/test_auth_flow.py`, `acesso.setup.ts`. Faltam a lista de senhas vazadas (DT-17) e o MFA obrigatório da Direção e da Supervisão (decisão do Product Owner: "por enquanto não") |
| V7 Sessão | Parcial | Refresh rotativo; saída encerra também os tokens de acesso; logout global; troca de senha encerra tudo | `test_logout_ends_every_token_of_that_session_only`, `seguranca.spec.ts`. Falta decidir o limite absoluto da sessão |
| V8 Autorização | Atende | Permissão por rota, escopo por unidade, turma ou família, e schema por escola | `test_security_sweep.py`, `familia.spec.ts`, testes de cada módulo |
| V9 Tokens autocontidos | Atende | Assinatura, `aud`, `iss`, validade e escola conferidos em toda requisição | `identity/tests/test_auth_flow.py`, `core/tests/test_tenancy.py` |
| V10 OAuth e OIDC | Não se aplica | Sem login por terceiros na R1 | — |
| V11 Criptografia | Atende | Fernet nos campos sensíveis, HMAC para busca de CPF, troca de chave testada | `identity/tests/test_rotate_field_keys.py`, [rotação de chaves](../operacao/rotacao-de-chaves.md) |
| V12 Comunicação | Parcial | TLS 1.2 ou superior, HTTP redirecionado, TLS até o banco e o Redis | Terraform validado; falta conferir no ambiente criado |
| V13 Configuração | Parcial | Segredos fora do código, varredura de segredos e de dependências no CI | `security.yml`. Uma exceção aberta: pillow, até 2027-03-31. Redis sem senha (DT-11) |
| V14 Proteção de dados | Atende | Campos classificados, CPF mascarado, saúde com leitura auditada, `Cache-Control: no-store` na API (corrigido em 2026-12-27; antes, só o BFF enviava) | [Privacidade](../modulos/privacidade.md), dicionário de dados |
| V15 Arquitetura | Atende | Fronteiras entre módulos verificadas no CI; SAST | `lint-imports`, `security.yml` |
| V16 Logs e erros | Atende | Dados pessoais mascarados; auditoria que não aceita alteração; erro sem detalhe interno | `core/tests/test_foundation_unit.py`, `core/tests/test_telemetry.py`, `audit/tests` |
| V17 WebRTC | Não se aplica | Não é usado | — |

## Varredura de rotas

`backend/config/tests/test_security_sweep.py` percorre todas as rotas registradas (mais de 300 operações), e não só as documentadas:

1. **Sem login**, só respondem as rotas da lista pública, com o motivo de cada grupo no próprio arquivo.
2. **Com a sessão de outra escola**, nenhuma rota interna responde.
3. **Com cada perfil padrão**, toda rota cuja permissão o perfil não tem responde 403.

Uma rota nova sem proteção reprova o CI. Uma exceção só entra na lista por alteração revisada. O perfil Suporte fica fora do item 3, porque só existe durante uma autorização temporária; ele tem testes próprios em `access/tests/test_rbac.py`.

A varredura usa identificadores inexistentes: prova a permissão, não o alcance sobre um registro real. O alcance foi conferido à parte, com 308 chamadas por situação: outra família, professor de outra turma e equipe de outra unidade.

## Achados desta verificação

| # | Achado | Risco | Situação |
|---|---|---|---|
| 1 | Qualquer professor lia as adaptações pedagógicas de qualquer aluno da unidade | Dado sensível de criança além do necessário | **Corrigido:** só de alunos das turmas em que leciona hoje; os demais respondem 404 |
| 2 | Depois de "Sair", um token de acesso copiado valia por até 15 minutos | Uso da sessão por terceiro | **Corrigido:** a saída encerra a sessão inteira (ADR-0023, claim `sid`) |
| 3 | O site não enviava `Strict-Transport-Security` (a API enviava) | Primeiro acesso por HTTP sujeito a interceptação | **Corrigido** |
| 4 | Sem teto de duração: a sessão usada todo dia nunca pede a senha de novo | Aparelho compartilhado ou perdido | **A VALIDAR** com o Product Owner |
| 5 | Senhas vazadas conhecidas são aceitas (DT-17) | Contas invadidas por reaproveitamento de senha | **A VALIDAR** |
| 6 | MFA opcional para Direção e Supervisão | Perfil com acesso amplo protegido só por senha | Aceito por enquanto pelo Product Owner; rever antes da produção |

O [teste de intrusão interno](pentest-interno.md), do mesmo dia, traz mais sete achados: cinco corrigidos, um a decidir e um informativo.

## Fora do alcance desta verificação

Infraestrutura real na AWS (WAF, rede, IAM), provedores de pagamento e assinatura, engenharia social e carga maliciosa. Os três primeiros entram no [escopo do pentest](escopo-do-pentest.md) quando existirem.
