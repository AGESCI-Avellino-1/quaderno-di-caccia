# frontend/CLAUDE.md

Vue 3.5 · TypeScript 6 · Vite 8 · vue-router 5 · Pinia 4 · Dexie 4 · Bootstrap 6 (alpha) ·
vite-plugin-pwa 2 · Vitest 5. Node 26. Read the root `CLAUDE.md` first.

## Layout

| Path                                                            | What                                                                                                                                                                                                                                                                                                                                  |
| --------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `src/api/http.ts`                                               | `richiesta<T>()`: fetch, same-origin cookie, `X-CSRFToken` on writes, `ErroreApi` for non-2xx (body parsed as JSON only when the server says so)                                                                                                                                                                                      |
| `src/api/allauth.ts`                                            | allauth headless _browser_ client (session, login, code, passkey, providers, signup, email verify, password reset, TOTP)                                                                                                                                                                                                              |
| `src/api/qdc.ts`                                                | Typed QdC API (mirror of the ninja schemas) + `temaDellaBranca`                                                                                                                                                                                                                                                                       |
| `src/offline/db.ts`                                             | Dexie DB (schema v3): `coda`, `cache`, `buste` and `scansioni` (encrypted payloads; the last two are the envelope for the hospital, `buste.ts`, DEC-595), `protezione` (vault), `meta` (device id); `svuotaDatiLocali()` / `cancellaTutto()`                                                                                                                                                                                        |
| `src/offline/outbox.ts`                                         | `scrivi()` (entry point), `accoda()` + `inviaCoda()` with `Idempotency-Key` (DEC-96)                                                                                                                                                                                                                                                  |
| `src/offline/cache.ts`                                          | `leggiConCache()`: network first, encrypted device copy when offline; `salvaInCache()`, `leggiDallaCache()`                                                                                                                                                                                                                           |
| `src/sicurezza/`                                                | Device protection (DEC-97): `cripto.ts` (Web Crypto), `cassaforte.ts` (vault states, PIN, wrong-PIN wipe, expiry), `biometria.ts` (passkey PRF), `dispositivo.ts` (registration, revocation check at start-up), `collegamenti.ts` (server headers → vault), `sessioneDaChiudere.ts` (leaving the device ends the server session, now or as soon as the network is back: a mark in `meta`; no login starts before)                                                                            |
| `src/stores/sessione.ts`                                        | Profile (`/api/v1/io`), role flags for menus, branch theme                                                                                                                                                                                                                                                                            |
| `src/composables/`                                              | `useRete` (online state, queue counters, auto-send), `useErrore` (readable errors), `useBloccoAutomatico` (lock after inactivity), `useFinestraVisibile` (the frame follows the viewport iOS leaves shifted, DEC-370)                                                                                                                 |
| `src/router/index.ts`                                           | Routes; `meta.pubblica`, `meta.richiede` (menu guard only)                                                                                                                                                                                                                                                                            |
| `src/navigazione/`                                              | The menu (DEC-241…DEC-243): `menu.ts` (groups and entries from the profile, shared by `MenuLaterale.vue`, the Home and `Briciole.vue`), `icone.ts` (the icons used), a group's own page at `/sezione/<chiave>` (`SezioneView.vue`, DEC-382). Bootstrap's JavaScript is not loaded: the drawer is a `<dialog>` opened by the component |
| `src/router/pagine.ts`                                          | Name of every page and the page above it: `[Pagina corrente]` in the title, the breadcrumb (DEC-244, DEC-246)                                                                                                                                                                                                                         |
| `src/components/CampoCodiceFiscale.vue`                         | Every codice fiscale input: "Calcola" proposes it from the person's data (server `/codice-fiscale`, municipalities from ISTAT, DEC-265); use it for any new CF field                                                                                                                                                                  |
| `src/components/EditorTesto.vue`                                | TipTap editor of every formatted text (DEC-250); styles menu, strikethrough and line of DEC-441 (a paragraph's style is its class `qdc-risalto`/`qdc-nota`, drawn by `theme/qdc.scss`); `sito/html.ts` mirrors the server's whitelist; the server cleans the HTML again                                                               |
| `src/components/LettorePdf.vue`                                 | A PDF drawn inside the page with pdf.js (`pdfjs-dist`, pinned), loaded only when opened (DEC-335); its worker is `.mjs`, typed by a location of its own in `docker/qdc-locations.conf`                                                                                                                                                |
| `src/stores/navigazione.ts`, `src/composables/useNomePagina.ts` | Names of pages with one of their own (a person, a unit, an event) for title and breadcrumb; menu counters                                                                                                                                                                                                                             |
| `src/stores/sito.ts`, `src/sito/segnaposto.ts`                  | Title and footer from `/api/v1/sito` (also before login), placeholders filled in by `riempi()` (DEC-246, DEC-247)                                                                                                                                                                                                                     |
| `src/theme/`                                                    | AGESCI palette (copied from the Django theme, do not edit) + `qdc.scss`                                                                                                                                                                                                                                                               |
| `docker/`                                                       | nginx config for the production `app` container; `public/errori/50x.html` is the self-contained page nginx and the reverse proxy on the host show when the server does not answer (DEC-270; Django's own error pages are `backend/templates/{400,403,403_csrf,404,500}.html`)                                                         |

## Rules

- **Permissions are not enforced here.** `sessione.capo`, `puoImportare`, route
  `meta.richiede` only hide UI. Every check that matters is in the backend policy.
- **Do not put data in `localStorage` or directly in Dexie.** The exceptions are the
  cookie notice's "Ho capito" (`BannerCookie.vue`, DEC-266) and the closing of the install
  banner (`pwa/installazione.ts`, DEC-283), the Home group open last
  (`navigazione/gruppoAperto.ts`, DEC-285) and the calendar's month/list and view
  (`eventi/calendario.ts`, DEC-286), the closing of the notifications' invitation
  (`pwa/notifiche.ts`, DEC-345): a date or a key each, no personal data. Reads for offline use go
  through `leggiConCache` / `salvaInCache` (encrypted, nothing saved in "solo online"
  mode); the service worker caches only the app shell, never API responses.
- The images of the patrol animals in use (DEC-353) are the service worker's only cache beyond
  the shell (`pwa/animali.ts`, `runtimeCaching` in `vite.config.ts`): no personal data. An uploaded
  image only ever goes in an `<img>` (`ImmagineAnimale.vue`, DEC-354). The page is
  `/animali-squadriglia`: `/animali/` is the folder of the symbols, which nginx would answer for.
- The approved totem images (DEC-453) are the app's own Cache Storage `qdc-totem` (`pwa/totem.ts`,
  shown by `ImmagineTotem.vue`): downloaded and checked whole (length, JPEG end marker), tried
  again, kept by versioned address; never the ones waiting for a capo, nothing while impersonating;
  emptied by `svuotaDatiLocali` with the rest of the device's data.
- **What a report carries** is decided in `pwa/informazioni.ts` (the Informazioni page, DEC-387,
  also with the app locked): reports are public, never a name, an email, a codice socio or a
  device id. A new line there means checking it against its test.
- **Writes** go through `scrivi({metodo, percorso, corpo, descrizione})`: queued and
  encrypted when the vault is active, sent directly otherwise. `descrizione` is stored
  in clear and shown in _Modifiche in sospeso_: no names, no health data. A 4xx stays
  in the queue as `errore` for the user to fix or discard: never drop it silently.
- The router guard order is deliberate: vault initialisation and revocation check →
  session of who left still to be closed → unlock → session → protection setup on first login. Do not load data before the
  vault is unlocked.
- WebAuthn PRF has uneven support (see the header of `biometria.ts`): the PIN must
  always remain a working way in.
- **allauth:** 401 with `flows` is a state ("not logged in yet", "needs email
  verification", "needs TOTP"), not an error — see `flussoInSospeso()`. Verify
  payloads at `/_allauth/openapi.html` before adding calls.
- Prop names: `key` is reserved in Vue — route params are named `chiave`.
- The ragazzi never read «Progressione Personale» (DEC-564): use `nomeCammino()` / `titoloPagina()`
  of `navigazione/menu.ts` for a name they may see.
- A form far from its save button uses `ModificheNonSalvate.vue` (bar and question before leaving,
  DEC-562). Fields have at least 16px of text on touch screens (`theme/qdc.scss`, DEC-561).
- UI text in Italian, short, no acronyms without explanation (users are capi and
  parents). Use Bootstrap classes and theme variables (`var(--ag-primary)`), no inline
  colours.
- The service worker is in **prompt** mode (`pwa/aggiornamento.ts`, `AggiornamentoApp.vue`, the
  Aggiorna button of `PiePagina.vue`, DEC-380): never switch to auto-update, a capo may be
  filling a form at camp.

## Tests

`npm test` (Vitest + jsdom + fake-indexeddb). When mocking `fetch`, return a **new**
`Response` for every call (`vi.fn(async () => new Response(...))`) and set
`Content-Type: application/json`: a Response body can be read once, and non-JSON
bodies are kept as text by design. Use `nuovoDatabase()` and `cassaforteSbloccata()`
from `src/__tests__/aiuti.ts` (fresh database, vault with fast PBKDF2) in every test that
touches offline data.

## Dev

`npm run dev` on http://localhost:5173; `/api`, `/_allauth`, `/accounts`, `/admin`,
`/static` are proxied to Django (`QDC_DJANGO_URL`, default `http://localhost:8000`).
Passkeys work on `localhost` only (WebAuthn needs a secure context).

## Not here yet

Capacitor (store app, DEC-105) was removed from the dependencies on purpose (its CLI
pulled vulnerable packages and it is not needed before the PWA is complete).
