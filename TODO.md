# TODO — manutenzione

Situazione delle [issue](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues) e delle
[segnalazioni di sicurezza](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/security/advisories)
su GitHub, aggiornata il 01/12/2026 (ultima versione: v1.69.0). Le cose ancora aperte del periodo di
sviluppo sono in [TODO_SVILUPPO.md](TODO_SVILUPPO.md).

## Aperte

| Issue                                                                    | Titolo                                                                          | Tipo          | Impatto | Difficoltà | Status |
| ------------------------------------------------------------------------ | ------------------------------------------------------------------------------- | ------------- | ------- | ---------- | ------ |

Nessuna segnalazione di sicurezza aperta.

### Desiderata valutati (senza issue: la apre il maintainer se decide di procedere)

Dal file dei desiderata del maintainer, valutati il 01/12/2026.

**D1 → [#128](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/128), DEC-454. «La mia tribù» più familiare: colore della branca, nome nascosto.** Fattibile, difficoltà
bassa. Chiarito con il maintainer (01/12):
- L'ordine resta quello di oggi: alfabetico sul nome di totem, il proprio in cima («il tuo»).
- Accanto ai totem di cui il socio (non il capo) sa di chi sono (DEC-416: i capi, sé stesso, la
  propria unità) un'impostazione del gruppo, cambiata dai capigruppo dove scrivono la descrizione
  della tribù: «niente / solo nome / nome e cognome», all'inizio **niente**. I capi vedono sempre
  nome e cognome.
- Ogni scheda, **su tutti i totem** (anche quelli anonimi per il socio: si capisce la branca, non
  la persona), ha lo **sfondo tenue della branca e il bordo del colore pieno** (L/C, E/G, R/S,
  Co.Ca.; due reparti hanno lo stesso colore).

**D2 → [#129](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/129), DEC-455. Modulo privacy con una scadenza.** Fattibile, difficoltà media. Chiarito con il maintainer
(01/12), modifica DEC-447:
- **Censito nell'anno = a posto:** chi l'ultima importazione porta attivo nell'anno associativo in
  corso ha la privacy a posto per quell'anno, anche senza gestione digitale (non sarebbe censito
  senza il modulo firmato). Il modulo nell'app serve a chi non è ancora censito: iscritti
  dall'app, nuovi capi e, nel nuovo anno, chi non è ancora rinnovato. Restano la gestione
  digitale, il segno a mano e il modulo verificato.
- **Scadenza:** una per anno associativo, fissata dai capigruppo; vale per chi a quella data deve
  ancora la privacy. Chi si iscrive dall'app dopo quella data ha la scadenza dell'iscrizione,
  fissata dal capo all'approvazione (come oggi).
- **Alla scadenza:** la data nell'avviso della Home; promemoria automatici via email una settimana
  prima e il giorno stesso a chi deve ancora la privacy (comando giornaliero, cron); dopo la data,
  nell'elenco dei capi chi è in ritardo è segnato «scaduta». Nessun blocco né sospensione.
- Da verificare nello sviluppo: che cosa diventa la colonna GESTIONE DIGITALE = False per un
  censito (oggi toglie il segno a mano e chiede il modulo) e l'anteprima dell'importazione.

**D3. Ordini di uniformi e distintivi dallo ScoutShop Campania.** Fattibile con riserve, difficoltà
alta (una funzione nuova a blocchi, come una fase).
- Catalogo (letto il 01/12): pagine pubbliche delle categorie «Uniforme Scout AGESCI» (3 pagine,
  18 prodotti l'una) e «Distintivi AGESCI» (almeno 10 pagine); per prodotto nome, prezzo, immagine
  e indirizzo; molte uniformi hanno varianti (taglie) con prezzi diversi, visibili solo nella
  pagina del prodotto; alcuni distintivi «Esaurito». Il sito sembra WordPress/WooCommerce ma non
  lo dichiara; la sua API pubblica non ha risposto (errore 520) e un secondo controllo automatico
  è stato fermato: l'importazione leggerebbe le pagine HTML, che si rompe se il sito cambia
  aspetto (va bene con un pulsante a mano, come chiesto, e un'anteprima prima di sostituire).
- Riserva: il sito dice «Tutti i diritti riservati». Proposta: copiare solo nome, prezzo, varianti
  e indirizzo, senza immagini né descrizioni (il link al prodotto le mostra); meglio ancora
  chiedere allo ScoutShop il permesso o un elenco prodotti (CSV).
- Flusso: catalogo aggiornato da un capo (Amministrazione); il genitore o il socio adulto ordina
  (prodotto, taglia, quantità); un capo conferma, anche cambiando i prezzi, e nasce una quota
  (nuova categoria «ordine»); «ordinato sullo ScoutShop»; mancanze o prezzi diversi: quota non
  pagata corretta, se pagata rimborso parziale (esiste già) o quota aggiuntiva; «arrivato, pronto
  per il ritiro» (avviso alla famiglia); «consegnato», concluso. In prima nota l'ordine allo
  ScoutShop è un'uscita del gruppo.
- Da decidere: quali capi gestiscono gli ordini (tesorieri? un incarico?), se più ordini si
  raccolgono in un «ordine cumulativo» con data, se il pagamento si chiede alla conferma o alla
  consegna, se i ragazzi minorenni ordinano tramite i genitori soltanto.

**D4 → [#132](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/132), DEC-458 (chiarito il 01/12). Riscontro rapido del censimento: privacy, quota di censimento, scheda medica.** Fattibile,
difficoltà media-alta (una pagina nuova e un cambio al modello della privacy). Valutato il
01/12/2026, da chiarire prima di aprire la issue.
- Cosa chiede: una tabella per il rinnovo annuale con, per ogni socio, la privacy (firmata o no),
  la quota di censimento (pagata o no) e la scheda medica (compilata o no; non vincolante per
  ora); interruttori modificabili in tabella e un salvataggio unico.
- Privacy in due modi: **gestione digitale** su BuonaStrada, con «completata» sì/no (i capi solo
  questa), e **gestione cartacea**, con il modulo firmato nell'app e il segno «Caricato su
  BuonaStrada». Gestione digitale completata = privacy a posto. Il capogruppo la segna a mano
  prima che arrivi l'export; quando l'export porta GESTIONE DIGITALE = True è completata da sola.
- Cosa c'è già: GESTIONE DIGITALE dall'export e il segno a mano «compilata su BuonaStrada»
  (DEC-447, oggi per staff dell'unità e capigruppo, solo finché l'export non lo dice), il modulo
  firmato e verificato, «censito nell'anno = a posto» (DEC-455), l'elenco «Privacy dei soci»;
  la quota di categoria CENSIMENTO (pagata o no per l'anno); la scheda medica nell'app
  (`InformazioniSanitarie`, con la data della firma su carta).
- Da chiarire: il nuovo stato «digitale in corso» e il segno «caricato su BuonaStrada» per il
  cartaceo cambiano DEC-447/DEC-455 (il segno a mano oggi vale «a posto»); chi usa la tabella
  (solo capigruppo o anche lo staff per la sua unità); «scheda medica compilata» = scheda presente
  nell'app, o firmata e verificata?; quota: solo quella di censimento dell'anno in corso; la
  tabella riguarda i soci attivi dell'anno o anche chi è «S» (non ancora rinnovato) nell'export.
- Dati di produzione (dal desiderata): tutti i soci sono ancora da completare, i capi hanno fatto
  la gestione digitale tranne uno in passaggio da un altro gruppo. Da segnare con la tabella,
  quando c'è (oppure prima, con il segno a mano esistente, se il maintainer vuole).

**D5. L'app e la policy AGESCI «Crescere protetti» 2026** — decisi dal maintainer il 01/12: punto 1 →
[#130](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/130) (DEC-456), punto 2 → [#131](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/131) (DEC-457); punti 3, 4 e 5 in attesa di cosa
decide l'associazione (il 3 forse in una futura versione di BuonaStrada); punto 6 no: è una scelta
educativa, già discussa in Co.Ca. e con i genitori. (tutela dei minori e degli adulti
vulnerabili; letta il 01/12/2026). La policy dice che gli adempimenti per attuarla arriveranno
dopo il Consiglio generale 2027: niente è obbligatorio oggi, ma alcune cose conviene prepararle.
Proposte, dalla più urgente; nessuna è decisa:
1. **Note e confidenze (urgente, difficoltà bassa).** Il capitolo 6 chiede che una confidenza su un
   sospetto abuso resti riservata: chi la raccoglie la fissa in appunti segreti e personali e la
   porta nei canali previsti (capi unità, capigruppo e AE, poi Zona e Regione,
   crescereprotetti@agesci.it), senza indagare. Nell'app una nota sul ragazzo (DEC-197) la leggono
   altri capi o il CSQ secondo le spunte, e il suo testo entra nel registro delle modifiche
   (auditlog, che l'amministratore tecnico vede dal pannello di amministrazione) e vi resta anche
   dopo averla cancellata. Proposta: un avviso nel modulo delle note e nel manuale («non scrivere qui
   confidenze o sospetti di abuso: segui la policy Crescere protetti») e il testo delle note fuori
   dal registro delle modifiche, come i verbali (DEC-329): resta chi l'ha scritta e quando.
2. **«A chi rivolgersi» (difficoltà bassa).** Capitoli 3 e 6: ragazzi, genitori e capi devono sapere a
   chi rivolgersi. Una pagina (o un riquadro nella Home e nel profilo) con il capo unità della
   propria unità, i capigruppo e l'AE di gruppo (presi dagli incarichi), un testo del gruppo per la
   Zona e l'indirizzo crescereprotetti@agesci.it; la policy in **Download** (DEC-341).
3. **Adempimenti annuali dei capi (difficoltà media, da fare dopo il CG 2027).** Capitolo 7 e
   allegati: ogni anno, prima delle attività, ogni capo sottoscrive la policy e rende
   l'autodichiarazione sull'assenza di condanne (telematica, verosimilmente su BuonaStrada). L'app
   potrebbe tenere per anno solo la data o un sì/no («policy sottoscritta», «autodichiarazione resa
   su BuonaStrada»), **mai il contenuto** (sono dati giudiziari, art. 10 GDPR), con un elenco per
   i capigruppo e un avviso quando un capo senza adempimenti è nello staff di un'unità o di un
   evento. Si aggancia al riscontro del censimento (D4).
4. **Formazione iniziale (difficoltà bassa, da valutare).** Capitolo 2: all'ingresso in Co.Ca., prima del
   servizio, i capigruppo danno un momento formativo su Patto associativo, policy e «Relazioni
   etiche, sane, di cura». Nel fascicolo del capo (DEC-206…DEC-208) si potrebbe segnare la data, e
   ricordarlo ai capigruppo per chi entra in Co.Ca. (anche col passaggio in Co.Ca., DEC-307).
5. **Assemblea di gruppo (difficoltà bassa, da valutare).** Capitolo 3: nell'assemblea annuale si
   indica che capi unità, capigruppo e AE sono i riferimenti per la tutela. Si può aggiungere un
   punto fisso alla convocazione o al verbale dell'assemblea (DEC-325…DEC-327, DEC-336), ma i testi
   sono quelli dei modelli AGESCI: da decidere se toccarli.
6. **Contatti diretti capo–minore (da discutere).** Il codice di condotta chiede di evitare segreti o
   dinamiche che isolino il ragazzo. L'app mostra ai capi il cellulare dei minori con i pulsanti
   WhatsApp/SMS (DEC-301): si potrebbe, per i minori, mettere in evidenza i genitori o avvisare
   di preferire i canali di gruppo. Scelta educativa del gruppo, non tecnica.
Già coerenti con la policy: i dati sanitari e le regole sul rapporto con il minore solo ai capi,
con il registro degli accessi (DEC-12, DEC-43, DEC-101, DEC-199); le deroghe di squadriglia
riservate (DEC-131…DEC-133); la protezione dei dati sul telefono (DEC-97).

**D6 → [#134](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/134), DEC-460. Pagina «Verbali»: i verbali divisi per riunione, con il filtro per anno.** Fattibile,
difficoltà bassa-media. Valutato e chiarito con il maintainer il 01/12/2026:
- Una pagina «Verbali» nel menu laterale per **chi legge almeno un verbale**: capi, ma anche
  ragazzi e genitori (squadriglia, riunioni dei genitori, assemblea); ognuno vede solo quelli che
  la policy di oggi gli fa leggere (`policy.puo_leggere_verbale`, DEC-323, DEC-401, DEC-430).
- **Divisi per tipo di riunione** (Co.Ca., staff, squadriglia, Alta Squadriglia, Consiglio Capi,
  Con.Ca.Vi., genitori, assemblea, persone scelte); per ogni riunione data, titolo, stato e link
  alla riunione, al PDF e ai verbali collegati (DEC-339).
- **Filtro per anno associativo** (1/10–30/9), all'inizio quello in corso.
- **Definitivi, bozze** (a chi oggi può leggerle: chi scrive, chi lo indica, i capi) **e, a chi
  deve scriverlo o indicarlo, le riunioni passate con il verbale ancora da fare** (non quelle
  segnate «non c'è verbale»).
- Cosa c'è già: oggi un verbale si raggiunge solo dalla pagina della sua riunione (`EventoView`);
  PDF e ZIP con gli allegati; i verbali mancanti dell'assemblea per i capigruppo (DEC-331).
- Come: un endpoint che elenca, per anno, i verbali leggibili e quelli mancanti di chi chiede;
  solo online, come i verbali (DEC-322). Nessun dato nuovo né cambio di policy.

**D7 → [#137](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/137), DEC-462. Spostare quote ed entrate in un'altra cassa, anche molte insieme.** Fattibile,
difficoltà media. Valutato e chiarito con il maintainer il 01/12/2026 (decisioni nella issue e nel
DEC). Cose da fare:
- Backend: `cassa.servizi.sposta(movimenti, cassa, motivo, utente, metodo=None)` in una transazione:
  controlli (tipo ENTRATA/USCITA, non storno né stornato, anno aperto, saldo iniziale della cassa di
  arrivo, nessuna `VerificaCassa` delle due casse con data ≥ quella del movimento), i movimenti dello
  stesso pagamento tutti insieme, `unita` = quella della cassa se contanti, scelta per banca e PayPal (proposta quella dell'evento, il gruppo per un evento di gruppo), anche cambiando solo l'unità nella stessa cassa; il motivo nel registro
  (auditlog con `additional_data` o un campo `motivo_spostamento`); il modo del `Pagamento` se
  indicato. `policy.puo_spostare_movimenti` (= `puo_gestire_quote`). `POST /movimenti/sposta`.
- `MetodoPagamento.CARTA` (migrazione), `cassa_per_pagamento`: carta → conto bancario; per un
  evento di livello gruppo i contanti nella cassa contanti senza unità, se c'è.
- Prima nota: il modo accanto al numero di ricevuta (dal pagamento collegato), il dettaglio della
  ricevuta a chi vede le quote (`policy.puo_vedere_pagamento`); caselle e «Sposta in…» con cassa,
  motivo e, per gli incassi delle quote, il modo.
- Test di ogni caso bloccato e dei ruoli; manuale (prima nota, pagamenti).
- Fatto il 01/12 (non ancora rilasciato): tutto quanto sopra, con il motivo in
  `Movimento.motivo_spostamento` (nel registro delle modifiche). Bloccato anche lo spostamento fuori
  dalla cassa di un movimento collegato a una riga dell'estratto conto (confermato dal
  maintainer il 01/12, nella DEC-462). Dettaglio della ricevuta da `GET /pagamenti/{id}`.
  Rilasciato nella v1.67.0. Poi (02/12, maintainer): le quote di un evento di gruppo pagate con
  bonifico, carta o PayPal entrano come del gruppo, non dell'unità del socio (v1.67.1).

**D8 → [#138](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/138), DEC-463. Quanto è di ogni unità nel conto comune, con un avviso se un'unità spende più del suo.**
Fattibile, difficoltà media. Valutato e chiarito con il maintainer il 02/12/2026:
- **I soldi di un'unità** = la sua parte del conto bancario e di PayPal (i movimenti con quell'unità)
  più la sua cassa contanti: un prelievo con la carta dell'unità (giroconto verso la sua cassa) non
  cambia il totale. Il **gruppo** ha la sua riga (movimenti senza unità e cassa contanti del gruppo).
- **Da dove parte:** quest'anno da zero, contano i movimenti nel conto e in PayPal dal **1° ottobre
  2026**; dal 2027/28 si riporta il saldo al 30 settembre (il calcolo prosegue: con l'anno chiuso i
  movimenti non cambiano più). La cassa contanti ha già il suo saldo.
- **Dove:** in Prima nota una scheda «Per unità», per ogni unità e per il gruppo: parte del conto,
  di PayPal, cassa e totale; il tesoriere e il capo unità vedono la propria anche sopra i movimenti
  della loro cassa. Due unità collegate con la cassa unita (DEC-288) sono **una riga**.
- **Avviso, mai un blocco:** registrando un'uscita (anche un rimborso o una riga dell'estratto
  conto) che porta l'unità sotto zero, l'app lo dice e registra lo stesso; in tabella l'unità sotto
  zero è in rosso. Nessuna email.
- **Chi vede:** la Co.Ca. tutta la tabella; il tesoriere rover o scolta solo la riga della sua unità
  (non il saldo del conto né le altre, DEC-151).
- Come: un calcolo in `cassa.servizi` (somme di `effetto` per unità dal 1/10/2026 nelle casse del
  gruppo, giroconti compresi con il loro segno, più il saldo della cassa contanti), un endpoint
  `/cassa/per-unita`, il saldo dopo il movimento nella risposta di chi registra; nessun dato nuovo.
- Chiarito poi (02/12): quello che c'era nel conto e in PayPal prima del 1/10/2026, saldo iniziale
  compreso, è del gruppo; la somma delle righe = saldo di tutte le casse; il tesoriere di gruppo e i
  capigruppo **assegnano** una parte del conto a un'unità o la riportano al gruppo
  (`AssegnazioneConto`, nessun soldo si muove). Fatto il 02/12 (`/soldi-per-unita`,
  `/assegnazioni-conto`), provato nel browser.

**D9 → [#139](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/139), DEC-464. Pagamento segnalato su quote già pagate: collegarlo al pagamento già registrato.**
Fattibile, difficoltà bassa-media. Richiesta e valutata con il maintainer il 02/12/2026. Caso reale: un
capo registra a mano il pagamento appena vede la ricevuta e la famiglia lo segnala dopo; oggi la
conferma è bloccata e il rifiuto manda «Le quote restano da pagare», falso.
- **Collega** alle ricevute già registrate: l'app elenca quelle che hanno pagato le quote segnalate
  e la collega a **tutte** (il `OneToOneField` `SegnalazionePagamento.pagamento` diventa una
  relazione a più pagamenti); segnalazione confermata, ricevuta della famiglia tolta.
- **Nessuna email** alla famiglia.
- **In parte pagate:** «Conferma il resto» (come oggi) oppure «Collega».
- **Modo diverso:** l'app propone di correggerlo come «Sposta in…» (stessi blocchi); da PayPal a
  bonifico/contanti storna «Quota PayPal» e «Trattenuta PayPal»; verso PayPal aggiunge «Quota
  PayPal» e, con l'accreditato, «Trattenuta PayPal» (`segnalazioni.movimenti_paypal`).
- **Chi:** chi oggi conferma le segnalazioni.
- Intanto: rifiutare con un motivo che dica che il pagamento è già registrato (ricevuta n. …).
- Deciso poi (02/12): nel modulo «Registra un pagamento» una quota con un pagamento segnalato in
  attesa è segnata «in verifica», con un avviso e il link; si registra lo stesso.
- Fatto il 02/12: `segnalazioni.collega`, `ricevute_registrate`, `POST /segnalazioni/{id}/collega`,
  `SegnalazionePagamento.pagamenti` (migrazione 0011), la pagina «Pagamenti da verificare»
  («Collega», «Conferma il resto», «Correggi il modo») e il segno nel modulo del capo.

### Da verificare sul server (senza issue)

Tempi della build con `scripts/aggiorna.sh`, misurati sui registri degli aggiornamenti alla 1.61.0 e
alla 1.61.1 (01/12, uguali): la costruzione dura ~3,5 minuti, quasi tutti nell'immagine `app`:
`npm ci` ~105 s (rifatto a ogni release perché in `package.json`/`package-lock.json` cambia il numero
di versione, le librerie no), `vue-tsc` dentro `npm run build` ~76 s (solo controllo, già fatto da CI
e quality gate), `vite build` + immagini di avvio + PWA ~11 s; `web` e `posta` in parallelo ~40 s
(24 s ciascuna per salvare l'immagine, che è la stessa). Fatti il 01/12, nella v1.61.2: l'aggiornamento dalla pagina alla 1.61.2 è durato ~2 minuti in tutto
(prima ~5), `npm ci` già in cache, `vite build` 41 s, `web` e `posta` su `qdc-backend`, immagini vecchie
tolte (3). (Prima della release provati sul server: con solo il numero di versione cambiato
l'immagine `app` si costruisce in 44 s invece di ~200, `npm ci` dalla cache, `vite build` 38 s), scelti
dal maintainer:
1. `npm ci` solo quando cambiano le librerie: nel Dockerfile del frontend azzerare la versione di
   `package.json` e `package-lock.json` prima di copiarli nello strato di `npm ci`, più una cache di
   npm (`--mount=type=cache,target=/root/.npm`) per quando cambiano (~100 s in meno);
2. niente `vue-tsc` nell'immagine, solo `vite build` (~75 s in meno);
3. una sola immagine per `web` e `posta` (stesso Dockerfile, cambia il comando): ~20 s e
   un'immagine in meno.
Dimensioni (01/12): `app` 115 MB (nginx 52 MB + 9,5 MB di app); `web`/`posta` 529 MB: python slim
~170 MB, venv 255 MB (Django 51, fontTools 35 e lxml 13 per pikepdf/PDF/A, cryptography 16,
allauth 16, Pillow 21, psycopg 20, reportlab 9, aiohttp 9 per pywebpush), bytecode compilato 49 MB
(serve all'avvio: il venv non è scrivibile da `qdc`). Da guadagnare poco: le traduzioni di Django e
delle librerie, tutte le lingue, ~13 MB (tenere solo it ed en); il resto serve.

Primo aggiornamento con lo script della v1.43.0 ([#93](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/93), riaperta): «Immagini della versione precedente tolte: 0»,
invece delle tre attese (backend, email, app). Da capire con `docker compose ps -q`,
`docker inspect --format '{{.Config.Image}} {{.Image}}' $(docker compose ps -q)` e
`docker images --filter dangling=true` sul server.

### Da fare su Read the Docs (senza issue)

Avviso «GitHub build status report failed» sui tre progetti: Read the Docs compila e pubblica,
ma non riesce a scrivere l'esito sui commit. Soluzione: passare dal webhook all'app GitHub di Read
the Docs (la migrazione automatica è solo per i clienti Business), un progetto alla volta:

0. Read the Docs → profilo → Impostazioni → Servizi connessi: collegare GitHub con la GitHub App e
   installarla sull'organizzazione AGESCI-Avellino-1 (serve un proprietario dell'organizzazione).
1. In ciascun progetto (`avellino1-qdc`, `qdc-installazione`, `qdc-manuale`): Impostazioni →
   Integrazioni → eliminare «Webhook per GitHub».
2. Su GitHub, repository → Settings → Webhooks: eliminare i webhook che cominciano con
   `https://app.readthedocs.org/api/v2/webhook/`.
3. In ciascun progetto: Impostazioni → repository collegato → scegliere
   `AGESCI-Avellino-1/quaderno-di-caccia` dall'elenco dell'app; il percorso del
   `.readthedocs.yaml` nelle impostazioni avanzate resta.
4. Verifica: una compilazione, il segno ✓ di Read the Docs sul commit, l'avviso che non torna.

Fonte: <https://docs.readthedocs.com/platform/stable/reference/git-integration.html>

### Visti e non toccati (senza issue)

Le altre pagine pubbliche (Progetto Educativo, calendario, codice fiscale) consumano lo stesso contatore per indirizzo della
lista d'attesa (20 iscrizioni l'ora): su una rete condivisa potrebbero farla rifiutare.

La lista d'attesa dice «non secondo l'ordine di arrivo», il modello dei criteri (`documenti/criteri.py`) considera la data della
richiesta per ultima: da tenere coerenti se si cambia uno dei due.

## Chiuse

| Issue                                                                    | Titolo                                                                                         | Release                                                                                 |
| ------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- |
| [#139](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/139) | Pagamento segnalato su quote già pagate: collegarlo al pagamento già registrato (DEC-464) | [v1.69.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.69.0) |
| [#138](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/138) | Prima nota: quanto è di ogni unità nel conto comune, con un avviso (DEC-463) | [v1.68.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.68.0) |
| [#137](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/137) | Prima nota: spostare movimenti nella cassa giusta, anche molti insieme; modo del pagamento in vista (DEC-462) | [v1.69.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.69.0) |
| [#136](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/136) | Eventi: quote di persone non in anagrafica, registrate dopo l'evento (DEC-461) | [v1.66.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.66.0) |
| [#135](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/135) | Verbale dell'assemblea: presidente e segretari nascosti sotto «Rendi definitivo» | [v1.65.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.65.0) |
| [#134](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/134) | Pagina «Verbali»: divisi per tipo di riunione, filtro per anno (DEC-460) | [v1.65.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.65.0) |
| [#133](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/133) | Pagamento PayPal registrato a mano: quota PayPal e trattenuta (DEC-459) | [v1.64.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.64.0) |
| [#132](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/132) | Censimento: tabella di riscontro e delegato censimenti (DEC-458) | [v1.64.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.64.0) |
| [#131](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/131) | «A chi rivolgersi»: i riferimenti per la tutela (DEC-457) | [v1.63.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.63.0) |
| [#130](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/130) | Note sui ragazzi: niente confidenze, testo fuori dal registro delle modifiche (DEC-456) | [v1.63.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.63.0) |
| [#129](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/129) | Privacy: censiti nell'anno a posto, scadenza dell'anno con promemoria (DEC-455) | [v1.62.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.62.1) |
| [#128](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/128) | La mia tribù: colore della branca, nome di chi ha il totem a scelta del gruppo (DEC-454) | [v1.62.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.62.0) |
| [#123](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/123) | Genitori: account attivato o invito ricevuto, nell'elenco dei capi (DEC-450) | [v1.60.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.60.0) |
| [#112](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/112) | La mia tribù: immagini dei totem intere anche con poca rete, tenute sul dispositivo (DEC-453) | [v1.61.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.61.1) |
| [#126](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/126) | Eventi: capi presenti e tabella dei partecipanti con soci e capi (DEC-452) | [v1.61.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.61.0) |
| [#125](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/125) | Inviti ai genitori: chi è escluso e perché (DEC-451) | [v1.61.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.61.0) |
| [#119](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/119) | Aggiornare il server dall'amministrazione, solo dal browser (DEC-446); riavvio senza sudo nella 1.60.2 | [v1.61.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.61.0) |
| [#122](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/122) | Genitori di chi è uscito: inattivi da soli, fuori dall'elenco (DEC-449) | [v1.59.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.59.0) |
| [#121](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/121) | Genitori: inviti solo a chi ha figli attivi; nome dei figli accanto al genitore (DEC-448) | [v1.58.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.58.0) |
| [#120](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/120) | Modulo privacy per maggiorenni e minorenni: precompilato, firmato e caricato; gestione digitale da BuonaStrada (DEC-447) | [v1.57.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.57.0) |
| [#118](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/118) | PDF delle cerimonie: numero di pagina (Pagina x di y; DEC-445) | [v1.56.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.56.0) |
| [#117](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/117) | Quota di un evento provvisoria (non ancora pagabile) o tolta finché nessuno ha pagato (DEC-444) | [v1.55.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.55.0) |
| [#116](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/116) | Codice socio vero scritto a mano, prima che arrivi da BuonaStrada (DEC-443) | [v1.55.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.55.0) |
| [#114](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/114) | Editor di testo: stili predefiniti (titoli, paragrafo in risalto, citazione, nota, linea, barrato; DEC-441); il testo lungo scorre nella casella | [v1.56.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.56.0) |
| [#113](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/113) | Alta Squadriglia con un nome, da chiudere e ricreare (DEC-440); anticamera: «in anticamera dal» invece di «dal» | [v1.54.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.54.0) |
| [#115](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/115) | Quote di un evento: segnare pagate più quote insieme; ricevuta firmata dai capigruppo, in PDF/A (DEC-442) | [v1.54.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.54.0) |
| [#111](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/111) | Libro delle cerimonie: voci di più unità, dell'Alta Squadriglia, del Consiglio capi o di altre strutture; chi è nella tribù o ha «Modifica totem» acceso ha vissuto la cerimonia del totem (DEC-438); Alta Squadriglia con l'anticamera (DEC-439) | [v1.53.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.53.0) |
| [#110](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/110) | Libro delle cerimonie e tradizioni (DEC-437) | [v1.51.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.51.0) |
| [#106](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/106) | Partecipanti selezionati: filtro per unità (DEC-434) | [v1.49.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.49.0) |
| [#105](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/105) | Pagina di un evento: il link per un altro recapito esce dal riquadro | [v1.48.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.48.1) |
| [#103](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/103) | Tema 3.0.0a5 e Bootstrap 6.0.0-alpha.2 | [v1.48.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.48.0) |
| [#86](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/86) | Compleanni: notifica del giorno e «Prossimi compleanni» (DEC-417); auguri al festeggiato (DEC-435) | [v1.50.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.50.0) |
| [#93](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/93) | Aggiornamento: build prima della manutenzione, pulizia delle immagini (DEC-425) | [v1.44.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.44.0) |
| [#109](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/109) | Babbo Natale nell'admin per l'amministratore tecnico; admin non nell'app installata (DEC-436) | [v1.50.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.50.0) |
| [#104](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/104) | Riunioni di staff: le serie visibili a tutti i capi | [v1.47.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.47.1) |
| [#102](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/102) | Avviso nei browser troppo vecchi (DEC-433)                                                     | [v1.47.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.47.0) |
| [#101](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/101) | Calendario: distinguere gli eventi a cui si partecipa dagli altri (DEC-432)                    | [v1.46.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.46.0) |
| [#100](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/100) | Riunioni: nuovo tipo «Partecipanti selezionati» (DEC-430, DEC-431)                             | [v1.46.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.46.0) |
| [#99](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/99) | Riunioni ed eventi: la fine proposta dev'essere dopo l'inizio (DEC-429)                        | [v1.46.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.46.0) |
| [#98](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/98) | Eventi: quota diversa o nessuna per i capi (DEC-428)                                           | [v1.45.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.45.0) |
| [#97](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/97) | Soci: ordinare per nome, cognome o codice socio (DEC-427)                                      | [v1.44.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.44.0) |
| [#96](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/96) | Pagine lunghe divise in gruppi che si aprono e si chiudono (DEC-426)                           | [v1.44.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.44.0) |
| [#95](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/95) | Menu a tendina che escono dal riquadro sul telefono                                            | [v1.43.2](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.43.2) |
| [#94](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/94) | Aggiornamento dell'app: due avvisi insieme (DEC-424)                                           | [v1.42.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.42.1) |
| [#92](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/92) | Modelli delle email raggruppati per funzionalità (DEC-423)                                     | [v1.42.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.42.0) |
| [#91](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/91) | Babbo Natale segreto, funzione che si può spegnere (DEC-421, DEC-422)                          | [v1.42.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.42.0) |
| [#90](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/90) | Soci: far uscire dall'app chi ha lasciato il gruppo (DEC-420)                                  | [v1.40.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.40.0) |
| [#89](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/89) | Soci: tornando indietro si perde il filtro dell'unità                                          | [v1.40.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.40.0) |
| [#88](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/88) | Reparto: vice equiparato al capo squadriglia (DEC-419)                                         | [v1.40.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.40.0) |
| [#87](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/87) | Nome di totem: ognuno si imposta il proprio (DEC-418)                                          | [v1.38.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.38.0) |
| [#85](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/85) | Nome di totem dei soci e pagina «La mia tribù» (DEC-416)                                       | [v1.36.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.36.0) |
| [#83](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/83) | Lista d'attesa: collegamento a «Invita nel gruppo» per i capi                                  | [v1.35.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.35.0) |
| [#80](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/80) | Invitati di riunioni ed eventi futuri sempre allineati ai membri (DEC-414)                     | [v1.34.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.34.1) |
| [#79](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/79) | Eliminare una riunione, non solo annullarla (DEC-413)                                          | [v1.33.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.33.0) |
| [#78](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/78) | Calendario: ordine del giorno nel calendario del telefono, «+» per creare dal giorno (DEC-412) | [v1.32.2](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.32.2) |
| [#77](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/77) | Bozza delle squadriglie in PDF da condividere; chi passa in R/S (DEC-411)                      | [v1.31.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.31.0) |
| [#76](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/76) | Informazioni: versione di iOS sbagliata da iOS 26 in poi                                       | [v1.30.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.30.0) |
| [#75](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/75) | Riorganizzazione delle squadriglie in bozza, applicata a mano dallo staff (DEC-410)            | [v1.30.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.30.0) |
| [#74](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/74) | Notifica: dopo lo sblocco si torna all'ultima pagina, non a quella della notifica              | [v1.30.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.30.0) |
| [#73](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/73) | Squadriglia creata senza animale, lo sceglie il capo squadriglia (DEC-409)                     | [v1.30.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.30.0) |
| [#72](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/72) | Unità sempre con tipo, nome e codice (DEC-408)                                                 | [v1.29.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.29.1) |
| [#71](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/71) | Unità collegate in una pagina sola, turni del gruppo (DEC-405, DEC-406)                        | [v1.29.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.29.0) |
| [#70](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/70) | Dalla progressione all'unità; «Indietro» nelle pagine di dettaglio (DEC-404)                   | [v1.29.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.29.0) |
| [#69](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/69) | Squadriglie e unità: correzioni (raggruppa #68, #70, #71)                                      | [v1.29.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.29.0) |
| [#68](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/68) | Squadriglie archiviate solo se vuote; storia per i ragazzi (DEC-403, DEC-407)                  | [v1.29.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.29.0) |
| [#65](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/65) | Riunioni: di staff e di staff congiunti, online o miste (DEC-401, DEC-402)                     | [v1.28.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.28.0) |
| [#64](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/64) | Eventi: «Campo · · Località» per gli eventi su BuonaCaccia                                     | [v1.27.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.27.1) |
| [#63](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/63) | Capo con codice provvisorio abilitato come censito                                             | [v1.27.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.27.0) |
| [#62](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/62) | Formazione capi: livello 1 con il codice socio provvisorio                                     | [v1.27.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.27.0) |
| [#61](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/61) | BuonaCaccia: tipi di evento e vincoli di iscrizione                                            | [v1.27.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.27.0) |
| [#60](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/60) | Ricerca mentre si scrive: eventi su BuonaCaccia e altri campi                                  | [v1.26.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.26.0) |
| [#59](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/59) | BuonaCaccia: registrare più iscrizioni insieme (DEC-396)                                       | [v1.25.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.25.0) |
| [#58](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/58) | Scelta di una persona: campo con ricerca (DEC-395)                                             | [v1.25.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.25.0) |
| [#57](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/57) | BuonaCaccia: senza quota non serve segnare il pagamento (DEC-394)                              | [v1.24.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.24.0) |
| [#56](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/56) | Testi: socio, Ragazzo/a e ragazzi/e al posto di ragazzo (DEC-393)                              | [v1.24.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.24.0) |
| [#55](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/55) | BuonaCaccia: la data reale dei passi di un'iscrizione (DEC-392)                                | [v1.24.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.24.0) |
| [#54](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/54) | BuonaCaccia: orario facoltativo e modifica dell'evento (DEC-391)                               | [v1.24.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.24.0) |
| [#53](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/53) | BuonaCaccia: «Scaduta, manca la scheda» senza scheda                                           | [v1.24.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.24.0) |
| [#52](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/52) | Eventi: pulsante Nuovo evento su BuonaCaccia (DEC-390)                                         | [v1.24.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.24.0) |
| [#51](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/51) | Eventi su BuonaCaccia: link allo stato e link all'evento (DEC-389)                             | [v1.24.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.24.0) |
| [#50](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/50) | Passkey: su iPhone non si crea se ne esiste già una sincronizzata (DEC-388)                    | [v1.23.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.23.0) |
| [#49](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/49) | Pagina Informazioni, con i dati tecnici da copiare (DEC-387)                                   | [v1.23.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.23.0) |
| [#48](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/48) | Avvisi esistenti solo a chi può agire (DEC-385)                                                | [v1.22.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.22.0) |
| [#47](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/47) | Organigramma: incarichi di unità e capi in più unità (DEC-384)                                 | [v1.22.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.22.0) |
| [#46](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/46) | Menu: pagine dei gruppi e nuova disposizione delle voci (DEC-382, DEC-383)                     | [v1.22.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.22.0) |
| [#45](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/45) | Progressione delle altre unità in sola lettura per i capi (DEC-381)                            | [v1.22.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.22.0) |
| [#44](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/44) | Versione sul server nel piè di pagina e pulsante Aggiorna (DEC-380)                            | [v1.22.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.22.0) |
| [#43](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/43) | Spese da rimborsare: voce, contatore e notifica (DEC-379, DEC-386)                             | [v1.22.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.22.0) |
| [#42](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/42) | Unità in ordine di branca, ovunque compaiono (DEC-378)                                         | [v1.22.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.22.0) |
| [#35](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/35) | Manuale d'uso online non personalizzato (DEC-371)                                              | [v1.20.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.20.0) |
| [#39](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/39) | Notifiche: invio di prova, amministratori tecnici (DEC-377)                                    | [v1.21.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.21.0) |
| [#38](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/38) | Verbali: nome del file PDF con titolo e data (DEC-376)                                         | [v1.20.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.20.1) |
| [#37](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/37) | App installata su macOS: i file non si scaricano (DEC-375)                                     | [v1.20.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.20.0) |
| [#36](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/36) | Verbali: segnaposto e anteprima (DEC-372…DEC-374)                                              | [v1.20.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.20.0) |
| [#34](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/34) | Barra fuori schermo su iPhone e foto che resta (DEC-370)                                       | [v1.19.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.19.1) |
| [#33](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/33) | Guida di installazione: i menu di Google Cloud sono cambiati                                   | [v1.19.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.19.1) |
| [#32](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/32) | Versione dell'app nel piè di pagina (DEC-369)                                                  | [v1.19.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.19.0) |
| [#30](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/30) | Assemblea: il punto Regolamento parte non spuntato (DEC-368)                                   | [v1.18.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.18.1) |
| [#29](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/29) | Località: nome facoltativo e numero civico (DEC-366, DEC-367)                                  | [v1.18.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.18.0) |
| [#28](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/28) | Azienda nel file dei contatti (DEC-361)                                                        | [v1.17.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.17.0) |
| [#27](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/27) | Ricerca degli indirizzi per le località (DEC-360)                                              | [v1.17.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.17.0) |
| [#26](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/26) | Ordine del giorno in riunione (DEC-362…DEC-365)                                                | [v1.17.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.17.0) |
| [#25](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/25) | Criteri di ammissione dell'anno                                                                | [v1.16.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.16.0) |
| [#23](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/23) | Scheda incarichi                                                                               | [v1.15.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.15.0) |
| [#22](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/22) | Animali di squadriglia                                                                         | [v1.15.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.15.0) |
| [#21](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/21) | Notifiche push sull'app installata                                                             | [v1.14.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.14.0) |
| [#20](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/20) | Modelli di convocazione e verbali del gruppo su carta intestata                                | [v1.14.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.14.0) |
| [#19](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/19) | Download: documenti del gruppo scaricabili in app                                              | [v1.14.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.14.0) |
| [#18](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/18) | Progetto Educativo di Gruppo (PEG): caricamento e storico delle versioni                       | [v1.14.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.14.0) |
| [#17](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/17) | Progetto del capo: inserimento e consultazione da parte della Co.Ca.                           | [v1.14.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.14.0) |
| [#16](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/16) | Calendario: voce «Tutti i miei eventi» come selezione predefinita                              | [v1.14.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.14.0) |
| [#15](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/15) | Schermata di avvio: durata minima configurabile (DEC-333)                                      | [v1.13.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.13.1) |
| [#14](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/14) | Schermata di avvio                                                                             | [v1.13.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.13.0) |
| [#13](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/13) | Verbali                                                                                        | [v1.13.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.13.0) |
| [#12](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/12) | Errore in pdf PWA                                                                              | [v1.12.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.12.1) |

## Non fatte

| Issue                                                                    | Titolo                         | Motivo                                                                                           |
| ------------------------------------------------------------------------ | ------------------------------ | ------------------------------------------------------------------------------------------------ |
| [#40](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/40) | Tutte le email arrivano doppie | Non era un problema dell'app: due indirizzi, con un inoltro verso la stessa casella              |
| [#41](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/41) | Le notifiche push non arrivano | Non era un problema: le notifiche arrivano                                                       |
| [#31](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/31) | Gestione casse                 | Già possibile: cassa comune di due unità collegate (DEC-288); banca e PayPal sono già del gruppo |

## Come si usa

Questo file si aggiorna su richiesta, leggendo la situazione su GitHub. Una richiesta nata fuori da
GitHub diventa prima una issue.

**Impatto** è il rischio di fare danni al codice esistente implementando la soluzione: quanto può
rompersi quello che oggi funziona.
**Difficoltà** è quanto è lungo e complicato realizzare la soluzione, a prescindere da quel rischio.
Le due cose sono indipendenti: spostare una decina di voci di menu può essere facile e toccare poco;
cambiare una riga in un punto da cui dipende tutta l'app è facile, ma ha un impatto alto.
**Impatto** e **Difficoltà** valgono Basso/Bassa, Medio/Media oppure Alto/Alta.

| Status | Significato                                                                          |
| ------ | ------------------------------------------------------------------------------------ |
| vuoto  | Appena scaricata da GitHub                                                           |
| VAL    | Valutate complessità, fattibilità e cose da fare; implementazione non ancora avviata |
| WIP    | Da sviluppare, ci stiamo lavorando                                                   |
| VER    | Sviluppo completato, in attesa dell'ok del maintainer                                |
| CLSD   | Chiusa con la soluzione: passa alla tabella «Chiuse», con la release                 |
| NO     | Non fattibile o si decide di non procedere: passa alla tabella «Non fatte»           |

- **Analisi:** ogni decisione presa su una issue va nei documenti di analisi, con il suo codice.
- **Chiusura con soluzione:** dopo lo sviluppo la issue passa a VER e si pubblica subito la release;
  la issue resta VER e aperta su GitHub. Quando il maintainer ha aggiornato la produzione, sulla
  issue si scrive come verificarla. Quando il maintainer conferma che funziona, passa a CLSD e si
  chiude su GitHub indicando la release nel commento di chiusura.
- **Non si procede:** la issue passa a NO e si chiude su GitHub.
- **Segnalazioni di sicurezza non ancora pubbliche:** questo file è pubblico, quindi finché la
  segnalazione non è pubblicata si scrive solo il suo codice GHSA, senza titolo né valutazioni. I
  dettagli delle segnalazioni attive stanno in `TODO_security.md`, che resta sul computer del
  maintainer e non va su GitHub.
