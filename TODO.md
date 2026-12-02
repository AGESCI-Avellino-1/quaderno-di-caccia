# TODO — manutenzione

Situazione delle [issue](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues) e delle
[segnalazioni di sicurezza](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/security/advisories)
su GitHub, aggiornata il 02/12/2026 (ultima versione: v1.71.1). Le cose ancora aperte del periodo di
sviluppo sono in [TODO_SVILUPPO.md](TODO_SVILUPPO.md).

## Da fare

### Issue aperte

| Issue                                                                      | Titolo                                                                                                                                 | Tipo       | Impatto | Difficoltà | Status |
| -------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- | ---------- | ------- | ---------- | ------ |
| [#145](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/145) | Movimenti da PayPal e dal POS Nexi nell'estratto conto (D12)                                                                           | Funzione   | Medio   | Media      | VER    |
| [#142](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/142) | Conti: storni con la data dell'originale, giroconti abbinati all'estratto conto, voci per anno, pagamenti fuori dalla prima nota (D11) | Correzione | Medio   | Media      | VER    |
| [#143](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/143) | Nuovi movimenti: restituire una quota, anticipo BuonaCaccia, censimenti, formazione capi, autofinanziamento, differenze di cassa (D11) | Funzione   | Medio   | Alta       | VER    |
| [#144](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/144) | Modello D completo: voci 2025/26, saldi, anno precedente, risultato, PDF ed Excel (D11)                                                | Funzione   | Medio   | Alta       | VER    |
| [#141](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/141) | Ordini di uniformi e distintivi dallo ScoutShop Campania (D3)                                                                          | Funzione   | Medio   | Media      | VER    |
| [#140](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/140) | Ammissione dei soci secondo le linee guida AGESCI: ordine della lista d'attesa, delibera della Co.Ca., quota, capi in servizio (D10)   | Funzione   | Medio   | Media      | VER    |

Nessuna segnalazione di sicurezza aperta.

### Desiderata da implementare

Dal file dei desiderata del maintainer (nota «Desiderata» in Apple Note). Un desiderata diventa una
issue quando il maintainer decide di procedere; realizzato, passa a «Desiderata realizzati».

| Desiderata | Cosa                                                                                                                                                                                           | Stato                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          | Difficoltà |
| ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------- |
| D3         | Ordini di uniformi e distintivi dallo ScoutShop Campania                                                                                                                                       | Issue [#141](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/141); valutato il 02/12 con il maintainer, tutto deciso (dettagli sotto)                                                                                                                                                                                                                                                                                                                                           | Media      |
| D5.3       | Crescere protetti: adempimenti annuali dei capi (policy sottoscritta, autodichiarazione)                                                                                                       | In attesa del Consiglio generale 2027 (forse su BuonaStrada)                                                                                                                                                                                                                                                                                                                                                                                                                                   | Media      |
| D5.4       | Crescere protetti: formazione iniziale di chi entra in Co.Ca.                                                                                                                                  | Da valutare, in attesa dell'associazione                                                                                                                                                                                                                                                                                                                                                                                                                                                       | Bassa      |
| D5.5       | Crescere protetti: punto fisso sulla tutela nell'assemblea di gruppo                                                                                                                           | Da valutare, in attesa dell'associazione                                                                                                                                                                                                                                                                                                                                                                                                                                                       | Bassa      |
| D10.1      | Ammissione (linee guida AGESCI, dic. 2024): ordine proposto nella lista d'attesa quando un'unità supera il massimo: intero ciclo educativo, relazioni della PP, equilibrio per sesso, poi data | Issue [#140](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/140); Valutato; il modello dei criteri cita già quest'ordine, la lista no (età e unità consigliate, l'ordine di arrivo non vincola). «Relazioni della PP» = parentele e amicizie (maintainer, 02/12): le parentele l'app le ricava dai genitori in comune con soci già nel gruppo; le amicizie no, domanda facoltativa nel modulo della lista d'attesa («conosce già qualcuno nel gruppo?», decisa dal maintainer) | Media      |
| D10.2      | Ammissione: la decisione è della Co.Ca., annotata nel suo verbale                                                                                                                              | Issue [#140](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/140); Valutato; oggi accolgono lo staff o i capigruppo (DEC-122) senza riferimento alla delibera. Ipotesi: numero e data del verbale (o la riunione dei verbali) su accoglienza e rifiuto, le richieste aperte nell'ordine del giorno della Co.Ca.                                                                                                                                                                 | Media      |
| D10.3      | Ammissione: la comunicazione di accoglienza indica quota di censimento e contributo, con i termini                                                                                             | Issue [#140](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/140); Valutato; l'email «Iscrizione accolta» parla solo di dati e moduli                                                                                                                                                                                                                                                                                                                                           | Bassa      |
| D10.5      | Ammissione: il massimo dipende da capi in servizio per branca e loro formazione                                                                                                                | Issue [#140](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/140); Valutato; nei criteri, accanto al massimo di ogni unità, mostrare quanti capi ha lo staff e il loro livello di formazione                                                                                                                                                                                                                                                                                    | Bassa      |
| D11        | Gestione economica e Modello D completo (vademecum 2025/26)                                                                                                                                    | Issue [#142](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/142), [#143](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/143), [#144](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/144); deciso il 02/12 (dettagli sotto)                                                                                                                                                                                                                     | Alta       |
| D12        | Movimenti da PayPal, POS Nexi e altre banche (formato configurabile, IA facoltativa)                                                                                                           | Issue [#145](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/145) per PayPal e Nexi (sviluppata il 02/12, in verifica); formato configurabile e IA dopo, da fare a parte                                                                                                                                                                                                                                                                                                        | Media      |

**D3. Ordini di uniformi e distintivi dallo ScoutShop Campania.** Valutato di nuovo il 02/12 con il
maintainer: fattibile, difficoltà media (una funzione nuova, che si può spegnere come Babbo Natale
segreto).

- ScoutShop (letto il 02/12): negozio WooCommerce della coop. Nuova Pino Vesuviano, Napoli; carrello
  con carta o PayPal (bonifico: spedizione dopo il pagamento), spedizione gratuita sopra 50 €
  (49,99 nella barra del sito), ritiro in negozio. Nessun ordine di gruppo, listino o fattura al
  gruppo. Interessano solo «Uniforme Scout AGESCI» (circa 50 articoli, con taglie e prezzo che
  cambia con la taglia) e «Distintivi AGESCI» (circa 175, prezzo unico 1–2 €).
- **Decisioni del maintainer (02/12):**
  - i distintivi della prima consegna li compra e consegna il gruppo, **fuori dall'app**; nell'app
    solo quello che pagano le famiglie: uniformi e distintivi persi da ricomprare;
  - **ordine cumulativo, i soldi passano dal gruppo**: le famiglie rimborsano con una quota;
  - gestisce **lo staff di ogni unità**: raccoglie e conferma le richieste dei suoi; l'ordine allo
    ScoutShop lo fa l'unità con la sua cassa, oppure gli ordini di più unità si uniscono in uno
    solo del gruppo, con la cassa di gruppo;
  - **quando si paga lo decide lo staff** per ogni ordine: prima di ordinare o alla consegna;
  - chiedono un articolo **i genitori** per il figlio/a minorenne e **i soci adulti** per sé, non i
    ragazzi/e minorenni;
  - **catalogo dal sito dello ScoutShop**, con il loro consenso (maintainer, 02/12: d'accordo, ma
    non tecnici, quindi niente elenco da parte loro): un pulsante «Aggiorna dal sito» legge le due
    categorie dall'API pubblica di WooCommerce (`/wp-json/wc/store/v1/products`, provata il 02/12:
    41 + 169 articoli, prezzo e disponibilità per ogni taglia), con una pausa tra le richieste;
    anteprima di nuovi, prezzi cambiati ed esauriti, applicata solo dopo la conferma; solo nome,
    taglie, prezzo, disponibilità e link (niente immagini né descrizioni); correggibile a mano; se
    il sito non risponde resta il catalogo già caricato;
  - il catalogo, uno solo per il gruppo, lo aggiornano dal sito e lo correggono **gli staff e i
    capigruppo**;
  - lo staff può **inserire una richiesta per conto di una famiglia** (a voce, telefono, carta): la
    famiglia la vede e ne riceve la quota.
- Flusso: richiesta (articolo, taglia, quantità) → lo staff conferma, anche correggendo il prezzo →
  quota alla famiglia, subito o alla consegna → «ordinato» (ordine dell'unità o del gruppo, uscita
  in prima nota) → «arrivato, pronto per il ritiro» (avviso alla famiglia) → «consegnato». Articolo
  mancante o prezzo diverso: quota non pagata corretta; se già pagata, rimborso parziale (c'è già)
  o quota in più.
- **Prima nota** (maintainer, 02/12): è il rimborso al costo di quanto anticipato dal gruppo, senza
  guadagno (spesso ci si rimette in commissioni), non una vendita: l'acquisto allo ScoutShop è
  un'uscita A.1 «Materie prime… merci», il rimborso delle famiglie un'entrata A.3 «Entrate per
  prestazioni e cessioni ad associati e fondatori» (maintainer, 02/12), con la ricevuta dell'app.
- **Dettagli decisi prima di partire** (maintainer, 02/12): la famiglia annulla da sola una
  richiesta finché lo staff non la conferma, poi la annulla lo staff finché l'ordine non è partito;
  la famiglia vede articolo, taglia, quantità, prezzo, stato e quota; avvisi (email e notifica)
  allo staff per una nuova richiesta e alla famiglia per conferma, pronta per il ritiro, annullata
  o cambiata; promemoria allo staff per le richieste da confermare da più di 7 giorni; la quota è un
  tipo nuovo «ScoutShop», senza sconto famiglia, con scadenza dello staff e i promemoria delle
  quote, incassata in A.3 «Rimborso ordini ScoutShop»; all'invio dell'ordine lo staff scrive
  l'importo pagato davvero (proposta la somma dei prezzi), data, cassa e, se vuole, la foto della
  fattura: uscita A.1 «Acquisti per ordini ScoutShop».
- **Corretto il 02/12 (DEC-496)** (segnalato dal maintainer in verifica, 02/12): l'anteprima di «Aggiorna dal
  sito» al primo caricamento è incomprensibile. Il catalogo è vuoto, quindi tutti i circa 210
  articoli finiscono in una sola riga «Nuovi: …» separata da virgole
  (`CatalogoShop.vue`, `scoutshop/sito.anteprima`). Proposta: al primo caricamento solo i conteggi
  per categoria (uniformi, distintivi) con l'elenco apribile in tabella (nome, taglie, prezzo); negli
  aggiornamenti successivi una sezione apribile per tipo di cambiamento (nuovi, prezzi, esauriti,
  tolti) con il numero nel titolo e una riga per articolo.
- **Corretto il 02/12 (DEC-496)** (segnalato dal maintainer in verifica, 02/12): nel catalogo taglie e prezzi non
  si leggono («42 37,80 € · 44 37,80 €…», taglie nell'ordine del sito: 62, 58, 60, 64, 42…).
  Proposta: taglie in ordine (numeri crescenti, poi le altre), raggruppate quando hanno lo stesso
  prezzo: «taglie 42–48: 37,80 € · 50–54: 38,50 € (52 esaurita)»; un prezzo unico senza taglie
  resta com'è.
- **Rifatto il 02/12 (DEC-496)** (maintainer in verifica, 02/12): la richiesta della famiglia («Uniformi e
  distintivi») va fatta come un negozio. Card per prodotto (anche senza immagini), si sceglie la
  taglia, si aggiunge al carrello, poi si invia la richiesta. Oggi è un modulo con tre menu a
  tendina (per chi, cosa, articolo) e un articolo per volta. Deciso dal maintainer (02/12):
  - **un carrello per la famiglia**: aggiungendo un articolo si scelgono taglia e per chi (un
    figlio/a o sé); con un solo socio la scelta non compare; l'invio fa una richiesta per riga;
  - **per cercare**: due schede, Uniforme e Distintivi, ricerca per nome e, per i distintivi, un
    filtro per branca (L/C, E/G, R/S, ricavata dal nome), di base quella del figlio/a; ciò che è
    solo di una branca che il gruppo non ha (nessuna unità attiva) non compare;
  - **il carrello vive nella pagina**: chiudendo prima di inviare si perde; nulla sul telefono
    né sul server finché non si invia;
  - **un gruppo «ScoutShop» nel menu principale** (maintainer, 02/12): Negozio, Le mie richieste,
    Richieste da gestire e Catalogo (questi due per staff e capigruppo); tolte le voci nel menu
    del profilo e in Gestione economica.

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

**D11. Gestione economica e Modello D completo** (maintainer, 02/12: analizzare tutta la gestione
economica con il nuovo vademecum AGESCI e arrivare a produrre il Modello D). Oggi l'app prepara
solo i totali per riga da ricopiare sull'app nazionale (scheda «Rendiconto» della Prima nota,
`cassa.servizi.modello_d`); DEC-06 e DEC-254 dicono che il rendiconto ufficiale resta fuori
dall'app: produrlo è una decisione nuova, che cambia queste due.

1. **Vademecum aggiornato al 22/10/2026, vale dal bilancio 2025/26** (maintainer). Rispetto a
   quello 2024–2025 che l'app usa: tutta la sezione B (attività diverse) è grigia, entrate e
   uscite; voci scout nuove in uscite A.5 («Offerta per uso Parrocchia», «Donazione») e D.1–D.3
   («Interessi passivi», «Ritenute, spese varie», «Imu, manutenzioni immobili uso investimento,
   spese condominiali»); le sezioni di investimenti e disinvestimenti in immobilizzazioni e
   finanziamenti (4 righe per parte), che l'app non ha. Va un file `modello_d_2025_2026.json`;
   oggi però l'app usa sempre il catalogo più recente, qualunque anno si chieda, e il rendiconto
   dice sempre «2024-2025»: il catalogo va scelto per anno.
2. **Saldi di inizio e fine anno**: il rendiconto mostra solo i saldi di oggi; servono cassa e
   banca al 1/10 e al 30/09 (da decidere dove va PayPal).
3. **Rettifiche delle verifiche di cassa**: restano fuori dai totali (DEC-154), quindi saldo
   iniziale + entrate − uscite non torna con il saldo finale. Da decidere come trattarle.
4. **Anno precedente, avanzo/disavanzo, stampa**: il modulo ufficiale ha l'anno precedente
   accanto; l'app non calcola il risultato e non esporta (né PDF né Excel).
5. **Storni datati oggi**: annullare un pagamento o stornare un movimento dopo il 30/09 mette il
   negativo nel nuovo anno e l'originale resta nel vecchio (`cassa.servizi.storna`).
6. **Uscite che l'app non registra da sola**: anticipo a BuonaCaccia (solo una data, DEC-89 dice
   A.2), censimenti versati a nazionale, zona e regione (U:A.5), quota di formazione capi; per un
   evento di autofinanziamento nessuno propone la riga C.2; i rimborsi spese ai capi non si
   collegano a un evento, quindi mancano nel suo rendiconto.
7. **Restituire una quota a una famiglia**: non c'è; solo annullare il pagamento o un'uscita a
   mano.
8. **Estratto conto e giroconti in entrata**: un versamento di contanti o un trasferimento da
   PayPal registrato come giroconto non si abbina alla riga dell'estratto; l'unica via è un
   «nuovo movimento», che lo conterebbe due volte.
9. **Pagamenti fuori dalla prima nota**: un pagamento registrato senza la cassa adatta (per
   esempio PayPal senza la sua cassa) resta fuori finché non si riporta.
10. **Righe senza voce scout** (per D3): una riga con voci scout si sceglie solo per voce; la A.3
    ha solo «Quote raccolte per gestione basi», la A.1 delle uscite solo «acquisto materiale
    vario». Per gli ordini ScoutShop serve una voce dell'app sotto A.3 (come «Quota PayPal» sotto
    D.1).

**Decisioni del maintainer (02/12):**

- l'app produce **il Modello D completo** come quello ufficiale: tutte le sezioni, anno corrente e
  precedente, avanzo/disavanzo, cassa e banca a inizio e fine anno; in **PDF ed Excel**, da
  allegare e da cui ricopiare sull'app nazionale (cambia DEC-06 e DEC-254);
- **PayPal** sta con la banca, nei «Depositi bancari e postali»;
- le **differenze di cassa** hanno una voce fissa dell'app, «Differenza di cassa»: l'ammanco in
  uscite A.5 «Uscite diverse di gestione», l'eccedenza in entrate A.10 «Altre entrate»; entrano
  nei totali e i saldi tornano (cambia DEC-154);
- uno **storno** prende la data dell'originale; se il suo anno è chiuso non si può (come oggi). Lo
  storno corregge un errore (soldi mai arrivati); quando i soldi tornano davvero alla famiglia si
  usa «Restituisci quota», qui sotto, con la data della restituzione;
- l'app registra da sola: l'**anticipo a BuonaCaccia** quando lo staff segna l'iscrizione pagata
  dal gruppo (A.2, DEC-89); il **versamento dei censimenti** a nazionale, zona e regione (A.5),
  proposto dalle quote di censimento incassate; la **quota di formazione capi** pagata dal gruppo
  [voce da verificare: proposta A.2 «Consulenze tecniche, formazione…»]; per un evento di
  **autofinanziamento** entrate e uscite propongono la riga C.2;
- **restituire una quota** a una famiglia, in tutto o in parte, con importo e motivo, dalla quota
  pagata: un importo negativo nella stessa voce di entrata dell'incasso (come lo storno), la quota
  torna dovuta per la differenza, email alla famiglia; **data: il giorno della restituzione**
  (oggi o scelto), così resta nell'anno in cui i soldi escono e torna con l'estratto conto;
- l'**anno precedente** del primo anno (2025/26, non in prima nota) si carica da un file
  esportato dall'app nazionale [da verificare: che formato dà; serve un esempio dal maintainer].

- **correzioni approvate**: voci del Modello D in base all'anno del bilancio (punto 1); un
  giroconto in entrata si abbina alla riga dell'estratto conto, senza contarlo due volte (punto
  8); avviso per i pagamenti rimasti fuori dalla prima nota (punto 9); il rimborso spese a un capo
  si collega a un evento ed entra nel suo rendiconto (punto 6); voci dell'app «Rimborso ordini
  ScoutShop» in entrate A.3 e «Acquisti per ordini ScoutShop» in uscite A.1 (punto 10, per D3).

**D12. Movimenti da PayPal, POS Nexi e altre banche** (maintainer, 02/12). Oggi l'estratto conto
si legge solo nel formato «Lista movimenti» di Intesa Sanpaolo (`banca/estratto.py`).

- **PayPal Business**: lettore del file «Attività» sulla cassa PayPal (DEC-254). La commissione
  reale diventa la «Trattenuta PayPal»; i pagamenti «in verifica» (DEC-255) si abbinano dal file; il
  trasferimento in banca è il giroconto di DEC-465; il saldo su ogni riga permette il controllo dei
  saldi. [da verificare sui file: intestazioni in italiano e in inglese a seconda della lingua del
  conto]
- **POS Nexi**: non è una cassa. Nexi accredita in banca un importo unico per più incassi, già senza
  commissioni; il file Nexi serve a scomporre quell'accredito dell'estratto Intesa nei singoli
  pagamenti (quote pagate con carta) e nella commissione. [da verificare sui file: quale rapporto,
  «transazioni» e/o «accrediti»]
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
- **Serve dal maintainer**: export PayPal e Nexi in `ignored/`, su un periodo con qualche
  movimento e almeno un trasferimento o accredito in banca. Nel repository solo file di prova
  inventati.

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

| Desiderata | Cosa                                                                             | Issue                                                                      | Analisi | Release                                                                                 |
| ---------- | -------------------------------------------------------------------------------- | -------------------------------------------------------------------------- | ------- | --------------------------------------------------------------------------------------- |
| D1         | «La mia tribù»: colore della branca, nome di chi ha il totem a scelta del gruppo | [#128](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/128) | DEC-454 | [v1.62.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.62.0) |
| D2         | Modulo privacy: censiti nell'anno, scadenza con promemoria                       | [#129](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/129) | DEC-455 | [v1.62.1](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.62.1) |
| D4         | Censimento: tabella di riscontro e delegato censimenti                           | [#132](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/132) | DEC-458 | [v1.64.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.64.0) |
| D5.1       | Crescere protetti: niente confidenze nelle note, testo fuori dal registro        | [#130](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/130) | DEC-456 | [v1.63.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.63.0) |
| D5.2       | Crescere protetti: «A chi rivolgersi»                                            | [#131](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/131) | DEC-457 | [v1.63.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.63.0) |
| D6         | Pagina «Verbali» divisa per riunione, filtro per anno                            | [#134](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/134) | DEC-460 | [v1.65.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.65.0) |
| D7         | Prima nota: spostare movimenti nella cassa giusta                                | [#137](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/137) | DEC-462 | [v1.67.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.67.0) |
| D8         | Prima nota: i soldi di ogni unità nel conto comune                               | [#138](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/138) | DEC-463 | [v1.68.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.68.0) |
| D9         | Pagamento segnalato su quote già pagate: collegarlo alla ricevuta                | [#139](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/139) | DEC-464 | [v1.69.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.69.0) |

Le valutazioni e le scelte di ciascuno sono nella issue e nella decisione dell'analisi.

## Chiuse

| Issue                                                                      | Titolo                                                                                                                                                                                                                                            | Release                                                                                 |
| -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- |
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
