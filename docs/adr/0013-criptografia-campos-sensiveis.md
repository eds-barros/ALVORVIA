# ADR-0013: Criptografar campos sensíveis na aplicação com rotação de chaves

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Product Owner, Arquitetura |
| Requisitos relacionados | RNF-SEG-02; RN-CAD-006; RN-FIN-010 |

## Contexto

A criptografia em repouso do RDS protege contra acesso físico/snapshot, mas não contra vazamento por consulta, backup lógico ou acesso indevido ao banco. Alguns campos têm risco muito alto.

## Decisão

Campos de alto risco — diagnóstico/CID e descrições clínicas, segredos TOTP, credenciais de integração — usam campo customizado `EncryptedTextField` (Fernet via `cryptography.MultiFernet`), com chaves por ambiente no Secrets Manager (protegidas por KMS) e suporte a rotação (re-cifragem em lote). Campos usados em busca exata usam coluna HMAC auxiliar (ex.: `cpf_hmac`). Campos criptografados não são filtráveis nem ordenáveis.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| Só criptografia do RDS | Transparente | Não protege contra acesso lógico |
| pgcrypto no banco | Sem código Python | Chave trafega para o banco; logs de consulta podem expor |
| Envelope encryption KMS por registro | Chave por dado | Custo e latência de chamadas KMS |
| **Fernet na aplicação + chaves no Secrets Manager** | Simples, rotacionável, testável | Campos não pesquisáveis; gestão de chaves na aplicação |

## Consequências

**Positivas**

- Vazamento do banco não expõe os campos mais sensíveis

**Negativas / custos**

- Restrições de consulta nesses campos
- Perda da chave = perda do dado (backup de chaves obrigatório)

**Ações decorrentes**

- Listar campos cifrados no dicionário de dados (Etapa 4)
- Runbook de rotação de chaves: [rotacao-de-chaves.md](../operacao/rotacao-de-chaves.md) (C9.2)

## Referências

- Documentação `cryptography` (Fernet)
