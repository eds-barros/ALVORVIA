#!/usr/bin/env bash
# Cria uma escola fictícia com todos os módulos.
#   ./criar-escola.sh demo "Escola Demonstração" direcao@exemplo.com.br "Nome da Direção"
# O convite do administrador fica no Mailpit (guia, seção 6).
set -euo pipefail
# shellcheck source=infra/hostinger/comum.sh
source "$(dirname "$0")/comum.sh"
exige_env
[[ $# -eq 4 ]] || erro 'Uso: ./criar-escola.sh <endereço> "<nome da escola>" <e-mail do administrador> "<nome do administrador>"'

dc exec -T api python manage.py shell -v 0 -c '
from apps.platform.models import Module, Plan
plan, created = Plan.objects.get_or_create(
    code="demonstracao",
    defaults={"name": "Demonstração", "max_active_students": 1000, "monthly_price": 0},
)
if created:
    plan.modules.set(Module.objects.all())
'
# CNPJ de exemplo, válido só na conta dos dígitos; muda a cada escola porque não pode repetir.
cnpj="$(dc exec -T api python -c '
import random
d = [random.randint(0, 9) for _ in range(8)] + [0, 0, 0, 1]
for w in ([5,4,3,2,9,8,7,6,5,4,3,2], [6,5,4,3,2,9,8,7,6,5,4,3,2]):
    r = sum(a * b for a, b in zip(d, w)) % 11
    d.append(0 if r < 2 else 11 - r)
print("".join(map(str, d)))')"
dc exec -T api python manage.py provision_tenant --slug "$1" --name "$2" --legal-name "$2" --cnpj "$cnpj" \
  --plan demonstracao --contact-email "$3" --admin-email "$3" --admin-name "$4"
echo "Endereço: https://$1.$(sed -n 's/^DOMINIO=//p' .env)"
