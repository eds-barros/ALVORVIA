# shellcheck shell=bash
# Funções usadas pelos outros scripts.
cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1

erro() { echo "ERRO: $*" >&2; exit 1; }
passo() { echo; echo "==> $*"; }
dc() { docker compose "$@"; }
exige_env() { [[ -f .env ]] || erro "Falta o arquivo .env. Rode primeiro: ./configurar.sh <domínio> <e-mail>"; }
