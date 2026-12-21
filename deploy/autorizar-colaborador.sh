#!/usr/bin/env bash
set -euo pipefail

if [[ $EUID -ne 0 || $# -ne 2 || ! $1 =~ ^[a-z][a-z0-9-]{0,18}$ ]]; then
  printf 'Uso: sudo bash deploy/autorizar-colaborador.sh nombre archivo_ed25519.pub\n' >&2
  exit 1
fi

usuario=qa-acceso-$1
autorizacion=/etc/qa-automation/accesos
install -d -m 0700 "$autorizacion"

# Se acepta una sola clave pública OpenSSH. El comentario no se copia.
mapfile -t claves < "$2"
linea=${claves[0]:-}
linea=${linea%$'\r'}
if [[ ${#claves[@]} -ne 1 || ! $linea =~ ^ssh-ed25519[[:blank:]]+([A-Za-z0-9+/]+={0,2})([[:blank:]].*)?$ ]]; then
  printf 'El archivo debe contener una sola clave pública Ed25519.\n' >&2
  exit 1
fi
clave="ssh-ed25519 ${BASH_REMATCH[1]}"
ssh-keygen -lf /dev/stdin <<< "$clave" >/dev/null

if ! id "$usuario" >/dev/null 2>&1; then
  useradd --create-home --user-group --shell /usr/sbin/nologin "$usuario"
  touch "$autorizacion/$usuario"
fi
if [[ ! -f "$autorizacion/$usuario" ]]; then
  printf 'El usuario ya existe y no pertenece a este instalador.\n' >&2
  exit 1
fi

ruta="/home/$usuario/.ssh"
install -d -m 0700 -o "$usuario" -g "$usuario" "$ruta"
temporal=$(mktemp "$ruta/authorized_keys.XXXXXXXX")
printf 'restrict,port-forwarding,permitopen="127.0.0.1:8000",command="/usr/sbin/nologin" %s\n' "$clave" > "$temporal"
chown "$usuario:$usuario" "$temporal"
chmod 0600 "$temporal"
mv -T -- "$temporal" "$ruta/authorized_keys"
printf 'Acceso SSH configurado para %s.\n' "$usuario"
