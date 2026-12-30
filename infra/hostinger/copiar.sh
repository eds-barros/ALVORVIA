#!/usr/bin/env bash
# Copia o banco e os arquivos para copias/<data>/ e mantém as 7 mais novas. Roda todo dia pelo cron.
set -euo pipefail
# shellcheck source=infra/hostinger/comum.sh
source "$(dirname "$0")/comum.sh"
exige_env
umask 077

mkdir -p copias
nome="$(date +%Y%m%d-%H%M%S)"
parcial="copias/.parcial-$nome"
mkdir "$parcial"
trap 'rm -rf "$parcial"' EXIT

dc exec -T postgres pg_dump -U alvorvia -d alvorvia -Fc > "$parcial/banco.dump"
# Um arquivo cortado no meio não tem o índice legível.
dc exec -T postgres pg_restore --list < "$parcial/banco.dump" > /dev/null
dc run --rm --no-deps -T migrar tar -C /dados/arquivos -czf - . > "$parcial/arquivos.tar.gz"
tar -tzf "$parcial/arquivos.tar.gz" > /dev/null
mv "$parcial" "copias/$nome"

find copias -mindepth 1 -maxdepth 1 -type d -name '20??????-??????' | sort -r | tail -n +8 | xargs -r rm -rf
echo "Cópia pronta: $PWD/copias/$nome ($(du -sh "copias/$nome" | cut -f1))"
