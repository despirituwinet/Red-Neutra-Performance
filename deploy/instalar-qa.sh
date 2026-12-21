#!/usr/bin/env bash
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  printf 'Ejecuta el instalador con sudo.\n' >&2
  exit 1
fi

origen=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
base=/opt/qa-automation
datos=/var/lib/qa-automation
config=/etc/qa-automation
servicio=qa-automation.service

test -f "$origen/app/main.py"
test -f "$origen/requirements.txt"
test -f "$origen/deploy/qa-automation.service"
apt-get update
apt-get install -y python3 python3-venv pandoc curl ca-certificates

if ! id qa-app >/dev/null 2>&1; then
  useradd --system --user-group --home-dir "$datos" --shell /usr/sbin/nologin qa-app
fi
install -d -m 0755 "$base"
install -d -m 0750 -o qa-app -g qa-app "$datos" "$datos/proyectos" "$datos/config"
install -d -m 0700 "$config"

version=$(mktemp -d "$base/release.XXXXXXXX")
chmod 0755 "$version"
cp -R "$origen/app" "$origen/qa_core" "$origen/runner" "$origen/requirements.txt" "$version/"
chown -R root:root "$version"
ln -s "$datos/config" "$version/config"
python3 -m venv "$version/.venv"
"$version/.venv/bin/python" -m pip install -q -r "$version/requirements.txt"

if [[ ! -f "$config/app.env" ]]; then
  umask 077
  env_nuevo=$(mktemp "$config/app.env.XXXXXXXX")
  "$version/.venv/bin/python" - > "$env_nuevo" <<'PY'
from secrets import token_urlsafe
from cryptography.fernet import Fernet

print(f"QA_MASTER_KEY={Fernet.generate_key().decode('ascii')}")
print(f"QA_RUNNER_TOKEN={token_urlsafe(32)}")
PY
  mv -- "$env_nuevo" "$config/app.env"
fi

if [[ ! -f "$datos/config/analistas.yaml" ]]; then
  install -m 0640 -o qa-app -g qa-app "$origen/deploy/analistas.ejemplo.yaml" "$datos/config/analistas.yaml"
fi

anterior=$(readlink "$base/current" || true)
enlace=$(mktemp -d "$base/switch.XXXXXXXX")
ln -s "$version" "$enlace/current"
mv -Tf -- "$enlace/current" "$base/current"
rmdir -- "$enlace"
install -m 0644 "$origen/deploy/$servicio" "/etc/systemd/system/$servicio"
systemctl daemon-reload
systemctl enable "$servicio"

if systemctl restart "$servicio"; then
  for intento in {1..15}; do
    if systemctl is-active --quiet "$servicio" &&
       curl --fail --silent --max-time 2 http://127.0.0.1:8000/api/config | grep -Fq '"credenciales_solo_runner":true'; then
      printf 'QA Automation está disponible en http://127.0.0.1:8000 dentro del servidor.\n'
      exit 0
    fi
    sleep 1
  done
fi

if [[ -n $anterior ]]; then
  enlace=$(mktemp -d "$base/switch.XXXXXXXX")
  ln -s "$anterior" "$enlace/current"
  mv -Tf -- "$enlace/current" "$base/current"
  rmdir -- "$enlace"
  systemctl restart "$servicio"
else
  systemctl stop "$servicio"
fi
printf 'El arranque no pasó la comprobación. Revisa sudo journalctl -u %s -n 40.\n' "$servicio" >&2
exit 1
