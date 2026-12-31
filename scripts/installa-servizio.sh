#!/usr/bin/env bash
# Installs a system service (systemd) that starts the app at boot and is driven with
# systemctl start, stop, restart, status (DEC-292), and the update asked from the page
# Aggiornamenti (DEC-446): NAME-aggiorna.path sees aggiornamenti/richiesta.json and starts
# NAME-aggiorna.service, which runs scripts/esegui-aggiornamento.sh as the same user. Run it
# with sudo: the containers keep running as the user who manages the app, the owner of
# its folder (not who runs sudo, who may be another user with sudo rights).
#
#   sudo scripts/installa-servizio.sh            # service "qdc"
#   sudo scripts/installa-servizio.sh --nome qdc-prova
#   sudo scripts/installa-servizio.sh --rimuovi  # removes it, the containers keep running
#
# --nome     name of the service (default qdc), one per installation on the server
# --utente   who manages the app (default: the owner of the app's folder)
# --rimuovi  disables and removes the service, without stopping the app
#
# Uses Docker when installed, otherwise Podman; set COMPOSE to override.
set -euo pipefail

RADICE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NOME="qdc"
UTENTE=""
RIMUOVI=false

uso() { sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --nome) NOME="${2:-}"; shift 2 ;;
    --utente) UTENTE="${2:-}"; shift 2 ;;
    --rimuovi) RIMUOVI=true; shift ;;
    -h|--help) uso 0 ;;
    *) echo "Opzione sconosciuta: $1" >&2; uso 1 ;;
  esac
done

[[ "$(id -u)" -eq 0 ]] || { echo "Lancialo con sudo: sudo $0 $*" >&2; exit 1; }
command -v systemctl >/dev/null 2>&1 || { echo "Questo server non usa systemd." >&2; exit 1; }
[[ "$NOME" =~ ^[A-Za-z0-9_-]+$ ]] || { echo "Nome del servizio non valido: $NOME" >&2; exit 1; }
UNITA="/etc/systemd/system/$NOME.service"
AGGIORNA="/etc/systemd/system/$NOME-aggiorna"

if $RIMUOVI; then
  systemctl disable --now "$NOME-aggiorna.path" 2>/dev/null || true
  rm -f "$AGGIORNA.path" "$AGGIORNA.service"
  systemctl disable "$NOME.service" 2>/dev/null || true
  rm -f "$UNITA"
  systemctl daemon-reload
  echo "Servizio $NOME rimosso. L'app resta avviata: i container ripartono come prima."
  exit 0
fi

# The owner of the app's folder, who reads .env and runs the containers: not who ran sudo,
# who may be another user with sudo rights (once a service was written for the wrong one).
PROPRIETARIO="$(stat -c %U "$RADICE" 2>/dev/null || stat -f %Su "$RADICE")"
UTENTE="${UTENTE:-$PROPRIETARIO}"
id "$UTENTE" >/dev/null 2>&1 || { echo "Utente sconosciuto: $UTENTE" >&2; exit 1; }
if [[ -n "${SUDO_USER:-}" && "$SUDO_USER" != "$UTENTE" ]]; then
  echo "Il servizio girerà come $UTENTE, il proprietario di $RADICE (non come $SUDO_USER, che ha"
  echo "lanciato sudo). Per un altro utente: --utente NOME."
fi
UID_UTENTE="$(id -u "$UTENTE")"
[[ -f "$RADICE/.env" ]] || { echo "Manca $RADICE/.env: prepara prima l'installazione (scripts/configure-prod.sh)." >&2; exit 1; }
if ! su -s /bin/sh "$UTENTE" -c "test -r '$RADICE/.env'" 2>/dev/null; then
  echo "L'utente $UTENTE non può leggere $RADICE/.env: scegli quello che gestisce l'app" >&2
  echo "con --utente NOME." >&2
  exit 1
fi

if [[ -z "${COMPOSE:-}" ]]; then
  if command -v docker >/dev/null 2>&1; then
    COMPOSE="$(command -v docker) compose"
  elif command -v podman >/dev/null 2>&1; then
    COMPOSE="$(command -v podman) compose"
  else
    echo "Non trovo né Docker né Podman." >&2
    exit 1
  fi
fi

DIPENDENZE="After=network-online.target"
AMBIENTE=""
if [[ "$COMPOSE" == *docker* ]]; then
  DIPENDENZE="After=network-online.target docker.service
Requires=docker.service"
elif [[ "$UID_UTENTE" -ne 0 ]]; then
  # Rootless Podman: the user's runtime directory must exist without anyone logged in.
  loginctl enable-linger "$UTENTE"
  AMBIENTE="Environment=XDG_RUNTIME_DIR=/run/user/$UID_UTENTE"
fi

cat > "$UNITA" <<UNIT
# Written by scripts/installa-servizio.sh (DEC-292): run it again instead of editing.
[Unit]
Description=Quaderno di Caccia ($RADICE)
Wants=network-online.target
$DIPENDENZE

[Service]
Type=oneshot
RemainAfterExit=yes
User=$UTENTE
WorkingDirectory=$RADICE
$AMBIENTE
ExecStart=$COMPOSE up -d
ExecReload=$COMPOSE up -d
ExecStop=$COMPOSE stop
TimeoutStartSec=900
TimeoutStopSec=180

[Install]
WantedBy=multi-user.target
UNIT
chmod 644 "$UNITA"

# The update from the page (DEC-446). The folder is shared with the container through the
# group of the installation's folder (scripts/permessi.sh); the logs are only the owner's.
GRUPPO="$(stat -c %g "$RADICE" 2>/dev/null || stat -f %g "$RADICE")"
[[ ! -L "$RADICE/aggiornamenti" && ! -L "$RADICE/registri" ]] \
  || { echo "aggiornamenti/ e registri/ devono essere cartelle, non collegamenti." >&2; exit 1; }
install -d -o "$UTENTE" -g "$GRUPPO" "$RADICE/aggiornamenti"
install -d -m 0700 -o "$UTENTE" -g "$GRUPPO" "$RADICE/registri"
su -s /bin/bash "$UTENTE" -c "COMPOSE='$COMPOSE' '$RADICE/scripts/permessi.sh' --prepara"
cat > "$AGGIORNA.service" <<UNIT
# Written by scripts/installa-servizio.sh (DEC-446): run it again instead of editing.
[Unit]
Description=Quaderno di Caccia ($RADICE): aggiornamento chiesto dall'app
After=$NOME.service

[Service]
Type=oneshot
User=$UTENTE
WorkingDirectory=$RADICE
$AMBIENTE
# Quoted: systemd splits an unquoted value on spaces, and "docker compose" became "docker".
Environment="COMPOSE=$COMPOSE"
Environment="QDC_SERVIZIO=$NOME"
Environment="PATH=/usr/local/bin:/usr/bin:/bin"
ExecStart=$RADICE/scripts/esegui-aggiornamento.sh
TimeoutStartSec=45min
UNIT
cat > "$AGGIORNA.path" <<UNIT
# Written by scripts/installa-servizio.sh (DEC-446): run it again instead of editing.
[Unit]
Description=Quaderno di Caccia ($RADICE): richieste di aggiornamento dall'app

[Path]
PathExists=$RADICE/aggiornamenti/richiesta.json
Unit=$NOME-aggiorna.service

[Install]
WantedBy=paths.target
UNIT
chmod 644 "$AGGIORNA.service" "$AGGIORNA.path"

systemctl daemon-reload
systemctl enable --now "$NOME.service"
su -s /bin/bash "$UTENTE" -c "COMPOSE='$COMPOSE' '$RADICE/scripts/permessi.sh'" \
  || echo "Quando l'app è avviata, come $UTENTE: scripts/permessi.sh"
systemctl enable --now "$NOME-aggiorna.path"
echo "Servizio $NOME installato: parte all'avvio del server."
echo "Aggiornamento dall'app pronto: l'amministratore tecnico lo avvia dalla pagina Aggiornamenti."
echo "  sudo systemctl status $NOME     # com'è"
echo "  sudo systemctl restart $NOME    # riavvia l'app"
echo "  sudo systemctl stop $NOME       # ferma l'app"
