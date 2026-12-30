#!/usr/bin/env bash
# Publica uma versão: constrói, copia o banco, migra, troca os contêineres e confere.
#   ./publicar.sh                          última versão da main
#   ./publicar.sh <commit> --sem-migrar    volta a uma versão anterior (o banco não volta)
#   ./publicar.sh --codigo-atual           usa a pasta como está, sem buscar no GitHub
set -euo pipefail
# shellcheck source=infra/hostinger/comum.sh
source "$(dirname "$0")/comum.sh"

main() {
  local alvo="origin/main" migrar=1 buscar=1 arg
  for arg in "$@"; do
    case "$arg" in
      --sem-migrar) migrar=0 ;;
      --codigo-atual) buscar=0 ;;
      -*) erro "Opção desconhecida: $arg" ;;
      *) alvo="$arg" ;;
    esac
  done
  exige_env

  if ((buscar)); then
    passo "Buscando o código"
    [[ -z "$(git status --porcelain --untracked-files=no)" ]] || erro "Há arquivos alterados no servidor. Veja com: git status"
    git fetch --quiet origin
    git checkout --quiet --detach "$alvo"
    # O checkout pode ter trocado este arquivo: recomeça com a versão nova dele.
    local opcoes=(--codigo-atual)
    ((migrar)) || opcoes+=(--sem-migrar)
    exec ./publicar.sh "${opcoes[@]}"
  fi

  local versao
  versao="$(git rev-parse --short=12 HEAD)"
  export VERSAO="$versao"

  passo "Construindo a versão $versao (a atual continua no ar)"
  dc --profile tarefas build

  passo "Banco de dados e filas"
  dc up -d --wait postgres redis
  ./copiar.sh

  if ((migrar)); then
    passo "Migrando o banco"
    dc run --rm -T migrar || erro "A migração falhou. A versão anterior continua no ar; a cópia feita agora está em copias/."
  fi

  passo "Trocando os contêineres"
  dc up -d --wait --remove-orphans
  # O Caddyfile é montado como arquivo: só um contêiner novo enxerga a versão trocada pelo Git.
  dc up -d --wait --no-deps --force-recreate caddy
  sed -i "s/^VERSAO=.*/VERSAO=$versao/" .env

  passo "Conferindo"
  conferir

  # Mantém as três versões mais novas, para voltar depressa.
  local imagem
  for imagem in alvorvia-backend alvorvia-web; do
    docker images "$imagem" --format '{{.Repository}}:{{.Tag}}' | tail -n +4 | xargs -r docker rmi >/dev/null 2>&1 || true
  done
  echo; echo "No ar: versão $versao em https://console.$(sed -n 's/^DOMINIO=//p' .env)"
}

conferir() {
  local tentativa
  dc exec -T web wget -qO- http://127.0.0.1:3000/api/health >/dev/null || erro "O site não respondeu. Veja: docker compose logs web"
  dc exec -T web wget -qO- http://api:8000/readyz >/dev/null || erro "A API não respondeu. Veja: docker compose logs api"
  for tentativa in 1 2 3 4 5 6; do
    if dc exec -T worker celery -A config inspect ping --timeout 5 >/dev/null 2>&1; then return; fi
    sleep 3
  done
  erro "O processador de tarefas não respondeu após $tentativa tentativas. Veja: docker compose logs worker"
}

main "$@"
exit
