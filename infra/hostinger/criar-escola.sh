#!/usr/bin/env bash
# Cria uma escola fictícia com todos os módulos.
#   ./criar-escola.sh demo "Escola Demonstração" direcao@exemplo.com.br "Nome da Direção"
# O convite do administrador fica no Mailpit (guia, seção 6).
set -euo pipefail
# shellcheck source=infra/hostinger/comum.sh
source "$(dirname "$0")/comum.sh"
exige_env
[[ $# -eq 4 ]] || erro 'Uso: ./criar-escola.sh <endereço> "<nome da escola>" <e-mail do administrador> "<nome do administrador>"'
dc exec -T api python manage.py create_demo_tenant "$@"
