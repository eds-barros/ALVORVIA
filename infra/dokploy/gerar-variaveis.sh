#!/usr/bin/env bash
# Gera, neste computador, as variáveis para colar na aba Environment do Dokploy.
#   bash infra/dokploy/gerar-variaveis.sh alvorvia.exemplo.com.br
set -euo pipefail
cd "$(dirname "$0")"
erro() { echo "ERRO: $*" >&2; exit 1; }

dominio="${1:-}"
[[ "$dominio" =~ ^([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}$ ]] || erro "Informe o domínio, em minúsculas. Ex.: alvorvia.exemplo.com.br"
# Trocar as chaves deixaria os dados cifrados ilegíveis para sempre.
[[ ! -e .env ]] || erro "infra/dokploy/.env já existe e não será trocado: sem as chaves dele, os dados cifrados não abrem mais."

aleatorio() { openssl rand -hex 32; }
umask 077
cat > .env <<FIM
# Contém segredos: não envie a ninguém nem ao Git. Guarde uma cópia em um cofre de senhas.
DOMINIO=$dominio
POSTGRES_PASSWORD=$(aleatorio)
DJANGO_SECRET_KEY=$(aleatorio)
JWT_SIGNING_KEY=$(aleatorio)
PII_HMAC_KEY=$(aleatorio)
FIELD_ENCRYPTION_KEYS=$(openssl rand -base64 32 | tr '+/' '-_')
# Entrada da caixa de e-mails de teste, no formato usuario:senha
EMAILS_ACESSO=alvorvia:$(openssl rand -hex 12)
FIM
echo "Criado: infra/dokploy/.env. Copie o conteúdo para a aba Environment do Dokploy."
