# CLAUDE.md — Quaderno di Caccia (QdC)

Design reference for anyone (human or Claude Code) working on this repository. Read it
before changing code; `backend/CLAUDE.md` and `frontend/CLAUDE.md` add the details of
each half.

## What this is

QdC is the app of the AGESCI Avellino 1 scout group (installable by other groups):
registry of members and families, personal file, Progressione Personale (PP), events and
attendance, fees and cash book. Capi use it heavily, also offline; ragazzi and parents
see only their own part.

**The requirements are in [`docs/analisi/analisi-requisiti.md`](docs/analisi/analisi-requisiti.md).**
Every decision has a code `DEC-nn`; code and comments cite them (`# DEC-31`). This copy in
the repository is the only source and every decision on an issue goes here; the original
on claude.ai (<https://claude.ai/artifact/Y8hDa3xkQ1cXVSToLTa7H7>, with the first
discussions) stopped around 30/10/2026.

## Rules that are not negotiable

### No guessing (anti-confabulation)

- **Never invent a requirement.** If the analysis does not cover a case, stop and ask
  the user (Andrea Bruno). Do not create `DEC-nn` codes: only the analysis assigns them.
  When you must proceed on an assumption, write it in the code/PR as
  `[da verificare]` and tell the user.
- **Never guess an API.** Check the installed version before using a library feature:
  `backend/.venv/lib/python3.14/site-packages/<pkg>`, `frontend/node_modules/<pkg>`.
  Versions in use are recent (Django 6.1, allauth 65.20, ninja 1.7, Vue 3.5,
  vue-router 5, Pinia 4, Vite 8, TypeScript 6): patterns from older tutorials are often
  wrong (e.g. Django 6.1 uses `MAILERS`, not `EMAIL_BACKEND`; ninja wants
  `Status(201, …)`, not tuples; allauth headless signup takes `password`, not
  `password1/password2`).
- **allauth endpoints:** with `mise run backend`, the full contract is at
  <http://localhost:8000/_allauth/openapi.html>. Check there before adding a call; only the
  pages listed in `backend/apps/accounts/porte.py` answer.
- **Never claim something works without running it.** "Tests pass" means you ran the
  commands in *Quality gate* below and they passed.
- **AGESCI terms** (branche, unità, Co.Ca., CSQ, Pista/Sentiero/Strada…) have precise
  meanings: use the glossary at the end of the analysis, do not paraphrase them.

### Personal data of minors

- **Never commit real data.** No BuonaStrada exports, dumps, screenshots with real
  names. Tests use the synthetic export in `backend/tests/export_sintetico.py`
  (fictional people, fake codici fiscali, group `T9999`). `.gitignore` blocks
  `RicercaSoci*.csv`, `*.sql*`, `*.sqlite3`, `backups/`.
- **Never log personal data** (names, CF, health data, contacts) at INFO or above.
- **Who sees what is decided only in `backend/apps/permessi/policy.py`** (DEC-09…DEC-20,
  DEC-39, DEC-40). Every endpoint asks the policy; the frontend only hides menu items,
  it never protects data. A new kind of data = a new policy function + tests in
  `tests/test_policy.py` and `tests/test_api.py` covering capo, capogruppo, CSQ,
  ragazzo, genitore and an unrelated person (`estraneo`) + its rows in
  `apps/permessi/matrice.json` (DEC-596, regenerated as the failing test says: read the diff).
- **Everything kept on a device is encrypted** (DEC-97, see "Protezione sul telefono"
  below). Offline data goes only through `leggiConCache`/`salvaInCache` and `scrivi`/
  `accoda`, never directly into IndexedDB or `localStorage`.
- **Health data** lives only in `apps/sanitaria`. It is not registered in the Django
  admin (the admin would bypass the access log, and the technical administrator must not
  see it, DEC-12). Every read, offline download and change goes through
  `apps.permessi.models.registra_accessi` (DEC-101). Offline, capi get only medicines,
  allergies and intolerances, not the whole medical form (DEC-55, DEC-95), which the PWA
  never caches (DEC-594). A capo's form is read by them, the capigruppo and, around a camp or
  an outing, who manages it (`policy.puo_vedere_sanitarie`; in an endpoint
  `sanitarie_leggibili`, DEC-593). The one exception offline is the envelope for the hospital
  (`sanitaria/busta.py`, `api_busta.py`, `frontend/src/offline/buste.ts`, DEC-595).

### Language

- Code, comments, docstrings, commit messages: **English**.
- Domain identifiers stay **Italian** and match the analysis: `Persona`, `Unita`,
  `Appartenenza`, `Incarico`, `squadriglia`, `anno_associativo`, `puo_importare`…
  Do not translate them.
- Everything the user reads (UI, API error messages, emails): **Italian**, plain words,
  no unexplained acronyms (the users are capi and parents, not developers).
- **Codes from the analysis** (`DEC-31`, and the question codes such as `V-02`, `N-19`,
  `O-05`, `R-08`, `PP-D`) go only in comments and docstrings. Never in anything a user
  can see or receive: UI, API messages, emails, labels, choices, command output, test
  names. `scripts/controlla-codici.py` (run by `mise run lint` and CI) enforces it.
- Conversation with the maintainer (explanations, questions, summaries): **Italian**.
  Only code and comments are in English.

## Architecture in one page

```
frontend/  Vue 3 PWA (TypeScript, Vite, Pinia, Dexie)  ──┐ same origin:
backend/   Django 6.1 + django-ninja API + allauth      ──┤ session cookie + CSRF,
           PostgreSQL 18                                   │ no CORS, no tokens
deploy/, compose.*.yml, scripts/   Docker, reverse proxy  ─┘
```

- **One origin.** In dev Vite proxies the Django paths; in production nginx (the `app`
  container) does. The list of Django paths exists in two places that must stay equal:
  `DJANGO_PATHS` in `frontend/vite.config.ts` and the `location ~ ^/(…)/` regex in
  `frontend/docker/qdc-locations.conf`.
- **Authentication:** django-allauth *headless* (`/_allauth/browser/v1/…`): email +
  password, login by emailed code, passkeys, Google, Apple (DEC-21, DEC-22). Sign-up is
  possible only through an invitation (`apps/accounts/adapters.py`). Session 30 days
  (DEC-23). django-axes limits login attempts. Login passkeys are created on the
  Dispositivi page (`components/PasskeyAccesso.vue`, after allauth's reauthentication)
  and are a way in, not a second factor (DEC-240): only TOTP asks for one
  (`accounts/stages.py`), so the emailed code stays the fallback. On a device whose data
  are protected, the passkey created there also unlocks them (DEC-295); a device that already has one, synced by Apple or Google, refuses a second and that one unlocks (DEC-388); allauth 65.20 asks
  who has a password to confirm it before adding one, even right after logging in.
- **API:** `/api/v1/` (django-ninja, `backend/config/api.py`). OpenAPI docs at
  `/api/v1/docs` in dev.
- **BuonaStrada is the source of truth for the registry** (DEC-02, DEC-27…DEC-35).
  Import = preview first, then apply. Corrections made in the app are never silently
  overwritten (DEC-31): the import reports a *differenza* instead. The group's official
  data corrected in the app (denominazione sociale, codice fiscale) are only filled in
  by the import while empty (DEC-252).
- **Offline writes** (DEC-94…DEC-96) go through the outbox in `frontend/src/offline/`:
  stored in IndexedDB, replayed in order with an `Idempotency-Key` header; the server
  (`apps/core/idempotenza.py`) answers a replay with the first outcome, never its body (DEC-583),
  and a copy arriving while the first is running with a 429 (tried again later),
  instead of executing it twice. Attendance and cash movements must be *append-only records* (no conflicts);
  for texts the last write wins.
- **Associative year** 1 Oct – 30 Sep, labelled by its end year (2025/26 = `2026`, as
  BuonaStrada does); ages computed at 30 April (DEC-37): `apps/core/anno.py`.
- **Audit:** django-auditlog records changes to every domain model; register new models
  in the app's `apps.py`. Reads of sensitive data are logged separately
  (`AccessoDatoSensibile`, DEC-101): health data and exceptions to single-sex patrols;
  extend it to every new sensitive category (notes reserved to the Co.Ca., DEC-43).

### Protezione sul telefono (DEC-97)

| Piece | Where |
| --- | --- |
| AES-GCM 256 data key; JSON payloads encrypted with the record key as authenticated data | `frontend/src/sicurezza/cripto.ts` |
| Key wrapped by the PIN (PBKDF2-SHA256, 600,000 iterations, ≥ 6 digits) and optionally by the PRF secret of the device's login passkey (fingerprint/face, works offline; one passkey per device, DEC-295) | `cassaforte.ts`, `biometria.ts` |
| States `da_configurare` / `solo_online` / `bloccata` / `sbloccata`; key only in memory | `cassaforte.ts` |
| 5 wrong PINs, counted for every tab before each try → everything wiped; lock after 5 minutes of inactivity | `cassaforte.ts`, `composables/useBloccoAutomatico.ts` |
| Device registered on the server, its id in the server-side session | `backend/apps/dispositivi` |
| Revocation by the owner or a capogruppo (DEC-23): the session is deleted; at start-up the app asks `/dispositivi/{id}/stato` (no login needed) and wipes itself | `dispositivi/api.py`, `sicurezza/dispositivo.ts` |
| Leaving the device (logout, 5 wrong PINs, expiry) also ends the server session, now or as soon as the network is back: a mark in `meta`, no login starts before | `sicurezza/sessioneDaChiudere.ts` |
| Offline window: every answer carries `X-QdC-Offline-Fino-Al` (last contact + `QDC_OFFLINE_GIORNI`, default 14); past it the data is wiped at start-up | `dispositivi/middleware.py`, `sicurezza/collegamenti.ts` |
| The clock put back over a day before the latest moment seen: nothing opens, and nothing is wiped, until the server says the time | `sicurezza/orologio.ts`, `cassaforte.verificaScadenza` |
| Several tabs: the configuration in memory is a copy, changed only through `modifica`/`sostituisci` in `cassaforte.ts`; after a wipe, or a change made in another tab, the page loads again | `composables/useDatiCancellati.ts` |
| Another account logging in on the same device wipes the previous one's data | `stores/sessione.ts` |
| The permissions changed (`impronta_permessi` in `/io`, `permessi/impronta.py`): the cache is emptied before anything shows, never the queue (DEC-594) | `stores/sessione.ts` |
| The envelopes for the hospital go the day after the event, before the PIN is asked, or when the server says they are not valid any more (DEC-595) | `offline/buste.ts` |
| The PRF output is stripped from the registration response before allauth stores it: the secret never reaches the server. A login passkey removed from the account, and an old local unlock passkey (before DEC-295) once replaced or wiped, are signalled to the password manager for removal (`signalUnknownCredential`, where supported); the credential ids come from `/api/v1/io/passkey` | `api/allauth.ts`, `biometria.ts`, `cassaforte.ts`, `accounts/api.py` |

**Threat model, stated honestly:** this protects against a lost, stolen or borrowed
phone and against anyone opening the app or its storage without the PIN. A 6-digit PIN
does **not** resist an offline brute force on a dump of the browser storage taken from
an unlocked or rooted phone (minutes on a GPU): there the defences are the phone's own
lock, remote revocation and the offline window. Do not weaken any of the three, and do
not lower the PBKDF2 iterations (tests pass a lower value explicitly).

Data in the queue's `descrizione` field and in cache keys is stored in clear: never put
names or health data there.

### BuonaStrada "Ricerca Soci" CSV traps (DEC-29)

First line `sep=,`; UTF-8 BOM; values wrapped as `="…"`; dates `dd/mm/yyyy` unwrapped;
every row has one trailing comma more than the header (82 fields vs 81); the guardian
column `RESP.GENITORIALE DATI` is free text parsed by regex; surname/name of parents
are split using the codice fiscale; in 2027 exports their birth dates lose the leading zeros
(`8/8/1974`) and a parent born abroad has no `(province)`; `CODICE STATUS SOCIO` N (new member)
and I (renewed with a transfer from another group, DEC-272) are as active as R; an export with
several years brings only who is active in its last year, the older years as closed periods,
units seen only in the past created inactive (DEC-271, DEC-273); who was active the year
before and is missing from the last one comes in suspended, every period closed (DEC-274);
an archived unit (`Unita.archiviata_il`, DEC-275) found again by the import, or by a
returning archived member, comes back still closed;
`TIPO UNITA` `BRANCO/CERCHIO` of any composition stays one: branco or cerchio is the
setting `AMBIENTE UNITA` (GIUNGLA/BOSCO), taken by the first import that gives it, then
the group's (DEC-225); there is no noviziato unit (checked on a zone-wide export, 2026-10-30); `PROFESSIONE` is a fixed list (`anagrafica.PROFESSIONI`, DEC-296), `NAZIONALITA` a numeric code with no table, the `INCARICO…` columns are empty (checked 2026-11-03); a value the database
would refuse (an email in the mobile column, a 17-character codice fiscale) is dropped with a
warning, never stopping the import (a parent with an invalid CF is not imported). All handled in
`backend/apps/importazione/buonastrada.py`, with a test for each trap. If a new export
breaks the parser, add the case to `tests/export_sintetico.py` first.

### Theme

Colours and the side menu come from **django-agesci-campania-theme 3.0.0a5**
(<https://github.com/AGESCI-Campania/django-agesci-campania-theme>), the line built on
**Bootstrap 6** (`bootstrap@6.0.0-alpha.2`, pinned): the maintainer chose the alpha on
purpose, to avoid a second migration later. `frontend/src/theme/_palette.scss`,
`_branche.scss` and `_sidebar.scss` are copied **byte for byte** (excluded from Prettier).
To update: copy the three files from the new release, never edit them here. The theme
loads Bootstrap Icons only on the Django side: the PWA bundles `bootstrap-icons` (MIT) as
inline SVG, listed in `frontend/src/navigazione/icone.ts` (plus a tent drawn there, which
the set lacks). The branch colour is chosen
with `<html data-branca="lc|eg|rs|capi|generico">` (DEC-72); components use
`var(--ag-primary)` and friends, never hard-coded colours.

Bootstrap 6 is **not** Bootstrap 5: before writing markup read the theme's AI rules
(<https://django-agesci-campania-theme.readthedocs.io/it/latest/llms-full.txt>) and
check a class exists in `frontend/node_modules/bootstrap/dist/css/bootstrap.css`. In
short: colours via `theme-*` (`btn btn-solid theme-primary`, `btn-outline`,
`alert theme-danger`, `badge theme-success`); text `fg-*` (`fg-2` for secondary text);
responsive prefixes `md:col-6`; spacing scale 1, 3, 5, 7, 12 (= v5 1–5); `<select
class="form-control">`; checkboxes are `input.check` inside `.form-field` (radio buttons `input.radio`), a switch is a
wrapper, `<div class="switch"><input type="checkbox" role="switch"></div>`, then the
label (on the input itself the browser draws its own checkbox on top); `.alert` is a flex
box, so wrap mixed content in one `<div>`; the theme is
light only (`data-bs-theme="light"`). The app's icons are the AGESCI logo (`resources/AGESCI.svg`, PNGs in
`frontend/public` made by `frontend/scripts/icone.ts`); a group's logo is `QDC_LOGO` in `.env`,
applied by `vite.config.ts` to a copy of `public/` at build time (DEC-294). The app image is
built from the repository root (root `.dockerignore`) to read `resources/`. The manual keeps
Avellino 1's logo (`resources/logo-avellino1.png`, also in its screenshots). Minimum browsers: Chrome/Edge 130, Firefox 132,
Safari 18, tried with the alpha.2 on 25/11/2026 (Bootstrap itself declares 138, 147 and 26: try them again at
every new version). Font: Titillium Web, bundled
(SIL OFL, `frontend/src/assets/fonts/OFL.txt`) so it works offline.

## Working on it

```bash
mise install && mise run setup   # tools, deps, dev database, migrations
mise run backend                 # Django  http://localhost:8000
mise run frontend                # PWA     http://localhost:5173  (use this one)
```

Dev emails (codes, invitations) are printed in the Django console.

Other `mise` tasks: `mise run dev` (database + backend + frontend together), `mise run
db` / `db:stop` (PostgreSQL via `$COMPOSE`), `mise run format` (autofix ruff/black/
prettier), `mise run importa -- file.csv [--applica]` (BuonaStrada import, preview by
default), `mise run docs` / `docs:pdf` (user manual, HTML and PDF, in `docs/_build/manuale/`),
`mise run docs:installazione` (installation guide, HTML),
`mise run docs:schermate` (manual screenshots, below).

### User manual (phase 8, DEC-230…DEC-239)

Sphinx + MyST Markdown. The user manual and the installation guide are two separate Read
the Docs projects on the same account (maintainer, 31/10/2026), each with its own folder,
`conf.py` and `.readthedocs.yaml`: the manual is `docs/manuale/`, the installation guide
`docs/installazione/` (online only); a third project, `qdc-manuale`, makes from the manual's pages a version with no group's logo or addresses (online only, same screenshots with Avellino 1's logo, DEC-371: `myst_substitutions` in `conf.py`, `mise run docs:generico`); each project's `.readthedocs.yaml` path is set in its
advanced settings on Read the Docs (projects `avellino1-qdc` and `qdc-installazione`, created
31/10/2026, and `qdc-manuale`, created 06/11/2026, rebuilt on every push and tag by a GitHub webhook each); the manual's PDF (`mise run docs:pdf`) is attached to every GitHub release
(DEC-232), the first one v1.0.0, and its notes (Novità, Aggiornare) go also at the top of
`CHANGELOG.md`, which `scripts/aggiorna.sh` shows before updating; `docs/_static` is shared; `docs/analisi/`
is for developers and never published. Pages in `docs/manuale/<profilo>/`, informal
"tu", step by step. Screenshots are never taken by hand: `frontend/scripts/schermate.ts`
(Playwright) starts its own Django (port 8001, database `qdc_manuale`) and Vite (5174),
fills the database with `manage.py dati_di_prova --azzera` (invented people, one account
per profile, password `manuale-di-prova`, refused unless DEBUG; the group's activity,
`commands/_attivita.py`, goes through the API as the capo who would do it, with dates
relative to today) and saves each scene as
`docs/manuale/img/<nome>-telefono.png` (framed) and `-computer.png`. A new chapter =
new scenes in `SCENE` (and data in `dati_di_prova` if needed), then the page; images go
in a `:::{container} schermate` block with `{.telefono width="30%"}` and
`{.computer width="65%"}` (the widths keep rinohtype from looping on the PDF).

Single tests:

```bash
cd backend  && uv run pytest tests/test_policy.py::test_name   # or -k "expr"
cd frontend && npx vitest run src/path/file.test.ts            # npm run test:watch for watch mode
```

### Quality gate (run before every commit; CI runs the same)

```bash
mise run lint     # ruff, black, eslint, prettier, vue-tsc
mise run test     # pytest + vitest
cd backend && uv run python manage.py makemigrations --check --dry-run
cd frontend && npm run build
```

Backend tests use in-memory SQLite locally and PostgreSQL in CI; set
`DATABASE_URL=postgres://qdc:qdc@localhost:5432/qdc` to run them on the dev database.

### Adding a feature (checklist)

1. Find the `DEC-nn` it implements; if none, ask.
2. Model in the right app (`backend/CLAUDE.md`), registered with auditlog, migration.
3. Permission in `policy.py` + tests for every role.
4. Endpoint in the app's `api.py`, typed schemas, Italian error messages.
5. Types and client in `frontend/src/api/qdc.ts`; reads through `leggiConCache`
   if needed offline, writes through `accoda` if they must work offline.
6. View + route; tests; quality gate.

## Roadmap (phases from the analysis)

| Phase | Content | Status |
| --- | --- | --- |
| 1. Fondamenta | accounts, roles, units, BuonaStrada import, parents and families; anticipated: device protection (DEC-97) and health essentials (DEC-55) | **built** — done: models, policy, import (CLI + API + UI), invitations (API + email + `crea_invito` + panel on the person page), login (password, code, passkey, Google/Apple), PWA with encrypted offline data, PIN/biometrics, device revocation and expiry, medicines/allergies/intolerances with offline "Al campo" view, access log for health data, units/staff/roles/squadriglie and their members (API + UI). corrections to BuonaStrada data forwarded by the capigruppo (DEC-31), patrol phones (DEC-13), non-medical dietary needs with the health essentials (DEC-49), what parents of an adult see and the alerts at 18 (DEC-26), requests from data subjects with full export and erasure (DEC-102), joining from the app (DEC-120…DEC-127). Tried in a browser end to end on 2026-10-29; login with Google and Apple tried for real by the maintainer (2026-11-06); left: passkey on real devices, cron in production |
| 2. Quote e cassa | fee types, sibling discount, agevolazioni, payments, receipts, cash book on Modello D | **built** — fees, family discount, agevolazioni, payments and receipts, cash book with Modello D totals, refunds, cash checks; decisions DEC-145…DEC-155; PayPal inside the app for the group that links its account (DEC-533, DEC-537…DEC-539: see below) |
| 3. Eventi e presenze | 4-level events, recurring meetings, offline attendance, iCal feed | **built** — events, attendance, fees in instalments, calendar, emails, fundraising and camp budgets, BuonaCaccia events (`apps/buonacaccia`); decisions DEC-137…DEC-144, DEC-156…DEC-164 |
| 4. Progressione Personale | E/G first (pilot, imprese), then R/S and L/C | **built** (`apps/progressione`): E/G blocks 1–2 built (sentiero, tappe, Promessa, badges, mete and impegni, also offline; specialità and brevetti with carta and maestro, specialità di squadriglia, imprese with posti d'azione) passaggi di branca (block 3), R/S (block 4: Carta di clan, passi, obiettivi, Punto della Strada, conclusione); L/C (block 5: stagioni, prede and voli, momenti, specialità L/C, Consiglio degli Anziani, Piccole Orme); a passage executed by mistake is corrected (DEC-178). Specialità and brevetti E/G may be inserted by the E/G and their CSQ (not the VCSQ), also already conquered: `da_confermare` until the reparto staff confirms them, left out of every count (`policy.puo_proporre_competenza`, DEC-524). Reference: the PP specification v1.0 ([`docs/analisi/specifica-pp.md`](docs/analisi/specifica-pp.md)); choices confirmed afterwards DEC-186…DEC-190 (CSQ and Consiglio d'impresa run imprese, the rover's own reading of the Punto della Strada, back to clan after an interruption); catalogs in `backend/data/cataloghi/` |
| 5. Fascicolo completo | full medical form with print and signatures (extends `apps/sanitaria`), notes with visibility, archiving | **built**: block 1 built (the whole AGESCI medical form, paper signature dates, contact for one event, print of the form and of an event's forms, group letterhead; DEC-192…DEC-195); block 2 built (staff and CSQ notes with their readers, rules on the relationship with the minor for the Co.Ca. only, also offline at camp; `apps/note`, DEC-197…DEC-199); block 3 built (profile photo cropped on the device, attachments to the PP, the file of a year with PDF, passage report, release form files kept only until the outcome; `apps/fascicolo`, DEC-200…DEC-205); block 4 built (the capi's file: years of service from the roles or rebuilt by hand, training entered by hand plus the BuonaCaccia capi camps, read by the whole Co.Ca.; DEC-206…DEC-208); block 5 built (years closed by a capogruppo and reopened until a chosen day, enforced by `core.chiusura.controlla_anno_aperto`, never on the Progressione (DEC-523); archiving two years after leaving to the group's shared Drive with a service account, checked before erasing; moving a file to another group; `apps/archivio`, `fascicolo.trasferimento`, DEC-209…DEC-217; a keyed fingerprint of the erased codice fiscale (`QDC_IMPRONTA_CHIAVE`, never changed) lets the import recognise who comes back; unpaid fees carry over as arrears; parents go with their last child; the archive ZIP is reimportable when someone comes back). The real Drive upload is tried at installation. Archiving uploads to the group's Drive (DEC-196) |
| 6. Dopo | notice board, bank statement matching, Carta di clan text | **built**: block 1 built (notice board `apps/bacheca`: staff for their unit, capigruppo for everything, any capo for the Co.Ca.; families, parents, ragazzi or Co.Ca.; optional email, attachments, archive of expired notices for the capi; `policy.avvisi_visibili`, DEC-218…DEC-220); block 2 built (bank statement `apps/banca`: the bank's XLSX read and checked on its balances, lines confirmed by the group treasurer and the capigruppo as fee payments with receipt, links to movements recorded by hand, new movements or transfers to a unit's cash; unit cards by last four digits; DEC-221…DEC-224); block 3 built (Carta di clan as PDF versions, proposed by rover and scolte, put in force by the clan staff and the capigruppo; every signature linked to the version in force on its day; `CartaClan` in `apps/progressione`, DEC-227…DEC-229) |
| 8. Documentazione di uso | installation guide (for groups running their own copy) and user guide for Avellino 1, on the PWA (no store app) | **built**: analysis in [`docs/analisi/manuali.md`](docs/analisi/manuali.md) (DEC-230…DEC-239); block 1 built (Sphinx, Read the Docs config, PDF, test data and automatic screenshots; introduction, parent's access and device protection); block 2 built (the rest of the parent's part), realigned on 31/10 with the side menu, payments reported by the family, the waiting list and the new registration form; block 3 built (BuonaCaccia registrations for parents; the ragazzo's part: common chapters, E/G with the capo squadriglia, R/S, L/C approved by the maintainer); block 4 built (the capo's part: unit, people, registrations and waiting list, camp, health data, notes, events and attendance, BuonaCaccia, Progressione by branch, passages, files, notice board, expenses, impersonation); block 5 built (capogruppo, treasurers and technical administrator; `dati_di_prova --csv` saves the invented export for the import preview). The user manual covers every profile; installation guide (`docs/installazione/`) reviewed with the maintainer on 01/11, restore from a backup tried for real; installations follow the released versions (tags), not `main` |

On hold: store app with Capacitor (DEC-105, phase 7), to be evaluated later (maintainer, 2026-10-29); the PWA has
priority and must stay the reference client;
check Apple guideline 4.2 with a prototype before investing (see "Punti ancora da
verificare" in the analysis).

## Decisions taken during phase 1 (DEC-110…DEC-136) and open points

The decisions of 28–29/10/2026 are in the analysis as DEC-110…DEC-136; where the code
implements them:


- "Staff dell'unità" (DEC-09, DEC-110) is an `Incarico` with role `STAFF`, not an `Appartenenza`:
  capi belong to the Co.Ca. from the import, and a second CAPO membership would look to
  the import like a change of unit. `policy.e_staff` counts the capo unità too. Linked
  units (`Unita.collegata_a`, two-way and in pairs, set only by `organizzazione.servizi.
  collega`) have one staff for every permission: staff checks go through
  `policy._unita_servite` (DEC-279); unit cash and treasurers stay per unit until the
  two unite their cash (`Unita.cassa_comune_dal`, `cassa.servizi.unisci_casse`, DEC-288). The
  assistenti ecclesiastici (DEC-281): `AE_GRUPPO` counts in `policy.e_capogruppo`,
  `AE_UNITA` in `policy.STAFF_DI_UNITA`; emails to the capigruppo stay to the capigruppo.
- Who appoints CSQ/VCSQ (the reparto staff), group roles (capigruppo in office; the
  technical administrator only when there is none) and unit treasurers (capo unità and
  capigruppo), DEC-111: `policy.puo_nominare`.
- Squadriglie (DEC-112, DEC-131…DEC-133): composed by the reparto staff and the
  capigruppo; one patrol at a time; CSQ/VCSQ are members and close their role before
  moving; single-sex, with exceptions (`DerogaSquadriglia`) decided by the Co.Ca.,
  recorded by a capogruppo, visible to capi only, valid while the person stays in the
  reparto; leaving the reparto ends patrol, CSQ role and exceptions
  (`organizzazione/servizi.esci_dal_reparto`, called by the import). Created and
  closed by the same people (`policy.puo_gestire_squadriglie`). The other patrol roles
  (`INCARICHI_DI_SQUADRIGLIA`, DEC-321) give no permissions: appointed by the CSQ and the
  reparto staff, they end by themselves with the membership.
- Health data is written by the staff of the person's unit and by the capigruppo for
  every unit (DEC-113, `policy.puo_modificare_sanitarie`).
- django-auditlog's `LogEntry` is in the Django admin and stores changed values (DEC-114),
  but never those of special categories, masked at registration with `core.storico.campi_riservati`
  (DEC-583: a new model with such data uses it too): the technical administrator is
  always a capo or has a delegation from the capigruppo for the data. Health data still
  stays out of the admin itself; `DerogaSquadriglia.motivazione` stays out of the audit
  log.
- Corrections (DEC-31, DEC-129): who corrects which field is
  `policy.campi_correggibili` (sex and place of birth: unit staff and capigruppo; the
  adult also their own consents); capigruppo and the technical administrator forward
  or discard (`puo_gestire_correzioni`). The daily summary to the capigruppo is
  `manage.py segnala_correzioni`, run by the host's cron (`deploy/cron/qdc.crontab`).
- A capo with a provisional code is «in attesa» (`policy.e_capo_in_attesa`) unless a capogruppo
  let them in as registered (`Persona.abilitato_come_censito_il`, DEC-400; the import clears it);
  their training level is 1 until BuonaStrada brings one (`anagrafica.servizi.livello_formazione`,
  DEC-399).
- A capogruppo may write BuonaStrada's real code before an export brings it
  (`anagrafica.servizi.scrivi_codice_socio`, `PUT /persone/{id}/codice-socio`,
  `Persona.codice_socio_a_mano_il`, DEC-443): it counts as real everywhere (not provisional, so
  the capo is no longer «in attesa»); the import confirms it or puts BuonaStrada's with a warning,
  and a hand-written code that BuonaStrada gives to another codice fiscale is freed
  (`importazione.servizi._codice_di_un_altro`).
- Joining from the app (DEC-120…DEC-127): sign-up is open with an
  invitation (DEC-21) **or** a registration code (`apps/iscrizioni`, kept in the
  session until the allauth sign-up, `accounts.adapters`). Approval gives a provisional
  codice socio `9` + 9 digits (`anagrafica.servizi.nuovo_codice_provvisorio`); the import
  replaces it by codice fiscale. `policy.e_capo_in_attesa`: a capo with a provisional
  code sees no sensitive data (`_vede`, staff checks, camp, exceptions, access log).
  Since DEC-264 the request already asks the child's sex and, for a minor, who holds the
  parental responsibility (both parents, one, a guardian) with contacts; applied at
  approval (`servizi._responsabilita_dalla_richiesta`).
  Completion by a deadline set at approval (`servizi.completa`, `mancanti`: the data
  BuonaStrada requires, the parents single or both, own mobile and email for adults and
  for minors in Clan/Fuoco or Noviziato); past it
  `promemoria_iscrizioni` suspends only that member: the family no longer sees them
  (`policy.tutelati` excludes them; an adult who joined themself gets `persona_di` None).
  Signed forms: capigruppo
  upload blank PDFs (`ModuloVuoto`), the family uploads scans (`AllegatoIscrizione`,
  PDF/JPEG/PNG ≤ 10 MB checked on the first bytes, random file names, served only by the
  API with `Categoria.MODULI` in the access log), who approves verifies and ticks the
  consents. Capigruppo list `/iscrizioni-buonastrada` (+ `.xlsx`/`.pdf`, openpyxl and
  reportlab, never stored), "inserita"; the import (`_persona`) replaces the provisional
  code and closes the registration (`iscrizioni.servizi.recepisci`).
- Registered on BuonaStrada in another unit on purpose (DEC-549, `anagrafica.EccezioneUnita`,
  `anagrafica/eccezioni.py`): the import keeps the app's unit and says nothing
  (`importazione.servizi._appartenenza`) until the two agree. Seen by the capi, the person and
  their parents only (`policy.vede_eccezione_unita`).
- The file to enter on BuonaStrada (DEC-548, `privacy/per_buonastrada.py`): what changed comes
  from `importazione/confronto.py`, the last applied export read again against the registry, not
  from the corrections. An account's email becomes the person's
  (`accounts.servizi.email_nella_scheda`), as a correction.
- Units (DEC-128): `nome` is the group's, may repeat, required except for
  the Co.Ca.; the BuonaStrada code (`Unita.codice`, CUN + progressive, e.g. O1, G1) is
  unique. A unit is always shown as type, name, code: "Clan/Fuoco Hirpinia (T1)"
  (`str(unita)`, `nomeUnita()` in the PWA). Units created by the import have no name
  (`Unita.senza_nome`, a warning on the unit page) until the group gives one.
- Import differences (DEC-130): when the app and BuonaStrada disagree (open
  correction, membership with `fonte=APP`) the user chooses per difference
  (`Differenza.chiave`); the preview proposes the more recent side, comparing the
  change date in the app with `ImportazioneBuonaStrada.dati_aggiornati_al`, asked at
  upload; on the same day the app wins. BuonaStrada winning closes the correction as
  `SUPERATA`.
- Every account has its own email: a child is not invited with a parent's address
  (DEC-116, supersedes DEC-25; `accounts/api.crea_invito`).
- After 18 (DEC-26, DEC-119): `VisibilitaGenitori` (contatti, sanitarie,
  scheda; same for all parents), read through `policy.genitori_vedono`; everything
  visible for six months unless the R/S chooses, then the fees only (DEC-581; `policy.figli_visibili(user,
  categoria)`, never `tutelati` alone, wherever a category counts); parents never write an adult's data. Alerts one month
  before and on the day: `manage.py avvisa_maggiore_eta` (cron). Fee link: phase 2.
- Families (DEC-579…DEC-582, DEC-591): a parent missing from the export is a `Differenza`
  (`GENITORE_MANCANTE`); a parent never sees the other's numbers (`policy.vede_recapiti_del_genitore`);
  consents through `policy.modo_consensi`; roles close with the membership they need
  (`organizzazione/segnali.py`, `servizi.chiudi_incarichi_senza_titolo`).
- Patrol phones (DEC-13, DEC-115): `GET /mia-squadriglia` (members see
  each other's phone, the CSQ also the parents'; VCSQ like a member; phones only);
  `Persona.telefono_squadriglia_da` / `_nascosto` / `telefono_per_i_figli` (on the
  parent), set by parents of a minor, the adult, unit staff and capigruppo
  (`policy.puo_impostare_telefono_squadriglia`). Order: own BuonaStrada mobile, parent
  or guardian chosen for the child, family number, none (`servizi.telefono_in_squadriglia`).
- Accounts from 14 by invitation without parental approval (DEC-117, as built); no second
  email confirmation after an invitation (DEC-118); non-medical dietary needs with the
  health data (DEC-135). Not built yet: capi training entered by hand (DEC-134, phase 5).
- How long data stay (DEC-584): `core/conservazione.py`, every model in a rule or in `ESENTI`;
  `manage.py applica_conservazione` only counts, `--applica` removes for good (weekly cron; terms approved
  on 30/12/2026; in production only after the maintainer has seen the count).
- Data subjects' rights (DEC-102, DEC-136): `apps/diritti`, capigruppo
  only. Erasure removes the app-only data and their audit history; an ex member who is
  not a parent of a member is anonymised, keeping the periods in units; the access log
  stays. New sensitive data = add it to `diritti.servizi.fascicolo` and `cancella`.
- Phases 2 and 3 (decided 29/10/2026): events and attendance DEC-137…DEC-144, fees and
  cash book DEC-145…DEC-156, optional emails DEC-157 (`anagrafica.PreferenzeEmail`,
  verified by the maintainer on 30/10/2026).
- BuonaCaccia events (DEC-158…DEC-164, `apps/buonacaccia`): an `Evento` with level
  `ESTERNO`, participants one by one (no `previsti`), created and changed only through
  `/buonacaccia/…` (`policy.puo_creare_evento` refuses `ESTERNO`). A minor's
  `IscrizioneBuonaCaccia` (deadlines computed: +9 days, 7 days before the start, release
  form 2 days before) is managed by the unit staff and the capigruppo
  (`policy.puo_gestire_iscrizione_buonacaccia`), who alone see `link_gestione` (kept
  out of the audit log). Files (release forms, photo) under random names, API only;
  capi reads of release forms logged as `MODULI`. The photo becomes a JPEG ≤ 1 MB with
  Pillow, metadata dropped. Fees: `CategoriaQuota.BUONACACCIA`, one `Quota` per
  registration, no family discount, never issued by `emetti` nor reminded by
  `promemoria_quote` (DEC-169: the app only shows them unpaid). Emails to the
  family at registration and reminders 2 days before and on the day, to the family and
  to the whole unit staff, always sent, not an optional kind of DEC-157 (DEC-168): `manage.py promemoria_buonacaccia` (cron). The family answers the event form;
  who manages the registration may also write answers and photo (paper forms). Adults: only a
  `Partecipazione`, plus `QuotaFormazione` for capi training (types of camp: DEC-170).
- Service and additional roles (DEC-165, DEC-166;
  `organizzazione.models`): service roles (`INCARICHI_DI_SERVIZIO`: capo unità, staff,
  and, outside the units, one of the `SERVIZI_DI_SUPPORTO`: `SUPPORTO_GRUPPO`,
  `SUPPORTO_EDUCATIVO`, which replaced `A_DISPOSIZIONE`, kept only for the history and
  replaced by itself when one of the two is assigned, DEC-293) and additional roles
  (`RUOLI_AGGIUNTIVI`: capogruppo, group and unit treasurers, `AMMINISTRATORE`) add up
  freely. A capo may serve several units; a support service excludes any unit service
  and the other support service (`Incarico._controlla_servizio`), and ends by itself when
  the capo is appointed to a unit (`organizzazione.api.crea_incarico`). The capigruppo appoint both new roles and
  see the capi with no service (`/gruppo/incarichi`, `senza_servizio`). The technical
  administrator: the first from the command line (`User.amministratore_tecnico`), then
  an `AMMINISTRATORE` role, always a capo; `policy.e_amministratore` reads both. Both
  also open the Django admin with every model permission, checked on every request
  (`accounts.amministrazione`: the admin site and a permissions-only backend; nothing
  copied onto `is_staff`/`is_superuser`).
- Using the app as another user (DEC-167;
  `apps/impersonazione`): capigruppo and technical administrators who are capi in
  BuonaStrada act as anyone with an account (the administrators never as a capogruppo or the
  group's AE, DEC-577); unit staff as its ragazzi and their
  parents, never capi (`policy.puo_impersonare`, checked again on every request). A
  reason is required, 30 minutes at most, never nested. `ImpersonazioneMiddleware`
  swaps `request.user` after auditlog's and the device middleware, so the audit log's
  actor stays the real user and `request.impersonatore` is set;
  `AccessoDatoSensibile` records `utente` (real) and `per_conto_di`. Blocked while it
  lasts (`middleware.BLOCCATE`): Django admin, allauth writes, devices, the calendar
  token, DEC-26 visibility, email choices, rights requests and full export, offline
  downloads; consents in `anagrafica.api.correggi`. The PWA saves nothing on the
  device and bypasses the offline queue (`sicurezza/impersonazione.ts`), hides "Esci"
  (it would wipe the capo's device) and shows "Torna a te". The person sees the list in
  their account (Dispositivi page); the Co.Ca. sees all of it (`/impersonazioni`).
- Looking at the app as someone else, view only (DEC-528; `impersonazione.models.Visione`): the
  capigruppo (`policy.puo_vedere_come`) choose a person, with or without an account, or a role
  with an example (`impersonazione.servizi.ruoli`). The middleware refuses every write but
  «Torna a te» (`CODICE_SOLO_VISIONE`) and swaps in the person's account, or for one without an
  account the stand-in `policy.EMAIL_VISIONE` (no password, never listed) carrying
  `persona_vista`, which `policy.persona_di` returns. No reason, not in the person's own list;
  the Co.Ca. reads `/visioni`. The PWA treats it as an impersonation (`solo_visione` in `/io`).
- Emails (DEC-276, DEC-277): every email goes through `impostazioni.posta.PostaQdC`. It
  drops what is addressed to a group (capi, genitori, ragazzi) switched off in the
  settings, counting it; the email type travels in the `X-QdC-Tipo` header set by
  `email.messaggio()`, and `posta.SEMPRE` lists what always goes (login, invitations,
  joining, waiting list). The SMTP server may come from the settings, with the password
  encrypted by `QDC_CHIAVE_SEGRETI` (`impostazioni.segreti`), or be a Gmail mailbox linked
  once with a Google login (`impostazioni.gmail`, DEC-278: the group's OAuth client, scope
  `gmail.send`, refresh token encrypted, sent through the Gmail API upload endpoint). A new email type that must
  always go is added to `SEMPRE`. Tests use locmem directly; `MAILERS_VERI` in
  `tests/test_impostazioni.py` exercises the real path. Emails to many wait in a queue
  (`impostazioni.coda`, DEC-311): blocks with a pause and a daily cap from the settings,
  sent by the `posta` service of `compose.prod.yml` (`manage.py invia_email_in_coda
  --continua`); what the person asks for (`posta.SUBITO`) goes at once. `QDC_EMAIL_IN_CODA`
  is off in development and in the tests.
- Meetings (DEC-310): not events for who uses the app (own page, never a fee), but each one
  is still an `Evento` of type RIUNIONE, so attendance, calendar and the offline copy are
  shared; `/eventi` leaves them out (`?riunioni=true` lists them), `/eventi` refuses to create
  or change one (`api_riunioni.py` does). A series (`RiunioneRicorrente`) has its circle
  (also the Consiglio degli Anziani), the linked unit, its `Localita` and the uniform, which a
  meeting may override (`Evento.uniforme`, None = as the series). Turns of patrols and
  sestiglie go round the unit's meetings (`eventi/turni.py`, DEC-312); turns of the group go round the
  units by week, month or quarter and show on the meetings of the unit that has them
  (`eventi/turni_gruppo.py`, `TurnoGruppo`, DEC-406). Two linked reparti show both reparti's
  patrols on each page (`organizzazione.api.reparti_insieme`, DEC-405); a patrol is archived only
  when empty, for good, and its animal never changes (`Squadriglia.archiviata_il`, DEC-403),
  but a patrol created without one gets it from its CSQ, correctable by the staff for a month
  (`Squadriglia.provvisoria`, `animale_scelto_il`, DEC-409). A draft of the future patrols
  (`organizzazione/riorganizzazione.py`, `BozzaSquadriglie`, DEC-410) is applied by hand from its
  first day and undone exactly from `chiusure`, like the passages.
  The reparto's flame (DEC-525) is `Unita.fiamma` (no history; one per reparto, on one of two
  linked reparti it is both's; `organizzazione.servizi.nomina_fiamma`, `policy.puo_nominare_fiamma`,
  cleared by `esci_dal_reparto`); the symbols by the names (fire, star, half star) only on the
  reparto's pages, from `servizi.simboli_reparto` in their answers and `SimboliSocio.vue` (DEC-526). Every list of a
  patrol's members goes CSQ, flame, the others by name, VCSQ (`servizi.ordina_in_squadriglia`,
  `riorganizzazione.membri_del_posto` with the draft's CSQ and VCSQ; DEC-527).
  Staff meetings (`Cerchia.STAFF`, DEC-401) join the staffs of units chosen freely, linked or not;
  only who is invited, the staffs of those units and the capigruppo see them (`policy.eventi_visibili`,
  `puo_leggere_verbale`). Co.Ca., staff and parents' meetings may be online or mixed with a link
  (`Evento.modalita`/`link`, copied from the series like the place; `servizi.puo_essere_online`,
  DEC-402), shown in the page, the iCal feed and the emails (`Evento.dove()`); the assembly never.
- Notice board drafts (DEC-545, `apps/bacheca`): `Avviso.stato` comes from `pubblicato_il` and
  `pubblica_il`; what is not out yet only the capi see (`policy.avvisi_visibili`). The `posta`
  service publishes the scheduled ones (`servizi.pubblica_pianificati`, called by
  `invia_email_in_coda`; it mounts the media for the photos in the emails): one that fails goes back
  to a draft, never tried twice. The text is HTML; its images are `ImmagineAvviso`, served only to who
  reads the notice, not `ImmagineEmail`, which is public. A notice for two linked units keeps the
  other one in `Avviso.altra_unita` (DEC-546). In an email template a placeholder with
  `html=True` puts formatted text in as it is: whoever sends it cleans it. The video is only a
  Google Drive link (`bacheca/video.py`), its player loaded on tap.
- Accounts (DEC-308, DEC-309, DEC-313): several invitations at once
  (`accounts.servizi.invita_molti`), a minor's personal link (`accounts/attivazione.py`: only
  the secret's fingerprint is kept; it ends in an ordinary invitation; its QR code is drawn on the
  device, DEC-518; under 14 only with the feature `autoiscrizione` on and `Persona.autoiscrizione_il`
  set by the unit staff or a capogruppo, checked again when the link is used, DEC-519), every account for the
  technical administrator (`accounts/gestione.py`, actions with a reason in `AzioneAccount`,
  blocked while impersonating). The link for a new password (DEC-535, `accounts/nuova_password.py`):
  by email from the unit staff, the capigruppo and the technical administrator, who alone may also
  get it to copy (reason, notice to the person); never in a log or in another answer. L/C and E/G may choose «Non ho un'email» on their link (DEC-530,
  `accounts/senza_email.py`): an internal address nobody receives (dropped by `impostazioni.posta`),
  login with the passkey or codice socio + password (`/accesso/codice` gives the address, allauth
  decides), a new link gives a new password, in R/S the app asks for an email
  (`/io/email-propria`, confirmed it replaces the internal one). A parent enters the Co.Ca. in two steps that can be undone
  (`iscrizioni.PassaggioInCoca`, DEC-307).
- Start screen (DEC-332): `frontend/scripts/avvio.ts` makes the iOS images at every build into the
  copy of `public/`, out of the precache; the same page is inside `#app` in `index.html`; a new
  iPhone size goes in `SCHERMI`. `QDC_NOME_AVVIO` is a build argument, like `QDC_LOGO`. So is
  `QDC_DURATA_AVVIO` (DEC-333): `pwa/avvio.ts` keeps that page on top in the installed app only.
- People chosen one by one (DEC-430, `Cerchia.SCELTI`): a meeting of level UNITA with no unit, its
  participants are the list itself; who created it and the capigruppo manage it
  (`policy.puo_gestire_selezionati`), only who is invited, the parents of the minors and they see
  it, never the medical forms. The email at creation is a choice (`avvisi.riunioni_nuove`,
  DEC-431). Events (not the patrol's mission) may be of people chosen too (DEC-531,
  `Evento.di_scelti`): no units, the cash chosen when created (`Evento.unita_cassa`, None = the
  group's; `policy.unita_cassa_sceglibili`, changed while `servizi.con_soldi` is false, read by
  `cassa.servizi`), the capi chosen are the only staff, medical forms of the ragazzi by who manages
  it and of the capi by the capigruppo only (`policy.schede_stampabili`). The ragazzi's ages in the next five years on the Soci page (DEC-532,
  `anagrafica/eta_future.py`, `GET /soci/eta-future`) are the year minus the year of birth, coloured
  by the branch ages in `Impostazioni.eta_massima_*`, not the units' waiting-list ages. `mio` tells one's own events from the others (`eventi.servizi.miei`, DEC-432); the end
  follows the start in the forms (`composables/useFineCheSegue.ts`, DEC-429).
- Minutes (DEC-322…DEC-331, `apps/verbali`): online only, never cached. Attachments go to the
  Drive in 8 MB pieces through the app (the proxies stop at 20 MB, the session address stays on
  the server) and come back as a stream: this is why gunicorn runs with threads (a sync worker
  is killed after 30 s of download) and answers carry `X-Accel-Buffering: no`. The parents'
  meetings and the assembly (DEC-325…DEC-327, `Cerchia.GENITORI`/`SOCI`) are one at a time, with
  a convocation (`verbali/convocazione.py`) that always goes; who is there is copied into the
  definitive minutes of the assembly and the Co.Ca. (five years, DEC-328).
- Features the group may switch off (DEC-421): `impostazioni/funzioni.py` lists them, off until a
  capogruppo or the technical administrator switches them on (`/impostazioni/funzioni/{chiave}`);
  off, their API answers 404, their emails and menu entry disappear, their data stay. A new one =
  an entry in `FUNZIONI` + `richiedi()` in each endpoint + its entry behind the profile's
  `funzioni`. The first is Babbo Natale segreto (`apps/babbonatale`, DEC-422); then the book of ceremonies
  and traditions (`apps/cerimonie`, DEC-437, built: entries, who writes, readers added by hand or
  by conditions, the register of who lived each, attachments, the texts offline, the totem
  ceremony moved there); the ScoutShop orders (`apps/scoutshop`, DEC-483…DEC-489: uniforms and lost badges, catalog read from the shop's site, requests, orders, fees; DEC-497…DEC-500: a unit's own requests without a fee, kits, the list for the order; DEC-534: several confirmed at once, one fee per person shared by its requests; DEC-543: the stocks, `deposito.py`, below; DEC-598: what the nightly reading leaves to a person, `sito.novita`, counted in the menu until applied or seen; `RichiestaShop.quota` a foreign key, recalculated by `servizi._ricalcola_quota`).
- Mailing lists as Google Groups (DEC-558, `apps/gruppi_google`): managed by the capigruppo and the
  technical administrator (`policy.puo_gestire_gruppi_google`); the app decides who is in, nobody is
  added by hand; details in `backend/CLAUDE.md`.
- The ScoutShop stocks (DEC-543, `scoutshop/deposito.py`, `api_deposito.py`): one of the group
  (`unita` None) and one per unit, linked units sharing theirs (`deposito_di`); the sum of
  `MovimentoScorta` by item and size, less what confirmed requests book. A request may be split in
  parts (`RichiestaShop.divisa_da`): the family sees one (`servizi.riunisci`,
  `stato_per_la_famiglia`, `api._famiglia_out`) and is never told of the stock, in the answers
  (`RichiestaOut`, not `RichiestaStaffOut`), emails or export, except «in deposito» for the
  group's own items. Every capo does everything in every stock (`policy.puo_usare_deposito_shop`).
- PayPal inside the app (DEC-533, DEC-537): `quote/paypal.py` is only the REST client,
  `quote/pagamenti_paypal.py` the rules. The money moves only at `cattura`, after checking
  under lock that the fees are still due; every request is saved first and carries the same
  `PayPal-Request-Id` when repeated. The family's page, PayPal's notification
  (`/api/v1/paypal/avvisi`, no login, signature checked by PayPal) and the cron
  (`ricontrolla_paypal`) may all reach the same payment: `applica` is safe to repeat. The
  sandbox only with `QDC_PAYPAL_PROVA` (development, test server), never on the real one.
  What the family adds is PayPal's exact fee or the group's rule of the link
  (`Gruppo.paypal_commissione_esatta`, `aggiunta_nell_app`, DEC-539). A payment given back
  whole from PayPal's site is recorded by itself, in part it is told to the treasurer
  (`_evento_rimborso`, DEC-538).
- Who gets into an account (DEC-575…DEC-578): a capo, or who has a role that is not the
  ragazzi's, is invited only by the capigruppo (`policy.solo_i_capigruppo_invitano`); the token of
  an invitation is only in its email; an invitation links an account already there without a person
  (`adapters.collega_invito`, when opened or at the next login). The CSQ's personal link never gives
  a new password. In the Django admin what gives powers is read only
  (`accounts.amministrazione.SolaLettura`: use it for any new model of that kind); the actions of
  `accounts/gestione.py` tell the capigruppo, and one of them appoints a capogruppo in an emergency.
  A revoked device or a new password (`User.save`) changes the calendar's address.
- Security corrections of 31/12/2026 (DEC-599…DEC-608): the capo's own yes to a camp is
  `eventi.ConfermaCapo` (`policy.puo_confermare_capo`), deleted when days or type change; changes to
  where the money goes or to the mail server are told by `impostazioni/avvisi_capigruppo.py`; the
  names of the health files on the Drive by `sanitaria/allegati.py`; the content policy of the pages is only
  reported for now (`frontend/docker/qdc-sicurezza.conf`, `/api/v1/csp`).
- Updates of the app (DEC-609…DEC-611): it updates itself only when nothing is open
  (`frontend/src/pwa/aggiornamentoAutomatico.ts`: at start before mounting, and on the unlock page;
  a Web Lock says to the other tabs that it is in use). Every request carries `X-QdC-Versione`;
  who sends none is an old version and `/sito` shows it the maintenance page; `VERSIONE_MINIMA` and the
  messages of `impostazioni/messaggi.py` are decided by the maintainer at each release.
- Device revocation, impersonation and idempotency work with the browser session only: allauth's
  "app" client and X-Session-Token are off until the store app (DEC-105) has the same checks.

## Private data

Everything ignored by git in this repository is private: never `git add -f` it, never commit it,
never upload or paste its content anywhere.
