#!/usr/bin/env bash
# Cópias do banco e dos arquivos, em /copias. Roda dentro do contêiner; no painel, use o terminal de alvorvia-copias.
#   copias listar
#   copias agora                                cópia avulsa
#   copias conferir <nome>                      restaura em um banco separado e apaga
#   copias substituir-dados-atuais <nome>       troca o banco pelo da cópia
#   copias diaria | antes-de-migrar             usados pela publicação
set -euo pipefail
export PGHOST=postgres PGUSER=alvorvia
umask 077

erro() { echo "ERRO: $*" >&2; exit 1; }
sql() { psql -d "$1" -v ON_ERROR_STOP=1 -qAt -c "$2"; }

copiar() { # <prefixo>
  local parcial nome
  nome="$1-$(date +%Y%m%d-%H%M%S)"
  parcial="$(mktemp -d /copias/.parcial-XXXXXX)"
  # Interrompida no meio, não deixa uma cópia que pareça inteira.
  if ! { pg_dump -d alvorvia -Fc -f "$parcial/banco.dump" \
      && pg_restore --list "$parcial/banco.dump" > /dev/null \
      && tar -C /dados/arquivos -czf "$parcial/arquivos.tar.gz" . \
      && tar -tzf "$parcial/arquivos.tar.gz" > /dev/null; }; then
    rm -rf "$parcial"
    erro "A cópia falhou. As anteriores foram mantidas."
  fi
  mv "$parcial" "/copias/$nome"
  # Mantém as 7 mais novas de cada tipo.
  find /copias -mindepth 1 -maxdepth 1 -type d -name "$1-20*" | sort -r | tail -n +8 | xargs -r rm -rf
  echo "Cópia pronta: $nome ($(du -sh "/copias/$nome" | cut -f1))"
}

restaurar_em() { # <banco> <pasta>
  sql postgres "DROP DATABASE IF EXISTS $1 WITH (FORCE)"
  sql postgres "CREATE DATABASE $1 OWNER alvorvia"
  pg_restore -d "$1" --no-owner --exit-on-error "$2/banco.dump"
  (( $(sql "$1" "SELECT count(*) FROM pg_tables WHERE schemaname NOT IN ('pg_catalog','information_schema')") > 0 )) \
    || erro "A cópia não tem nenhuma tabela."
}

limpar_redis() {
  local resposta
  exec 3<>/dev/tcp/redis/6379 || return 1
  printf 'FLUSHALL\r\n' >&3
  read -r -t 10 resposta <&3 || return 1
  exec 3>&-
  [[ "$resposta" == +OK* ]]
}

escolher() {
  [[ "${1:-}" =~ ^[a-z-]+-[0-9]{8}-[0-9]{6}$ && -f "/copias/$1/banco.dump" && -f "/copias/$1/arquivos.tar.gz" ]] \
    || erro "Cópia não encontrada. Veja os nomes com: copias listar"
}

case "${1:-}" in
  listar) find /copias -mindepth 1 -maxdepth 1 -type d -name '*-20*' -exec basename {} \; | sort ;;
  agora) copiar avulsa ;;
  antes-de-migrar)
    if [[ "$(sql alvorvia "SELECT to_regclass('public.platform_tenant') IS NOT NULL")" == t ]]; then
      copiar antes-de-migrar
    else
      echo "Primeira publicação: ainda não há o que copiar."
    fi
    ;;
  diaria)
    # Uma por dia, às 6h15 UTC (3h15 em Brasília). Uma falha aparece no registro e não para as próximas.
    trap 'exit 0' TERM INT
    echo "Cópia diária agendada para as 6h15 UTC."
    while true; do
      agora="$(date -u +%s)"
      alvo=$(( agora / 86400 * 86400 + 6 * 3600 + 900 ))
      (( alvo > agora )) || alvo=$(( alvo + 86400 ))
      sleep $(( alvo - agora )) & wait $!
      "$0" copia-do-dia || true
    done
    ;;
  copia-do-dia) copiar diaria ;;
  conferir)
    escolher "${2:-}"
    trap 'sql postgres "DROP DATABASE IF EXISTS alvorvia_conferencia WITH (FORCE)"' EXIT
    restaurar_em alvorvia_conferencia "/copias/$2"
    echo "Cópia válida: $(sql alvorvia_conferencia 'SELECT count(*) FROM public.platform_tenant') escola(s)."
    ;;
  substituir-dados-atuais)
    escolher "${2:-}"
    # Restaura ao lado primeiro: se a cópia tiver defeito, o banco atual nem é tocado.
    restaurar_em alvorvia_nova "/copias/$2"
    guardada="$(mktemp -d)"
    cp "/copias/$2/arquivos.tar.gz" "$guardada/"
    copiar antes-de-restaurar
    # Com as conexões barradas, ninguém grava no banco antigo durante a troca.
    sql postgres "ALTER DATABASE alvorvia WITH ALLOW_CONNECTIONS false"
    trap 'sql postgres "ALTER DATABASE alvorvia WITH ALLOW_CONNECTIONS true"' EXIT
    sql postgres "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname IN ('alvorvia','alvorvia_nova')" > /dev/null
    sleep 1
    sql postgres "DROP DATABASE IF EXISTS alvorvia_anterior WITH (FORCE)"
    psql -d postgres -v ON_ERROR_STOP=1 -q <<'SQL'
BEGIN;
ALTER DATABASE alvorvia RENAME TO alvorvia_anterior;
ALTER DATABASE alvorvia_nova RENAME TO alvorvia;
COMMIT;
SQL
    trap - EXIT
    sql postgres "DROP DATABASE alvorvia_anterior WITH (FORCE)"
    # Os arquivos têm nome único e nunca mudam: basta repor os da cópia.
    tar -C /dados/arquivos -xzf "$guardada/arquivos.tar.gz"
    rm -rf "$guardada"
    # Filas e cache falam do banco antigo.
    limpar_redis || erro "Dados trocados, mas o Redis não foi limpo. Reinicie a pilha no painel."
    # O PgBouncer só tenta de novo 15 s depois de uma conexão recusada (server_login_retry).
    sleep 17
    echo "Restaurado. Todos precisam entrar de novo. Situação anterior: a cópia antes-de-restaurar mais nova."
    ;;
  *) sed -n '2,8p' "$0"; exit 1 ;;
esac
