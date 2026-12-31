#!/usr/bin/env bash
# Prepares a production server: writes .env and, for a reverse proxy on the host,
# the virtual host to install.
#
#   scripts/configure-prod.sh --proxy nginx-host --domain qdc.example.org
#
# --proxy  nginx-docker  nginx runs in Docker, publishes 80/443 and terminates TLS
#          nginx-host    nginx already on the server proxies to 127.0.0.1:<port>
#          apache-host   Apache already on the server proxies to 127.0.0.1:<port>
#          apache-vhost  like apache-host, in a virtual host made by a panel (Virtualmin…)
# --domain public host name (no https://)
# --port   local port of the containers for the other modes (default 8080)
#
# Safe to run again: existing secrets are kept, the other values are updated.
set -euo pipefail

RADICE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$RADICE/.env"
PROXY=""
DOMINIO=""
PORTA="8080"

uso() { sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --proxy) PROXY="${2:-}"; shift 2 ;;
    --domain) DOMINIO="${2:-}"; shift 2 ;;
    --port) PORTA="${2:-}"; shift 2 ;;
    -h|--help) uso 0 ;;
    *) echo "Opzione sconosciuta: $1" >&2; uso 1 ;;
  esac
done

if [[ -z "$PROXY" ]]; then
  echo "Reverse proxy: 1) nginx-docker  2) nginx-host  3) apache-host  4) apache-vhost"
  read -r -p "Scelta [2]: " scelta
  case "${scelta:-2}" in 1) PROXY=nginx-docker ;; 2) PROXY=nginx-host ;; 3) PROXY=apache-host ;; 4) PROXY=apache-vhost ;; esac
fi
[[ -z "$DOMINIO" ]] && read -r -p "Dominio (es. qdc.esempio.org): " DOMINIO

case "$PROXY" in nginx-docker|nginx-host|apache-host|apache-vhost) ;; *) echo "Proxy non valido: $PROXY" >&2; exit 1 ;; esac
[[ "$DOMINIO" =~ ^[A-Za-z0-9.-]+$ ]] || { echo "Dominio non valido: $DOMINIO" >&2; exit 1; }
[[ "$PORTA" =~ ^[0-9]+$ ]] || { echo "Porta non valida: $PORTA" >&2; exit 1; }

[[ -f "$ENV_FILE" ]] || cp "$RADICE/.env.example" "$ENV_FILE"
chmod 600 "$ENV_FILE"

valore() { grep -E "^$1=" "$ENV_FILE" | tail -1 | cut -d= -f2- || true; }

# True when nothing listens on 127.0.0.1:<port> (binding succeeds).
porta_libera() {
  python3 -c "import socket,sys; s=socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(('127.0.0.1', int(sys.argv[1])))" "$1" 2>/dev/null
}

# The host proxy reaches the containers on a local port: it must be free, unless it is
# the port of this installation already running (same QDC_HTTP_PORT in .env).
if [[ "$PROXY" != "nginx-docker" ]] && ! porta_libera "$PORTA"; then
  if [[ "$PORTA" == "$(valore QDC_HTTP_PORT)" ]]; then
    echo "La porta $PORTA è occupata: se è questa installazione già avviata va bene, altrimenti scegline un'altra con --port."
  else
    libera="$PORTA"
    while ! porta_libera "$libera"; do
      libera=$((libera + 1))
      (( libera <= 65535 )) || { echo "Nessuna porta libera dopo $PORTA." >&2; exit 1; }
    done
    if [[ -t 0 ]]; then
      read -r -p "La porta $PORTA è già usata da un altro programma. Usare la $libera? [S/n] " risposta
      case "${risposta:-s}" in [sSyY]*) PORTA="$libera" ;; *) echo "Scegli un'altra porta con --port." >&2; exit 1 ;; esac
    else
      echo "La porta $PORTA è già usata da un altro programma; la prima libera è la $libera (--port $libera)." >&2
      exit 1
    fi
  fi
fi

imposta() {
  local chiave="$1" nuovo="$2" tmp
  tmp="$(mktemp)"
  grep -vE "^$chiave=" "$ENV_FILE" > "$tmp" || true
  printf '%s=%s\n' "$chiave" "$nuovo" >> "$tmp"
  cat "$tmp" > "$ENV_FILE"
  rm -f "$tmp"
}

segreto() { python3 -c "import secrets; print(secrets.token_urlsafe($1))"; }

# Secrets: generated once, never overwritten. The DB password goes inside a URL: hex only.
attuale="$(valore DJANGO_SECRET_KEY)"
if [[ -z "$attuale" || "$attuale" == "change-me" ]]; then imposta DJANGO_SECRET_KEY "$(segreto 50)"; fi
[[ -n "$(valore POSTGRES_PASSWORD)" ]] || imposta POSTGRES_PASSWORD "$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
[[ -n "$(valore POSTGRES_DB)" ]] || imposta POSTGRES_DB qdc
[[ -n "$(valore POSTGRES_USER)" ]] || imposta POSTGRES_USER qdc
# Recognises who comes back after archiving (DEC-217): generated once, never changed.
[[ -n "$(valore QDC_IMPRONTA_CHIAVE)" ]] || imposta QDC_IMPRONTA_CHIAVE "$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
# Encrypts the SMTP password saved in the settings (DEC-277).
[[ -n "$(valore QDC_CHIAVE_SEGRETI)" ]] || imposta QDC_CHIAVE_SEGRETI "$(python3 -c 'import secrets; print(secrets.token_hex(32))')"

imposta DJANGO_DEBUG false
imposta DJANGO_ALLOWED_HOSTS "$DOMINIO"
imposta DJANGO_CSRF_TRUSTED_ORIGINS "https://$DOMINIO"
imposta QDC_FRONTEND_URL "https://$DOMINIO"
imposta QDC_DOMAIN "$DOMINIO"
imposta QDC_REVERSE_PROXY "$PROXY"
imposta QDC_HTTP_PORT "$PORTA"
"$RADICE/scripts/permessi.sh" --prepara

if [[ "$PROXY" == "nginx-docker" ]]; then
  imposta COMPOSE_FILE "compose.prod.yml:compose.nginx-docker.yml"
  imposta QDC_PROXY_COUNT 1   # client → nginx (container) → Django
  mkdir -p "$RADICE/deploy/nginx-docker/acme"
else
  imposta COMPOSE_FILE "compose.prod.yml"
  imposta QDC_PROXY_COUNT 2   # client → proxy on the host → nginx (container) → Django
  mkdir -p "$RADICE/deploy/generated"
  destinazione="$RADICE/deploy/generated/qdc-$PROXY.conf"
  # Only our placeholders are replaced: nginx/Apache variables stay untouched. The
  # installation folder serves the error page when the containers are down (DEC-270).
  sed -e "s/\${QDC_DOMAIN}/$DOMINIO/g" -e "s/\${QDC_HTTP_PORT}/$PORTA/g" \
    -e "s|\${QDC_RADICE}|$RADICE|g" \
    "$RADICE/deploy/$PROXY/qdc.conf.template" > "$destinazione"
fi

echo
echo "Configurazione scritta in .env (proxy: $PROXY, dominio: $DOMINIO)."
echo "Il server di posta si imposta dall'app (Impostazioni), oppure con le voci DJANGO_EMAIL_* in .env."
echo "Conserva una copia di .env con i backup: QDC_IMPRONTA_CHIAVE non si può rigenerare."
case "$PROXY" in
  nginx-docker)
    cat <<EOT

Primo certificato (una sola volta, con le porte 80/443 libere):
  sudo certbot certonly --standalone -d $DOMINIO
Rinnovo: certbot renew --webroot -w $RADICE/deploy/nginx-docker/acme \\
         --deploy-hook "docker compose -f $RADICE/compose.prod.yml -f $RADICE/compose.nginx-docker.yml exec app nginx -s reload"
Avvio:   docker compose up -d --build
EOT
    ;;
  nginx-host)
    cat <<EOT

Virtual host generato: deploy/generated/qdc-nginx-host.conf
  sudo cp deploy/generated/qdc-nginx-host.conf /etc/nginx/sites-available/qdc.conf
  sudo ln -s /etc/nginx/sites-available/qdc.conf /etc/nginx/sites-enabled/
  sudo certbot --nginx -d $DOMINIO && sudo nginx -t && sudo systemctl reload nginx
Avvio:   docker compose up -d --build
EOT
    ;;
  apache-host)
    cat <<EOT

Virtual host generato: deploy/generated/qdc-apache-host.conf
  sudo a2enmod proxy proxy_http headers ssl rewrite http2
  sudo cp deploy/generated/qdc-apache-host.conf /etc/apache2/sites-available/qdc.conf
  sudo a2ensite qdc && sudo certbot --apache -d $DOMINIO && sudo systemctl reload apache2
Avvio:   docker compose up -d --build
EOT
    ;;
  apache-vhost)
    cat <<EOT

Direttive generate: deploy/generated/qdc-apache-vhost.conf
  Il virtual host di $DOMINIO e il suo certificato li crea il pannello (es. Virtualmin).
  Aggiungi le direttive del file al virtual host HTTPS (porta 443) di $DOMINIO, poi:
  sudo a2enmod proxy proxy_http headers
  sudo apachectl configtest && sudo systemctl reload apache2
Avvio:   docker compose up -d --build
EOT
    ;;
esac
