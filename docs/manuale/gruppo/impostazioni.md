# Impostazioni

Nel menu, in **Amministrazione**, tocca **Impostazioni**. Ogni riquadro lo vede chi lo può
cambiare: i capigruppo e l'amministratore tecnico il sito, le email e le pagine legali; solo
i capigruppo l'intestazione delle stampe; i capigruppo e il tesoriere di gruppo i pagamenti.

:::{container} schermate
![Le impostazioni sul telefono](../img/gruppo/impostazioni-telefono.png){.telefono width="30%"}
![Le impostazioni sul computer](../img/gruppo/impostazioni-computer.png){.computer width="65%"}
:::

## Nome e titolo del sito

Il nome e la sigla del sito e del gruppo, il **titolo completo** (nella barra in alto), il
**titolo breve** (nella scheda del browser) e una **riga del piè di pagina** facoltativa.
Nei titoli puoi usare i segnaposto tra parentesi quadre, come [Nome sito], [Gruppo] o
[Pagina corrente] (l'elenco è in **Cosa puoi scrivere tra parentesi quadre**); sotto ogni
campo vedi come diventa. Questi nomi servono solo per il titolo: i dati ufficiali sono più
sotto.

Con [Release] nella riga del piè di pagina si legge la versione dell'app aperta su quel
telefono o computer, per esempio v1.18.1: è utile quando qualcuno segnala un errore. Un
telefono non ancora aggiornato mostra il numero vecchio. Con [Release server] si legge invece la
versione installata sul server, solo dopo l'accesso. La riga si vede anche prima: con [Release] la
versione la legge anche chi non ha un account.

L'app [si aggiorna da sola](../introduzione.md#quando-esce-una-versione-nuova) quando si apre o è
bloccata. Se mentre la si usa il telefono o il computer è rimasto indietro, nel piè di pagina compare a chi è entrato
il pulsante **Aggiorna**, anche se non usi questi segnaposto. Quando il browser ha già scaricato la nuova
versione, al suo posto compare un riquadro in basso con **Aggiorna** e **Più tardi**: uno solo
alla volta. Se tocchi **Più tardi**, torna il pulsante nel piè di pagina.

Il **Link per le segnalazioni** è dove porta **Apri una segnalazione** nella pagina
[Informazioni](../introduzione.md#se-qualcosa-non-va): un modulo o una pagina del gruppo, con un
indirizzo che inizia con `https://`. Se lo lasci vuoto, porta alle segnalazioni pubbliche del
progetto su GitHub. **Scrivi al gruppo** usa invece l'email del gruppo scritta nei dati ufficiali:
se manca, quella voce non compare.

## Intestazione delle stampe

I dati ufficiali del gruppo, sui moduli da firmare (come la scheda sanitaria) e sulle
ricevute: denominazione sociale, codice fiscale, partita IVA (se il gruppo ce l'ha), sede,
contatti, iscrizione al RUNTS (il Registro unico nazionale del Terzo settore) e il **logo** (PNG o
JPEG). Denominazione e codice fiscale arrivano da BuonaStrada; se li correggi qui, l'importazione
non li cambia più. La partita IVA da BuonaStrada non arriva: la scrivi solo qui.

## Testi della scheda sanitaria

La scheda sanitaria stampata (vedi [Scheda sanitaria](../capo/sanitaria)) ha, sopra le firme,
una dichiarazione e un consenso al trattamento dei dati. In **Testi della scheda sanitaria**
un capogruppo li cambia e tocca **Salva**; **Torna al testo di base** rimette quelli del
modello del gruppo.

## Volantino della lista d'attesa

**Invita nel gruppo** (vedi
[Invitare altre famiglie](../genitore/lista-attesa.md#invitare-altre-famiglie)) offre a tutti
un volantino da stampare con il QR code della lista d'attesa. In **Volantino della lista
d'attesa** un capogruppo ne cambia il testo e tocca **Salva**; **Torna al testo di base**
rimette quello proposto dall'app. Nel testo puoi scrivere **[Gruppo]** e **[Sigla gruppo]**,
che sul volantino diventano il nome e la sigla del gruppo; una riga vuota separa i paragrafi.
**Scarica il volantino** mostra com'è venuto.

:::{container} schermate
![Il testo del volantino nelle impostazioni, sul telefono](../img/gruppo/volantino-telefono.png){.telefono width="30%"}
![Il testo del volantino nelle impostazioni, sul computer](../img/gruppo/volantino-computer.png){.computer width="65%"}
:::

## Auguri di compleanno

Il giorno del compleanno, alle 8, ragazzi/e e capi che hanno attivato le
[notifiche](../genitore/notifiche.md) ricevono gli auguri sul telefono. In **Auguri di compleanno**
(gruppo **Testi**) un capogruppo o l'amministratore tecnico ne cambia il testo e tocca **Salva**;
**Torna al testo di base** rimette «Tanti auguri, [Nome]!». **[Nome]** diventa il nome di battesimo di
chi compie gli anni e deve esserci, altrimenti il testo non si salva. È una notifica: niente
grassetto né a capo, al massimo 200 caratteri.

## Pagamenti

Come le famiglie possono pagare: accendi i modi che il gruppo accetta.

- **Contanti, ai capi** e **Carte di credito o di debito, ai capi**;
- **Bonifico**: IBAN, intestatario e, se vuoi, banca e BIC/SWIFT (per i bonifici dall'estero);
- **PayPal**: il link del gruppo (per esempio https://paypal.me/nome: l'app aggiunge in fondo
  l'importo) e la **quota aggiuntiva** per i costi di PayPal: nessuna, fissa, in percentuale
  o a fasce di importo (con quanto si aggiunge **oltre** la fascia più alta). Sotto vedi un
  esempio di quanto paga una famiglia. Più in basso la **commissione di PayPal**, cioè quanto
  trattiene PayPal (percentuale più parte fissa; per i conti business in Italia di solito
  3,4 % + 0,35 €): serve solo a proporre commissione e accreditato quando registri a mano un
  pagamento PayPal.

:::{container} schermate
![I pagamenti nelle impostazioni, sul telefono](../img/gruppo/impostazioni-pagamenti-telefono.png){.telefono width="30%"}
![I pagamenti nelle impostazioni, sul computer](../img/gruppo/impostazioni-pagamenti-computer.png){.computer width="65%"}
:::

Le famiglie vedono, nelle loro quote, solo i modi accesi. La prima volta che accendi PayPal,
l'app crea in prima nota il conto PayPal, con saldo zero da oggi.

Quando qualcuno cambia l'IBAN, l'intestatario o PayPal, tutti i capigruppo ricevono un'email e una
notifica con chi l'ha fatto e che cosa è cambiato, anche il capogruppo che ha fatto la modifica.
La modifica vale subito: se non ve l'aspettavate, controllate qui e chiedete a chi l'ha fatta.

### PayPal nell'app

Un gruppo con un conto **PayPal Business** può collegarlo: le famiglie pagano le quote
dall'app, e pagamento, ricevuta e prima nota si registrano da soli, con la commissione vera
di PayPal. Lo collegano i capigruppo, il tesoriere di gruppo e l'amministratore tecnico.

1. In **PayPal nell'app** tocca **Collega PayPal**.
2. Scrivi il **Client ID** e il **Secret** dell'app creata su developer.paypal.com (come si crea
   è nella guida di installazione; di solito lo fa l'amministratore tecnico).
3. Tocca **Prova e collega**: se PayPal accetta le credenziali, il conto è collegato.

:::{container} schermate
![PayPal nell'app, sul telefono](../img/gruppo/impostazioni-paypal-telefono.png){.telefono width="30%"}
![PayPal nell'app, sul computer](../img/gruppo/impostazioni-paypal-computer.png){.computer width="65%"}
:::

Con il conto collegato il link non si usa più. In **Cosa pagano in più le famiglie per PayPal**
scegli tra:

- **la quota aggiuntiva scelta qui sopra**, come con il link (anche nessuna): è la scelta
  iniziale. Quello che PayPal trattiene in più è un costo del gruppo;
- **la commissione esatta di PayPal**: la famiglia la paga in più, perché al gruppo arrivi tutta
  la quota. Controlla che la **commissione di PayPal** nei Pagamenti sia quella del vostro conto.

In prima nota va comunque la commissione vera, presa da PayPal. Con **Scollega** si torna a come
era prima.

**Pagamenti da controllare** compare solo quando serve (al tesoriere di gruppo arriva anche
un'email): per esempio una quota pagata su PayPal mentre un capo la registrava in contanti. Tocca
**Restituisci su PayPal** per ridare tutto a chi ha pagato, oppure **L'ho sistemato a mano**.

## Età delle branche

Nel gruppo **Gruppo**, **Età delle branche** dice fino a che età, compresa, si sta in ogni branca:
colora la tabella «Età nei prossimi anni» ([Soci e genitori](../capo/persone.md)) della pagina
Soci. All'inizio sono: Lupetti e Coccinelle fino a 11 anni,
Esploratori e Guide fino a 15, Rover e Scolte fino a 21. Un capogruppo o l'amministratore tecnico
le cambia e tocca **Salva**; devono crescere da una branca all'altra. L'età è l'anno meno l'anno
di nascita. Sono diverse dalle età di ogni unità per la lista d'attesa, che si cambiano nella
pagina dell'unità.

## Modelli delle email

Ogni email che l'app manda ha un modello. Nelle Impostazioni tocca **Modelli delle email**: si
apre la pagina con i modelli divisi per argomento (account e accesso, iscrizioni, eventi e
riunioni, quote e spese…), tutti chiusi. Tocca un argomento per aprirlo (quello aperto prima si
chiude): accanto al nome vedi quanti modelli contiene e quanti hai personalizzato o sono da
correggere. Tocca il modello da cambiare.

1. Cambia l'**Oggetto** e il **Testo** con l'editor (grassetto, elenchi, link, tabelle,
   immagini).
2. I **segnaposto** si inseriscono toccandoli; quelli indispensabili (per esempio il link o il
   codice) devono restare: se ne manca uno, il modello non si salva.
3. Tocca **Anteprima** per vederla con dati di esempio, poi **Salva**.

Con **Torna al testo di base** annulli le tue modifiche. Il **Piè di pagina comune delle
email**, in cima alla stessa pagina (per esempio con il logo) si aggiunge a tutte le email, tranne quelle in cui lo togli
dal loro modello.

### L'editor di testo

È lo stesso nei modelli, nel piè di pagina e nella privacy policy e nei termini, e in tutti gli
altri testi dell'app (verbali, ordine del giorno, libro delle cerimonie, progetto del capo…).

- **Stile**: il menu all'inizio della barra dice com'è il paragrafo dove sei e lo cambia:
  **Paragrafo**, **Titolo 1**, **Titolo 2**, **Titolo 3**, **Paragrafo in risalto** (in un
  riquadro colorato), **Citazione** (rientrata, in corsivo) e **Nota in piccolo** (caratteri più
  piccoli e grigi, per le avvertenze). Gli stili si vedono uguali nell'app, nelle email e nei PDF.
- **Barrato** e **Linea di separazione**: il primo accanto al sottolineato, la seconda accanto
  alla tabella.
- **Allineamento**: con i tre pulsanti accanto agli elenchi metti il paragrafo a sinistra, al
  centro o a destra; vale anche per un'immagine dentro il paragrafo (per esempio il logo al
  centro).
- **Dimensione di un'immagine**: toccala; sotto i pulsanti compaiono **Piccola**, **Media**,
  **Grande** e **Originale**. Sul computer puoi anche trascinare uno degli angoli in basso.
  Nelle email un'immagine non è mai più larga del messaggio, anche sul telefono.
- **HTML**: il pulsante **HTML** mostra il codice del testo, da modificare a mano; toccalo di
  nuovo per tornare all'editor. Restano solo gli elementi che le email possono contenere
  (paragrafi e i loro stili, titoli, grassetto, corsivo, sottolineato, barrato, elenchi, link,
  tabelle, linee, immagini caricate nell'app e allineamento): il resto si toglie, e l'editor ti dice cosa ha tolto.

:::{container} schermate
![Il piè di pagina delle email con il logo, sul telefono](../img/gruppo/editor-testo-telefono.png){.telefono width="30%"}
![Il piè di pagina delle email con il logo, sul computer](../img/gruppo/editor-testo-computer.png){.computer width="65%"}
:::

## Chi riceve le email

Quando inizi a usare l'app, le email non arrivano a nessuno: puoi importare i dati e
preparare tutto con calma. In **Chi riceve le email** accendi un gruppo alla volta, quando
gli hai presentato l'app: prima **Capi**, poi **Genitori** e **Ragazzi/e**.

- Finché un gruppo è spento, le email per lui non partono e non vengono tenute da parte:
  accendendolo non arrivano promemoria vecchi. Accanto al gruppo vedi quante non sono partite.
- Chi è in più gruppi, per esempio un capo che è anche genitore, le riceve se almeno uno è
  acceso.
- Partono sempre, a chiunque: i codici per entrare, il cambio della password, gli **inviti**
  (puoi invitare i capi anche prima di accendere i loro avvisi) e le email dell'iscrizione
  dall'app, della lista d'attesa e del [Babbo Natale segreto](../babbo-natale).

## Funzioni facoltative

Alcune funzioni il gruppo può decidere di non usarle. In **Funzioni facoltative** i
capigruppo e l'amministratore tecnico le accendono e le spengono con un interruttore; quando
aggiorni l'app, una funzione nuova di questo tipo arriva **spenta**.

- Spenta, la funzione sparisce per tutti: niente voce nel menu, niente email né notifiche, e
  i suoi modelli di email non compaiono in **Modelli delle email**.
- Quello che contiene non si perde: riaccendendola torna tutto com'era.

Oggi ci sono il [Babbo Natale segreto](../babbo-natale), il libro delle
[cerimonie e tradizioni](../cerimonie), gli [ordini allo ScoutShop](../scoutshop) di uniformi e
distintivi, l'**IA per l'estratto conto** (sotto) e gli **account dei ragazzi/e sotto i 14 anni
dal link personale** ([il link personale](../capo/persone)): accesa, lo staff dell'unità o un
capogruppo può segnare nella scheda di un ragazzo/a sotto i 14 anni l'**Autoiscrizione**, se i
genitori l'hanno autorizzata per iscritto (l'autorizzazione firmata la conserva il gruppo). Chi ha
Google Workspace può accendere anche le [mailing list con i gruppi Google](mailing-list).

## Immagini della Progressione

Le immagini di tappe, momenti, Promessa, specialità, brevetti e delle barrette di capo e vice capo
squadriglia che si vedono nella
[Progressione Personale](../capo/progressione) vengono dal sito dello ScoutShop Campania e restano sul
server del gruppo. Le aggiornano i capigruppo e l'amministratore tecnico, quando serve (la prima
volta dopo l'installazione, poi se cambia qualche distintivo):

1. In **Immagini della Progressione** (gruppo **Gruppo**) tocca **Aggiorna dallo ScoutShop**.
2. Controlla l'anteprima: per ogni voce c'è il distintivo trovato. Se uno manca o è sbagliato,
   scegli tu quello giusto: la scelta resta anche per le volte dopo.
3. Tocca **Applica**: le immagini si scaricano anche se lasci la pagina.

L'abbinamento serve anche a sapere quanti distintivi ci sono in deposito. Senza immagini la
Progressione funziona lo stesso.

## Servizio di intelligenza artificiale

Serve all'**IA per l'estratto conto** ([estratto conto](estratto-conto)): per il file di una
banca che l'app non conosce, propone quali colonne sono data, descrizione e importi; per le righe
che l'app non sa dove mettere, propone la voce del Modello D. In **Servizio
di intelligenza artificiale** i capigruppo e l'amministratore tecnico scelgono:

- **Claude (Anthropic)**, con la chiave del gruppo; il modello si può lasciare vuoto;
- oppure un servizio **compatibile con OpenAI**, anche installato su un computer del gruppo
  (per esempio Ollama): l'indirizzo, il modello e, se serve, la chiave.

La chiave si conserva cifrata e non si vede più; per cambiarla scrivine una nuova. Il servizio
lo paga il gruppo. Per il formato all'IA vanno solo i nomi delle colonne e due righe in cui ogni
testo è sostituito da «testo»: restano date e importi, nessun nome né causale. Per le voci va il
testo delle righe senza i nomi delle persone del gruppo, gli IBAN, i codici fiscali, le email e i
numeri lunghi. Il nome di chi non è in anagrafica (un nonno che paga, un fornitore) l'app non lo
riconosce: può arrivare al servizio. Accenderla è una scelta della Comunità capi.

## Privacy policy e termini

Le pagine pubbliche linkate in fondo a ogni pagina. Partono da un testo di base: cambialo con
l'editor e tocca **Pubblica**. Fallo controllare a chi segue la privacy per il gruppo prima di
considerarlo definitivo. Quando pubblichi una nuova privacy policy, a tutti ricompare
l'avviso sui cookie.
