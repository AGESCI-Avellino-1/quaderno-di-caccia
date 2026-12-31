#!/usr/bin/env bash
# Runs the update asked from the page Aggiornamenti (DEC-446), as Plancia does. Started by
# the unit qdc-aggiorna.path of systemd when aggiornamenti/richiesta.json appears (installed
# by scripts/installa-servizio.sh); it can be run by hand too. The container only writes the
# request: it never gets access to Docker.
#
#   richiesta.json (the app) → in-corso.json (here) → scripts/aggiorna.sh --si
#   stato.json (aggiorna.sh, or here when it ends without an outcome) → the page, the email
#
# The container writes in aggiornamenti/: nothing else is kept there. The lock and the logs are
# in registri/, which it does not see; links are never followed.
#
# Uses Docker when installed, otherwise Podman; set COMPOSE to override.
set -euo pipefail

RADICE="${QDC_RADICE_ESECUTORE:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
# aggiorna.sh checks the new version out, this very file included: run from a copy.
if [[ -z "${QDC_RADICE_ESECUTORE:-}" ]]; then
  copia="$(mktemp)"
  cp "${BASH_SOURCE[0]}" "$copia"
  QDC_RADICE_ESECUTORE="$RADICE" QDC_COPIA_ESECUTORE="$copia" exec bash "$copia" "$@"
fi
trap 'rm -f "${QDC_COPIA_ESECUTORE:-}"' EXIT
cd "$RADICE"

CARTELLA="aggiornamenti"
RICHIESTA="$CARTELLA/richiesta.json"
IN_CORSO="$CARTELLA/in-corso.json"
STATO="$CARTELLA/stato.json"
REGISTRI="registri"
SERVIZIO="${QDC_SERVIZIO:-qdc}"
if [[ -z "${COMPOSE:-}" ]]; then
  if command -v docker >/dev/null 2>&1; then COMPOSE="docker compose"; else COMPOSE="podman compose"; fi
fi

for comando in flock python3; do
  command -v "$comando" >/dev/null 2>&1 \
    || { echo "Manca $comando sul server (flock è nel pacchetto util-linux)." >&2; exit 1; }
done
mkdir -p "$REGISTRI"
chmod 700 "$REGISTRI"
# One at a time.
exec 9>"$REGISTRI/.blocco"
flock -n 9 || { echo "Un aggiornamento è già in corso."; exit 0; }

# A link is not a request: removed, or the systemd unit would start again and again.
[[ ! -L "$RICHIESTA" ]] || rm -f "$RICHIESTA"
[[ -f "$RICHIESTA" ]] || { echo "Nessuna richiesta di aggiornamento."; exit 0; }
if [[ -e "$IN_CORSO" || -L "$IN_CORSO" ]]; then
  echo "C'è già $IN_CORSO: un aggiornamento precedente si è interrotto? Controlla e toglilo." >&2
  exit 1
fi
mv -T "$RICHIESTA" "$IN_CORSO"

# The request, checked: an integer id and a vX.Y.Z version (aggiorna.sh checks the tag exists).
read -r ID VERSIONE < <(python3 - "$IN_CORSO" <<'PY'
import json, os, re, stat, sys
try:
    fd = os.open(sys.argv[1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, encoding="utf-8") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise ValueError("not a file")
        r = json.loads(f.read(10000))
    i, v = int(r["id"]), str(r["versione"])
    if i <= 0 or not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", v):
        raise ValueError(v)
    print(i, v)
except Exception:
    print("0 non-valida")
PY
)

# The outcome written here: a request refused, or aggiorna.sh ended without one.
stato_finale() {
  python3 - "$STATO" "$ID" "$VERSIONE" "$1" <<'PY'
import datetime, json, os, sys, tempfile
destinazione, i, v, messaggio = sys.argv[1:5]
dati = {"id": int(i) or None, "versione": v, "fase": "fine", "messaggio": messaggio,
        "percentuale": None, "esito": "non_riuscito",
        "aggiornato_il": datetime.datetime.now().astimezone().isoformat(), "log": []}
fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(destinazione)), prefix=".stato-")
with os.fdopen(fd, "w", encoding="utf-8") as f:
    json.dump(dati, f, ensure_ascii=False)
os.chmod(tmp, 0o644)
os.replace(tmp, destinazione)
PY
}
# The app records the outcome and emails the technical administrators.
registra_esito() {
  $COMPOSE exec -T web python manage.py esito_aggiornamento >/dev/null 2>&1 \
    || echo "Non riesco a registrare l'esito nell'app: lo farà la pagina quando si apre." >&2
}

if [[ "$ID" == "0" ]]; then
  stato_finale "Richiesta di aggiornamento non valida: ignorata."
  rm -f "$IN_CORSO"
  registra_esito
  echo "Richiesta non valida." >&2
  exit 1
fi

# Only forward: an older version would meet a newer database. Going back is done by hand.
INSTALLATA="$(git describe --tags --abbrev=0 --match 'v[0-9]*' 2>/dev/null || true)"
if [[ -n "$INSTALLATA" && "$INSTALLATA" != "$VERSIONE" \
  && "$(printf '%s\n%s\n' "$INSTALLATA" "$VERSIONE" | sort -V | tail -1)" == "$INSTALLATA" ]]; then
  stato_finale "La $VERSIONE è più vecchia della $INSTALLATA installata: dall'app non si torna indietro."
  rm -f "$IN_CORSO"
  registra_esito
  echo "Versione più vecchia di quella installata: ignorata." >&2
  exit 1
fi

# A COMPOSE without "compose" (an unquoted Environment= of an old unit keeps only "docker")
# would run "docker build": the request ends here, with what to do.
if [[ "${COMPOSE}" != *compose* ]]; then
  stato_finale "Il server non è pronto per l'aggiornamento dall'app: rilancia sudo scripts/installa-servizio.sh."
  rm -f "$IN_CORSO"
  echo "COMPOSE vale \"${COMPOSE}\": rilancia sudo scripts/installa-servizio.sh." >&2
  exit 1
fi

LOG="$REGISTRI/aggiornamento-${ID}-$(date +%Y%m%d-%H%M%S).log"
echo "Aggiornamento richiesto dall'app: $VERSIONE (richiesta $ID), registro in $LOG"
esito=0
# aggiorna.sh reads the last lines of its own log for the page: written and read on purpose.
# shellcheck disable=SC2094
scripts/aggiorna.sh --si --servizio "$SERVIZIO" --stato-file "$STATO" --id "$ID" --log "$LOG" \
  "$VERSIONE" >"$LOG" 2>&1 || esito=$?

# aggiorna.sh always writes the outcome; if it ended earlier (an unexpected error), it is here.
chiuso="$(python3 - "$STATO" "$ID" <<'PY'
import json, sys
try:
    with open(sys.argv[1], encoding="utf-8") as f:
        s = json.load(f)
    print("si" if s.get("id") == int(sys.argv[2]) and s.get("esito") else "no")
except Exception:
    print("no")
PY
)"
if [[ "$chiuso" != "si" ]]; then
  stato_finale "Aggiornamento interrotto da un errore imprevisto (codice $esito): il registro è sul server, in $LOG."
fi
rm -f "$IN_CORSO"
registra_esito
# The last 20 logs are kept.
find "$REGISTRI" -name 'aggiornamento-*.log' | sort -r | tail -n +21 | xargs rm -f
exit "$esito"
