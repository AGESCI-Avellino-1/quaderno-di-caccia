# syntax=docker/dockerfile:1
# QdC PWA served by nginx, which also forwards the Django paths to the "web" service,
# so app and API share one origin (session cookie + CSRF, no CORS).

# Built from the repository root (compose.prod.yml), to read the logos in resources/.

# The app's version changes at every release, its libraries seldom: with the version set to
# 0.0.0 the two files are the same from one release to the next, and the npm ci layer below is
# reused instead of installing everything again (~100 s on the server).
FROM node:26-alpine@sha256:5f34ae846dc28d3666d2929d94301a3cf79ca946c36f467525ee869dfb171e33 AS dipendenze
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN node -e "const fs = require('fs'); \
  for (const f of ['package.json', 'package-lock.json']) { \
    const j = JSON.parse(fs.readFileSync(f, 'utf8')); j.version = '0.0.0'; \
    if (j.packages && j.packages['']) j.packages[''].version = '0.0.0'; \
    fs.writeFileSync(f, JSON.stringify(j)); }"

FROM node:26-alpine@sha256:5f34ae846dc28d3666d2929d94301a3cf79ca946c36f467525ee869dfb171e33 AS build
WORKDIR /app/frontend
COPY --from=dipendenze /app/frontend/package.json /app/frontend/package-lock.json ./
# npm's download cache, for the releases that do change the libraries.
RUN --mount=type=cache,target=/root/.npm npm ci
# The real package.json (its version goes in the app) comes with the rest.
COPY frontend/ ./
COPY resources/ /app/resources/
# The group's own logo (DEC-294), a path from the repository root; empty = AGESCI.
ARG QDC_LOGO=""
# Under the app's name on the start screen (DEC-332); empty = nothing.
ARG QDC_NOME_AVVIO=""
# Seconds the installed app keeps the start screen (DEC-333); empty = 2.
ARG QDC_DURATA_AVVIO=""
# vite build only: the type check (vue-tsc, ~75 s on the server) runs in CI and before every
# release, and does not change what is built.
RUN QDC_LOGO="$QDC_LOGO" QDC_NOME_AVVIO="$QDC_NOME_AVVIO" QDC_DURATA_AVVIO="$QDC_DURATA_AVVIO" npx vite build

FROM nginx:stable-alpine@sha256:83cc137be6094da4a311e2882a048eb15d463ff06250f4c05dd611d27468bdce
# The official image renders /etc/nginx/templates/*.template into conf.d at start-up.
COPY frontend/docker/default.conf.template /etc/nginx/templates/default.conf.template
COPY frontend/docker/qdc-locations.conf frontend/docker/qdc-sicurezza.conf /etc/nginx/qdc/
COPY frontend/docker/qdc-log.conf /etc/nginx/conf.d/00-qdc-log.conf
COPY --from=build /app/frontend/dist /usr/share/nginx/html
