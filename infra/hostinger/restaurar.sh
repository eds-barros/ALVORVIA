#!/usr/bin/env bash
# Confere ou restaura uma cópia feita por copiar.sh.
#   ./restaurar.sh --conferir copias/20270101-031500                   só testa, em um banco separado
#   ./restaurar.sh --substituir-dados-atuais copias/20270101-031500    troca o banco pelo da cópia
set -euo pipefail
# shellcheck source=infra/hostinger/comum.sh
source "$(dirname "$0")/comum.sh"
exige_env

modo="${1:-}"
copia="${2:-}"
[[ "$modo" == --conferir || "$modo" == --substituir-dados-atuais ]] || erro "Escolha --conferir ou --substituir-dados-atuais."
[[ -f "$copia/banco.dump" && -f "$copia/arquivos.tar.gz" ]] || erro "Cópia não encontrada: $copia"

psql_em() { dc exec -T postgres psql -U alvorvia -d "$1" -v ON_ERROR_STOP=1 -qAt -c "$2"; }
recriar() {
  psql_em postgres "DROP DATABASE IF EXISTS $1 WITH (FORCE)"
  psql_em postgres "CREATE DATABASE $1 OWNER alvorvia"
  dc exec -T postgres pg_restore -U alvorvia -d "$1" --no-owner --exit-on-error < "$copia/banco.dump"
}
tabelas() { psql_em "$1" "SELECT count(*) FROM pg_tables WHERE schemaname NOT IN ('pg_catalog','information_schema')"; }

if [[ "$modo" == --conferir ]]; then
  trap 'psql_em postgres "DROP DATABASE IF EXISTS alvorvia_conferencia WITH (FORCE)" || true' EXIT
  recriar alvorvia_conferencia
  total="$(tabelas alvorvia_conferencia)"
  ((total > 0)) || erro "A cópia restaurou sem nenhuma tabela."
  echo "Cópia válida: $total tabelas, $(psql_em alvorvia_conferencia 'SELECT count(*) FROM public.platform_tenant') escola(s)."
  exit
fi

passo "Guardando a situação atual antes de trocar"
# Separa a cópia escolhida: a nova pode apagar a mais antiga, que talvez seja a escolhida.
guardada="$(mktemp -d copias/.restaurando-XXXXXX)"
trap 'rm -rf "$guardada"' EXIT
cp "$copia/banco.dump" "$copia/arquivos.tar.gz" "$guardada/"
copia="$guardada"
./copiar.sh

passo "Restaurando"
dc stop caddy web api worker beat pgbouncer
recriar alvorvia
# Os arquivos têm nome único e nunca mudam: basta repor os da cópia.
dc run --rm --no-deps -T migrar tar -C /dados/arquivos -xzf - < "$copia/arquivos.tar.gz"
dc exec -T redis redis-cli FLUSHALL > /dev/null
dc up -d --wait
echo "Restaurado. Entre em uma escola e confira."
