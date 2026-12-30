#!/usr/bin/env bash
# Cria o .env com chaves novas. Uso: ./configurar.sh teste.alvorvia.com.br voce@exemplo.com.br
set -euo pipefail
# shellcheck source=infra/hostinger/comum.sh
source "$(dirname "$0")/comum.sh"

dominio="${1:-}"
email="${2:-}"
[[ "$dominio" =~ ^([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}$ ]] || erro "Informe o domínio, em minúsculas. Ex.: teste.alvorvia.com.br"
[[ "$email" =~ ^[^@[:space:]\$\"\']+@[^@[:space:]\$\"\']+$ ]] || erro "Informe o e-mail que recebe avisos sobre os certificados."
# Trocar as chaves deixaria os dados cifrados ilegíveis para sempre.
[[ ! -e .env ]] || erro "O .env já existe e não será trocado: sem as chaves dele, os dados cifrados não abrem mais."

aleatorio() { openssl rand -hex 32; }

umask 077
cat > .env <<FIM
# Gerado por configurar.sh. Contém segredos: não envie a ninguém nem ao Git. Guarde uma cópia fora do servidor.
DOMINIO=$dominio
ACME_EMAIL=$email
VERSAO=atual

POSTGRES_PASSWORD=$(aleatorio)
DJANGO_SECRET_KEY=$(aleatorio)
JWT_SIGNING_KEY=$(aleatorio)
PII_HMAC_KEY=$(aleatorio)
FIELD_ENCRYPTION_KEYS=$(openssl rand -base64 32 | tr '+/' '-_')

# Avisos no navegador (opcional): docker compose exec api python manage.py generate_vapid_keys
VAPID_PRIVATE_KEY=

# Vazio: os e-mails ficam no Mailpit e não chegam a ninguém. Preencha só para testar com um provedor real.
EMAIL_HOST=
EMAIL_PORT=
EMAIL_USE_TLS=
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
FIM
echo "Criado: $PWD/.env"
echo "Próximo passo: ./publicar.sh"
