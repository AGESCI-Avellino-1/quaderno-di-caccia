# TODO — manutenzione

Situazione delle [issue](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues) e delle
[segnalazioni di sicurezza](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/security/advisories)
su GitHub, aggiornata il 03/12/2026 (ultima versione: v2.5.0). Le cose ancora aperte del periodo di
sviluppo sono in [TODO_SVILUPPO.md](TODO_SVILUPPO.md).

## Da fare

### Issue aperte

| Issue                                                                      | Titolo                                                                               | Tipo       | Impatto | Difficoltà | Status |
| -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ | ---------- | ------- | ---------- | ------ |
| [#155](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/155) | ScoutShop: voci generiche (camicia, pantalone…) e ricerca degli articoli (D18)       | Funzione   | Medio   | Media      | VER    |
| [#160](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/160) | ScoutShop: duplicare un kit (D24)                                                    | Funzione   | Basso   | Bassa      | VAL    |
| [#159](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/159) | ScoutShop: categorie del sito scelte dal gruppo (D23)                                | Funzione   | Basso   | Bassa      | VER    |
| [#158](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/158) | ScoutShop: righe di solo testo nei kit e nelle voci generiche (D22)                  | Funzione   | Basso   | Bassa      | VER    |
| [#157](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/157) | ScoutShop: la categoria Abbigliamento nel catalogo (D21)                             | Funzione   | Basso   | Bassa      | VER    |
| [#156](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/156) | ScoutShop: articoli del gruppo comprati in blocco e scorta (D19)                     | Funzione   | Medio   | Media      | VER    |
| [#154](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/154) | ScoutShop chiuso per aggiornamento (D17)                                             | Funzione   | Medio   | Bassa      | VER    |
| [#153](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/153) | ScoutShop: articolo esaurito allo shop, annullare o aspettare (D16)                  | Funzione   | Medio   | Media      | VER    |
| [#152](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/152) | ScoutShop: catalogo aggiornato da solo ogni notte (D15)                              | Funzione   | Medio   | Bassa      | VER    |
| [#151](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/151) | Persone: il codice socio dopo i nomi dei figli, non dopo il badge dell'account (D14) | Correzione | Basso   | Bassa      | VER    |
| [#150](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/150) | Estratto conto: formato configurabile per le altre banche e IA facoltativa (D12)     | Funzione   | Medio   | Alta       | VER    |
| [#148](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/148) | ScoutShop: richieste a nome dell'unità, kit ed elenco per l'ordine (D13)             | Funzione   | Medio   | Media      | VER    |

Nessuna segnalazione di sicurezza aperta.

### Desiderata da implementare

Dal file dei desiderata del maintainer (nota «Desiderata» in Apple Note). Un desiderata diventa una
issue quando il maintainer decide di procedere; realizzato, passa a «Desiderata realizzati».

| Desiderata | Cosa                                                                                                                                                                                                                                       | Stato                                                                                                                                                       | Difficoltà |
| ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------- |
| D5.3       | Crescere protetti: adempimenti annuali dei capi (policy sottoscritta, autodichiarazione)                                                                                                                                                   | In attesa del Consiglio generale 2027 (forse su BuonaStrada)                                                                                                | Media      |
| D5.4       | Crescere protetti: formazione iniziale di chi entra in Co.Ca.                                                                                                                                                                              | Da valutare, in attesa dell'associazione                                                                                                                    | Bassa      |
| D5.5       | Crescere protetti: punto fisso sulla tutela nell'assemblea di gruppo                                                                                                                                                                       | Da valutare, in attesa dell'associazione                                                                                                                    | Bassa      |
| D12        | Movimenti da PayPal, POS Nexi e altre banche (formato configurabile, IA facoltativa)                                                                                                                                                       | Issue [#150](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/150) per il formato configurabile e l'IA; PayPal e Nexi fatti con #145 (v2.0.0) | Media      |
| D13        | ScoutShop: ordini a nome dell'unità, kit (per esempio del nuovo censito), elenco per l'ordine                                                                                                                                              | Issue [#148](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/148); sviluppata il 03/12 (DEC-497…DEC-500), in verifica                        | Media      |
| D14        | Persone: il codice socio di un genitore che è anche capo dopo i nomi dei figli, separato da « - », non dopo il badge dell'account (allineamento)                                                                                           | Issue [#151](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/151); niente da decidere                                                        | Bassa      |
| D15        | ScoutShop: catalogo aggiornato da solo ogni notte (prezzi e disponibilità), email ai capigruppo per gli articoli nuovi                                                                                                                     | Issue [#152](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/152); valutato il 03/12, tutto deciso (dettagli sotto)                          | Media      |
| D16        | ScoutShop: articolo esaurito allo shop, la famiglia annulla (con rimborso) o aspetta; avviso alle famiglie; integrazione se il prezzo cambia molto                                                                                         | Issue [#153](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/153); valutato il 03/12, tutto deciso (dettagli sotto)                          | Media      |
| D17        | ScoutShop chiuso per manutenzione: chi lo gestisce lo usa, gli altri vedono un messaggio                                                                                                                                                   | Issue [#154](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/154); valutato il 03/12 (DEC-504), in sviluppo                                  | Bassa      |
| D18        | ScoutShop: voci generiche nel kit (camicia, pantalone… con le versioni uomo/donna/junior) e ricerca al posto delle tendine lunghe                                                                                                          | Issue [#155](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/155); sviluppata il 03/12 (DEC-505), in verifica                                | Media      |
| D19        | ScoutShop: articoli del gruppo (es. distintivo Avellino 1) comprati in blocco e rivenduti uno alla volta, senza un'uscita per ogni richiesta                                                                                               | Issue [#156](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/156); sviluppata il 03/12 (DEC-506), in verifica                                | Media      |
| D20        | Icona dell'app piccola nel Dock del Mac: margine dell'8% delle icone (`scripts/icone.ts`), bianco intorno al logo del gruppo e riquadro che macOS aggiunge alle web app; provare icona senza margine e logo ritagliato, su Safari e Chrome | Raccolto il 03/12                                                                                                                                           | Bassa      |
| D21        | ScoutShop: la categoria «Abbigliamento» del sito nel catalogo, terza scheda del Negozio; un articolo tolto a mano resta fuori                                                                                                              | Issue [#157](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/157); in sviluppo (03/12)                                                       | Bassa      |
| D22        | ScoutShop: righe di solo testo nei kit (promemoria da spuntare) e versione di solo testo nelle voci                                                                                                                                        | Issue [#158](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/158); sviluppata il 03/12 (DEC-508), in verifica                                | Bassa      |
| D23        | ScoutShop: tutte le categorie del sito selezionabili, con la scheda del Negozio (nuova «Altro»); Uniforme e Distintivi sempre accese                                                                                                       | Issue [#159](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/159); sviluppata il 03/12 (DEC-509), in verifica                                | Bassa      |
| D24        | ScoutShop: «Duplica» per i kit (un kit copiato con le sue righe, poi si modifica); per ora i kit R/S e capi sono stati copiati a mano in produzione                                                                                        | Issue [#160](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/160); raccolto il 03/12, da valutare, non ancora da fare                        | Bassa      |

**D5. L'app e la policy AGESCI «Crescere protetti» 2026** (tutela dei minori e degli adulti
vulnerabili; letta il 01/12/2026). La policy dice che gli adempimenti per attuarla arriveranno dopo il
Consiglio generale 2027: niente è obbligatorio oggi. Punti 1 e 2 realizzati ([#130](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/130), [#131](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/131));
3, 4 e 5 in attesa di cosa decide l'associazione; 6 no.

3. **Adempimenti annuali dei capi (difficoltà media, da fare dopo il CG 2027).** Capitolo 7 e
   allegati: ogni anno, prima delle attività, ogni capo sottoscrive la policy e rende
   l'autodichiarazione sull'assenza di condanne (telematica, verosimilmente su BuonaStrada). L'app
   potrebbe tenere per anno solo la data o un sì/no («policy sottoscritta», «autodichiarazione resa
   su BuonaStrada»), **mai il contenuto** (sono dati giudiziari, art. 10 GDPR), con un elenco per
   i capigruppo e un avviso quando un capo senza adempimenti è nello staff di un'unità o di un
   evento. Si aggancia alla tabella del censimento (D4, #132).
4. **Formazione iniziale (difficoltà bassa, da valutare).** Capitolo 2: all'ingresso in Co.Ca., prima del
   servizio, i capigruppo danno un momento formativo su Patto associativo, policy e «Relazioni
   etiche, sane, di cura». Nel fascicolo del capo (DEC-206…DEC-208) si potrebbe segnare la data, e
   ricordarlo ai capigruppo per chi entra in Co.Ca. (anche col passaggio in Co.Ca., DEC-307).
5. **Assemblea di gruppo (difficoltà bassa, da valutare).** Capitolo 3: nell'assemblea annuale si
   indica che capi unità, capigruppo e AE sono i riferimenti per la tutela. Si può aggiungere un
   punto fisso alla convocazione o al verbale dell'assemblea (DEC-325…DEC-327, DEC-336), ma i testi
   sono quelli dei modelli AGESCI: da decidere se toccarli.
6. **Contatti diretti capo–minore — non si fa** (maintainer, 01/12: scelta educativa, già discussa in Co.Ca. e con i genitori). Il codice di condotta chiede di evitare segreti o
   dinamiche che isolino il ragazzo. L'app mostra ai capi il cellulare dei minori con i pulsanti
   WhatsApp/SMS (DEC-301): si potrebbe, per i minori, mettere in evidenza i genitori o avvisare
   di preferire i canali di gruppo. Scelta educativa del gruppo, non tecnica.

Già coerenti con la policy: i dati sanitari e le regole sul rapporto con il minore solo ai capi,
con il registro degli accessi (DEC-12, DEC-43, DEC-101, DEC-199); le deroghe di squadriglia
riservate (DEC-131…DEC-133); la protezione dei dati sul telefono (DEC-97).

**D12. Movimenti da PayPal, POS Nexi e altre banche** (issue #150; maintainer, 02/12). Oggi l'estratto conto
si legge nel formato «Lista movimenti» di Intesa Sanpaolo (`banca/estratto.py`), più i file di
PayPal e del POS Nexi.

- **PayPal e POS Nexi**: fatti con l'issue #145 (DEC-494, DEC-495, v2.0.0).
- **Altre banche** (scelta del maintainer, 02/12): lettori pronti per i formati diffusi (Intesa,
  PayPal, Nexi, poi quelli mandati dai gruppi con un esempio anonimizzato) **più un formato
  configurabile** nelle Impostazioni: il tesoriere carica un file di esempio e indica le colonne
  (data, descrizione, importo o accrediti/addebiti), il formato delle date, il separatore dei
  decimali e la riga di partenza, con l'anteprima; senza saldi nel file, si scrivono a mano o il
  controllo si salta. **IA facoltativa**, solo se il gruppo la configura (chiave cifrata nelle
  Impostazioni, funzione spenta di base, DEC-421): propone la configurazione dalle intestazioni e da
  due righe senza dati personali; il tesoriere la controlla.
- **Più avanti, da decidere a parte**: regole imparate dalle conferme (stesso testo → stessa voce);
  l'IA per proporre la voce delle righe rimaste senza abbinamento, sempre senza dati personali e
  con la conferma del tesoriere. Mandare dati delle righe a un servizio esterno è una decisione
  della Co.Ca. (fornitore che tratta dati, informativa; DEC-226).

**D13. ScoutShop: ordini a nome dell'unità, kit ed elenco per l'ordine** (maintainer, 03/12;
issue #148). Decisioni nell'analisi: DEC-497 (richieste a nome dell'unità, una sola uscita
dell'ordine), DEC-498 (kit dello staff per l'unità, dei capigruppo anche per branca e gruppo; i
non facoltativi già spuntati), DEC-499 (kit per chi entra in cima al Negozio, senza email),
DEC-500 (elenco per articolo e taglia, con i nomi, i non disponibili in fondo, stampa dal browser).

Come verificarla (funzione «Ordini ScoutShop» accesa):

1. Da capo unità, in **ScoutShop → Kit**, crea un kit della tua unità con un articolo
   facoltativo; da capogruppo, uno della branca E/G segnato «Per chi entra».
2. Da genitore, in **Negozio**: i kit sono in cima, quello per chi entra per primo solo se il
   figlio/a è entrato quest'anno; aprendo un kit i non facoltativi sono già spuntati; scegli le
   taglie, metti nel carrello e invia.
3. Da staff, in **Richieste da gestire**, in fondo **Richiesta per l'unità**: nasce già
   confermata, senza quota né email. Ordinala con una richiesta di una famiglia: una sola uscita
   in prima nota, la descrizione dice quanto è per le unità.
4. **Elenco per l'ordine** (in cima a Richieste da gestire): righe per articolo e taglia con i
   nomi; un articolo esaurito o tolto dal catalogo dopo la richiesta finisce in fondo. **Stampa**:
   sulla carta niente menu, briciole né barra dei cookie (vale anche per la stampa del
   fascicolo).

**D15. Catalogo dello ScoutShop aggiornato da solo** (issue #152; maintainer, 03/12, dalla nota; valutato
il 03/12, tutto deciso). Oggi «Aggiorna dal sito» è solo a mano: la lettura del 02/12 in
produzione è durata 4 min 20 s per 210 articoli (circa 400 richieste, una per taglia, con mezzo
secondo di pausa). Una volta a settimana lascerebbe gli esauriti segnati come disponibili per
giorni; più volte al giorno non serve.

- **Ogni notte** (per esempio alle 4) un comando del cron legge il sito, finché la funzione
  ScoutShop è accesa; applica da solo **prezzi e disponibilità**.
- **Articoli tolti dal sito**: tolti da soli dal catalogo, come oggi (le richieste restano; nei
  kit diventano «non più disponibili») (maintainer, 03/12).
- **Articoli corretti a mano**: la notte non li tocca; l'email dice che sul sito sono cambiati.
  La correzione si toglie con l'anteprima di «Aggiorna dal sito», come oggi (maintainer, 03/12).
- **Articoli nuovi**: un'email ai capigruppo, che li aggiungono con l'anteprima di oggi.
- L'email ai capigruppo parte solo se c'è qualcosa da dire: articoli nuovi, tolti, o corretti a
  mano ma cambiati sul sito. Se il sito non risponde si riprova la notte dopo; dopo tre notti di
  fila un avviso ai capigruppo. [scelte di Claude, da confermare in verifica]
- La cooperativa: l'ok già dato alla lettura del catalogo (DEC-484) basta anche per quella di
  ogni notte (maintainer, 03/12).

**#150 (D12), come verificarla**: in **Estratto conto**, sul conto bancario, **È il file di
un'altra banca?**: un file di esempio, riga delle intestazioni, colonne, **Anteprima**, **Salva
il formato**; poi **Carica** quel file (senza colonna del saldo compaiono i due saldi facoltativi).
L'IA: accendere «IA per l'estratto conto» nelle Funzioni facoltative e impostare il servizio
(Claude con la chiave del gruppo, o uno compatibile con OpenAI); compare **Proponi con l'IA**.
Decisioni in DEC-503.

**D16. Articolo esaurito allo ScoutShop** (issue #153; maintainer, 03/12, dalla nota; valutato il 03/12,
tutto deciso).

- **Avviso per le famiglie** (nel Negozio e nell'email di conferma): se l'articolo è esaurito si
  può annullare quella parte della richiesta, con il rimborso se già pagata, o aspettare che torni
  disponibile; se il prezzo cambia si può chiedere un'integrazione.
- Lo staff segna una richiesta **«mancante allo ScoutShop»**, anche dopo l'ordine; la famiglia
  riceve un avviso.
- **Chi sceglie tra annullare e aspettare**: la famiglia in «Le mie richieste», oppure lo staff al
  suo posto se gliel'ha detto a voce (maintainer, 03/12). Annullare: la quota non pagata si
  annulla, quella pagata si restituisce dalla ricevuta (DEC-472). Aspettare: la richiesta torna tra
  quelle da ordinare, nell'elenco per l'ordine (DEC-500).
- **Prezzo cambiato**: lo decide lo staff, senza soglie, con il cambio di prezzo di oggi (DEC-486)
  (maintainer, 03/12).
- **Attesa**: dopo 30 giorni ancora mancante, un promemoria (una volta) allo staff e alla famiglia
  per decidere; niente si annulla da solo (maintainer, 03/12).
- **Ordine già pagato**: la cooperativa rimborsa al gruppo la parte mancante (maintainer, 03/12):
  in prima nota un'entrata collegata all'ordine, che ne riduce il costo. [da verificare in
  sviluppo: la voce del Modello D di quell'entrata] → sviluppato come uscita negativa nella stessa
  voce A.1 «Acquisti per ordini ScoutShop», come la restituzione di una quota è un'entrata
  negativa (DEC-502; scelta di Claude, da confermare in verifica).

Come verificare #152 e #153 (funzione «Ordini ScoutShop» accesa):

1. #152: sul server, `manage.py aggiorna_catalogo_scoutshop` (alle 4:10 nel cron dopo la
   release): prezzi e disponibilità del Catalogo seguono il sito; se ci sono articoli nuovi o
   tolti arriva l'email ai capigruppo e gli articoli nuovi sono nell'anteprima del Catalogo.
2. #153: su una richiesta confermata (o ordinata) tocca **Mancante allo ScoutShop**; il genitore
   riceve l'email e in **Le mie richieste** sceglie **Aspetto** o **Annulla**; lo staff vede la
   scelta. Se l'ordine era pagato, in **Richieste da gestire** compare **Rimborsi dallo
   ScoutShop**: registrato, in prima nota c'è un'uscita negativa alla voce «Acquisti per ordini
   ScoutShop».

**D17. ScoutShop chiuso per aggiornamento** (maintainer, 03/12; valutato il 03/12, tutto deciso:
DEC-504). Lo chiudono e riaprono (solo a mano) staff e capigruppo, che continuano a usarlo; le
famiglie vedono un messaggio fisso con una nota facoltativa di chi chiude, non fanno richieste
nuove ma vedono «Le mie richieste» (e annullano quelle non confermate). Continuano la lettura
notturna del catalogo, gli avvisi e le richieste scritte dallo staff. Issue #154, sviluppata il 03/12, in verifica: in Richieste da gestire **Chiudi per aggiornamento…**, poi da genitore il Negozio mostra il messaggio; **Riapri**.

**D18. ScoutShop: voci generiche e ricerca** (maintainer, 03/12; valutato il 03/12, tutto deciso:
DEC-505). Sullo ScoutShop lo stesso capo esiste in più versioni con le loro taglie (camicia
Uomo/Donna/Junior, pantalone corto uomo/donna/junior, maglione Adulto/Junior, calzettoni; catalogo
di produzione letto il 03/12: 41 articoli dell'uniforme, 169 distintivi). Nel Catalogo staff e
capigruppo definiscono le **voci generiche** («Camicia») con le versioni, scelte con la ricerca a
scelta multipla; il Negozio mostra una card
per voce e i kit usano le voci; il genitore sceglie versione e taglia in un menu raggruppato per
versione, senza proposte dell'app. Ricerca al posto delle tendine degli articoli (kit, richiesta per
una famiglia, per l'unità).

**#155 e #156, come verificarle**: nel **Catalogo**, **Nuova voce** «Camicia» con le tre versioni
scelte scrivendo; nel Negozio una card «Camicia», versione e taglia in un menu; nel kit la voce
si trova scrivendo. **Aggiungi a mano** il distintivo del gruppo come «Articolo del gruppo» con la
soglia, **Correggi la scorta** (conteggio iniziale); una richiesta di una famiglia si conferma e
si chiude con **Consegnata dalla scorta**; l'acquisto in blocco è una richiesta per «Il gruppo»
ordinata e segnata consegnata; sotto la soglia è nell'elenco per l'ordine.

**D19. ScoutShop: articoli del gruppo** (maintainer, 03/12; valutato il 03/12, tutto deciso:
DEC-506). Articoli del gruppo (il distintivo Avellino 1), comprati al magazzino in blocco e rivenduti
uno alla volta: aggiunti a mano nel Catalogo come «del gruppo» con il prezzo per pezzo; le richieste
si confermano con la quota come oggi ma si consegnano dalla scorta, senza ordine; l'acquisto in
blocco è una richiesta per il gruppo ordinata come le altre (un'uscita A.1), che consegnata riempie
la scorta. Conto della scorta (correggibile a mano) e soglia: sotto, l'articolo compare nell'elenco
per l'ordine come da ricomprare.

**D21. ScoutShop: categoria Abbigliamento** (maintainer, 03/12). La categoria del sito
<https://www.scoutshopcampania.it/categoria-prodotto/abbigliamento/> (id 363 dell'API pubblica, 55
prodotti il 03/12: giacche, pile, t-shirt, pantaloncini, guanti, ma anche casula, stola, polo
Rotary, magliette delle route; 4 sono anche nell'Uniforme) entra nel catalogo come terza
categoria: letta come le altre (anteprima e lettura notturna, circa 150 richieste in più), terza
scheda del Negozio, con voci, kit, richieste e quote come le altre; un prodotto in più categorie
si legge una volta, nella prima. Gli articoli che al gruppo non servono si tolgono a mano («Nel
catalogo»). Da correggere insieme: oggi un articolo tolto a mano ma ancora sul sito risulta
«nuovo» ogni notte e **Applica** lo rimette; deve restare fuori finché non lo si rimette a mano.

### Da verificare sul server (senza issue)

Immagine `web`/`posta` (529 MB, 02/12): da guadagnare poco, le traduzioni di Django e delle librerie in
tutte le lingue, ~13 MB (tenere solo it ed en); il resto serve. Fatti nella v1.61.2: `npm ci` solo
quando cambiano le librerie, niente `vue-tsc` nell'immagine, una sola immagine per `web` e `posta`
(aggiornamento da ~5 a ~2 minuti). Verificato alla v1.68.0 e alla v1.69.0: lo script toglie le
immagini della versione precedente («tolte: 2», `app` e quella comune a `web`/`posta`), il dubbio di
[#93](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/93) è risolto.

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

## Desiderata realizzati

| Desiderata | Cosa                                                                             | Issue                                                                                                                                                                                                                              | Analisi                  | Release                                                                                 |
| ---------- | -------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------ | --------------------------------------------------------------------------------------- |
| D1         | «La mia tribù»: colore della branca, nome di chi ha il totem a scelta del gruppo | [#128](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/128)                                                                                                                                                         | DEC-454                  | [v1.62.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.62.0) |
| D2         | Modulo privacy: censiti nell'anno, scadenza con promemoria                       | [#129](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/129)                                                                                                                                                         | DEC-455                  | [v1.62.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.62.1) |
| D3         | Ordini di uniformi e distintivi dallo ScoutShop Campania                         | [#141](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/141)                                                                                                                                                         | DEC-483…DEC-489, DEC-496 | [v2.0.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v2.0.0)   |
| D4         | Censimento: tabella di riscontro e delegato censimenti                           | [#132](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/132)                                                                                                                                                         | DEC-458                  | [v1.64.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.64.0) |
| D5.1       | Crescere protetti: niente confidenze nelle note, testo fuori dal registro        | [#130](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/130)                                                                                                                                                         | DEC-456                  | [v1.63.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.63.0) |
| D5.2       | Crescere protetti: «A chi rivolgersi»                                            | [#131](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/131)                                                                                                                                                         | DEC-457                  | [v1.63.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.63.0) |
| D6         | Pagina «Verbali» divisa per riunione, filtro per anno                            | [#134](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/134)                                                                                                                                                         | DEC-460                  | [v1.65.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.65.0) |
| D7         | Prima nota: spostare movimenti nella cassa giusta                                | [#137](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/137)                                                                                                                                                         | DEC-462                  | [v1.67.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.67.0) |
| D8         | Prima nota: i soldi di ogni unità nel conto comune                               | [#138](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/138)                                                                                                                                                         | DEC-463                  | [v1.68.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.68.0) |
| D9         | Pagamento segnalato su quote già pagate: collegarlo alla ricevuta                | [#139](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/139)                                                                                                                                                         | DEC-464                  | [v1.69.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.69.0) |
| D10        | Ammissione dei soci secondo le linee guida AGESCI                                | [#140](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/140)                                                                                                                                                         | DEC-479…DEC-482          | [v1.70.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.70.0) |
| D11        | Gestione economica e Modello D completo (vademecum 2025/26)                      | [#142](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/142), [#143](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/143), [#144](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/144) | DEC-465…DEC-478          | [v1.71.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.71.1) |

Le valutazioni e le scelte di ciascuno sono nella issue e nella decisione dell'analisi.

## Chiuse

| Issue                                                                      | Titolo                                                                                                                                                                                                                                            | Release                                                                                 |
| -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- |
| [#149](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/149) | Verbale dell'assemblea: il risultato di bilancio scritto con la virgola (anche quota di gruppo e totale delle quote); l'anteprima del bilancio si aggiorna al salvataggio dell'assemblea                                                          | [v2.0.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v2.0.1)   |
| [#140](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/140) | Ammissione dei soci secondo le linee guida AGESCI: ordine della lista d'attesa, delibera della Co.Ca., quota, capi in servizio (DEC-479…DEC-482)                                                                                                  | [v1.70.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.70.0) |
| [#145](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/145) | Movimenti da PayPal e dal POS Nexi nell'estratto conto (DEC-494, DEC-495)                                                                                                                                                                         | [v2.0.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v2.0.0)   |
| [#144](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/144) | Modello D completo: voci 2025/26, saldi, anno precedente, risultato, PDF ed Excel (DEC-477, DEC-478)                                                                                                                                              | [v1.71.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.71.1) |
| [#143](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/143) | Nuovi movimenti: restituire una quota, anticipo BuonaCaccia, censimenti, formazione capi, autofinanziamento, differenze di cassa (DEC-469…DEC-476)                                                                                                | [v1.71.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.71.1) |
| [#142](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/142) | Conti: storni con la data dell'originale, giroconti abbinati all'estratto conto, voci per anno, pagamenti fuori dalla prima nota (DEC-465…DEC-468)                                                                                                | [v1.70.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.70.0) |
| [#141](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/141) | Ordini di uniformi e distintivi dallo ScoutShop Campania: catalogo dal sito, richieste delle famiglie, ordini, quote e prima nota (DEC-483…DEC-489, DEC-496)                                                                                      | [v2.0.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v2.0.0)   |
| [#139](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/139) | Pagamento segnalato su quote già pagate: collegarlo al pagamento già registrato (DEC-464)                                                                                                                                                         | [v1.69.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.69.0) |
| [#138](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/138) | Prima nota: quanto è di ogni unità nel conto comune, con un avviso (DEC-463)                                                                                                                                                                      | [v1.68.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.68.0) |
| [#137](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/137) | Prima nota: spostare movimenti nella cassa giusta, anche molti insieme; modo del pagamento in vista (DEC-462)                                                                                                                                     | [v1.69.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.69.0) |
| [#136](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/136) | Eventi: quote di persone non in anagrafica, registrate dopo l'evento (DEC-461)                                                                                                                                                                    | [v1.66.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.66.0) |
| [#135](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/135) | Verbale dell'assemblea: presidente e segretari nascosti sotto «Rendi definitivo»                                                                                                                                                                  | [v1.65.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.65.0) |
| [#134](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/134) | Pagina «Verbali»: divisi per tipo di riunione, filtro per anno (DEC-460)                                                                                                                                                                          | [v1.65.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.65.0) |
| [#133](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/133) | Pagamento PayPal registrato a mano: quota PayPal e trattenuta (DEC-459)                                                                                                                                                                           | [v1.64.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.64.0) |
| [#132](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/132) | Censimento: tabella di riscontro e delegato censimenti (DEC-458)                                                                                                                                                                                  | [v1.64.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.64.0) |
| [#131](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/131) | «A chi rivolgersi»: i riferimenti per la tutela (DEC-457)                                                                                                                                                                                         | [v1.63.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.63.0) |
| [#130](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/130) | Note sui ragazzi: niente confidenze, testo fuori dal registro delle modifiche (DEC-456)                                                                                                                                                           | [v1.63.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.63.0) |
| [#129](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/129) | Privacy: censiti nell'anno a posto, scadenza dell'anno con promemoria (DEC-455)                                                                                                                                                                   | [v1.62.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.62.1) |
| [#128](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/128) | La mia tribù: colore della branca, nome di chi ha il totem a scelta del gruppo (DEC-454)                                                                                                                                                          | [v1.62.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.62.0) |
| [#123](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/123) | Genitori: account attivato o invito ricevuto, nell'elenco dei capi (DEC-450)                                                                                                                                                                      | [v1.60.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.60.0) |
| [#112](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/112) | La mia tribù: immagini dei totem intere anche con poca rete, tenute sul dispositivo (DEC-453)                                                                                                                                                     | [v1.61.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.61.1) |
| [#126](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/126) | Eventi: capi presenti e tabella dei partecipanti con soci e capi (DEC-452)                                                                                                                                                                        | [v1.61.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.61.0) |
| [#125](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/125) | Inviti ai genitori: chi è escluso e perché (DEC-451)                                                                                                                                                                                              | [v1.61.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.61.0) |
| [#119](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/119) | Aggiornare il server dall'amministrazione, solo dal browser (DEC-446); riavvio senza sudo nella 1.60.2                                                                                                                                            | [v1.61.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.61.0) |
| [#122](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/122) | Genitori di chi è uscito: inattivi da soli, fuori dall'elenco (DEC-449)                                                                                                                                                                           | [v1.59.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.59.0) |
| [#121](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/121) | Genitori: inviti solo a chi ha figli attivi; nome dei figli accanto al genitore (DEC-448)                                                                                                                                                         | [v1.58.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.58.0) |
| [#120](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/120) | Modulo privacy per maggiorenni e minorenni: precompilato, firmato e caricato; gestione digitale da BuonaStrada (DEC-447)                                                                                                                          | [v1.57.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.57.0) |
| [#118](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/118) | PDF delle cerimonie: numero di pagina (Pagina x di y; DEC-445)                                                                                                                                                                                    | [v1.56.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.56.0) |
| [#117](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/117) | Quota di un evento provvisoria (non ancora pagabile) o tolta finché nessuno ha pagato (DEC-444)                                                                                                                                                   | [v1.55.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.55.0) |
| [#116](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/116) | Codice socio vero scritto a mano, prima che arrivi da BuonaStrada (DEC-443)                                                                                                                                                                       | [v1.55.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.55.0) |
| [#114](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/114) | Editor di testo: stili predefiniti (titoli, paragrafo in risalto, citazione, nota, linea, barrato; DEC-441); il testo lungo scorre nella casella                                                                                                  | [v1.56.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.56.0) |
| [#113](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/113) | Alta Squadriglia con un nome, da chiudere e ricreare (DEC-440); anticamera: «in anticamera dal» invece di «dal»                                                                                                                                   | [v1.54.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.54.0) |
| [#115](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/115) | Quote di un evento: segnare pagate più quote insieme; ricevuta firmata dai capigruppo, in PDF/A (DEC-442)                                                                                                                                         | [v1.54.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.54.0) |
| [#111](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/111) | Libro delle cerimonie: voci di più unità, dell'Alta Squadriglia, del Consiglio capi o di altre strutture; chi è nella tribù o ha «Modifica totem» acceso ha vissuto la cerimonia del totem (DEC-438); Alta Squadriglia con l'anticamera (DEC-439) | [v1.53.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.53.0) |
| [#110](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/110) | Libro delle cerimonie e tradizioni (DEC-437)                                                                                                                                                                                                      | [v1.51.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.51.0) |
| [#106](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/106) | Partecipanti selezionati: filtro per unità (DEC-434)                                                                                                                                                                                              | [v1.49.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.49.0) |
| [#105](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/105) | Pagina di un evento: il link per un altro recapito esce dal riquadro                                                                                                                                                                              | [v1.48.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.48.1) |
| [#103](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/103) | Tema 3.0.0a5 e Bootstrap 6.0.0-alpha.2                                                                                                                                                                                                            | [v1.48.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.48.0) |
| [#86](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/86)   | Compleanni: notifica del giorno e «Prossimi compleanni» (DEC-417); auguri al festeggiato (DEC-435)                                                                                                                                                | [v1.50.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.50.0) |
| [#93](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/93)   | Aggiornamento: build prima della manutenzione, pulizia delle immagini (DEC-425)                                                                                                                                                                   | [v1.44.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.44.0) |
| [#109](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/109) | Babbo Natale nell'admin per l'amministratore tecnico; admin non nell'app installata (DEC-436)                                                                                                                                                     | [v1.50.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.50.0) |
| [#104](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/104) | Riunioni di staff: le serie visibili a tutti i capi                                                                                                                                                                                               | [v1.47.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.47.1) |
| [#102](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/102) | Avviso nei browser troppo vecchi (DEC-433)                                                                                                                                                                                                        | [v1.47.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.47.0) |
| [#101](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/101) | Calendario: distinguere gli eventi a cui si partecipa dagli altri (DEC-432)                                                                                                                                                                       | [v1.46.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.46.0) |
| [#100](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/100) | Riunioni: nuovo tipo «Partecipanti selezionati» (DEC-430, DEC-431)                                                                                                                                                                                | [v1.46.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.46.0) |
| [#99](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/99)   | Riunioni ed eventi: la fine proposta dev'essere dopo l'inizio (DEC-429)                                                                                                                                                                           | [v1.46.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.46.0) |
| [#98](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/98)   | Eventi: quota diversa o nessuna per i capi (DEC-428)                                                                                                                                                                                              | [v1.45.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.45.0) |
| [#97](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/97)   | Soci: ordinare per nome, cognome o codice socio (DEC-427)                                                                                                                                                                                         | [v1.44.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.44.0) |
| [#96](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/96)   | Pagine lunghe divise in gruppi che si aprono e si chiudono (DEC-426)                                                                                                                                                                              | [v1.44.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.44.0) |
| [#95](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/95)   | Menu a tendina che escono dal riquadro sul telefono                                                                                                                                                                                               | [v1.43.2](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.43.2) |
| [#94](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/94)   | Aggiornamento dell'app: due avvisi insieme (DEC-424)                                                                                                                                                                                              | [v1.42.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.42.1) |
| [#92](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/92)   | Modelli delle email raggruppati per funzionalità (DEC-423)                                                                                                                                                                                        | [v1.42.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.42.0) |
| [#91](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/91)   | Babbo Natale segreto, funzione che si può spegnere (DEC-421, DEC-422)                                                                                                                                                                             | [v1.42.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.42.0) |
| [#90](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/90)   | Soci: far uscire dall'app chi ha lasciato il gruppo (DEC-420)                                                                                                                                                                                     | [v1.40.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.40.0) |
| [#89](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/89)   | Soci: tornando indietro si perde il filtro dell'unità                                                                                                                                                                                             | [v1.40.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.40.0) |
| [#88](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/88)   | Reparto: vice equiparato al capo squadriglia (DEC-419)                                                                                                                                                                                            | [v1.40.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.40.0) |
| [#87](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/87)   | Nome di totem: ognuno si imposta il proprio (DEC-418)                                                                                                                                                                                             | [v1.38.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.38.0) |
| [#85](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/85)   | Nome di totem dei soci e pagina «La mia tribù» (DEC-416)                                                                                                                                                                                          | [v1.36.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.36.0) |
| [#83](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/83)   | Lista d'attesa: collegamento a «Invita nel gruppo» per i capi                                                                                                                                                                                     | [v1.35.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.35.0) |
| [#80](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/80)   | Invitati di riunioni ed eventi futuri sempre allineati ai membri (DEC-414)                                                                                                                                                                        | [v1.34.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.34.1) |
| [#79](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/79)   | Eliminare una riunione, non solo annullarla (DEC-413)                                                                                                                                                                                             | [v1.33.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.33.0) |
| [#78](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/78)   | Calendario: ordine del giorno nel calendario del telefono, «+» per creare dal giorno (DEC-412)                                                                                                                                                    | [v1.32.2](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.32.2) |
| [#77](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/77)   | Bozza delle squadriglie in PDF da condividere; chi passa in R/S (DEC-411)                                                                                                                                                                         | [v1.31.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.31.0) |
| [#76](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/76)   | Informazioni: versione di iOS sbagliata da iOS 26 in poi                                                                                                                                                                                          | [v1.30.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.30.0) |
| [#75](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/75)   | Riorganizzazione delle squadriglie in bozza, applicata a mano dallo staff (DEC-410)                                                                                                                                                               | [v1.30.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.30.0) |
| [#74](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/74)   | Notifica: dopo lo sblocco si torna all'ultima pagina, non a quella della notifica                                                                                                                                                                 | [v1.30.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.30.0) |
| [#73](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/73)   | Squadriglia creata senza animale, lo sceglie il capo squadriglia (DEC-409)                                                                                                                                                                        | [v1.30.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.30.0) |
| [#72](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/72)   | Unità sempre con tipo, nome e codice (DEC-408)                                                                                                                                                                                                    | [v1.29.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.29.1) |
| [#71](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/71)   | Unità collegate in una pagina sola, turni del gruppo (DEC-405, DEC-406)                                                                                                                                                                           | [v1.29.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.29.0) |
| [#70](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/70)   | Dalla progressione all'unità; «Indietro» nelle pagine di dettaglio (DEC-404)                                                                                                                                                                      | [v1.29.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.29.0) |
| [#69](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/69)   | Squadriglie e unità: correzioni (raggruppa #68, #70, #71)                                                                                                                                                                                         | [v1.29.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.29.0) |
| [#68](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/68)   | Squadriglie archiviate solo se vuote; storia per i ragazzi (DEC-403, DEC-407)                                                                                                                                                                     | [v1.29.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.29.0) |
| [#65](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/65)   | Riunioni: di staff e di staff congiunti, online o miste (DEC-401, DEC-402)                                                                                                                                                                        | [v1.28.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.28.0) |
| [#64](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/64)   | Eventi: «Campo · · Località» per gli eventi su BuonaCaccia                                                                                                                                                                                        | [v1.27.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.27.1) |
| [#63](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/63)   | Capo con codice provvisorio abilitato come censito                                                                                                                                                                                                | [v1.27.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.27.0) |
| [#62](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/62)   | Formazione capi: livello 1 con il codice socio provvisorio                                                                                                                                                                                        | [v1.27.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.27.0) |
| [#61](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/61)   | BuonaCaccia: tipi di evento e vincoli di iscrizione                                                                                                                                                                                               | [v1.27.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.27.0) |
| [#60](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/60)   | Ricerca mentre si scrive: eventi su BuonaCaccia e altri campi                                                                                                                                                                                     | [v1.26.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.26.0) |
| [#59](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/59)   | BuonaCaccia: registrare più iscrizioni insieme (DEC-396)                                                                                                                                                                                          | [v1.25.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.25.0) |
| [#58](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/58)   | Scelta di una persona: campo con ricerca (DEC-395)                                                                                                                                                                                                | [v1.25.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.25.0) |
| [#57](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/57)   | BuonaCaccia: senza quota non serve segnare il pagamento (DEC-394)                                                                                                                                                                                 | [v1.24.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.24.0) |
| [#56](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/56)   | Testi: socio, Ragazzo/a e ragazzi/e al posto di ragazzo (DEC-393)                                                                                                                                                                                 | [v1.24.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.24.0) |
| [#55](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/55)   | BuonaCaccia: la data reale dei passi di un'iscrizione (DEC-392)                                                                                                                                                                                   | [v1.24.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.24.0) |
| [#54](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/54)   | BuonaCaccia: orario facoltativo e modifica dell'evento (DEC-391)                                                                                                                                                                                  | [v1.24.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.24.0) |
| [#53](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/53)   | BuonaCaccia: «Scaduta, manca la scheda» senza scheda                                                                                                                                                                                              | [v1.24.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.24.0) |
| [#52](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/52)   | Eventi: pulsante Nuovo evento su BuonaCaccia (DEC-390)                                                                                                                                                                                            | [v1.24.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.24.0) |
| [#51](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/51)   | Eventi su BuonaCaccia: link allo stato e link all'evento (DEC-389)                                                                                                                                                                                | [v1.24.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.24.0) |
| [#50](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/50)   | Passkey: su iPhone non si crea se ne esiste già una sincronizzata (DEC-388)                                                                                                                                                                       | [v1.23.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.23.0) |
| [#49](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/49)   | Pagina Informazioni, con i dati tecnici da copiare (DEC-387)                                                                                                                                                                                      | [v1.23.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.23.0) |
| [#48](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/48)   | Avvisi esistenti solo a chi può agire (DEC-385)                                                                                                                                                                                                   | [v1.22.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.22.0) |
| [#47](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/47)   | Organigramma: incarichi di unità e capi in più unità (DEC-384)                                                                                                                                                                                    | [v1.22.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.22.0) |
| [#46](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/46)   | Menu: pagine dei gruppi e nuova disposizione delle voci (DEC-382, DEC-383)                                                                                                                                                                        | [v1.22.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.22.0) |
| [#45](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/45)   | Progressione delle altre unità in sola lettura per i capi (DEC-381)                                                                                                                                                                               | [v1.22.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.22.0) |
| [#44](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/44)   | Versione sul server nel piè di pagina e pulsante Aggiorna (DEC-380)                                                                                                                                                                               | [v1.22.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.22.0) |
| [#43](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/43)   | Spese da rimborsare: voce, contatore e notifica (DEC-379, DEC-386)                                                                                                                                                                                | [v1.22.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.22.0) |
| [#42](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/42)   | Unità in ordine di branca, ovunque compaiono (DEC-378)                                                                                                                                                                                            | [v1.22.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.22.0) |
| [#35](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/35)   | Manuale d'uso online non personalizzato (DEC-371)                                                                                                                                                                                                 | [v1.20.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.20.0) |
| [#39](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/39)   | Notifiche: invio di prova, amministratori tecnici (DEC-377)                                                                                                                                                                                       | [v1.21.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.21.0) |
| [#38](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/38)   | Verbali: nome del file PDF con titolo e data (DEC-376)                                                                                                                                                                                            | [v1.20.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.20.1) |
| [#37](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/37)   | App installata su macOS: i file non si scaricano (DEC-375)                                                                                                                                                                                        | [v1.20.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.20.0) |
| [#36](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/36)   | Verbali: segnaposto e anteprima (DEC-372…DEC-374)                                                                                                                                                                                                 | [v1.20.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.20.0) |
| [#34](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/34)   | Barra fuori schermo su iPhone e foto che resta (DEC-370)                                                                                                                                                                                          | [v1.19.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.19.1) |
| [#33](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/33)   | Guida di installazione: i menu di Google Cloud sono cambiati                                                                                                                                                                                      | [v1.19.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.19.1) |
| [#32](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/32)   | Versione dell'app nel piè di pagina (DEC-369)                                                                                                                                                                                                     | [v1.19.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.19.0) |
| [#30](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/30)   | Assemblea: il punto Regolamento parte non spuntato (DEC-368)                                                                                                                                                                                      | [v1.18.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.18.1) |
| [#29](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/29)   | Località: nome facoltativo e numero civico (DEC-366, DEC-367)                                                                                                                                                                                     | [v1.18.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.18.0) |
| [#28](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/28)   | Azienda nel file dei contatti (DEC-361)                                                                                                                                                                                                           | [v1.17.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.17.0) |
| [#27](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/27)   | Ricerca degli indirizzi per le località (DEC-360)                                                                                                                                                                                                 | [v1.17.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.17.0) |
| [#26](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/26)   | Ordine del giorno in riunione (DEC-362…DEC-365)                                                                                                                                                                                                   | [v1.17.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.17.0) |
| [#25](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/25)   | Criteri di ammissione dell'anno                                                                                                                                                                                                                   | [v1.16.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.16.0) |
| [#23](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/23)   | Scheda incarichi                                                                                                                                                                                                                                  | [v1.15.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.15.0) |
| [#22](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/22)   | Animali di squadriglia                                                                                                                                                                                                                            | [v1.15.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.15.0) |
| [#21](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/21)   | Notifiche push sull'app installata                                                                                                                                                                                                                | [v1.14.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.14.0) |
| [#20](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/20)   | Modelli di convocazione e verbali del gruppo su carta intestata                                                                                                                                                                                   | [v1.14.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.14.0) |
| [#19](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/19)   | Download: documenti del gruppo scaricabili in app                                                                                                                                                                                                 | [v1.14.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.14.0) |
| [#18](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/18)   | Progetto Educativo di Gruppo (PEG): caricamento e storico delle versioni                                                                                                                                                                          | [v1.14.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.14.0) |
| [#17](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/17)   | Progetto del capo: inserimento e consultazione da parte della Co.Ca.                                                                                                                                                                              | [v1.14.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.14.0) |
| [#16](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/16)   | Calendario: voce «Tutti i miei eventi» come selezione predefinita                                                                                                                                                                                 | [v1.14.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.14.0) |
| [#15](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/15)   | Schermata di avvio: durata minima configurabile (DEC-333)                                                                                                                                                                                         | [v1.13.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.13.1) |
| [#14](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/14)   | Schermata di avvio                                                                                                                                                                                                                                | [v1.13.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.13.0) |
| [#13](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/13)   | Verbali                                                                                                                                                                                                                                           | [v1.13.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.13.0) |
| [#12](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/12)   | Errore in pdf PWA                                                                                                                                                                                                                                 | [v1.12.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.12.1) |

## Non fatte

| Issue                                                                    | Titolo                         | Motivo                                                                                                                                       |
| ------------------------------------------------------------------------ | ------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------- |
| [#40](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/40) | Tutte le email arrivano doppie | Non era un problema dell'app: due indirizzi, con un inoltro verso la stessa casella                                                          |
| [#41](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/41) | Le notifiche push non arrivano | Non era un problema: le notifiche arrivano                                                                                                   |
| [#31](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/31) | Gestione casse                 | Già possibile: cassa comune di due unità collegate (DEC-288); banca e PayPal sono già del gruppo                                             |
| D10.4 (desiderata)                                                       | Libro degli associati          | Issue [#140](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/140); C'è già in BuonaStrada: non si duplica (maintainer, 02/12) |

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
