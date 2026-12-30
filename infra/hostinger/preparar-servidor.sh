#!/usr/bin/env bash
# Prepara um Ubuntu 24.04 novo, uma única vez, como root: atualizações, firewall, usuário próprio e cópia diária.
# Pode ser repetido sem estragar nada.
set -euo pipefail

USUARIO=alvorvia
PASTA=/opt/alvorvia

[[ $EUID -eq 0 ]] || { echo "Rode como root." >&2; exit 1; }
passo() { echo; echo "==> $*"; }

passo "Atualizando o sistema"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get upgrade -yq
apt-get install -yq ca-certificates cron curl git openssl ufw unattended-upgrades
printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' > /etc/apt/apt.conf.d/20auto-upgrades
timedatectl set-timezone America/Sao_Paulo

passo "Docker"
if ! docker compose version >/dev/null 2>&1; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  # shellcheck source=/dev/null
  . /etc/os-release
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $VERSION_CODENAME stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -q
  apt-get install -yq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
systemctl enable --now docker cron

passo "Memória de reserva (a construção do site usa bastante)"
if [[ -z "$(swapon --show --noheadings)" && ! -e /swapfile ]]; then
  fallocate -l 4G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

passo "Usuário $USUARIO"
id "$USUARIO" >/dev/null 2>&1 || adduser --disabled-password --gecos "" "$USUARIO"
usermod -aG docker "$USUARIO"
casa="$(getent passwd "$USUARIO" | cut -d: -f6)"
install -d -m 700 -o "$USUARIO" -g "$USUARIO" "$casa/.ssh"
if [[ -s /root/.ssh/authorized_keys ]]; then
  install -m 600 -o "$USUARIO" -g "$USUARIO" /root/.ssh/authorized_keys "$casa/.ssh/authorized_keys"
fi
[[ -e "$casa/.ssh/id_ed25519" ]] || runuser -u "$USUARIO" -- ssh-keygen -q -t ed25519 -N "" -C "servidor-homologacao" -f "$casa/.ssh/id_ed25519"
install -d -o "$USUARIO" -g "$USUARIO" "$PASTA"

passo "Firewall: só SSH, HTTP e HTTPS"
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443
ufw --force enable

passo "Acesso por SSH"
if [[ -s /root/.ssh/authorized_keys ]]; then
  # Começa por 00: no sshd, vale a primeira ocorrência de cada opção.
  printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin prohibit-password\n' > /etc/ssh/sshd_config.d/00-alvorvia.conf
  mkdir -p /run/sshd
  sshd -t
  systemctl reload ssh 2>/dev/null || systemctl restart ssh
  echo "Entrada por senha desligada; só por chave. Teste em outra janela antes de fechar esta."
else
  echo "ATENÇÃO: nenhuma chave SSH cadastrada. A entrada por senha continua ligada. Cadastre a chave e rode de novo."
fi

passo "Cópia diária às 3h15"
echo "15 3 * * * $USUARIO [ ! -x $PASTA/infra/hostinger/copiar.sh ] || $PASTA/infra/hostinger/copiar.sh 2>&1 | logger -t alvorvia-copia" > /etc/cron.d/alvorvia
chmod 644 /etc/cron.d/alvorvia

passo "Pronto. Cadastre esta chave no GitHub, em Settings > Deploy keys, sem permissão de escrita:"
cat "$casa/.ssh/id_ed25519.pub"
