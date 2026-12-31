#!/usr/bin/env bash
# The folders shared with the containers, readable only by who manages the app and by the app
# itself: aggiornamenti/ (the update asked from the page) and secrets/ (keys of services).
# The containers get the group of the installation's folder (QDC_GRUPPO in .env, used by
# compose.prod.yml), so the other users of the server need no permission.
#
#   scripts/permessi.sh            # writes QDC_GRUPPO, restarts what needs it, sets the permissions
#   scripts/permessi.sh --prepara  # only writes QDC_GRUPPO, before the containers start
#
# Run it as the user who manages the app: no sudo. Safe to run again (aggiorna.sh does).
# Uses Docker when installed, otherwise Podman; set COMPOSE to override.
set -euo pipefail

RADICE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RADICE"
if [[ -z "${COMPOSE:-}" ]]; then
  if command -v docker >/dev/null 2>&1; then COMPOSE="docker compose"; else COMPOSE="podman compose"; fi
fi
[[ -f .env ]] || { echo "Manca .env: prepara prima l'installazione (scripts/configure-prod.sh)." >&2; exit 1; }

GRUPPO="$(stat -c %g . 2>/dev/null || stat -f %g .)"
# Rootless Podman: the user's own group is group 0 inside the containers.
[[ "$COMPOSE" == *podman* && "$(id -u)" -ne 0 ]] && GRUPPO=0

if [[ "$(sed -n 's/^QDC_GRUPPO=//p' .env | tail -1)" != "$GRUPPO" ]]; then
  # A last line without its newline would swallow the new one.
  [[ -z "$(tail -c1 .env)" ]] || echo >> .env
  if grep -q '^QDC_GRUPPO=' .env; then
    nuovo="$(mktemp)"
    sed "s/^QDC_GRUPPO=.*/QDC_GRUPPO=$GRUPPO/" .env > "$nuovo"
    cat "$nuovo" > .env
    rm -f "$nuovo"
  else
    echo "QDC_GRUPPO=$GRUPPO" >> .env
  fi
fi
[[ "${1:-}" == "--prepara" ]] && exit 0

# The permissions are narrowed only once the app is in the group, or it would lose its keys.
nel_gruppo() { $COMPOSE exec -T web id -G 2>/dev/null | tr ' ' '\n' | grep -qx "$GRUPPO"; }
if ! nel_gruppo; then
  $COMPOSE up -d
  nel_gruppo || { echo "L'app non è nel gruppo $GRUPPO: lascio i permessi come sono." >&2; exit 1; }
fi
# The group of the installation's folder, inherited by what is created inside.
if [[ -d aggiornamenti && ! -L aggiornamenti ]]; then
  chgrp "$(stat -c %g . 2>/dev/null || stat -f %g .)" aggiornamenti
  chmod 2770 aggiornamenti
fi
if [[ -d secrets && ! -L secrets ]]; then
  chgrp -R "$(stat -c %g . 2>/dev/null || stat -f %g .)" secrets
  find secrets -type d -exec chmod 750 {} +
  find secrets -type f -exec chmod 640 {} +
fi
echo "Permessi a posto: aggiornamenti/ e secrets/ sono solo di chi gestisce l'app e dell'app."
