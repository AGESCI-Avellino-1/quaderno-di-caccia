#!/usr/bin/env bash
# Updates the app to a released version (DEC-292): what changes since the installed
# version (from CHANGELOG.md), the new version built while the app still runs, then
# maintenance on, backup, the new version started, a check that it answers, maintenance
# off and the old images removed (DEC-425). If it does not answer, the previous images
# come back by themselves, without building them again; if the database had already
# changed, it says to restore the backup just made.
#
#   scripts/aggiorna.sh            # the latest version (the latest vX.Y.Z tag)
#   scripts/aggiorna.sh v1.5.0     # a given version
#   scripts/aggiorna.sh --si v1.5.0
#
# --si          does not ask for confirmation (for example when .env.example changes)
# --servizio    name of the systemd service, if installed (default qdc)
# --stato-file  writes the progress as JSON, for the page Aggiornamenti (DEC-446)
# --id          the request of the page, written in the progress file
# --log         the file with the whole output, whose last lines go in the progress file
#
# Run it as the user who manages the app; sudo is asked only to restart the service.
# Uses Docker when installed, otherwise Podman; set COMPOSE to override.
set -euo pipefail

RADICE="${QDC_RADICE:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
# git checkout replaces this very file while bash is still reading it: run from a copy.
if [[ -z "${QDC_RADICE:-}" ]]; then
  copia="$(mktemp)"
  cp "${BASH_SOURCE[0]}" "$copia"
  QDC_RADICE="$RADICE" QDC_COPIA="$copia" exec bash "$copia" "$@"
fi
cd "$RADICE"
SERVIZIO="qdc"
CONFERMA=true
VERSIONE=""
STATO_FILE=""
ID_RICHIESTA="null"
LOG_FILE=""
ESITO_SCRITTO=false
# True from when this script puts the maintenance on until the new version starts.
MANUTENZIONE_DA_TOGLIERE=false
GIA_IN_MANUTENZIONE=false

uso() { sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --si) CONFERMA=false; shift ;;
    --servizio) SERVIZIO="${2:-}"; shift 2 ;;
    --stato-file) STATO_FILE="${2:-}"; shift 2 ;;
    --id) ID_RICHIESTA="${2:-}"; shift 2 ;;
    --log) LOG_FILE="${2:-}"; shift 2 ;;
    -h|--help) uso 0 ;;
    -*) echo "Opzione sconosciuta: $1" >&2; uso 1 ;;
    *) VERSIONE="$1"; shift ;;
  esac
done

if [[ -z "${COMPOSE:-}" ]]; then
  if command -v docker >/dev/null 2>&1; then COMPOSE="docker compose"; else COMPOSE="podman compose"; fi
fi
# A COMPOSE without "compose" (an unquoted Environment= of systemd keeps only "docker") would
# run "docker build" instead of "docker compose build": stop with a clear message.
if [[ "${COMPOSE}" != *compose* ]]; then
  echo "COMPOSE vale \"${COMPOSE}\": deve essere per esempio \"docker compose\"." >&2
  exit 1
fi
# The engine behind compose, for the images: docker or podman.
MOTORE="${QDC_MOTORE:-}"
if [[ -z "$MOTORE" ]]; then
  case "$COMPOSE" in podman*) MOTORE=podman ;; *) MOTORE=docker ;; esac
fi

# The progress for the page Aggiornamenti (DEC-446), atomically, readable by the container:
# stato <phase> <message> [percentage] [outcome: riuscito | non_riuscito]
stato() {
  [[ -n "$STATO_FILE" ]] || return 0
  STATO_ID="$ID_RICHIESTA" STATO_VERSIONE="$VERSIONE" STATO_FASE="$1" STATO_MESSAGGIO="$2" \
    STATO_PERCENTUALE="${3:-}" STATO_ESITO="${4:-}" STATO_LOG="$LOG_FILE" \
    python3 - "$STATO_FILE" <<'PY' || true
import datetime, json, os, sys, tempfile
e = os.environ
righe = []
if e["STATO_LOG"] and os.path.exists(e["STATO_LOG"]):
    with open(e["STATO_LOG"], encoding="utf-8", errors="replace") as f:
        righe = [r.rstrip("\n") for r in f.readlines()[-200:]]
dati = {
    "id": None if e["STATO_ID"] == "null" else int(e["STATO_ID"]),
    "versione": e["STATO_VERSIONE"],
    "fase": e["STATO_FASE"][:40],
    "messaggio": e["STATO_MESSAGGIO"][:500],
    "percentuale": int(e["STATO_PERCENTUALE"]) if e["STATO_PERCENTUALE"] else None,
    "esito": e["STATO_ESITO"] or None,
    "aggiornato_il": datetime.datetime.now().astimezone().isoformat(),
    "log": righe,
}
cartella = os.path.dirname(os.path.abspath(sys.argv[1]))
fd, tmp = tempfile.mkstemp(dir=cartella, prefix=".stato-")
with os.fdopen(fd, "w", encoding="utf-8") as f:
    json.dump(dati, f, ensure_ascii=False)
os.chmod(tmp, 0o644)
os.replace(tmp, sys.argv[1])
PY
}
# The outcome, once: riuscito or non_riuscito.
fine() {
  stato fine "$2" 100 "$1"
  ESITO_SCRITTO=true
}
# Whatever way the script ends, the page gets an outcome.
# shellcheck disable=SC2329  # called by the trap below
alla_fine() {
  local codice=$?
  # Stopped by anything before the new version started: the app running is still the one of
  # before, so it never stays in maintenance (DEC-569).
  if $MANUTENZIONE_DA_TOGLIERE; then togli_manutenzione || true; fi
  if [[ -n "$STATO_FILE" ]] && ! $ESITO_SCRITTO; then
    if [[ "$codice" -eq 0 ]]; then
      fine riuscito "L'app è alla versione $VERSIONE."
    else
      fine non_riuscito "Aggiornamento non riuscito (codice $codice): il registro è sul server."
    fi
  fi
  rm -f "${QDC_COPIA:-}"
}
trap alla_fine EXIT

togli_manutenzione() {
  MANUTENZIONE_DA_TOGLIERE=false
  $GIA_IN_MANUTENZIONE && return 0
  gestione manutenzione disattiva 2>/dev/null \
    || echo "Togli la manutenzione dall'app, in Impostazioni (l'amministratore tecnico può entrare)."
}
passo() { echo; echo "== $*"; }
chiedi() {
  $CONFERMA || return 0
  read -r -p "$1 [s/N] " risposta
  [[ "$risposta" =~ ^[sS] ]]
}
gestione() { $COMPOSE exec -T web python manage.py "$@"; }
# The migrations recorded in the database, to know whether the update changed it.
migrazioni() {
  # shellcheck disable=SC2016  # variables are expanded inside the container
  $COMPOSE exec -T db sh -c \
    'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At -c "select app, name from django_migrations order by 1, 2"'
}
# Django answers on its health check, through its host and HTTPS checks like the proxy.
risponde() {
  $COMPOSE exec -T web python -c "
import os, urllib.request as u
h = os.environ['DJANGO_ALLOWED_HOSTS'].split(',')[0]
u.urlopen(u.Request('http://127.0.0.1:8000/api/v1/salute',
    headers={'Host': h, 'X-Forwarded-Proto': 'https'}), timeout=5)" >/dev/null 2>&1 \
    && $COMPOSE exec -T app true >/dev/null 2>&1
}
# Is version $1 later than $2 (both X.Y.Z)?
dopo() {
  [[ "$1" != "$2" && "$(printf '%s\n%s\n' "$1" "$2" | sort -V | tail -1)" == "$1" ]]
}
# The sections of the new version's CHANGELOG.md after the installed version, up to the
# new one (both without the v). Nothing when the file is missing (versions before 1.10).
novita() {
  local da="$1" a="$2" elenco="" v
  local registro
  registro="$(git show "$VERSIONE:CHANGELOG.md" 2>/dev/null)" || return 0
  while read -r v; do
    if dopo "$v" "$da" && ! dopo "$v" "$a"; then elenco+=" $v "; fi
  done < <(sed -n 's/^## \([0-9][0-9.]*\) .*/\1/p' <<<"$registro")
  [[ -n "$elenco" ]] || return 0
  awk -v elenco="$elenco" '
    /^## [0-9]/ { dentro = index(elenco, " " $2 " ") > 0 }
    dentro { print }
  ' <<<"$registro"
}
# The space needed in the installation's folder, in MB: twice the last backup (the new one, and
# room for its growth) and 300 MB for the code.
spazio_necessario() {
  local ultimo byte=0 file
  # shellcheck disable=SC2012  # names written by backup-db.sh: no spaces
  ultimo="$(ls -t backups/qdc-*.sql.gz 2>/dev/null | head -1 || true)"
  if [[ -n "$ultimo" ]]; then
    for file in "$ultimo" "${ultimo%.sql.gz}.media.tar.gz"; do
      [[ -f "$file" ]] && byte=$((byte + $(wc -c <"$file")))
    done
  fi
  echo $((byte * 2 / 1048576 + 300))
}
# The free MB on the disk of a folder; nothing when it cannot be read.
liberi() { df -Pm "$1" 2>/dev/null | awk 'NR == 2 { print $4 }'; }
# Is there space for the backup and the new version (DEC-569)? The space is really reserved for
# a moment, because `df` does not see the quota of the user or of the group.
basta_lo_spazio() {
  local servono prova uscita disco radice_motore
  servono="$(spazio_necessario)"
  disco="$(liberi .)"
  if [[ -n "$disco" && "$disco" -lt "$servono" ]]; then
    MOTIVO_SPAZIO="servono $servono MB nella cartella dell'app e sul disco ce ne sono $disco"
    return 1
  fi
  if command -v fallocate >/dev/null 2>&1; then
    mkdir -p backups
    prova="backups/.prova-spazio-$$"
    if ! uscita="$(LC_ALL=C fallocate -l "${servono}M" "$prova" 2>&1)"; then
      rm -f "$prova"
      # A file system that cannot reserve space: the disk's free space, above, is enough.
      if [[ "$uscita" != *"not supported"* ]]; then
        MOTIVO_SPAZIO="servono $servono MB nella cartella dell'app, e l'utente $(id -un) non può usarli: forse ha una quota"
        return 1
      fi
    fi
    rm -f "$prova"
  fi
  # The images are built on the engine's own disk, often the same one.
  radice_motore="$($MOTORE info --format '{{.DockerRootDir}}' 2>/dev/null \
    || $MOTORE info --format '{{.Store.GraphRoot}}' 2>/dev/null || true)"
  disco="$(liberi "${radice_motore:-.}" || true)"
  if [[ -n "$disco" && "$disco" -lt "$SPAZIO_IMMAGINI" ]]; then
    MOTIVO_SPAZIO="servono $SPAZIO_IMMAGINI MB per costruire la nuova versione e sul disco ce ne sono $disco"
    return 1
  fi
}
SPAZIO_IMMAGINI=2048
MOTIVO_SPAZIO=""
aspetta() {
  for _ in $(seq 1 60); do
    risponde && return 0
    sleep 5
  done
  return 1
}
# The images of the running containers, one "name id" per line (DEC-425): the containers keep
# their image while a build gives its name to a new one. The id is the image's own, asked by
# name: with Docker's containerd store the one a container reports may not be accepted by
# `image rm` (first update to 1.43.0: nothing removed).
immagini() {
  local c nome id
  for c in $($COMPOSE ps -q 2>/dev/null); do
    nome="$($MOTORE inspect --format '{{.Config.Image}}' "$c" 2>/dev/null)" || continue
    id="$($MOTORE image inspect --format '{{.Id}}' "$nome" 2>/dev/null)" \
      || id="$($MOTORE inspect --format '{{.Image}}' "$c" 2>/dev/null)" || continue
    echo "$nome $id"
  done | sort -u
}
# The spare name of an image of before (DEC-425): Docker 29 deletes an image left without a
# name as soon as its last container goes, that is when the new version starts; with a name it
# stays, ready for going back without building anything.
riserva() {
  printf 'qdc-precedente:%s' "$(printf '%s' "$1" | tr -c 'A-Za-z0-9_.-' '-' | cut -c1-120)"
}
metti_da_parte() {
  local nome id
  [[ -n "$IMMAGINI_PRIMA" ]] || return 0
  while read -r nome id; do
    $MOTORE tag "$id" "$(riserva "$nome")" || return 1
  done <<<"$IMMAGINI_PRIMA"
}
togli_riserva() {
  local nome id
  [[ -n "$IMMAGINI_PRIMA" ]] || return 0
  while read -r nome id; do
    $MOTORE image rm "$(riserva "$nome")" >/dev/null 2>&1 || true
  done <<<"$IMMAGINI_PRIMA"
}
# The names back on the images of before, from their spare names: the next start uses them,
# nothing is built.
ripristina_immagini() {
  local nome id
  [[ -n "$IMMAGINI_PRIMA" ]] || return 1
  while read -r nome id; do
    $MOTORE tag "$(riserva "$nome")" "$nome" 2>/dev/null || $MOTORE tag "$id" "$nome" || return 1
  done <<<"$IMMAGINI_PRIMA"
  togli_riserva
}
# After an update that answers: the spare names go, and with them the images of before that no
# container uses any more, only ours; with Docker also the build cache older than four weeks
# (Podman's cache is made of those images). What cannot be removed is said, with the reason.
pulisci_immagini() {
  local dopo id esito liberate=0
  dopo="$(immagini | awk '{print $2}')"
  togli_riserva
  # shellcheck disable=SC2013  # image ids, one word each
  for id in $(awk '{print $2}' <<<"$IMMAGINI_PRIMA" | sort -u); do
    grep -qxF "$id" <<<"$dopo" && continue
    if ! $MOTORE image inspect "$id" >/dev/null 2>&1; then
      liberate=$((liberate + 1))
      continue
    fi
    if esito="$($MOTORE image rm "$id" 2>&1)"; then
      liberate=$((liberate + 1))
    else
      echo "Non riesco a togliere l'immagine ${id:0:19}: $esito" >&2
    fi
  done
  echo "Immagini della versione precedente tolte: $liberate."
  if [[ "$MOTORE" == docker ]]; then
    docker builder prune -f --filter until=672h >/dev/null 2>&1 || true
  fi
}
avvia() {
  # From the page there is nobody to type sudo's password: without it, compose restarts the
  # containers itself, which is what the service does too (DEC-446). The same when sudo
  # refuses (a user not in the sudoers, a wrong password): with the service left as it was,
  # the old containers would keep running (manual update to 1.60.1).
  if systemctl cat "$SERVIZIO.service" >/dev/null 2>&1 && { $CONFERMA || sudo -n true 2>/dev/null; }; then
    sudo systemctl restart "$SERVIZIO.service" && return 0
    echo "Non riesco a riavviare il servizio $SERVIZIO con sudo: riavvio i container direttamente." >&2
  fi
  $COMPOSE up -d || echo "Il riavvio non è riuscito: controllo comunque se l'app risponde." >&2
}
# The containers still running from before the start although their image was built again:
# the old version answering in place of the new one. One "container image" per line.
contenitori_vecchi() {
  local c nome nome_prima id_prima
  for c in $($COMPOSE ps -q 2>/dev/null); do
    grep -qxF "$c" <<<"$CONTENITORI_PRIMA" || continue
    nome="$($MOTORE inspect --format '{{.Config.Image}}' "$c" 2>/dev/null)" || continue
    while read -r nome_prima id_prima; do
      [[ "$nome_prima" == "$nome" ]] || continue
      if [[ "$($MOTORE image inspect --format '{{.Id}}' "$nome" 2>/dev/null)" != "$id_prima" ]]; then
        echo "$c $nome"
      fi
    done <<<"$IMMAGINI_PRIMA"
  done
}

# --- Which version --------------------------------------------------------------------------

if [[ -n "$(git status --porcelain --untracked-files=no)" ]]; then
  echo "Ci sono file dell'app modificati a mano (git status): sistemali prima di aggiornare." >&2
  exit 1
fi
git fetch --tags --quiet
if [[ -z "$VERSIONE" ]]; then
  VERSIONE="$(git tag -l 'v[0-9]*' --sort=-v:refname | head -1)"
  [[ -n "$VERSIONE" ]] || { echo "Non trovo nessuna versione (tag vX.Y.Z)." >&2; exit 1; }
fi
git rev-parse -q --verify "refs/tags/$VERSIONE" >/dev/null \
  || { echo "La versione $VERSIONE non esiste. Le versioni: git tag -l 'v*'" >&2; exit 1; }
# With the keys of who publishes set on this server (guide, "Aggiornare"), an unsigned version
# or one signed by others is refused.
if [[ -n "$(git config --get gpg.ssh.allowedSignersFile || true)" ]] \
  && ! git verify-tag "$VERSIONE" >/dev/null 2>&1; then
  echo "La versione $VERSIONE non ha una firma valida: non aggiorno, l'app non è stata toccata." >&2
  fine non_riuscito "La versione $VERSIONE non ha una firma valida: l'app non è stata toccata."
  exit 1
fi
PRIMA="$(git rev-parse HEAD)"
NOME_PRIMA="$(git describe --tags --exact-match 2>/dev/null || git rev-parse --short HEAD)"
stato controllo "Controllo della versione $VERSIONE" 5
if [[ "$(git rev-parse "$VERSIONE^{commit}")" == "$PRIMA" ]]; then
  echo "L'app è già alla versione $VERSIONE."
  fine riuscito "L'app era già alla versione $VERSIONE."
  exit 0
fi
echo "Aggiornamento da $NOME_PRIMA a $VERSIONE."
# The installed version: its tag, or the latest one it contains.
INSTALLATA="$(git describe --tags --abbrev=0 --match 'v[0-9]*' "$PRIMA" 2>/dev/null || true)"
NOVITA="$(novita "${INSTALLATA#v}" "${VERSIONE#v}")"
if [[ -n "$NOVITA" ]]; then
  passo "Cosa cambia dalla ${INSTALLATA:-versione installata} alla $VERSIONE"
  echo "$NOVITA"
fi
echo
echo "Le note della versione: https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/$VERSIONE"

if ! git diff --quiet "$PRIMA" "$VERSIONE" -- .env.example; then
  passo "Le impostazioni di esempio (.env.example) cambiano"
  git --no-pager diff "$PRIMA" "$VERSIONE" -- .env.example
  echo "Confronta con il tuo .env e aggiungi le voci nuove che ti servono (anche dopo)."
  chiedi "Proseguire?" || exit 1
fi
if ! git diff --quiet "$PRIMA" "$VERSIONE" -- deploy/nginx-host deploy/apache-host deploy/apache-vhost; then
  echo "Cambiano le configurazioni del reverse proxy sul server: dopo l'aggiornamento"
  echo "rilancia scripts/configure-prod.sh e confronta il file in deploy/generated/."
fi
chiedi "Aggiornare ora a $VERSIONE?" || exit 1

if ! basta_lo_spazio; then
  echo "Spazio insufficiente: $MOTIVO_SPAZIO." >&2
  echo "Non aggiorno; l'app non è stata toccata. Libera spazio e riprova." >&2
  fine non_riuscito "Spazio insufficiente sul server: $MOTIVO_SPAZIO. L'app è rimasta alla $NOME_PRIMA, senza interruzioni."
  exit 1
fi

# --- The new version, built while the app still runs (DEC-425) ----------------------------

passo "Versione $VERSIONE: costruzione (l'app resta in linea)"
stato costruzione "Costruzione della versione $VERSIONE (qualche minuto, l'app resta in linea)" 15
IMMAGINI_PRIMA="$(immagini)"
if ! metti_da_parte; then
  echo "Non riesco a mettere da parte le immagini in uso: senza, il ritorno indietro non è sicuro." >&2
  echo "Non aggiorno; l'app non è stata toccata." >&2
  togli_riserva
  exit 1
fi
# The code of before. Forced: a checkout interrupted halfway leaves files that look modified,
# and there were none when the script started. If not even this works, it says so and goes on.
ripristina_codice() {
  git -c advice.detachedHead=false checkout --quiet --force "$PRIMA" && return 0
  echo "Non riesco a rimettere i file della versione $NOME_PRIMA: l'app in funzione è comunque quella." >&2
  echo "Quando il problema è risolto: git checkout --force $NOME_PRIMA" >&2
}
if ! git -c advice.detachedHead=false checkout --quiet "$VERSIONE" || ! $COMPOSE build; then
  echo "La costruzione della versione $VERSIONE non è riuscita: resto alla $NOME_PRIMA." >&2
  ripristina_codice
  ripristina_immagini || true
  fine non_riuscito "La costruzione della $VERSIONE non è riuscita: l'app è rimasta alla $NOME_PRIMA, senza interruzioni."
  exit 1
fi
# Stopping before the start: the old code and its images, so a restart starts the old version.
torna_indietro_senza_avviare() {
  ripristina_codice
  ripristina_immagini || $COMPOSE build || true
}

# --- Maintenance and backup -----------------------------------------------------------------

passo "Manutenzione"
stato manutenzione "Manutenzione attivata" 50
if [[ "$(gestione manutenzione 2>/dev/null || true)" == "attiva" ]]; then
  GIA_IN_MANUTENZIONE=true
  echo "L'app era già in manutenzione: resterà così alla fine."
elif ! gestione manutenzione attiva 2>/dev/null; then
  echo "Non riesco a mettere la manutenzione da qui (la versione in uso è la 1.4 o precedente?):"
  echo "se puoi, mettila dall'app, in Impostazioni, prima di proseguire."
  if ! chiedi "Proseguire senza?"; then
    torna_indietro_senza_avviare
    exit 1
  fi
else
  MANUTENZIONE_DA_TOGLIERE=true
fi

passo "Backup"
stato backup "Backup del database" 60
if ! uscita="$(scripts/backup-db.sh)"; then
  echo "Il backup non è riuscito: non aggiorno." >&2
  torna_indietro_senza_avviare
  togli_manutenzione
  fine non_riuscito "Il backup non è riuscito: l'app è rimasta alla $NOME_PRIMA."
  exit 1
fi
echo "$uscita"
BACKUP="$(echo "$uscita" | sed -n 's/^Backup: \(.*\.sql\.gz\)$/\1/p')"
MIGRAZIONI_PRIMA="$(migrazioni)"

# --- The new version started ----------------------------------------------------------------

passo "Avvio della versione $VERSIONE"
stato avvio "Avvio della $VERSIONE (con l'aggiornamento del database)" 75
CONTENITORI_PRIMA="$($COMPOSE ps -q 2>/dev/null || true)"
# The app's group for the shared folders, read when the containers are created.
[[ ! -x scripts/permessi.sh ]] || scripts/permessi.sh --prepara || true
# From here the database may change: the maintenance goes only when a version answers.
MANUTENZIONE_DA_TOGLIERE=false
avvia
echo "Aspetto che l'app risponda (al massimo 5 minuti: all'avvio aggiorna il database)…"
RISPONDE=false
if aspetta; then
  RISPONDE=true
  # Answering is not enough: the old containers answer too when the restart did not happen.
  vecchi="$(contenitori_vecchi || true)"
  if [[ -n "$vecchi" ]]; then
    echo "Rispondono ancora i container della versione $NOME_PRIMA:" >&2
    echo "$vecchi" >&2
    echo "Li riavvio con la versione $VERSIONE." >&2
    $COMPOSE up -d || true
    vecchi=""
    if aspetta; then vecchi="$(contenitori_vecchi || true)"; else RISPONDE=false; fi
  fi
  if [[ -n "$vecchi" ]]; then
    # The new version never started, so the database is the one of before: back to the
    # previous code and images, the running containers stay as they are.
    echo "La versione $VERSIONE non è partita: l'app è rimasta alla $NOME_PRIMA." >&2
    torna_indietro_senza_avviare
    togli_manutenzione
    fine non_riuscito "La $VERSIONE non è partita (riavvio dei container non riuscito): l'app è rimasta alla $NOME_PRIMA."
    exit 1
  fi
fi
if $RISPONDE; then
  [[ ! -x scripts/permessi.sh ]] || scripts/permessi.sh \
    || echo "Controlla i permessi delle cartelle: scripts/permessi.sh" >&2
  togli_manutenzione
  pulisci_immagini
  passo "Fatto: l'app è alla versione $VERSIONE."
  fine riuscito "L'app è alla versione $VERSIONE."
  exit 0
fi

# --- It does not answer: back to the previous version ---------------------------------------

passo "L'app non risponde: torno alla versione $NOME_PRIMA"
stato ritorno "La $VERSIONE non risponde: torno alla $NOME_PRIMA" 90
$COMPOSE logs --tail 40 web || true
CAMBIATO=false
[[ "$(migrazioni)" != "$MIGRAZIONI_PRIMA" ]] && CAMBIATO=true
git -c advice.detachedHead=false checkout --quiet "$PRIMA"
# The images of before are still here: their names back, nothing to build (DEC-425).
if ! ripristina_immagini && ! $COMPOSE build; then
  echo "Non riesco a ricostruire la versione $NOME_PRIMA: segui i controlli della guida di" >&2
  echo "installazione. L'app resta in manutenzione; il backup appena fatto è $BACKUP." >&2
  fine non_riuscito "Non riesco a ricostruire la $NOME_PRIMA: l'app resta in manutenzione. Backup: $BACKUP."
  exit 1
fi
if $CAMBIATO; then
  echo
  echo "La versione $VERSIONE ha già cambiato il database: la $NOME_PRIMA potrebbe non"
  echo "funzionare con il database nuovo. Ripristina il backup appena fatto"
  echo "($BACKUP e il .media.tar.gz con la stessa data), come spiega la guida di installazione"
  echo "in «Backup e ripristino», poi controlla che l'app risponda e togli la manutenzione."
  echo "L'app resta in manutenzione."
  fine non_riuscito "La $VERSIONE non risponde e ha già cambiato il database: va ripristinato il backup $BACKUP. L'app resta in manutenzione."
  exit 1
fi
avvia
if aspetta; then
  togli_manutenzione
  echo "L'app è di nuovo alla versione $NOME_PRIMA e risponde. Il database non era cambiato."
  fine non_riuscito "La $VERSIONE non rispondeva: l'app è tornata alla $NOME_PRIMA (database invariato)."
else
  echo "Neanche la versione $NOME_PRIMA risponde: segui i controlli della guida di installazione."
  echo "L'app resta in manutenzione; il backup appena fatto è $BACKUP."
  fine non_riuscito "Né la $VERSIONE né la $NOME_PRIMA rispondono: l'app resta in manutenzione. Backup: $BACKUP."
fi
exit 1
