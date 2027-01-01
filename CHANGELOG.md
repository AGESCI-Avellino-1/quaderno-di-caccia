# Novità del Quaderno di Caccia

Le novità di ogni versione, dalla più recente. `scripts/aggiorna.sh` mostra le sezioni tra la
versione installata e quella nuova prima di chiedere se aggiornare. Il dettaglio di ogni
versione, con il manuale in PDF, è nella pagina
[Releases](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases).

## 2.39.0 — 1 gennaio 2027

### Novità

**L'app si aggiorna da sola** ([#239](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/239)): quando si apre, o quando è bloccata e ci si torna, installa la versione nuova prima di chiedere accesso, PIN o passkey, con una barra di avanzamento. Mentre la si usa resta l'avviso con **Aggiorna**. Senza rete si apre la versione che c'è.

**Chi ha ancora una versione vecchia** vede, al posto delle pagine, l'invito ad aggiornare. Serve solo questa volta: dalla 2.39.0 in poi l'app fa da sé.

**Da sapere**: le novità che chiedono di fare qualcosa compaiono una volta sola dopo l'accesso, a chi riguardano, con **Ho capito**. La prima ricorda ai capi di confermare che partecipano ai campi e alle uscite.

**Versioni dell'app sui dispositivi**: l'amministratore tecnico vede in **Aggiornamenti** quanti dispositivi usano ogni versione.

**Cambio del PIN**: corretto un raro caso in cui, cambiando il PIN, tornava valido quello di prima.

Aggiornate le librerie.

### Aggiornare

- Nessuna operazione sul server.
- Avvisa il gruppo: se l'app non si aggiorna da sola, toccare **Aggiorna** in fondo alla pagina; se il pulsante non c'è, chiudere del tutto l'app e riaprirla.

## 2.38.0 — 31 dicembre 2026

### Novità

**Correzioni di sicurezza, seconda parte**: consigliamo a tutti i gruppi di aggiornare appena possibile.

**Rientrare nell'app**: con questa versione può servire un nuovo accesso. I dati e le modifiche non ancora inviate restano sul telefono. Se le notifiche si spengono, l'app propone di riattivarle.

**Capi al campo**: la scheda sanitaria di un capo, anche nella busta per l'ospedale, si legge solo se quel capo ha confermato che partecipa, dalla pagina dell'evento. Può confermare anche un capogruppo per lui.

**Avvisi**: i capigruppo ricevono un'email e una notifica quando cambiano l'IBAN, PayPal o il server della posta. Chi cambia password o passkey riceve un'email.

**Mailing list**: un nuovo indirizzo vale solo dopo che la persona ha aperto il link ricevuto per email, entro 3 giorni.

**Verifica di cassa**: se registri un movimento con una data precedente all'ultima verifica, l'app lo dice e la cassa resta **Da verificare di nuovo** fino alla prossima.

**Anno chiuso**: blocca anche date, luogo, inviti, presenze e verbali degli eventi di quell'anno. Le quote già emesse si possono sempre pagare.

**Fascicolo completo**: prima di scaricarlo, il capogruppo vede l'elenco delle voci che di solito il ragazzo e i genitori non leggono.

**Pannello di amministrazione**: si apre solo dall'app e chiede di confermare chi sei.

**Documenti sulla cartella Drive**: quelli nuovi vanno in due sottocartelle, e i nomi dei documenti sanitari non dicono più di chi sono.

### Aggiornare

- Prima dei prossimi campi e uscite, chiedi ai capi di confermare che partecipano: vale anche per gli eventi già in programma.
- Dopo l'aggiornamento lancia `scripts/permessi.sh`, senza sudo: toglie agli altri utenti del server l'accesso alle chiavi. Dagli aggiornamenti successivi parte da solo.
- Se aggiorni dalla pagina dell'app, rilancia una volta `sudo scripts/installa-servizio.sh`.
- Controlla chi è membro del Drive condiviso: può aprire tutti i file salvati dall'app. Vedi la guida, pagina **Archivio**.
- I backup non contengono più gli accessi aperti: dopo un ripristino tutti devono entrare di nuovo.

## 2.37.1 — 31 dicembre 2026

### Novità

**Correzioni di sicurezza**: consigliamo a tutti i gruppi di aggiornare appena possibile.

**Uscire dall'app**: se esci, o sbagli il PIN 5 volte, mentre il telefono è senza rete, per rientrare serve internet. La pagina di accesso lo dice, con il pulsante **Riprova**.

**Immagini**: si caricano JPEG, PNG e WebP. GIF, BMP e TIFF non si caricano più, e nemmeno le immagini con una risoluzione troppo alta. Le foto dei telefoni vanno bene come prima.

### Aggiornare

- Niente da fare a mano.
- L'app usa al massimo 2 GB di memoria e l'invio delle email 1 GB. Se il server ne ha meno di 4 GB o vuoi altri limiti, cambia `QDC_MEMORIA_WEB` e `QDC_MEMORIA_POSTA` in `.env`.

## 2.37.0 — 31 dicembre 2026

### Novità

**ScoutShop, numero sul Catalogo**: il menu mostra agli staff e ai capigruppo quante novità del sito ci sono da guardare, cioè gli articoli nuovi e quelli corretti a mano che sul sito sono cambiati.

**«Visto»**: nel catalogo, accanto ad **Applica**, spegne il numero per tutti senza aggiungere niente, fino alla prossima novità. Gli articoli visti restano nell'anteprima e si possono aggiungere dopo. Anche l'email della notte non ripete più quello che è già stato visto.

### Aggiornare

- Niente da fare a mano.

## 2.36.0 — 30 dicembre 2026

### Novità

**Permessi e privacy, revisione generale**: ognuno vede e cambia solo quello che gli serve per il ruolo che ha oggi. Un incarico rimasto aperto non conta più quando la persona lascia il gruppo, e un capo non ancora registrato su BuonaStrada non apre dati riservati.

**Chi vede cosa**: in **Amministrazione** i capigruppo trovano, per ogni tipo di dato, chi lo legge e chi lo cambia. Le risposte vengono dalle regole che l'app applica davvero.

**Busta per l'ospedale**: chi gestisce un campo o un'uscita scarica sul telefono, da tre giorni prima, le schede sanitarie complete dei partecipanti e le scansioni di tessera sanitaria e documento dei ragazzi. Si legge senza rete e si cancella da sola il giorno dopo la fine.

**Scheda sanitaria dei capi**: la leggono il capo stesso, i capigruppo e, nei giorni di un campo o di un'uscita, chi li gestisce. Non più tutta la Comunità capi.

**Famiglie**: ogni genitore vede e cambia solo i propri recapiti; dell'altro vede il nome. Se un figlio maggiorenne non sceglie che cosa mostrare ai genitori, sei mesi dopo i 18 anni questi vedono solo le quote.

**Importazione da BuonaStrada**: se un genitore non è più nell'esportazione, l'app chiede se tenerlo o toglierlo. L'anteprima elenca anche gli incarichi che finiscono.

**Consensi**: li scrivono i genitori o il maggiorenne; lo staff solo indicando la data del modulo firmato.

**Conservazione dei dati**: ogni dato ha una durata scritta, e un lavoro settimanale toglie quelli scaduti.

**Scheda di BuonaCaccia in PDF**: dopo averla compilata su BuonaCaccia puoi caricare il PDF nell'iscrizione. Resta nel fascicolo, al posto delle risposte scritte nell'app.

**Impersona**: sotto i risultati compare chi non ha ancora un account, con lo stato dell'invito.

### Aggiornare

- Il link del calendario ora cambia quando scolleghi un dispositivo o cambi la password: se il calendario sul telefono smette di aggiornarsi, aggiungilo di nuovo dalla pagina **Calendario**.
- Le copie salvate sui telefoni si svuotano una volta: con la rete, riscarica **Al campo**. Le modifiche non ancora inviate restano.
- La prima importazione da BuonaStrada può elencare genitori non più presenti: scegli per ognuno.
- La pulizia dei dati scaduti cancella per sempre: prima di aggiungerla ai lavori programmati, lancia `applica_conservazione` senza `--applica` e guarda quanti dati toglierebbe.
- L'aggiornamento toglie dallo storico delle modifiche i valori riservati già scritti: non si può tornare indietro. Conserva il backup fatto prima.
- Sono cambiati i modelli per il reverse proxy (`nginx-host`, `apache-host`, `apache-vhost`): i link segreti restano fuori dai log. Rilancia `scripts/configure-prod.sh` e confronta il file.
- I testi delle email che hai personalizzato restano come li hai scritti.

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.36.0
```

Provata con i test, anche su PostgreSQL, e nel browser. Se qualcosa non va, segnalalo con una issue.

## 2.35.1 — 28 dicembre 2026

### Correzioni

**Mailing list, indirizzi Gmail**: lo stesso indirizzo Gmail scritto con o senza punti conta come uno solo. Prima chi era già nel gruppo con l'altra grafia poteva essere tolto per errore.

**Mailing list piccole**: l'app si ferma e chiede conferma anche quando uscirebbero tutti i membri di una lista piccola, non solo quando sono tanti.

**Mailing list appena create**: se il server si ferma mentre crea il gruppo su Google, al giro dopo l'app scrive prima chi può mandare messaggi e solo dopo aggiunge le persone.

**App bloccata**: aprendo l'app la tastiera del PIN non compare più da sola; tocca le caselle quando ti serve. Così chi sblocca con impronta o volto vede il pulsante **Aggiorna** in fondo.

**Aggiornamento del server**: lo script controlla prima che ci sia spazio per il backup e per la nuova versione, e se si interrompe non lascia l'app in manutenzione. Un backup non riuscito non lascia file a metà.

### Aggiornare

Le mailing list già collegate continuano da sole, senza confermarle di nuovo. Il controllo dello spazio vale dall'aggiornamento successivo a questo.

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.35.1
```

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 2.35.0 — 28 dicembre 2026

### Novità

**Eventi di BuonaCaccia archiviati**: se nessuno di quelli da iscrivere viene ammesso, l'evento si archivia da solo. Ai capi non compare più nel calendario, neanche in quello del telefono, né tra gli eventi, e non arrivano promemoria. Lo rimetti con un tocco, e torna da solo se qualcuno può di nuovo partecipare. Se chi era ammesso ha rinunciato, lo archivi tu dalla pagina dell'evento.

**Mostra archiviati**: nel **Calendario** e negli **Eventi** i capi possono rivedere anche quelli archiviati.

**Problemi con l'iscrizione**: un nuovo esito per chi è da iscrivere su BuonaCaccia. Chiede una nota con il problema avuto e cosa state facendo; la persona resta da iscrivere, con la nota in pagina e nel PDF, finché non segnate com'è finita.

### Aggiornare

Con l'aggiornamento si archiviano anche gli eventi che avevano già tutti gli esiti «Non ammesso».

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.35.0
```

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 2.34.1 — 28 dicembre 2026

### Novità

**Da iscrivere su BuonaCaccia: il motivo di chi non si può scegliere**. Se cerchi una persona che non rispetta i vincoli dell'evento, o che è già iscritta, l'app la mostra con il motivo, per esempio il livello di formazione troppo basso, invece di «Nessuno con questo nome». Da lì apri la sua scheda, se c'è un dato da correggere.

**Correggi un dato, più in vista**: nella scheda di una persona il riquadro **Dati di BuonaStrada** è ora nel gruppo **Dati**, e prima di tutto chiede di scegliere il dato da correggere.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.34.1
```

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 2.34.0 — 28 dicembre 2026

### Novità

**Da iscrivere su BuonaCaccia**: prima che si aprano le iscrizioni a un evento, i capi preparano chi va iscritto, soci e capi. Per chi non è capo si sceglie il capo unità di cui serve il codice socio.

**Una pagina con tutti gli eventi**: la nuova voce **Da iscrivere**, sotto **Eventi su BuonaCaccia**, mostra ogni evento che ha qualcuno da iscrivere, con il link, i codici socio e il giorno di apertura. Lo stesso elenco si scarica in PDF su carta intestata.

**Com'è andata**: dalla stessa pagina ogni capo segna se la persona è ammessa, in lista d'attesa o non ammessa. Per un minorenne ammesso o in lista d'attesa l'app registra l'iscrizione e avvisa la famiglia.

**Promemoria a chi fa l'iscrizione**: se per un evento c'è qualcuno da iscrivere, il promemoria elenca solo loro. Lo ricevono il capo unità indicato, il capo da iscrivere e gli altri capi che scegliete; il giorno dell'apertura arriva entro le 08:00.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.34.0
```

Il database si aggiorna da solo.

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 2.33.0 — 28 dicembre 2026

### Novità

**iPhone, pagina ingrandita**: dopo aver scritto in un campo la pagina restava più grande dello schermo, con il menu fuori vista. Su telefoni e tablet il testo dei campi ora è un po' più grande, così l'iPhone non ingrandisce più da solo.

**Presenze non salvate**: nella pagina di un evento, finché ci sono presenze o capi aggiunti da salvare, in fondo allo schermo resta una barra con **Salva le presenze**. Se esci senza salvare, l'app ti chiede cosa fare.

**Distintivi da consegnare, il foglio da stampare**: i distintivi uguali sono vicini. **(SD)** segna quelli per cui manca solo il distintivo, l'asterisco quelli non ancora comunicati. Quando lo scarichi puoi scegliere di aggiungere le immagini.

**Il Sentiero della mia squadriglia**: una nuova voce di menu per il capo squadriglia, con la tappa, gli impegni e le specialità di ogni squadrigliere e il suo Sentiero a portata di dito.

**Pista, Sentiero, Strada**: i ragazzi e le ragazze non leggono più «Progressione Personale», ma il nome che usano nella loro branca.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.33.0
```

Il database non cambia.

Provata con i test, anche su PostgreSQL; la correzione per l'iPhone non è ancora stata provata su un telefono vero. Se qualcosa non va, segnalalo con una issue.

## 2.32.0 — 27 dicembre 2026

### Novità

**Barrette di capo e vice capo squadriglia**: compaiono da sole tra i distintivi da consegnare quando li nomini, nella pagina, nel foglio da stampare e nella consegna dal deposito. La data di consegna è diversa da quella della nomina: l'app propone oggi e non accetta un giorno precedente all'incarico. Le vedono anche il ragazzo o la ragazza e i genitori, nella sua Progressione.

**Barrette al posto delle stelle**: se le immagini sono state scaricate, accanto ai nomi di capo e vice capo squadriglia c'è la barretta, ovunque prima c'era la stella.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.32.0
```

Il database si aggiorna da solo. Chi è già capo o vice capo squadriglia compare tra quelli da consegnare: se ha già la barretta, segna la consegna senza toccare il deposito. Per vedere le immagini delle barrette, dopo l'aggiornamento apri **Impostazioni**, **Immagini della Progressione**, e tocca **Aggiorna dallo ScoutShop**.

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 2.31.1 — 27 dicembre 2026

### Novità

**Distintivi da consegnare**: nell'app installata sul Mac **Scarica PDF** apriva una finestra bianca, anche se il file arrivava nei Download. Ora scarica il file senza aprire finestre.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.31.1
```

Nessuna modifica alle impostazioni né al database.

Provata con i test, non su un Mac. Se qualcosa non va, segnalalo con una issue.

## 2.31.0 — 27 dicembre 2026

### Novità

**Distintivi da consegnare più in vista**: per chi è in staff è la prima voce di **Progressione personale**, nella Home e nel menu, con il numero di quelli che mancano. Le unità collegate, o le più unità in cui si è in staff, stanno nella stessa pagina: si guardano insieme o una alla volta.

**Il foglio da stampare**: lo staff scarica il PDF dei distintivi da consegnare, con i pezzi da preparare, quanti ce ne sono in deposito e chi li deve ricevere, con una casella da spuntare. Prima le Promesse, poi le tappe, poi specialità e brevetti. Quelli non ancora comunicati ai ragazzi sono segnati.

**Progressione dell'unità**: accanto a ogni nome c'è il distintivo della tappa o del momento in cui si trova, se le immagini sono state caricate.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.31.0
```

Nessuna modifica alle impostazioni né al database.

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 2.30.1 — 27 dicembre 2026

### Novità

**Distintivi da consegnare**: come data della consegna l'app propone quella della conquista, invece di oggi. Si può sempre cambiare. Dopo una consegna simbolica propone ancora oggi.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.30.1
```

Nessuna modifica alle impostazioni né al database.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 2.30.0 — 27 dicembre 2026

### Novità

**Mailing list con i gruppi Google** (funzione facoltativa, arriva spenta): per chi ha Google Workspace con un dominio suo. Un indirizzo solo per lo staff, per i genitori di un'unità, per i rover e le scolte, per la Comunità capi e per tutti i genitori; con lo stesso indirizzo si condividono le cartelle di foto e video su Google Drive. Per ogni unità si sceglie il prefisso e quali mailing list creare. Chi c'è lo decide l'app e segue unità, incarichi e famiglie. I gruppi che ci sono già si collegano: l'app mostra chi entra e chi esce e non cambia niente prima della conferma.

**Le scelte di genitori e R/S**: in **Privacy e preferenze** ognuno può usare un'altra email solo per le mailing list, restare solo per foto e video o uscire. Capigruppo e amministratore tecnico vedono l'indirizzo di ognuno e, per assistenza, possono scriverne un altro.

**Distintivi da consegnare**: due elenchi nascono da soli dalla Progressione Personale, quelli già comunicati ai ragazzi e quelli che per ora sa solo lo staff. La consegna scala il distintivo dal deposito, se c'è; se non c'è si può segnare come simbolica. Il capo squadriglia può segnalare le specialità e i brevetti della sua squadriglia: entrano nella Progressione quando lo staff conferma.

**Immagini nella Progressione Personale**: specialità, brevetti, tappe, momenti e Promessa si vedono con la loro immagine, con una griglia per scegliere i prossimi. Le immagini si caricano una volta da **Impostazioni**, in **Immagini della Progressione**.

**Prima nota**: la cassa di un movimento si cambia anche da **Modifica…**, insieme agli altri dati.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.30.0
```

Il database si aggiorna da solo all'avvio. Le altre modifiche servono solo a chi vuole le mailing list: attivare due API di Google e dare un ruolo all'account di servizio, e aggiungere al cron le due righe di `aggiorna_gruppi_google` che sono in `deploy/cron/qdc.crontab`. I passaggi sono nella guida di installazione, in **Mailing list con i gruppi Google**.

Provata con i test, anche su PostgreSQL. Le chiamate a Google sono state provate con un gruppo di prova; l'aggiornamento completo dei gruppi solo con un Google simulato. Se qualcosa non va, segnalalo con una issue.

## 2.29.1 — 26 dicembre 2026

### Novità

**Foglio presenze da stampare**: le presenze già segnate nell'app escono con la X nella loro colonna; prima le caselle erano sempre vuote. Chi non è ancora segnato resta da compilare a mano. Il foglio, per eventi e riunioni, è ora su carta intestata del gruppo.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.29.1
```

Nessuna modifica alle impostazioni né al database.

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 2.29.0 — 26 dicembre 2026

### Novità

**Rimborso o credito per chi non partecipa più a un evento**: nelle quote della persona, **Se non partecipa più a un evento pagato** chiude in un solo passaggio le quote dell'evento, anche a rate. Si sceglie quanto rimborsare (dalla stessa cassa o da un'altra, anche con PayPal) e quanto lasciare come credito della famiglia; il resto lo trattiene il gruppo. Lo fanno i capigruppo e il tesoriere di gruppo; per gli eventi di unità anche lo staff, che può lasciare solo il credito.

**Il credito si usa da solo**: paga le prossime quote della famiglia, anche dei fratelli, a partire da quella che scade prima, e non scade. La famiglia riceve un'email con la ricevuta e vede il credito rimasto in **Le mie quote**.

**Prima nota**: sotto ogni cassa si vede quanto è a credito delle famiglie, e da lì si può rimborsare. I saldi non cambiano. Se il credito paga una quota di un'altra cassa, l'eventuale giroconto va registrato a mano.

**Chi lascia il gruppo**: se non ha fratelli nel gruppo, l'app avvisa il tesoriere e i capigruppo che il credito va rimborsato. Finché resta aperto, la persona non si può archiviare.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.29.0
```

Nessuna modifica alle impostazioni. Il database si aggiorna da solo all'avvio.

Provata con i test, anche su PostgreSQL. Il rimborso con PayPal è provato solo con un PayPal simulato. Se qualcosa non va, segnalalo con una issue.

## 2.28.1 — 26 dicembre 2026

### Novità

**Riepilogo del censimento per la Comunità Capi**: in **Riepilogo in PDF**, nella pagina **Censimento**, i capigruppo e il delegato censimenti possono scegliere anche la sola Comunità Capi, con i capi in elenco.

**Nomi dei file**: il PDF delle quote e il foglio delle presenze prendono il nome dal titolo dell'evento, per esempio `quote-campo-invernale.pdf`. Per le riunioni c'è anche il giorno.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.28.1
```

Nessuna modifica alle impostazioni né al database.

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 2.28.0 — 26 dicembre 2026

### Novità

**Riepilogo dei censimenti in PDF**: nella pagina **Censimento** si scarica un foglio con l'intestazione del gruppo e, per ogni socio, la quota di censimento, la quota di gruppo, la scheda privacy, la scheda medica (solo a che punto è, mai i dati sanitari) e se ha l'account. I capigruppo e il delegato censimenti lo scaricano per un'unità, per due unità collegate o per tutto il gruppo, capi compresi; lo staff per le sue unità.

**Quote di un evento in PDF**: un pagamento segnalato dalla famiglia e ancora da controllare è «Pagato, da verificare» e nei totali è contato a parte, non più tra quelli da pagare.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.28.0
```

Nessuna modifica alle impostazioni né al database.

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 2.27.0 — 25 dicembre 2026

### Novità

**Riepilogo delle quote di un evento in PDF**: nella pagina di ogni evento con una quota, anche su BuonaCaccia, i capi che lo gestiscono scaricano un foglio con l'intestazione del gruppo e, per ogni socio, la data e la modalità del pagamento, oppure «Non pagato». Con una quota a rate c'è una colonna per ogni rata. Chi ha pagato senza essere in anagrafica è in fondo allo stesso elenco.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.27.0
```

Nessuna modifica alle impostazioni né al database.

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 2.26.0 — 24 dicembre 2026

### Novità

**Dati per BuonaStrada**: nella pagina **Censimento**, i capigruppo e il delegato censimenti scaricano un file Excel con i dati di chi ha completato il censimento e, per i minorenni, dei genitori. Le celle gialle sono i dati cambiati rispetto all'ultima importazione da BuonaStrada; un secondo foglio li elenca con il valore di BuonaStrada accanto a quello nuovo. Per ogni socio l'interruttore **Inserito** segna chi è già stato riportato lì.

**Censito/a in un'altra unità**: quando un ragazzo/a vive le attività in un'unità ma su BuonaStrada resta in un'altra del gruppo, un capogruppo o il delegato censimenti lo registra nella sua scheda, in **Account e gestione**. L'importazione lascia l'unità dell'app e non segnala più la differenza. L'eccezione finisce da sola quando le due unità coincidono. La vedono i capi, il ragazzo/a e i suoi genitori.

**L'email dell'account**: chi entra nell'app con un'email diversa da quella che ha su BuonaStrada trova la nuova email nella sua scheda, come correzione da riportare su BuonaStrada.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.26.0
```

Nessuna modifica alle impostazioni. Il database si aggiorna da solo: per gli account che ci sono già, l'email con cui si entra passa nella scheda della persona se è diversa, e compare tra le correzioni da inoltrare.

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 2.25.0 — 24 dicembre 2026

### Novità

**Un avviso per tutti, capi compresi**: in **Bacheca** → **Nuovo avviso**, in **A chi** c'è la scelta **Tutti, capi compresi**. L'email e la notifica arrivano a famiglie, ragazzi/e e capi: tutti i capi per un avviso al gruppo, lo staff per quello di un'unità. Chi è sia capo sia genitore riceve una sola email. **Famiglie e ragazzi/e** funziona come prima: i capi trovano l'avviso solo in bacheca.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.25.0
```

Nessuna modifica alle impostazioni. Il database si aggiorna da solo.

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 2.24.1 — 24 dicembre 2026

### Novità

**Un avviso per due unità collegate**: in **Bacheca** → **Nuovo avviso**, in **Per** c'è anche la voce con le due unità insieme. È un avviso solo: chi ha figli in entrambe lo vede e riceve l'email una volta. Scegliendo una sola unità, l'avviso va solo a quella, come prima.

### Correzioni

**Le unità chiuse** non compaiono più tra quelle per cui pubblicare un avviso. I loro vecchi avvisi restano.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.24.1
```

Nessuna modifica alle impostazioni. Il database si aggiorna da solo.

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 2.24.0 — 24 dicembre 2026

### Novità

**Bacheca: bozze, anteprima e pubblicazione pianificata**: in **Bacheca** → **Nuovo avviso** un avviso si prepara con calma. **Salva come bozza** lo tiene da parte, **Anteprima** lo mostra come lo vedranno gli altri, e con **A un giorno e ora** esce da solo quando vuoi, insieme all'email e alla notifica. Le bozze e gli avvisi pianificati li vedono tutti i capi, mai le famiglie e i ragazzi/e.

**Foto nel testo degli avvisi**: il testo si formatta (grassetto, elenchi, link) e le foto si mettono nel punto che vuoi, fino a 5 MB per avviso. Arrivano anche dentro l'email. L'app le rimpicciolisce e toglie i dati nascosti, come il luogo dello scatto. Le vede solo chi può leggere l'avviso.

**Un video nell'avviso**: incolla il link pubblico di un video su Google Drive e chi legge lo guarda nella bacheca. Si carica solo quando lo si tocca.

**Allegati** da aggiungere già mentre si scrive l'avviso.

### Correzioni

**Avvisa per email e con una notifica** è il nuovo nome di «Manda anche un'email», che faceva partire anche la notifica senza dirlo.

**Le immagini nei modelli delle email** scattate con il telefono in verticale non sono più girate.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.24.0
```

Nessuna modifica alle impostazioni. Il database si aggiorna da solo: gli avvisi già pubblicati restano come sono. Chi usa un proprio file compose al posto di `compose.prod.yml` aggiunge al servizio `posta` il volume `media:/data/media`, che serve per le foto nelle email degli avvisi pianificati.

Provata con i test, anche su PostgreSQL, e a mano nel browser. Se qualcosa non va, segnalalo con una issue.

## 2.23.0 — 23 dicembre 2026

### Novità

**Il deposito dello ScoutShop**: i pezzi già comprati, dai distintivi alle camicie, si tengono in un deposito del gruppo e in uno per ogni unità (uno solo per due unità collegate). Nella nuova pagina **ScoutShop** → **Deposito**, per tutti i capi:

- conti i pezzi a mano o con un **file Excel** da scaricare, compilare e ricaricare, che prima di salvare mostra cosa cambia;
- li sposti da un deposito all'altro e vedi tutti i movimenti;
- scegli sotto quale numero un articolo è **da ricomprare**.

**Le richieste servite dal deposito**: quando confermi una richiesta l'app propone i pezzi dell'unità, poi quelli del gruppo, e il resto da ordinare. Se non bastano la richiesta si divide, ma per la famiglia resta una sola, con una sola quota. Nella **Richiesta per l'unità**, con **Per il deposito**, compri pezzi da tenere. Le famiglie vedono un normale ordine; solo gli articoli del gruppo hanno la scritta «Disponibile in deposito».

**Pronte e consegnate tutte insieme**: in **Richieste da gestire** spunti più richieste e tocchi **Segna pronte per il ritiro** o **Segna consegnate**. Ogni famiglia riceve una sola email con tutti gli articoli, anche di più figli.

**Un'email alla consegna**: la famiglia riceve l'elenco di cosa ha ritirato e quanto resta da pagare.

**Il numero delle richieste da confermare** è nel menu, accanto a **Richieste da gestire**.

### Correzioni

**Conferma le spuntate**: il riquadro per confermare più richieste si apre subito sotto il pulsante, non più in fondo all'elenco.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.23.0
```

Nessuna modifica alle impostazioni. Il database si aggiorna da solo: la scorta degli articoli del gruppo passa nel deposito del gruppo, con le sue soglie, e da ora si corregge nella pagina **Deposito** e non più nel **Catalogo**.

Provata con i test, anche su PostgreSQL, e a mano su un server di prova. Se qualcosa non va, segnalalo con una issue.

## 2.22.1 — 23 dicembre 2026

### Correzioni

**Chi è solo da caricare su BuonaStrada è completato**: nel file Excel dei censimenti chi ha fatto tutto e aspetta solo il caricamento della privacy su BuonaStrada è verde, **Completato**, e viene prima degli altri completati. Per avere l'elenco, nel foglio **Soci** filtra **Stato** su «Completato» e **Manca dal gruppo** su «caricare la privacy su BuonaStrada»; il foglio **Riepilogo** dice quanti sono per ogni unità.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.22.1
```

Nessuna modifica alle impostazioni né al database.

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 2.22.0 — 23 dicembre 2026

### Novità

**I colori nel file Excel dei censimenti**: in **BuonaStrada** → **Censimento**, il file di **Scarica in Excel** ha nel foglio **Soci** ogni riga colorata secondo a che punto è il censimento, scritto anche nella colonna **Stato**, subito dopo il nome:

- **verde, Completato**: non manca niente;
- **giallo, Iniziato, manca qualcosa**: qualcosa è fatto, il resto è nelle due colonne «Manca»;
- **arancione, Non iniziato**: niente privacy e nessuna quota di censimento pagata o segnalata;
- **rosso, Senza account**: manca qualcosa dalla famiglia e nessuno può entrare nell'app per completarlo, cioè non ha l'account il socio maggiorenne o nessun genitore del minorenne.

Il foglio **Riepilogo** conta i quattro stati per ogni unità e ha la legenda dei colori.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.22.0
```

Nessuna modifica alle impostazioni né al database.

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 2.21.2 — 23 dicembre 2026

### Correzioni

**I costi di PayPal anche nell'elenco delle ricevute**: nella pagina **Quote**, della famiglia e della persona, ogni ricevuta di un pagamento con PayPal mostra il totale ricevuto, come il PDF, con la riga **Costi di PayPal**.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.21.2
```

Nessuna modifica alle impostazioni né al database.

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 2.21.1 — 23 dicembre 2026

### Correzioni

**I costi di PayPal sulla ricevuta**: la ricevuta di un pagamento con PayPal ha anche la riga **Costi di PayPal**, con quanto la famiglia ha pagato in più per PayPal, compresa nel totale; lo stesso totale è nell'email della ricevuta. Vale per ogni pagamento PayPal: dall'app, con il link del gruppo o registrato a mano. Anche le ricevute già emesse, scaricate di nuovo, hanno la riga. La prima nota non cambia.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.21.1
```

Nessuna modifica alle impostazioni né al database.

### Documentazione

Il manuale (Quote, per i genitori) spiega la riga dei costi di PayPal sulla ricevuta.

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 2.21.0 — 22 dicembre 2026

### Novità

**Pagare le quote con PayPal dentro l'app** ([#184](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/184)): un gruppo con un conto **PayPal Business** può collegarlo in **Impostazioni › Gruppo**, **PayPal nell'app** (capigruppo, tesoriere di gruppo, amministratore tecnico). Le famiglie pagano le quote dall'app, con PayPal o con una carta, e pagamento, ricevuta e prima nota si registrano da soli, con la commissione vera di PayPal; anche se la famiglia chiude la pagina prima di tornare nell'app. Il gruppo sceglie che cosa pagano in più le famiglie: la quota aggiuntiva come con il link, oppure la commissione esatta di PayPal. Le quote si restituiscono dall'app; una restituzione fatta dal sito di PayPal è registrata da sola se è di tutto il pagamento, altrimenti un'email dice a chi gestisce i pagamenti di registrarla. Se una famiglia contesta un pagamento arriva un'email al tesoriere di gruppo e ai capigruppo. Senza collegamento non cambia niente: restano il link di PayPal e la segnalazione della famiglia.

**Il servizio che manda le email in coda si ferma bene** quando il server si riavvia o si aggiorna: finisce l'email che sta mandando e non ne manda nessuna due volte.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.21.0
```

Con migrazioni del database. Nessuna modifica alle impostazioni. Per PayPal nell'app c'è un nuovo lavoro, `ricontrolla_paypal`, ogni quarto d'ora: aggiungilo al crontab del server come in `deploy/cron/qdc.crontab` (la guida di installazione, «Pagare con PayPal dall'app»):

```
*/15 * * * * cd /srv/qdc && docker compose exec -T web python manage.py ricontrolla_paypal > /dev/null
```

### Documentazione

Il manuale spiega come collegare PayPal (capigruppo), come restituire una quota pagata con PayPal e che cosa fare se una famiglia contesta un pagamento (tesorieri), come pagare con PayPal dall'app (genitori). La guida di installazione ha un capitolo nuovo, «Pagare con PayPal dall'app». Schermate nuove di PayPal nell'app e del pagamento.

Provata con i test, anche su PostgreSQL, e con l'ambiente di prova di PayPal (soldi finti). Se qualcosa non va, segnalalo con una issue.

## 2.20.0 — 21 dicembre 2026

### Novità

**Il censimento in Excel per la Comunità Capi** ([#190](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/190)): in **BuonaStrada**, **Censimento**, i capigruppo e il delegato censimenti trovano **Scarica in Excel**, un file da mandare alla Comunità Capi per sollecitare chi non ha finito il censimento. Il foglio **Riepilogo** dice, per ogni unità, quanti sono a posto e quanti da completare; il foglio **Soci** ha tutti, ragazzi/e e capi, prima chi è da completare, con la privacy, la quota e che cosa manca: **dalla famiglia** (il modulo della privacy o la gestione digitale, la quota da pagare) e **dal gruppo** (un modulo o un pagamento segnalato da verificare, la privacy da caricare su BuonaStrada, la quota da emettere). Ci sono sempre tutti i soci, anche con un filtro scelto nella pagina; non ci sono importi, contatti, codici né niente sulla scheda medica.

**Librerie aggiornate**, anche per una segnalazione di sicurezza su uno strumento usato per costruire l'app (terser).

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.20.0
```

Nessuna modifica alle impostazioni.

### Documentazione

Il manuale (BuonaStrada, per i capigruppo) spiega il file del censimento.

Provata con i test, con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.19.0 — 20 dicembre 2026

### Novità

**Mandare a una persona il link per la nuova password** ([#187](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/187)): per chi ha dimenticato la password e non riesce a chiederne una da sé, nella scheda della persona, in **Accesso all'app**, c'è **Manda l'email per la nuova password**, accanto al ragazzo/a e ai genitori che hanno un account. L'email va all'indirizzo dell'account, con un link che vale una volta sola e 3 giorni; chi la manda il link non lo vede. Possono farlo lo staff per i ragazzi/e della sua unità e i loro genitori, i capigruppo per tutti; per rimandarla alla stessa persona si aspettano 10 minuti. L'amministratore tecnico la manda a chiunque da **Amministrazione**, **Account**, e solo lui può anche **creare un link** da copiare, per esempio per WhatsApp: scrive il motivo, che resta tra le ultime azioni, e la persona è avvisata via email. Chi ha il secondo fattore continua a usarlo. Per gli account senza email resta il nuovo link personale.

**Corretto**: nella scheda, accanto a chi ha un account non compare più anche «Nessun account».

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.19.0
```

Una migrazione del database, veloce (i nuovi tipi di azione sugli account).

### Documentazione

Il manuale (Persone per i capi, Amministratore tecnico, Accesso per le famiglie) spiega come mandare il link per la nuova password.

Provata con i test, con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.18.0 — 18 dicembre 2026

### Novità

**ScoutShop: confermare più richieste insieme** ([#185](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/185)): in **ScoutShop**, **Richieste da gestire**, lo staff spunta le richieste da confermare (con **Tutte** e **Nessuna**) e tocca **Conferma le spuntate…**: per ogni articolo controlla il prezzo, vede il totale di ogni persona e sceglie una volta sola quando paga la famiglia. Ogni ragazzo/a ha una sola quota **«Rimborso acquisti ScoutShop»** con il totale dei suoi articoli, e ogni famiglia riceve una sola email con tutto quello che è stato confermato, anche per più figli. Lo stesso nome della quota vale quando si conferma una richiesta sola. Se si paga alla consegna, gli articoli consegnati alla stessa persona nello stesso giorno finiscono in una quota. Un articolo annullato, con il prezzo cambiato o esaurito allo ScoutShop ricalcola la quota comune; se la famiglia ha già pagato più di quanto resta, prima si restituisce la differenza dalla ricevuta. Le quote già aperte restano come sono.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.18.0
```

Una migrazione del database, veloce (la quota comune a più richieste dello ScoutShop).

### Documentazione

Il manuale (ScoutShop, per le famiglie e per lo staff) spiega la conferma di più richieste e la quota comune.

Provata con i test, con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.17.0 — 13 dicembre 2026

### Novità

**Età dei ragazzi/e nei prossimi anni** ([#181](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/181)): nella pagina **Soci** il pulsante **Età nei prossimi anni** apre una tabella dei ragazzi/e attivi, dal più giovane al più grande, con l'unità, l'anno di nascita e l'età nei cinque anni associativi a partire da quello in corso. L'età è l'anno meno l'anno di nascita: nel 2026/27 chi è nato nel 2015 ha 11 anni. Ogni casella ha il colore della branca in cui si sta a quell'età e, oltre il Clan, quello dei capi; il filtro per unità vale anche qui. La vedono tutti i capi. Fino a che età si sta in ogni branca lo decidono i capigruppo nelle **Impostazioni**, gruppo **Gruppo**, **Età delle branche**: all'inizio L/C fino a 11 anni, E/G fino a 15, R/S fino a 21.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.17.0
```

Una migrazione del database, veloce (le età delle branche).

### Documentazione

Il manuale del capo (Soci e genitori) e quello del capogruppo (Impostazioni) spiegano la tabella e le età delle branche, con le schermate nuove.

Provata con i test, con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.16.0 — 12 dicembre 2026

### Novità

**Eventi con persone scelte una per una** ([#180](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/180)): un'uscita, un campo, un autofinanziamento o un altro evento può avere come invitati solo alcune persone, scelte per nome come nelle riunioni con partecipanti selezionati: in **Chi è invitato** scegli **Persone scelte una per una**. Lo staff sceglie tra i ragazzi/e delle sue unità e tutti i capi, i capigruppo tra tutti i soci. Lo vedono solo gli invitati, i genitori dei minorenni, chi l'ha creato e i capigruppo; lo gestiscono chi l'ha creato e i capigruppo. Quando lo crei scegli la **cassa** di quote e spese, di una tua unità o del gruppo: si cambia finché non ci sono pagamenti o spese. Quota anche a rate, budget e presenze come negli altri eventi; contano come staff solo i capi invitati. Le schede sanitarie dei ragazzi/e le stampa chi gestisce l'evento, quelle dei capi invitati solo i capigruppo.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.16.0
```

Una migrazione del database, veloce (la cassa scelta di un evento).

### Documentazione

Il manuale del capo (Eventi e presenze, Dati sanitari) spiega gli eventi con persone scelte, con le schermate nuove.

Provata con i test, con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.15.0 — 12 dicembre 2026

### Novità

**Attivare l'app senza email** ([#179](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/179)): un lupetto, una coccinella, un esploratore o una guida che non può avere un'email apre il suo link personale (o il QR code), spunta **Non ho un'email** e va subito avanti: sceglie una password e da allora entra con il suo **codice socio** e la password, oppure con l'impronta o il volto del telefono. Se dimentica la password o cambia telefono, un capo gli genera un nuovo link, che fa scegliere una nuova password sullo stesso account. Al ragazzo/a arrivano le notifiche sul telefono; le email continuano ad andare ai genitori. Un invito a un'email sbagliata o inventata si annulla da solo; nel riquadro dell'account i capi lo vedono segnato **senza email**. In clan e in noviziato serve sempre un'email: chi ci arriva senza la vede chiesta in Home, e una volta confermata entra con quella.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.15.0
```

Nessuna migrazione del database.

### Documentazione

Il manuale del ragazzo/a (primo accesso) e del capo (link personale) spiega l'accesso senza email.

Provata con i test, con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.14.0 — 12 dicembre 2026

### Novità

**Babbo Natale segreto della squadriglia** ([#178](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/178)): il capo squadriglia (non il vice) crea uno scambio di regali per la sua squadriglia, scegliendo la squadriglia in **Per chi**. Parte con tutti gli squadriglieri, lui compreso; può togliere qualcuno ma non aggiungere persone di fuori, e fa l'estrazione da solo. Partecipa come gli altri: vede solo a chi fa il regalo lui. Lo staff del reparto e i capigruppo vedono lo scambio e lo possono gestire.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.14.0
```

Una migrazione del database, veloce (la squadriglia dello scambio).

### Documentazione

Il capitolo «Babbo Natale segreto» del manuale spiega lo scambio della squadriglia.

Provata con i test, con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.13.0 — 12 dicembre 2026

### Novità

**Guarda l'app come un altro** ([#177](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/177)): i capigruppo, dal menu del profilo (**Guarda l'app come…**) o dalla scheda di una persona, vedono l'app come la vede un altro ruolo (genitore, lupetto o coccinella, esploratore o guida, capo squadriglia, rover o scolta, capo in servizio, tesorieri), con una persona di esempio che si può cambiare, oppure come una persona qualunque, anche senza account. Solo visione: ogni modifica viene rifiutata e non partono email né notifiche. Non serve un motivo e la persona non lo vede tra chi ha usato l'app al suo posto; la Comunità capi trova l'elenco nella pagina **Impersona**. Dura al massimo 30 minuti; **Torna a te** la chiude. «Impersona» resta com'era.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.13.0
```

Una migrazione del database, veloce (il registro di chi guarda l'app come un altro).

### Documentazione

Nuovo capitolo del manuale dei capigruppo: «Guardare l'app come un altro».

Provata con i test, con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.12.0 — 12 dicembre 2026

### Novità

**Ordine dei membri della squadriglia** ([#176](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/176)): in ogni elenco dei membri di una squadriglia (pagina dell'unità, «La mia squadriglia», riorganizzazione delle squadriglie e il suo PDF) viene prima il capo squadriglia, poi chi porta la fiamma del reparto, poi gli altri in ordine alfabetico e per ultimo il vice. Se la fiamma la porta il capo o il vice, resta al suo posto.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.12.0
```

Nessuna migrazione del database.

### Documentazione

Il manuale del capo (pagina dell'unità) e del capo squadriglia spiega l'ordine.

Provata con i test, con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.11.0 — 12 dicembre 2026

### Novità

**Fiamma del reparto e simboli accanto ai nomi** ([#175](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/175)): nella pagina del reparto, sotto le squadriglie, lo staff del reparto o un capogruppo sceglie chi porta la **Fiamma del reparto** (o **Nessuna**). Con due reparti collegati se ne nomina una per reparto, oppure una sola per tutti e due. Nelle pagine del reparto (unità, squadriglia, sentiero del reparto, imprese) accanto ai nomi compaiono una fiamma per chi porta la fiamma, una stella per il capo squadriglia e una mezza stella per il vice. La fiamma non dà permessi e finisce da sola quando il ragazzo/a esce dal reparto.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.11.0
```

Una migrazione del database, veloce (la fiamma del reparto).

### Documentazione

Il manuale del capo (pagina dell'unità) e del capo squadriglia spiega la fiamma e i simboli.

Provata con i test, con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.10.1 — 12 dicembre 2026

### Correzioni

**Specialità da confermare: prima di cancellarle l'app chiede se sei sicuro** ([#174](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/174)): **Scarta** (staff del reparto) e **Togli** (chi l'ha aggiunta) non cancellano più al primo tocco: compare «Sei sicuro?» con **Sì, scarta** (o **Sì, togli**) e **Lascia stare**, perché la specialità si cancella con la carta e gli allegati.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.10.1
```

Nessuna migrazione del database.

## 2.10.0 — 12 dicembre 2026

### Novità

**Specialità e brevetti aggiunti dal ragazzo/a e dal capo squadriglia** ([#174](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/174)): nel Sentiero, in **Specialità e brevetti**, un esploratore o una guida tocca **Aggiungi** per una specialità o un brevetto da conquistare, con la carta e il maestro, o già conquistato negli anni passati. Il capo squadriglia fa lo stesso per i suoi squadriglieri (il vice no). Restano **Da confermare** e non contano finché lo staff del reparto non tocca **Conferma** (o **Scarta**); fino ad allora chi li ha aggiunti può cambiarne la carta o toglierli. Nel **Sentiero del reparto** lo staff vede chi ne ha da confermare.

### Correzioni

**La Progressione si corregge anche negli anni chiusi** ([#173](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/173)): correggere la data di una tappa o della Promessa, o aggiungere una specialità conquistata anni fa, non chiede più di far riaprire l'anno a un capogruppo. Presenze, quote, prima nota e verbali di un anno chiuso restano bloccati come prima. Nella pagina del Sentiero un errore resta visibile in alto mentre scorri, anche sul telefono, finché non tocchi **Chiudi**.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.10.0
```

Una migrazione del database, veloce (le specialità da confermare).

### Documentazione

Il manuale del ragazzo/a E/G e del capo squadriglia spiega come aggiungere specialità e brevetti; quello del capo, come confermarli; quello dei capigruppo, che la chiusura dell'anno non blocca più la Progressione.

Provata con i test, con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.9.0 — 11 dicembre 2026

### Novità

**Eventi su BuonaCaccia solo per alcuni soci** ([#171](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/171)): nel modulo dell'evento, in **Chi può iscriversi**, un capo sceglie **Per branca** oppure **Solo alcuni soci** e spunta chi può iscriversi, tra tutti i soci del gruppo. Età e livello di formazione valgono comunque; chi non è tra i soci scelti non compare tra chi si può registrare e l'app non lo iscrive. Chi è già iscritto e viene tolto dall'elenco resta iscritto. I nomi scelti li vedono solo i capi.

**Apertura e chiusura delle iscrizioni su BuonaCaccia** ([#171](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/171)): l'evento ha, facoltativi, il giorno in cui le iscrizioni si aprono e quello in cui si chiudono (su BuonaCaccia sempre alle 09:00). Si vedono nella pagina dell'evento; registrare un'iscrizione fuori da questi giorni dà solo un avviso. Il giorno dell'apertura, due giorni prima della chiusura e la mattina della chiusura parte un promemoria a chi può ancora iscriversi: allo staff per i ragazzi/e della sua unità, con i nomi; ai capi e ai soci maggiorenni direttamente, e per rover e scolte maggiorenni anche al loro staff. È la nuova email «Iscrizioni su BuonaCaccia», che trovi tra i modelli.

**Riunioni di gruppo** ([#172](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/172)): in **Nuove riunioni**, **Di chi** ha anche **Di gruppo**: sono invitati tutti i soci, ragazzi/e di ogni unità e capi, e i genitori dei minorenni la vedono come le altre riunioni dei figli. La crea qualunque capo; la gestiscono chi l'ha creata e i capigruppo.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.9.0
```

Due migrazioni del database, veloci (i soci scelti e le date delle iscrizioni degli eventi su BuonaCaccia, il nuovo tipo di riunione). I promemoria delle iscrizioni partono con il comando giornaliero che c'è già, `promemoria_buonacaccia`: non serve cambiare il cron.

### Documentazione

Il manuale del capo (eventi su BuonaCaccia, riunioni) spiega i soci scelti, le date delle iscrizioni e le riunioni di gruppo.

Provata con i test, con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.8.0 — 11 dicembre 2026

### Novità

**QR code del link personale** ([#170](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/170)): quando lo staff, un capogruppo o il capo squadriglia genera il link personale di un ragazzo/a per creare il suo account, sotto il link compare anche il suo QR code, da far inquadrare con la fotocamera del suo telefono.

**Account dei ragazzi/e sotto i 14 anni dal link personale** ([#170](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/170)): una nuova funzione facoltativa, spenta finché il gruppo non la accende in **Impostazioni → Funzioni facoltative**. Accesa, nella scheda di un ragazzo/a sotto i 14 anni senza account lo staff della sua unità o un capogruppo trova **Account sotto i 14 anni** con l'interruttore **Autoiscrizione**: si accende quando i genitori hanno autorizzato per iscritto il ragazzo/a a creare il suo account (l'autorizzazione firmata la conserva il gruppo). Da quel momento il link personale si genera come per i più grandi, anche dal capo squadriglia. Spegnendo l'interruttore, o la funzione, un link già mandato non vale più.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.8.0
```

Una migrazione del database, veloce (due campi nuovi nella scheda delle persone). La nuova funzione resta spenta finché non la accendi.

### Documentazione

Il manuale (persone, capo squadriglia, accesso dei ragazzi/e, impostazioni) spiega il QR code e l'autoiscrizione sotto i 14 anni.

Provata con i test, con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.7.1 — 10 dicembre 2026

### Correzioni

**Scheda firmata di chi non ha ancora la scheda nell'app** ([#169](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/169)): confermando la scheda sanitaria firmata di chi aveva compilato solo il modulo di carta, l'app si fermava con «La scheda non è ancora compilata nell'app.», e con il Drive del gruppo collegato il file restava comunque caricato lì. Ora la pagina lo dice prima, con **Trascrivi la scheda**: copi nell'app i dati scritti sul modulo firmato, salvi e torni al documento per confermare la firma. Niente viene caricato sul Drive finché la conferma non può andare a buon fine.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.7.1
```

Nessuna migrazione del database. Se prima di questa versione hai provato a salvare sul Drive una scheda firmata senza scheda nell'app, sul Drive può esserne rimasta una copia: controlla e togli i doppioni dopo la conferma.

### Documentazione

Il manuale (privacy dei soci, Documenti da verificare) spiega come trascrivere la scheda prima di confermare la firma.

Provata con i test, con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.7.0 — 10 dicembre 2026

### Novità

**Documenti da verificare, uno dopo l'altro** ([#169](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/169)): una pagina nuova in **Il mio gruppo** raccoglie i moduli privacy firmati e i documenti della scheda medica (tessera sanitaria, documenti d'identità, scheda firmata) caricati dalle famiglie che puoi verificare tu: lo staff quelli della sua unità, i capigruppo tutti. Si parte dal più vecchio; il documento si vede nella pagina, lo confermi o lo rifiuti e arriva il successivo, senza aprire la scheda di ogni socio. **Salta** lo rimanda in fondo. Il numero dei documenti che aspettano te è nel menu e nella Home.

**Censimento più chiaro** ([#169](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/169)): in cima alla tabella un riquadro dice cosa hai da verificare, con **Inizia a verificare**; nelle righe, i documenti da verificare portano a quelli del socio. Lo staff di un'unità ora vede la tabella per i suoi ragazzi/e, senza poterla cambiare.

**Documenti della scheda medica rifiutati con il motivo** ([#169](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/169)): come per il modulo privacy, un documento che non va bene si rifiuta scrivendo il motivo; il documento è tolto e chi l'ha caricato riceve il motivo per email, per caricarne un altro.

### Correzioni

**Icona nel Dock del Mac** ([#163](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/163)): Safari sul Mac metteva nel Dock l'icona pensata per Android, con il logo piccolo. Per vederla, reinstalla l'app sul computer con Safari.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.7.0
```

Nessuna migrazione del database. C'è un'email nuova, «Documento della scheda medica da rifare», che parte sempre come quella del modulo privacy da rifare; il testo si può cambiare nelle impostazioni delle email.

### Documentazione

Il manuale spiega la pagina Documenti da verificare (privacy dei soci), il rifiuto dei documenti della scheda medica e il riquadro del censimento.

Provata con i test, con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.6.0 — 5 dicembre 2026

### Novità

**Estratto conto: come l'ultima volta** ([#164](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/164)): quando registri una riga come entrata, spesa o giroconto, l'app se lo ricorda e alle righe dei caricamenti successivi con lo stesso testo (a parte date, importi e numeri, per esempio il canone di ogni mese) propone la stessa scelta. In cima, **Come l'ultima volta** le raccoglie: togli la spunta a quelle da fare in un altro modo e tocca **Conferma le spuntate**. Niente si registra senza conferma.

**Estratto conto: le voci proposte dall'IA** ([#164](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/164)): se il gruppo ha acceso l'**IA per l'estratto conto**, **Proponi le voci con l'IA** mette una voce del Modello D alle righe che l'app non sa dove mettere, da controllare prima di registrare. All'IA va il testo della banca senza i nomi delle persone del gruppo, gli IBAN, i codici fiscali, le email e i numeri lunghi.

**ScoutShop: Duplica per i kit** ([#160](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/160)): un kit nuovo già compilato, «Copia di …», con le stesse righe, da cambiare e salvare.

**ScoutShop: totale e Tutte nelle richieste da gestire** ([#161](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/161), [#162](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/162)): accanto a «Confermate, da ordinare» il totale da ordinare e quello delle richieste spuntate; **Tutte** e **Nessuna** per spuntarle in una volta (Tutte lascia fuori le mancanti per cui la famiglia aspetta).

**Crescere protetti: formazione d'ingresso e assemblea** ([#166](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/166), [#167](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/167)): nel fascicolo del capo il tipo di formazione «Momento formativo d'ingresso in Co.Ca.»; nella convocazione dell'assemblea il punto «Tutela dei minori: i riferimenti nel Gruppo», già spuntato, che nel verbale diventa un paragrafo.

**Icona dell'app più grande** ([#163](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/163)): il logo riempie di più l'icona, che nel Dock del Mac sembrava piccola. Per vederla, reinstalla l'app sul computer.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.6.0
```

Con due migrazioni del database (le voci imparate dell'estratto conto, il nuovo tipo di formazione). Se il gruppo usa l'IA per l'estratto conto, ora manda anche il testo delle righe senza i nomi: la descrizione della funzione nelle impostazioni lo dice; accenderla resta una scelta della Comunità capi.

### Documentazione

Il manuale spiega le voci come l'ultima volta e quelle dell'IA (estratto conto), Duplica e il totale delle richieste (ScoutShop), il momento formativo d'ingresso (fascicolo del capo) e il punto sulla tutela (assemblea).

Provata con i test, con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.5.0 — 3 dicembre 2026

### Novità

**Categorie dello ScoutShop scelte dal gruppo** ([#159](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/159)): nel **Catalogo**, in **Categorie lette dal sito**, si vedono tutte le categorie del sito dello ScoutShop, sottocategorie comprese, e si accendono quelle da leggere, scegliendo per ognuna la scheda del Negozio: Uniforme, Distintivi, Abbigliamento o la nuova **Altro**. Uniforme e distintivi si leggono sempre. Una categoria spenta esce dal catalogo alla lettura successiva; le richieste già fatte restano. Così entrano anche prodotti come la t-shirt AGESCI, che sul sito sta in «Scout › Abbigliamento Scout».

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.5.0
```

Con una migrazione del database (le categorie del sito, accese quelle lette finora). Dopo l'aggiornamento, nel Catalogo dello ScoutShop apri **Categorie lette dal sito**, tocca **Leggi le categorie dal sito**, accendi quelle che ti servono e poi tocca **Aggiorna dal sito** e **Applica**.

### Documentazione

Il manuale spiega come scegliere le categorie lette dal sito (ScoutShop).

Provata con i test, con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.4.0 — 3 dicembre 2026

### Novità

**Abbigliamento nello ScoutShop** ([#157](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/157)): il catalogo legge anche la categoria «Abbigliamento» del sito dello ScoutShop (giacche, pile, t-shirt, pantaloncini…), terza scheda del Negozio accanto a Uniforme e Distintivi, con voci, kit e richieste come le altre. Un prodotto che sul sito sta in più categorie si legge una volta sola.

**Articoli tolti a mano**: un articolo tolto dal catalogo a mano (per esempio un capo d'abbigliamento che al gruppo non serve) resta fuori anche se è ancora sul sito: la lettura di ogni notte non lo segnala più come nuovo e «Applica» non lo rimette. Torna solo se lo rimetti tu.

**Righe di solo testo** ([#158](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/158)): nei kit si possono scrivere le cose che servono ma non sono sullo ScoutShop (scarponcini, il fazzoletto del gruppo…): la famiglia le vede e le può spuntare come promemoria, ma non vanno nel carrello. Una voce generica può avere una **versione di solo testo** («Maglione di lana blu, comprato altrove»): una scelta in più nel menu, che non mette niente nel carrello.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.4.0
```

Con migrazioni del database (la categoria Abbigliamento, i testi nei kit e nelle voci). Dopo l'aggiornamento, nel Catalogo dello ScoutShop tocca **Aggiorna dal sito** e poi **Applica** per far entrare l'abbigliamento, e togli a mano quello che al gruppo non serve.

### Documentazione

Il manuale spiega l'abbigliamento, gli articoli tolti a mano e le righe di solo testo (ScoutShop).

Provata con i test e nel browser con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.3.0 — 3 dicembre 2026

### Novità

**Voci generiche dello ScoutShop** ([#155](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/155)): sullo ScoutShop lo stesso capo ha più versioni (la camicia uomo, donna e junior, il pantalone corto, il maglione adulto e junior…). Nel **Catalogo**, in **Voci generiche**, si crea una voce («Camicia») scegliendone le versioni scrivendo. Nel Negozio la voce è una sola scheda e il genitore sceglie insieme versione e taglia; anche i kit possono contenere una voce. Gli articoli si cercano scrivendo anche nella composizione dei kit e nelle richieste dello staff, invece che in tendine lunghissime.

**Articoli del gruppo** ([#156](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/156)): un articolo come il distintivo del gruppo, comprato al magazzino in blocco e rivenduto uno alla volta, si aggiunge a mano come **Articolo del gruppo**, con il prezzo per pezzo e la soglia. Le richieste delle famiglie si confermano con la quota come le altre e si chiudono con **Consegnata dalla scorta**, senza ordini né uscite; l'acquisto in blocco è una richiesta per il gruppo, ordinata come le altre, che quando arriva riempie la scorta. La scorta si corregge a mano con il motivo e, sotto la soglia, l'articolo compare nell'elenco per l'ordine come da ricomprare.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.3.0
```

Con una migrazione del database (voci generiche, articoli del gruppo e scorta). Dopo l'aggiornamento, nel Catalogo dello ScoutShop crea le voci generiche e aggiungi gli articoli del gruppo con il loro conteggio iniziale.

### Documentazione

Il manuale spiega le voci generiche, gli articoli del gruppo e la scorta (ScoutShop).

Provata con i test e nel browser con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.2.0 — 3 dicembre 2026

### Novità

**ScoutShop chiuso per aggiornamento** ([#154](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/154)): mentre si aggiorna il catalogo, si preparano i kit o si gestiscono gli ordini, lo staff e i capigruppo possono chiudere lo ScoutShop alle famiglie con **Chiudi per aggiornamento…**, in cima alle pagine dello ScoutShop, e una nota facoltativa. Chi lo gestisce continua a usarlo; le famiglie e i soci adulti vedono «Lo ScoutShop è chiuso per aggiornamento: riapre a breve.» con la nota, non fanno richieste nuove ma vedono le loro e possono annullare quelle non confermate. Si riapre a mano con **Riapri**.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.2.0
```

Con una migrazione del database (lo stato di chiusura dello ScoutShop).

### Documentazione

Il manuale spiega come chiudere e riaprire lo ScoutShop.

Provata con i test e nel browser con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.1.0 — 3 dicembre 2026

Lo ScoutShop cresce (richieste per l'unità, kit, elenco per l'ordine, articoli esauriti,
catalogo aggiornato ogni notte) e l'estratto conto legge anche il file di un'altra banca.

### Novità

**ScoutShop: richieste per l'unità, kit ed elenco per l'ordine** ([#148](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/148)):

- **Richiesta per l'unità**, in **Richieste da gestire**: il materiale che serve all'unità (per esempio i distintivi da consegnare), già confermata e senza quota. Si ordina con le altre; l'uscita dell'ordine resta una sola e la sua descrizione dice quanto è per le unità.
- **Kit**, nuova voce del menu ScoutShop: lo staff prepara i kit della sua unità, i capigruppo anche per una branca o per tutto il gruppo. Le famiglie li trovano in cima al Negozio, con gli articoli da prendere allo ScoutShop già spuntati e i facoltativi (che si comprano anche altrove) da scegliere; il kit «per chi entra» è il primo per chi è entrato quest'anno.
- **Elenco per l'ordine**: tutto quello da comprare, per articolo e taglia, con per chi è; in fondo quello che non è più disponibile. Si stampa dalla pagina.

**Catalogo dello ScoutShop aggiornato ogni notte** ([#152](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/152)): prezzi e disponibilità seguono il sito da soli, gli articoli tolti dal sito escono dal catalogo, quelli corretti a mano restano come sono. Gli articoli nuovi restano nell'anteprima del catalogo e i capigruppo ricevono un'email; se il sito non risponde per tre notti di fila, un avviso.

**Articoli esauriti allo ScoutShop** ([#153](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/153)): lo staff segna una richiesta **Mancante allo ScoutShop**, anche dopo l'ordine; la famiglia sceglie in **Le mie richieste** se aspettare o annullare (con il rimborso se l'ha pagata), oppure lo dice allo staff. Dopo un mese, un promemoria. Se l'ordine era già pagato, il rimborso della cooperativa si registra sull'ordine e in prima nota ne riduce il costo.

**Estratto conto di un'altra banca** ([#150](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/150)): in **Estratto conto**, **È il file di un'altra banca?** permette di indicare una volta com'è fatto il file della banca del conto (Excel o CSV), con l'anteprima; poi si carica come gli altri. Se il file non ha i saldi si possono scrivere a mano. Facoltativa, l'**IA per l'estratto conto** propone le colonne: si accende nelle impostazioni, con Claude o un servizio compatibile con OpenAI e la chiave del gruppo; riceve solo le intestazioni e due righe senza testi.

### Correzioni

**Lista delle persone** ([#151](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/151)): il codice socio sta dopo il nome (e i figli), separato da « - », e il badge dell'account resta allineato in fondo alla riga.

**La stampa di una pagina** (elenco per l'ordine, fascicolo): sulla carta non escono più il menu laterale, le briciole di pane e la barra dei cookie.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.1.0
```

Con migrazioni del database (kit, richieste per l'unità, articoli esauriti, formato dell'estratto conto, servizio di IA). Un comando giornaliero nuovo, da aggiungere al cron dell'host come in `deploy/cron/qdc.crontab`:

```
10 4 * * *  cd /srv/qdc && docker compose exec -T web python manage.py aggiorna_catalogo_scoutshop
```

### Documentazione

Il manuale spiega kit, richieste per l'unità, elenco per l'ordine, articoli esauriti e catalogo notturno (ScoutShop), il file di un'altra banca (estratto conto) e il servizio di IA (impostazioni); schermate delle impostazioni e dell'estratto conto aggiornate. La guida di installazione elenca il nuovo comando giornaliero.

Provata con i test e nel browser con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 2.0.1 — 3 dicembre 2026

### Correzioni

**Il risultato di bilancio nel verbale dell'assemblea** ([#149](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/149)): scritto con la virgola, come si fa di solito (per esempio 140,31), non compariva né nel verbale dell'assemblea né in quello separato del bilancio, dove restava «…», e l'app non lo segnalava tra i dati mancanti. Ora gli importi si leggono come li scrivi (140,31, 1.234,56, anche negativi); un testo che non è un numero viene rifiutato quando salvi. Vale anche per la quota di gruppo e il totale delle quote. Un risultato già salvato con la virgola compare da solo dopo l'aggiornamento, senza riscriverlo.

**L'anteprima del verbale del bilancio**: dopo aver salvato i dati del verbale dell'assemblea, l'anteprima del bilancio già aperta nei **Verbali collegati** si aggiorna da sola, senza ricaricare la pagina.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.0.1
```

Senza migrazioni del database.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 2.0.0 — 2 dicembre 2026

Una versione nuova, non solo un aggiornamento: lo ScoutShop diventa un vero negozio e
l'estratto conto legge anche PayPal e il POS.

### Novità

**ScoutShop come un negozio** ([#141](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/141)): lo ScoutShop ha un suo gruppo nel menu principale.

- **Negozio**: una card per articolo, in due schede, Uniforme e Distintivi, con la ricerca per nome e, per i distintivi, il filtro per branca (di base quella del figlio/a). Gli articoli di una sola branca che il gruppo non ha non compaiono.
- Su un articolo si scelgono taglia, per chi e quantità e lo si mette nel **carrello**, uno per tutta la famiglia; **Invia la richiesta** manda tutto insieme e lo staff riceve un solo avviso per ragazzo/a. Il carrello non si salva: va inviato prima di chiudere.
- **Le mie richieste** per seguire quelle inviate; **Richieste da gestire** e **Catalogo** per gli staff e i capigruppo. Le voci di prima, nel menu del profilo e in Gestione economica, non ci sono più.
- Taglie e prezzi si leggono in ordine, raggruppati quando costano uguale («42–48: 37,80 € · 50–54: 38,50 €»).
- **Aggiorna dal sito**, la prima volta, dice solo quanti articoli entrano, con l'elenco da aprire; le volte dopo divide i cambiamenti in sezioni da aprire (nuovi, prezzi, esauriti, tolti).

**Estratto conto di PayPal e del POS Nexi** ([#145](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/145)): la pagina **Estratto conto** si apre anche sul conto PayPal.

- Sul conto PayPal si carica il file delle **attività** di PayPal (CSV). La tariffa trattenuta diventa una «Trattenuta PayPal», quanto la famiglia ha pagato oltre le quote una «Quota PayPal»; i soldi che PayPal prende dalla banca o le manda sono giroconti, proposti dall'app e poi ritrovati nell'estratto della banca.
- Sul conto bancario si carica anche l'**elenco delle transazioni del POS Nexi** (CSV): per ogni «Accredito POS» della banca l'app trova i pagamenti di cui è fatto e, confermando, registra la commissione negli oneri bancari. Se ha sbagliato, **Cambia i pagamenti del POS** permette di correggerla prima di confermare.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v2.0.0
```

Con una migrazione del database (la commissione sulle righe dell'estratto conto e i pagamenti del POS).

### Documentazione

Il manuale spiega il negozio e il carrello (ScoutShop) e il caricamento di PayPal e del POS (estratto conto); schermata dell'estratto conto aggiornata.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.71.1 — 2 dicembre 2026

### Correzioni

**Quota di formazione capi pagata dal gruppo** ([#143](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/143)): l'uscita va nella voce A.2 «Spese per attività/cacce/uscite…», come gli anticipi a BuonaCaccia, invece che in «Consulenze tecniche, formazione…» (indicazione del tesoriere). I totali del Modello D non cambiano: è sempre la riga A.2.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.71.1
```

Senza migrazioni del database.

### Documentazione

Il manuale della prima nota indica la voce giusta.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.71.0 — 2 dicembre 2026

### Novità

**Correggere la prima nota**: il tesoriere di gruppo e i capigruppo possono ora sistemare i movimenti registrati per errore, sempre scrivendo il motivo, che resta nel registro delle modifiche.

- **Modifica…** accanto a un movimento cambia data, descrizione, voce del Modello D, unità ed evento; importo e tipo restano fissi (per quelli si storna). La data resta nello stesso anno associativo, non passa in un anno chiuso né oltre una verifica di cassa, e non cambia per l'incasso di una quota (vale la ricevuta) o per un movimento dell'estratto conto (vale la banca).
- **Cancella…** fa sparire un movimento creato per errore e già stornato, insieme al suo storno: i saldi non cambiano. Non in un anno chiuso, e non se è collegato a una riga dell'estratto conto. Il rimborso cancellato di una spesa di un capo la riporta da rimborsare.
- Il **saldo iniziale** di una cassa si corregge anche dopo i primi movimenti, con il motivo; la sua data non cambia più, e dopo una verifica di cassa si corregge con una verifica nuova.

### Correzioni

**Catalogo ScoutShop**: se la lettura del sito si interrompe (per esempio per un riavvio del server), dopo 30 minuti la pagina lo dice e si può riprovare, invece di restare per sempre «in lettura».

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.71.0
```

Con una migrazione del database (il motivo della correzione del saldo iniziale).

### Documentazione

Il manuale spiega come modificare e cancellare un movimento e correggere il saldo iniziale (prima nota); schermata della prima nota aggiornata.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.70.0 — 2 dicembre 2026

### Novità

**Modello D completo** ([#144](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/144)): nella **Prima nota**, la scheda **Rendiconto** mostra il Modello D dell'anno come il modulo ufficiale: tutte le sezioni con l'anno precedente accanto, gli avanzi o disavanzi, cassa e depositi (banca e PayPal) a inizio e fine anno, e avvisa se i conti non tornano. **Scarica il PDF per BuonaStrada** dà il bilancio in PDF/A, senza carta intestata, disposto come il Modello D del tool AGESCI; c'è anche **Scarica in Excel**. Dal bilancio 2025/26 valgono le voci del vademecum aggiornato al 22 ottobre 2026. L'anno che non è in prima nota (per chi ha iniziato le casse il 1° ottobre 2026, il 2025/26) si scrive a mano una volta con **Scrivi l'anno…**, ricopiandolo dal tool AGESCI.

**Nuovi movimenti** ([#143](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/143)):
- **Restituisci** accanto a ogni quota di una ricevuta: tutto o parte, con data e motivo; la quota torna da pagare per quella parte e la famiglia riceve un'email (diverso dall'annullare, che corregge un errore).
- Segnare un'iscrizione **pagata su BuonaCaccia** registra da sola l'uscita dal conto PayPal o bancario; la **quota di formazione capi** si può segnare «La paga il gruppo».
- Nella scheda **Casse**, **Censimenti da versare**: incassato, già versato a nazionale, Zona e Regione, e il versamento in prima nota.
- Per un evento di autofinanziamento il movimento propone la riga C.2; una **spesa anticipata** può indicare il suo evento, e il rimborso entra nel suo rendiconto.
- Le **differenze delle verifiche di cassa** entrano nei totali (ammanchi tra le uscite A.5, eccedenze tra le entrate A.10).

**Ordini ScoutShop** ([#141](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/141)): una funzione da accendere nelle impostazioni. Le famiglie (e i soci adulti) chiedono uniformi e distintivi persi dal catalogo dello ScoutShop Campania, aggiornabile dal sito; lo staff conferma, ordina (con l'uscita in prima nota) e consegna; la famiglia rimborsa con una quota. Avvisi e promemoria per staff e famiglie.

**Ammissione secondo le linee guida nazionali** ([#140](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/140)): la **Lista d'attesa** ha l'**Ordine proposto** (anni possibili nel gruppo, fratelli e amicizie, equilibrio maschi e femmine, data), con la domanda facoltativa «Conosce già qualcuno nel gruppo?» nel modulo. Accogliendo o rifiutando una richiesta di iscrizione si indica la riunione della Co.Ca. che l'ha deciso, e una richiesta si aggiunge al suo ordine del giorno. L'email di accoglienza elenca le quote da pagare; nei criteri di ammissione, accanto ai massimi, ci sono i capi dello staff con la formazione.

### Correzioni

**Conti** ([#142](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/142)): lo storno prende la data del movimento (anche quello di un pagamento annullato), così resta nello stesso anno; nell'**Estratto conto** un versamento di contanti o un trasferimento da PayPal si collega al giroconto già registrato o lo crea dalla riga, senza contarlo due volte; le voci del Modello D sono quelle dell'anno del movimento; un pagamento senza la cassa adatta avvisa il tesoriere di gruppo.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.70.0
```

Con migrazioni del database. Per gli ordini ScoutShop c'è un nuovo lavoro giornaliero, `promemoria_scoutshop`, alle 9 (vedi la guida di installazione, «Lavori giornalieri»): aggiungilo al crontab del server.

### Documentazione

Il manuale spiega il Modello D completo, i nuovi movimenti della prima nota, l'estratto conto con i giroconti, la restituzione di una quota, l'ordine proposto della lista d'attesa e la delibera della Co.Ca., e ha un capitolo nuovo, «Uniformi e distintivi». Schermate aggiornate di lista d'attesa, richieste di iscrizione, criteri di ammissione, prima nota, estratto conto, spese e scheda della persona.

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 1.69.1 — 2 dicembre 2026

### Correzioni

**L'email di un genitore**: capita che in BuonaStrada un genitore abbia l'email dell'altro, e così non può avere un account suo. Nella scheda del genitore, in **Dati**, c'è **Cambia** accanto all'email: lo possono fare i capigruppo e anche lo staff dell'unità dei figli, e l'app non accetta un'email che è già di un'altra persona. L'email nuova vale subito nell'app e resta tra le correzioni da fare su BuonaStrada (nella scheda è scritto **da correggere su BuonaStrada**); all'importazione, se BuonaStrada ha ancora un'altra email, l'anteprima mostra la differenza e chi importa sceglie quale tenere. Un genitore con più figli soci dà una sola differenza invece di una per figlio.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.69.1
```

Senza migrazioni del database.

### Documentazione

Il manuale del capo spiega come cambiare l'email di un genitore (schede delle persone).

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.69.0 — 2 dicembre 2026

### Novità

**Pagamento segnalato e già registrato** ([#139](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/139)): se un capo ha registrato a mano un pagamento che la famiglia aveva già segnalato, in **Pagamenti da verificare** la segnalazione mostra le quote **già pagate** e le ricevute registrate dopo; con **Collega** si chiude, collegata a quelle ricevute, senza un pagamento nuovo e senza email alla famiglia (prima si poteva solo rifiutarla, e la famiglia leggeva che le quote restavano da pagare). Se è pagata solo una parte, si sceglie fra **Collega** e **Conferma il resto**. Se la famiglia ha segnalato un modo diverso da quello registrato, **Correggi il modo** sposta l'incasso nel conto giusto e corregge la ricevuta: da PayPal a bonifico storna «Quota PayPal» e «Trattenuta PayPal», verso PayPal le aggiunge. Nel modulo **Registra un pagamento** una quota già segnalata è segnata **in verifica**, con un avviso.

### Correzioni

**Trattenuta PayPal** ([#137](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/137)): non chiede più il giustificativo e in prima nota non è più segnalata «Senza giustificativo».

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.69.0
```

Con una migrazione del database (una segnalazione può essere collegata a più ricevute).

### Documentazione

Il manuale spiega come collegare una segnalazione a un pagamento già registrato (pagamenti e ricevute).

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 1.68.0 — 2 dicembre 2026

### Novità

**I soldi di ogni unità** ([#138](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/138)): il conto bancario e PayPal sono uno solo per tutto il gruppo, ma ogni movimento dice di quale unità è. In **Prima nota**, nella nuova scheda **Per unità**, vedi per ogni unità e per il gruppo la sua parte del conto e di PayPal, la sua cassa contanti e il totale a disposizione; due unità con la cassa unita sono su una riga. Nel conto le unità partono da zero il 1° ottobre 2026: quello che c'era prima è tutto del gruppo, e la somma delle righe è sempre uguale al saldo di tutte le casse. Sopra i movimenti di una cassa contanti c'è il totale della sua unità; il tesoriere rover o scolta vede solo la sua unità.

**Assegnare una parte del conto**: il tesoriere di gruppo e i capigruppo possono dare a un'unità una parte dei soldi del gruppo nel conto (per esempio un fondo per il campo), o riportarla al gruppo, con **Assegna una parte del conto**: nessun soldo si muove, cambia solo di chi è.

**Avviso, mai un blocco**: quando un'uscita, un rimborso, una riga dell'estratto conto o un'assegnazione porta un'unità (o il gruppo) sotto zero, l'app lo dice e registra lo stesso; nella tabella l'unità è segnata **Sotto zero**.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.68.0
```

Con una migrazione del database (le parti del conto assegnate alle unità).

### Documentazione

Il manuale spiega i soldi di ogni unità e come assegnare una parte del conto (prima nota), con una nuova schermata.

Provata con i test, anche su PostgreSQL, e nel browser. Se qualcosa non va, segnalalo con una issue.

## 1.67.1 — 2 dicembre 2026

### Correzioni

**Quote degli eventi di gruppo in banca e in PayPal** ([#137](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/137)): le quote di un evento di gruppo pagate con bonifico, carta o PayPal entrano nel conto come soldi del gruppo, non più dell'unità del socio, così il conto tiene traccia di quanto è di ogni unità. I pagamenti già registrati restano come sono: se serve, correggili con **Sposta in…** nella prima nota, scegliendo lo stesso conto e l'unità **Gruppo**.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.67.1
```

Senza migrazioni del database.

### Documentazione

Il manuale lo dice nei pagamenti del gruppo.

Provata con i test, anche su PostgreSQL. Se qualcosa non va, segnalalo con una issue.

## 1.67.0 — 1 dicembre 2026

### Novità

**Spostare i movimenti nella cassa giusta** ([#137](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/137)): in **Prima nota** il tesoriere di gruppo e i capigruppo spuntano le entrate e le uscite finite nella cassa sbagliata (per esempio pagamenti con la carta registrati in contanti prima che ci fosse il conto bancario, o le quote di un evento di gruppo nella cassa del reparto), toccano **Sposta in…**, scelgono la cassa e scrivono il motivo. Cambiano solo la cassa e l'unità, senza storni: nel conto bancario e in PayPal si sceglie anche l'unità, e scegliendo la stessa cassa si cambia solo quella. Per le quote si corregge anche il modo del pagamento, e la ricevuta riscaricata lo riporta. I movimenti di uno stesso pagamento si spostano insieme; l'app non sposta niente se un movimento è già compreso in una verifica di cassa, è di un anno chiuso, è prima del saldo iniziale della cassa o è collegato all'estratto conto, e dice quale. Il cambio, con il motivo, resta nel registro delle modifiche.

**Ricevuta e modo in prima nota**: accanto alle entrate delle quote ci sono il numero della ricevuta e il modo del pagamento; chi vede quelle quote apre il **Dettaglio** (chi ha pagato, quali quote, la ricevuta da scaricare).

**Pagamento con carta o POS**: un nuovo modo di pagamento, che entra nel conto bancario come il bonifico. Le quote in contanti di un evento di gruppo entrano nella cassa contanti del gruppo, se c'è.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.67.0
```

Con due migrazioni del database (il motivo dello spostamento e il nuovo modo di pagamento).

### Documentazione

Il manuale spiega come spostare i movimenti e il dettaglio della ricevuta (prima nota) e il pagamento con carta (pagamenti); nuova schermata della prima nota.

Provata con i test, anche su PostgreSQL, e nel browser. Se qualcosa non va, segnalalo con una issue.

## 1.66.0 — 1 dicembre 2026

### Novità

**Quote di chi non è in anagrafica** ([#136](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/136)): dopo un evento il tesoriere di gruppo e i capigruppo possono aggiungere le quote già incassate da persone che non sono in anagrafica, senza inserirle: nel **Rendiconto** dell'evento, in **Quote di chi non è in anagrafica**, scrivono nome e cognome, importo, data e modo del pagamento. La quota entra in prima nota come quelle dei soci, conta tra le quote incassate e tra i partecipanti dell'evento (anche nel budget di un campo) e ha la sua ricevuta numerata, con il nome e l'evento: non parte per email, si scarica con **Ricevuta** e la inoltri tu. Si annulla come gli altri pagamenti, con il motivo. Nomi e ricevute di queste persone li vedono solo il tesoriere di gruppo e i capigruppo.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.66.0
```

Con una migrazione del database (il collegamento di un pagamento all'evento).

### Documentazione

Il manuale spiega le quote di chi non è in anagrafica (pagamenti del gruppo, rendiconto dell'evento).

Provata con i test, anche su PostgreSQL, e nel browser. Se qualcosa non va, segnalalo con una issue.

## 1.65.0 — 1 dicembre 2026

### Novità

**Pagina «Verbali»** ([#134](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/134)): nel menu **Attività** c'è la pagina **Verbali**, con tutti i verbali che puoi leggere, divisi per tipo di riunione (Comunità capi, squadriglia, Alta Squadriglia, Consiglio Capi, Con.Ca.Vi., riunioni dei genitori, assemblea, staff, persone scelte) e un anno associativo alla volta, all'inizio quello in corso. Per ogni riunione vedi se il verbale è **Definitivo**, con il suo **PDF**, o in **Bozza**; chi indica chi scrive vede anche le riunioni di Comunità capi, dei genitori e l'assemblea già fatte con il verbale **Da scrivere**. La vedono anche ragazzi/e e genitori, quando c'è un verbale che possono leggere: chi legge cosa non cambia.

### Correzioni

**Presidente dell'assemblea** ([#135](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/135)): nel verbale dell'assemblea dei soci la scelta di presidente e segretari non riceveva le presenze segnate dopo aver aperto il verbale, e chiedeva di segnarle anche quando c'erano: il verbale non si poteva rendere definitivo. Ora **Presidente**, **Segretari** e **Scrutatori** stanno nel modulo del verbale, si scelgono scrivendo un nome invece di spuntare una casella per ogni presente e si salvano con **Salva i dati**; salvando le presenze il verbale le riceve subito, senza perdere quello che stai scrivendo. L'elenco di cosa manca per renderlo definitivo nomina anche presidente e segretario.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.65.0
```

Senza migrazioni del database.

### Documentazione

Il manuale spiega la pagina Verbali (capi, genitori, capo squadriglia) e la scelta di presidente, segretari e scrutatori dell'assemblea. Schermate nuove per la pagina Verbali.

Provata con i test e nel browser (pagina Verbali e modulo del verbale dell'assemblea). Se qualcosa non va, segnalalo con una issue.

## 1.64.0 — 1 dicembre 2026

### Novità

**Pagamenti PayPal registrati a mano** ([#133](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/133)): quando registri un pagamento con PayPal compaiono la **Quota PayPal** pagata in più dalla famiglia (già calcolata con la regola del gruppo) e l'importo **Accreditato da PayPal** (quello netto della mail di PayPal), con la stima di commissione e accreditato da prendere con **Usa questi valori**. Nel conto PayPal entrano da soli «Quota PayPal» e «Trattenuta PayPal», collegati alla ricevuta, così la cassa PayPal coincide con quella reale. Le quote risultano pagate per intero, e chi ha pagato non vede né la commissione né l'accreditato. La commissione di PayPal (all'inizio 3,4 % + 0,35 €, quella dei conti business in Italia) si cambia nelle impostazioni dei pagamenti. In **Chi ha pagato** l'app propone i genitori e i tutori, ma accetta qualsiasi nome.

### Correzioni

**Privacy dei capi** ([#132](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/132)): i capi fanno la privacy sempre online, con la gestione digitale; l'app non chiede più loro il modulo cartaceo (avviso nella Home, promemoria della scadenza). Finché la gestione digitale non è completata, il loro stato dice «gestione digitale da completare».

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.64.0
```

Con una migrazione del database (la commissione di PayPal del gruppo). Controlla in **Impostazioni → Pagamenti** che la commissione di PayPal sia quella del vostro conto.

### Documentazione

Il manuale spiega i campi PayPal del pagamento, la commissione nelle impostazioni e la privacy dei capi. Schermate rifatte per il pagamento e le impostazioni dei pagamenti.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.63.0 — 1 dicembre 2026

### Novità

**Censimento** ([#132](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/132)): in **BuonaStrada → Censimento** una tabella con ogni socio nel gruppo, compresi chi non è ancora rinnovato e chi ha un codice provvisorio: come va su BuonaStrada la privacy (**gestione digitale**, completata o no, oppure **gestione cartacea**, con il modulo verificato nell'app e poi «caricato su BuonaStrada»), la quota di censimento dell'anno e la scheda medica (compilata o no, mai i dati sanitari). Si cambiano gli interruttori di più soci e si salva una volta sola. Una gestione digitale segnata completata mette la privacy a posto anche prima che l'export lo dica; i capi hanno solo la gestione digitale. Nuovo ruolo di gruppo facoltativo, il **delegato censimenti** (sempre un capo, nominato dai capigruppo): con i capigruppo usa la tabella, importa da BuonaStrada e vede le iscrizioni da inserire.

**A chi rivolgersi** ([#131](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/131)): dalla policy AGESCI *Crescere protetti*, una pagina nel menu del profilo per ragazzi/e, genitori e capi con il capo unità della propria unità, i capigruppo e l'assistente ecclesiastico di gruppo (email e cellulare), il testo del gruppo per la Zona e la Regione e l'indirizzo crescereprotetti@agesci.it. I capigruppo, in **Impostazioni**, scrivono quel testo e scelgono la policy tra i documenti di **Download** (da caricare per genitori e ragazzi/e).

### Correzioni

**Note e confidenze** ([#130](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/130)): il modulo delle note avvisa di non scriverci confidenze o sospetti di abuso, come chiede *Crescere protetti*. Il testo delle note non entra più nel registro delle modifiche, e viene tolto anche dalle voci già registrate: restano chi ha scritto, cambiato o cancellato una nota e quando.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.63.0
```

Con migrazioni del database (tra cui quella che toglie il testo delle note dal registro delle modifiche). Dopo l'aggiornamento: carica in **Download** la policy *Crescere protetti* per genitori e ragazzi/e e sceglila in **Impostazioni → A chi rivolgersi**; se il gruppo lo vuole, nomina il delegato censimenti tra i ruoli di gruppo.

### Documentazione

Nuovo capitolo «A chi rivolgersi»; il manuale spiega l'avviso nelle note, la tabella del censimento e il delegato censimenti. Schermate nuove per l'avviso nelle note, «A chi rivolgersi» e il censimento.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.62.1 — 1 dicembre 2026

### Correzioni

**Privacy dei censiti** ([#129](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/129)): aggiornando alla 1.62.0, l'anno del censimento dato ai soci già importati era quello più vecchio dell'export (per esempio 1995) invece dell'ultimo, e nessuno risultava censito per l'anno in corso. Ora l'anno si ricalcola rileggendo i file delle importazioni già fatte: ogni socio ha l'ultimo anno in cui BuonaStrada lo porta attivo (nuovo, rinnovato o trasferito). Chi nell'ultimo export è ancora «S» (non rinnovato) per l'anno in corso continua a dover consegnare il modulo, finché un'importazione non lo porta rinnovato. L'importazione registra anche l'anno più recente dell'export, non quello della prima riga.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.62.1
```

Con una migrazione del database, che ricalcola l'anno del censimento dai file delle importazioni.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.62.0 — 1 dicembre 2026

### Novità

**«La mia tribù» più familiare** ([#128](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/128)): ogni scheda ha lo sfondo tenue e il bordo del colore della branca di chi ha quel nome di totem (giallo L/C, verde E/G, rosso R/S, viola per i capi). Cosa leggono i ragazzi/e accanto ai totem di cui sanno di chi sono lo scelgono i capigruppo in **Impostazioni**, dove scrivono la descrizione della tribù: **niente** (all'inizio), **solo il nome** o **nome e cognome**. I capi vedono sempre nome e cognome.

**Privacy: censiti a posto e scadenza dell'anno** ([#129](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/129)): chi l'importazione da BuonaStrada porta attivo nell'anno associativo in corso ha la privacy a posto per quell'anno; il modulo nell'app resta per chi non è ancora censito (chi si iscrive dall'app, un nuovo capo, a inizio anno chi non è ancora rinnovato). In **Privacy dei soci** i capigruppo fissano la data entro cui consegnare il modulo: compare nell'avviso della Home, una settimana prima e il giorno stesso parte un'email di promemoria (modello «Modulo privacy in scadenza», modificabile), e dopo la data nell'elenco è segnato «scaduta». Nessun blocco.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.62.0
```

Con migrazioni del database: a chi oggi risulta attivo da BuonaStrada viene dato l'anno dell'ultima importazione applicata, quindi chi è stato importato quest'anno ha subito la privacy a posto. Per i promemoria della scadenza aggiungi al cron del server la riga di `promemoria_privacy` (`deploy/cron/qdc.crontab`, alle 7:55; la guida di installazione, «Lavori giornalieri»).

### Documentazione

Il manuale spiega i colori e i nomi in «La mia tribù», la privacy dei censiti e la scadenza (genitori, capi, capigruppo). Schermate rifatte per «La mia tribù» e le sue impostazioni.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.61.2 — 1 dicembre 2026

### Correzioni

**Aggiornamenti più veloci**: la costruzione della nuova versione, che durante l'aggiornamento avviene con l'app ancora in linea, passa da circa 3 minuti e mezzo a meno di un minuto nella maggior parte delle release. Le librerie del frontend si reinstallano solo quando cambiano (prima a ogni versione), il controllo dei tipi TypeScript non si ripete sul server (lo fanno già i controlli prima di ogni release), e `web` e `posta` usano una sola immagine, `qdc-backend` (prima due identiche, `qdc-web` e `qdc-posta`).

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.61.2
```

Nessuna migrazione del database. Il guadagno si vede dall'aggiornamento successivo: questa volta Docker riempie la cache. Le immagini `qdc-web` e `qdc-posta` della versione precedente vengono tolte dallo script; se ne restano, si tolgono con `docker image rm qdc-web qdc-posta`.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.61.1 — 30 novembre 2026

### Correzioni

**Immagini dei totem intere anche con poca rete** ([#112](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/112)): in «La mia tribù» e nella scheda del totem, con una connessione scarsa alcune immagini si fermavano a metà. Ora l'app controlla che ogni immagine arrivi intera e, se no, riprova da sola fino a 3 volte; se ancora non arriva, sull'immagine compare **Riprova**. Le immagini approvate (animali o piante, non dati personali) restano sul dispositivo e si riscaricano solo quando cambiano; quelle in attesa di approvazione no. Uscendo dall'app, o quando il dispositivo si azzera, vanno via con il resto dei dati.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.61.1
```

Nessuna migrazione del database.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.61.0 — 30 novembre 2026

### Novità

**Lo staff presente agli eventi** ([#126](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/126)): quando segni le presenze di un evento (non delle riunioni), nella sezione **Staff** l'app propone il capo unità e lo staff delle unità coinvolte; li segni presenti o assenti e con **Aggiungi un capo** scegli dalla Comunità Capi chi è venuto a dare una mano (**Togli** se l'hai aggiunto per errore). Si salva con le presenze, anche senza rete. I capi segnati presenti contano nel budget del campo al posto dello staff delle unità, nei totali delle presenze dell'anno e, se l'evento ha una quota per i capi, la ricevono loro.

**Tabella dei partecipanti** ([#126](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/126)): nella pagina dell'evento, per i capi che lo gestiscono e i capigruppo, una tabella con ragazzi/e e capi dello staff: unità, socio o capo e, se c'è una quota, **pagata**, **da pagare** o **non paga**; in alto il numero dei soci, dei capi, di chi paga e di chi no. Prima delle presenze è una previsione, dopo conta chi è presente.

**Chi non si può invitare, e perché** ([#125](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/125)): in **Invita chi non ha un account**, sotto l'elenco, **Non si possono invitare ora** mostra chi manca e il motivo: invito ancora valido, nessuna email, email già di un altro account, o email anche di un'altra persona, dicendo di chi (un figlio o una figlia, l'altro genitore, un'altra scheda con lo stesso nome, spesso un doppione da correggere). Prima il pannello poteva restare vuoto senza spiegazioni.

### Aggiornare

Dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.61.0
```

Nessuna migrazione del database.

### Documentazione

Il manuale del capo spiega lo staff presente, la tabella dei partecipanti e chi non si può invitare. Schermate rifatte per presenze e inviti, nuove per lo staff e la tabella.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.60.2 — 30 novembre 2026

### Correzioni

**Aggiornamento con lo script** ([#119](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/119)): lanciato da un utente che non può usare `sudo`, `scripts/aggiorna.sh` non riusciva a riavviare il servizio, i container della versione di prima continuavano a rispondere e lo script scriveva comunque «Fatto». Ora, se sudo non riesce, riavvia i container con `docker compose up -d`; prima di dire «Fatto» controlla che a rispondere siano i container della versione nuova e, se restano quelli di prima, torna alla versione precedente e lo dice.

### Aggiornare

Se non l'hai ancora fatto dopo la 1.60.1, rilancia una volta, da un utente che può usare `sudo`, `sudo scripts/installa-servizio.sh` e controlla che `grep COMPOSE /etc/systemd/system/qdc-aggiorna.service` mostri le virgolette. Poi aggiorna dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.60.2
```

Nessuna migrazione del database. Lo script che aggiorna è quello della versione installata: la correzione vale dall'aggiornamento successivo. Se questa volta il riavvio non riesce, `docker compose -f compose.prod.yml up -d` lo completa.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.60.1 — 30 novembre 2026

### Correzioni

**Aggiornamento dall'app** ([#119](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/119)): l'unità di systemd scritta da `scripts/installa-servizio.sh` non metteva tra virgolette `COMPOSE`, e systemd teneva solo `docker`: l'aggiornamento chiesto dalla pagina falliva nella costruzione («docker buildx build requires 1 argument»), lasciando l'app alla versione di prima. Ora le virgolette ci sono, e gli script si fermano con un messaggio chiaro se `COMPOSE` è sbagliato.

### Aggiornare

Se un aggiornamento dalla pagina è fallito così, **prima** correggi l'unità sul server, una volta:

```bash
sudo sed -i -E 's/^Environment=COMPOSE=(.*)$/Environment="COMPOSE=\1"/' /etc/systemd/system/qdc-aggiorna.service
sudo systemctl daemon-reload
```

Poi aggiorna dalla pagina **Aggiornamenti**, oppure dal terminale:

```bash
scripts/aggiorna.sh v1.60.1
```

Nessuna migrazione del database. Dopo l'aggiornamento, `sudo scripts/installa-servizio.sh` riscrive comunque le unità con la versione corretta.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.60.0 — 30 novembre 2026

### Novità

**Account e inviti dei genitori** ([#123](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/123)): nell'elenco **Genitori** i capi vedono accanto a ognuno se entra nell'app: **account attivo**, **invitato** (con la data fino a cui vale l'invito), **invito scaduto** o **mai invitato** (con «senza email» se non ha un indirizzo). Con **Accesso** filtrano l'elenco: Con account, Invitati, Senza account.

### Correzioni

**Servizio di sistema** ([#119](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/119)): `scripts/installa-servizio.sh` scrive il servizio per il proprietario della cartella dell'app, non per chi lancia `sudo`. Lanciato da un altro utente con `sudo`, prima il servizio non partiva (`.env`: permission denied); ora lo script lo dice e si ferma se quell'utente non può leggere `.env`.

### Aggiornare

```bash
scripts/aggiorna.sh v1.60.0
```

Nessuna migrazione del database. Se l'unità dell'aggiornamento dall'app non è ancora installata (lo dice la pagina Aggiornamenti), lancia `sudo scripts/installa-servizio.sh` (con `--nome` se il servizio ha un altro nome). Se aggiorni dalla 1.56 o precedente, segui anche le istruzioni della 1.57.0.

### Documentazione

La pagina del manuale su soci e genitori spiega lo stato dell'account; la guida di installazione dice con quale utente gira il servizio. Schermate rifatte per l'elenco dei genitori.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.59.0 — 30 novembre 2026

### Novità

**Genitori inattivi** ([#122](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/122)): un genitore senza figli in un'unità oggi è inattivo, da solo, in qualunque modo il figlio sia uscito (dall'app, con l'importazione o prima). L'elenco **Genitori** mostra solo gli attivi; con **Tutte le unità** si spunta **Mostra anche gli inattivi**, e nella scheda di un genitore inattivo i capi leggono «inattivo: nessun figlio in un'unità». L'account resta, per i propri dati e le quote da saldare; le email del gruppo già non gli arrivano. Se un figlio rientra, il genitore torna attivo.

### Aggiornare

```bash
scripts/aggiorna.sh v1.59.0
```

Nessuna migrazione del database. Se aggiorni dalla 1.56 o precedente, segui anche le istruzioni della 1.57.0.

### Documentazione

La pagina del manuale su soci e genitori spiega i genitori inattivi. Schermate rifatte per l'elenco dei genitori.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.58.0 — 30 novembre 2026

### Novità

**Genitori: inviti e figli accanto al nome** ([#121](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/121)):

- **Inviti:** in Genitori, **Invita chi non ha un account** ha la casella **Solo genitori di ragazzi/e attivi**, già spuntata: restano fuori i genitori di chi non è più in un'unità. Dopo **Tutti** si tolgono a mano quelli che non servono.
- **Figli accanto al nome:** per i capi, accanto a ogni genitore compaiono tra parentesi i nomi dei figli attivi, per esempio «Rossi Mario (Giulia, Luca)»: nell'elenco, negli inviti, nella scheda e quando lo si cerca per sceglierlo, anche scrivendo il nome del figlio.

### Aggiornare

```bash
scripts/aggiorna.sh v1.58.0
```

Nessuna migrazione del database. Se aggiorni dalla 1.56 o precedente, segui anche le istruzioni della 1.57.0 (importare da BuonaStrada, rilanciare il servizio di sistema).

### Documentazione

La pagina del manuale sulle persone spiega la casella e i figli tra parentesi. Schermate rifatte per gli inviti ai genitori e le schede dei genitori.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.57.0 — 30 novembre 2026

### Novità

**Modulo privacy dei soci** ([#120](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/120)): ogni socio deve avere la privacy a posto, compilata su BuonaStrada oppure con il modulo di AGESCI firmato e verificato.

- **Gestione digitale:** l'importazione legge da BuonaStrada chi ha compilato la privacy lì; se l'export non lo dice ancora, lo staff o un capogruppo lo segna nella scheda del socio.
- **Modulo già compilato:** i due moduli AGESCI (maggiorenni, e minorenni compilato dai genitori) arrivano con l'app, che li dà già compilati con i dati che conosce; in **Modulistica** un capogruppo può caricare una revisione nuova, data vuota.
- **Caricarlo firmato:** il socio maggiorenne o un genitore lo carica dalla pagina **Modulo privacy**, in PDF o con una foto per pagina; nella **Home** trova l'avviso se manca.
- **Verifica:** lo staff dell'unità o un capogruppo lo apre, indica i consensi per le foto e gli usi commerciali (se diversi da BuonaStrada diventano una correzione da riportare) e lo segna valido, oppure lo rifiuta con un motivo che arriva per email.
- **Privacy dei soci:** in Il mio gruppo, l'elenco dei soci senza privacy a posto, con il promemoria via email.
- **Iscrizione dall'app:** la privacy è il nuovo modulo, e l'iscrizione è completa solo con il modulo verificato.

**Aggiornare il server dall'app** ([#119](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/119)): l'amministratore tecnico, dal browser del computer, apre **Aggiornamenti** in Amministrazione: vede la versione installata, con **Controlla ora** l'ultima pubblicata, e la installa con **Aggiorna**, dopo aver confermato la sua identità. La pagina segue l'aggiornamento e alla fine gli amministratori tecnici ricevono un'email con l'esito.

### Aggiornare

```bash
scripts/aggiorna.sh v1.57.0
```

Tre migrazioni del database, applicate dallo script. Poi, **una volta**:

1. **Importa subito da BuonaStrada.** Fino al primo import l'app non sa chi ha compilato la privacy su BuonaStrada: tutti i soci risulterebbero senza privacy e i genitori vedrebbero l'avviso nella Home.
2. **Per aggiornare in futuro dall'app**, rilancia il servizio di sistema (serve `sudo`; con `--nome` se l'avevi installato con un altro nome):

   ```bash
   sudo scripts/installa-servizio.sh
   ```

   Servono anche `python3` e `flock` (pacchetto `util-linux`) sul server. Senza questo passo la pagina Aggiornamenti dice che il server non è pronto; l'aggiornamento con lo script continua a funzionare come prima.

Le iscrizioni dall'app ancora aperte avranno tra le cose che mancano anche il modulo privacy.

### Documentazione

Il manuale spiega il modulo privacy per genitori, capi e capigruppo, e l'aggiornamento dall'app per l'amministratore tecnico; la guida di installazione ha la sezione «Dall'app» in Aggiornamenti. Schermate rifatte per la scheda di un socio.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.56.0 — 30 novembre 2026

### Novità

**Numero di pagina nel PDF delle cerimonie** ([#118](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/118)): il PDF di una voce del libro delle cerimonie e tradizioni, quando è lungo più di una pagina, porta in fondo a ogni pagina «Pagina x di y».

### Correzioni

**Editor di testo con un testo lungo** ([#114](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/114)): la casella non cresce più oltre lo schermo; il testo scorre al suo interno e la barra dei pulsanti resta sempre in vista.

### Aggiornare

```bash
scripts/aggiorna.sh v1.56.0
```

Nessuna migrazione del database.

### Documentazione

La pagina del manuale sul libro delle cerimonie dice del numero di pagina nel PDF.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.55.0 — 30 novembre 2026

### Novità

**Quota di un evento provvisoria o tolta** ([#117](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/117)): nel modulo della quota di un evento c'è **Provvisoria: non ancora da pagare**. Finché è spuntata, nell'evento si vede «Quota provvisoria, da confermare» con importo e rate, ma la quota non arriva ai partecipanti: niente in **Le mie quote**, nessun promemoria, nessun pagamento. Quando la cifra è decisa togli la spunta e salva: da quel momento arriva a tutti. Con **Togli la quota…** l'evento resta senza quota.

- Rendere provvisoria una quota già arrivata, o toglierla, si può solo se nessuno ha pagato o segnalato un pagamento; altrimenti l'app dice chi, e prima vanno annullati quei pagamenti.

**Codice socio scritto a mano** ([#116](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/116)): quando BuonaStrada ha già dato il codice socio ma il socio non compare ancora nell'export, un capogruppo lo scrive nella scheda, in **Codice socio di BuonaStrada**. Da subito vale come quello vero in tutta l'app, e un capo non è più in attesa.

- Finché un'importazione non lo conferma si può correggere con **Correggi il codice socio**.
- Se BuonaStrada porta un codice diverso, vale quello di BuonaStrada e l'anteprima dell'importazione lo segnala; se il codice scritto in BuonaStrada è di un'altra persona, il socio torna al codice provvisorio, senza scambiare le due persone.

### Aggiornare

```bash
scripts/aggiorna.sh v1.55.0
```

Due migrazioni del database, applicate dallo script.

### Documentazione

Le pagine del manuale sugli eventi, sulle iscrizioni e su BuonaStrada spiegano le novità. Schermate rifatte per la quota di un evento e per la scheda di un capo con codice provvisorio.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.54.0 — 30 novembre 2026

### Novità

**Quote di un evento segnate pagate insieme** ([#115](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/115)): nella scheda dell'evento, sotto **Chi ha pagato**, il pulsante **Segna pagate** elenca le quote ancora da pagare. Spunta quelle pagate, o tocca **Seleziona tutte da pagare**, e per ognuna controlla importo, data, come ha pagato, cassa e chi ha versato; poi tocca **Segna pagato**.

- **Proposte:** chi ha versato parte dal genitore per un minore e dal socio per un adulto; data, modo e cassa da quelli della quota spuntata per ultima.
- **Ricevute:** le quote della stessa famiglia con gli stessi dati fanno una sola ricevuta, che parte per email come sempre. Se anche una sola quota ha un errore non si registra niente.
- Le quote che non puoi segnare (per esempio dei ragazzi di un'altra unità) compaiono senza casella.

**Ricevute firmate dai capigruppo, in PDF/A** ([#115](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/115)): ogni ricevuta, anche quelle già emesse, porta in fondo i nomi dei capigruppo in carica il giorno del pagamento, e il file è in PDF/A, il formato pensato per conservare i documenti nel tempo. Un carattere che il font della ricevuta non ha (una lettera cirillica, un'emoji) compare come «?».

**Stili nell'editor di testo** ([#114](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/114)): in tutti i testi formattati (modelli delle email, verbali, ordine del giorno, libro delle cerimonie, progetto del capo…) il menu **Stile** all'inizio della barra cambia il paragrafo in **Titolo 1**, **Titolo 2**, **Titolo 3**, **Paragrafo in risalto**, **Citazione** o **Nota in piccolo**; due pulsanti nuovi per il **barrato** e la **linea di separazione**. Gli stili si vedono nell'app, nelle email e nei PDF. I titoli scritti finora restano Titolo 1 e Titolo 2.

**Anticamera dell'Alta Squadriglia** ([#113](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/113)): accanto a chi è in anticamera c'è scritto «in anticamera dal», per non confonderlo con il giorno d'ingresso.

### Aggiornare

```bash
scripts/aggiorna.sh v1.54.0
```

Nessuna migrazione del database. Il server usa tre librerie nuove per le ricevute in PDF/A (pikepdf, lxml, fonttools): la prima build è un po' più lunga. Dopo l'aggiornamento, come prima prova, scarica una ricevuta.

### Documentazione

Le pagine del manuale sugli eventi, sui pagamenti, sull'editor di testo e sul libro delle cerimonie spiegano le novità. Schermate rifatte per la quota di un evento e per l'editor.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.53.0 — 28 novembre 2026

### Novità

**Alta Squadriglia con un nome** ([#113](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/113)): nella pagina del reparto l'Alta Squadriglia ha un nome, che lo staff del reparto e i capigruppo cambiano quando vogliono. Ne è aperta una alla volta per reparto, o per due reparti collegati.

- **Chiuderla:** **Chiudi l'Alta Squadriglia**, dopo una conferma, la chiude per sempre: chi è dentro esce e resta nello storico, l'anticamera si svuota. Le chiuse restano in fondo al riquadro, con chi c'era.
- **Crearne una nuova:** parte vuota; si possono copiare le voci del libro della vecchia (per esempio la cerimonia d'ingresso), con testo, condizioni e allegati, senza chi le ha vissute.
- **Nel libro delle cerimonie** una voce dell'Alta Squadriglia si sceglie direttamente per nome, e la condizione **È nell'Alta Squadriglia** chiede quella. Le voci di un'Alta Squadriglia chiusa restano con il suo nome: le leggono i capi e chi le ha vissute.
- Le riunioni ricorrenti dell'Alta Squadriglia prendono il suo nome.

**Reparti collegati** ([#111](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/111)): nel modulo di una voce del Consiglio capi i due reparti collegati sono una scelta sola, con tutti e due i nomi; il riquadro dell'Alta Squadriglia dice con quale reparto è condivisa.

### Aggiornare

```bash
scripts/aggiorna.sh v1.53.0
```

Tre migrazioni del database, applicate dallo script. L'Alta Squadriglia che c'era diventa quella aperta del reparto, con il nome «Alta Squadriglia» e tutto quello che aveva, storia compresa: cambiale il nome dalla pagina del reparto.

### Documentazione

Le pagine del manuale sull'unità e sul libro delle cerimonie spiegano come creare, rinominare e chiudere l'Alta Squadriglia e cosa succede alle sue voci. Schermate rifatte per la pagina del reparto e per il libro.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.52.0 — 28 novembre 2026

### Novità

**Libro delle cerimonie: di chi è una voce** ([#111](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/111)): una voce può essere di tutto il gruppo, della Comunità capi, di una o più unità (anche il noviziato), dell'Alta Squadriglia o del Consiglio capi di un reparto, di una o più squadriglie, del Consiglio degli Anziani.

- **Chi scrive:** gruppo e Comunità capi i capigruppo; le voci di più unità lo staff di una qualsiasi di esse (aggiunge solo le proprie); Alta Squadriglia, Consiglio capi e squadriglie lo staff del reparto; Consiglio degli Anziani lo staff del branco o del cerchio. I capigruppo sempre.
- **Chi legge:** scegliendo di chi è la voce, l'app compila le condizioni che corrispondono; si possono cambiare. Nuova condizione **È in una squadriglia**; **Consiglio capi** e **Alta Squadriglia** si possono chiedere di un reparto (con quello collegato).

**La tribù ha vissuto la cerimonia del totem:** chi ha un nome di totem, o ha acceso **Modifica totem**, compare da solo nel registro della cerimonia del totem («nella tribù» al posto del giorno) e la legge. Chi è segnato lì senza un nome di totem se lo scrive da sé, una volta.

**Alta Squadriglia con l'anticamera:**

- Nella pagina del reparto lo staff mette in **anticamera** chi sta per entrare e lo fa **entrare** con il suo giorno, anche direttamente e con un giorno degli anni passati, per chi c'era già prima dell'app. Chi è entrato resta anche gli anni dopo, finché è in reparto; chi esce o viene tolto resta nella storia, **Negli anni passati**.
- Due reparti collegati hanno una sola Alta Squadriglia.
- Chi è in anticamera non legge le voci dell'Alta Squadriglia finché non entra; alle riunioni e agli eventi dell'Alta Squadriglia è invitato solo se lo staff spunta **Invita anche chi è nell'anticamera**.
- Una voce dell'Alta Squadriglia può essere la **cerimonia d'ingresso**: chi viene segnato tra chi l'ha vissuta entra quel giorno, e chi entra dalla pagina del reparto compare da solo tra chi l'ha vissuta.
- Con l'aggiornamento gli elenchi per anno di prima diventano periodi: gli anni di fila di ognuno diventano un periodo, dal 1° ottobre del primo al 30 settembre dell'ultimo. Chi è nell'elenco di quest'anno resta dentro.

### Aggiornare

```bash
scripts/aggiorna.sh v1.52.0
```

Cinque migrazioni del database (di chi è una voce, la cerimonia d'ingresso, l'Alta Squadriglia a periodi), applicate dallo script.

### Documentazione

Le pagine del manuale sul libro delle cerimonie, sull'unità (il riquadro Alta Squadriglia), sulle riunioni e sugli eventi spiegano le novità; quella della tribù, nel solo manuale generico, la cerimonia del totem. Schermate rifatte per il libro e per la pagina del reparto.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.51.0 — 27 novembre 2026

### Novità

**Libro delle cerimonie e tradizioni** ([#110](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/110)): una nuova voce del menu, **Cerimonie e tradizioni**, raccoglie le cerimonie e le tradizioni del gruppo, ognuna di tutto il gruppo o di un'unità, con il testo formattato, il PDF e gli allegati (PDF o immagini fino a 10 MB). È una funzione che si accende nelle **Impostazioni**; arriva spenta.

- **Chi scrive:** le voci di tutto il gruppo i capigruppo, quelle di un'unità lo staff dell'unità (anche collegata) e i capigruppo.
- **Chi legge:** tutti i capi leggono tutte le voci; i genitori mai. Un ragazzo o una ragazza legge una voce, finché è nel gruppo, se soddisfa le sue condizioni (unità, branca, incarico di squadriglia, Consiglio capi, Alta Squadriglia, nome di totem, passaggio, Promessa, tappa, Partenza, un'altra cerimonia vissuta), se è stato scelto a mano o se è nel registro. Prima di salvare, **Chi la legge oggi** mostra l'elenco.
- **Chi l'ha vissuta:** ogni voce ha il registro di chi l'ha vissuta, con il giorno, anche negli anni passati. Lo vedono i capi e, per la loro voce, chi c'è segnato.
- **Senza rete:** aprendo il libro con la rete, il telefono tiene cifrati i testi delle voci che leggi; PDF, allegati e registro solo con la rete.

**Cerimonia del totem nel libro:** il testo che era nelle **Impostazioni** diventa una voce del libro, letta come prima solo dai capi, e «La mia tribù» rimanda lì. Un gruppo che l'aveva già scritta trova il libro acceso dopo l'aggiornamento.

### Aggiornare

```bash
scripts/aggiorna.sh v1.51.0
```

Sei migrazioni del database (il libro, con la cerimonia del totem portata dalle impostazioni), applicate dallo script.

### Documentazione

Una nuova pagina del manuale, **Cerimonie e tradizioni**, spiega come leggere, scrivere, scegliere chi legge, segnare chi l'ha vissuta e usare il libro senza rete, con le schermate. Le pagine della tribù e delle impostazioni del gruppo rimandano al libro.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.50.0 — 27 novembre 2026

### Novità

**Auguri di compleanno** ([#86](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/86)): il giorno del compleanno, alle 8, chi compie gli anni riceve sul telefono una notifica di auguri, per esempio «Tanti auguri, Marco!», invece di niente. Se festeggia anche qualcun altro, la notifica con il suo nome arriva a parte. Si spengono con **Compleanni del giorno**, come le altre. Il testo lo cambiano capigruppo e amministratore tecnico in **Impostazioni**, gruppo **Testi**, **Auguri di compleanno**; [Nome] deve esserci.

**Babbo Natale segreto nel pannello di amministrazione** ([#109](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/109)): per chi proprio non riesce a entrare nell'app e vuole sapere a chi fare il regalo, l'amministratore tecnico, e solo lui, legge nel pannello di amministrazione gli scambi, i partecipanti e a chi fa il regalo ciascuno. Solo in lettura, e solo mentre la funzione è accesa.

**Pannello di amministrazione solo nel browser** ([#109](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/109)): la voce del menu non compare più nell'app installata; resta quando il sito è aperto in una scheda del browser.

### Aggiornamenti tecnici

Librerie aggiornate: django-auditlog 3.4.2 e django-ninja 1.8.0 per il server; Vue 3.5.45, vue-router 5.5, Vite 8.3.8, l'editor di testo (tiptap 3.33) e altri strumenti per l'app.

### Aggiornare

```bash
scripts/aggiorna.sh v1.50.0
```

Una migrazione del database (il testo degli auguri), applicata dallo script.

### Documentazione

Il manuale spiega gli auguri nelle pagine dei compleanni e delle notifiche, e il testo nelle impostazioni del gruppo. Le pagine del Babbo Natale segreto e dell'amministratore tecnico spiegano il pannello di amministrazione.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.49.0 — 25 novembre 2026

### Novità

**Partecipanti selezionati: filtro per unità** ([#106](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/106)): scegliendo le persone di una riunione, un menu mostra solo quelle di un'unità o della Co.Ca.; **Scegli tutti** e **Togli tutti** valgono per le persone mostrate. Chi è già scelto resta scelto cambiando unità.

### Aggiornare

```bash
scripts/aggiorna.sh v1.49.0
```

Nessuna migrazione del database.

### Documentazione

Il manuale del capo spiega il filtro, con le schermate aggiornate.

Provata con i test e nel browser. Se qualcosa non va, segnalalo con una issue.

## 1.48.1 — 25 novembre 2026

### Correzioni

- **Testi lunghi sul telefono** ([#105](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/105)): nella pagina di un evento «Un altro recapito per le emergenze, solo per questo evento…» usciva dal riquadro. Ora va a capo, come altri tre testi lunghi: le regole sul rapporto con il minore, il verbale collegato da aggiungere e «Non sei tu?» nella pagina di sblocco.

### Aggiornare

```bash
scripts/aggiorna.sh v1.48.1
```

Nessuna migrazione del database.

### Documentazione

Rifatte le schermate del manuale che cambiano.

Provata con i test e nel browser in formato telefono. Se qualcosa non va, segnalalo con una issue.

## 1.48.0 — 25 novembre 2026

### Novità

**Bootstrap 6.0.0-alpha.2** ([#103](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/103)): la grafica passa al tema AGESCI 3.0.0a5. Le funzioni non cambiano. Su computer sparisce la striscia vuota a destra della pagina, nei campi data e ora l'icona è in fondo al campo e le intestazioni sono più vicine ai campi. I browser che servono restano gli stessi.

### Aggiornare

```bash
scripts/aggiorna.sh v1.48.0
```

Nessuna migrazione del database.

### Documentazione

Rifatte le schermate del manuale che cambiano.

Provata con i test, confrontando tutte le schermate del manuale prima e dopo e provando le pagine principali con Chromium 130, Firefox 131 e 132 e WebKit 18.0 e 18.2 (il motore di Safari, non su un iPhone vero). Se qualcosa non va, segnalalo con una issue.

## 1.47.1 — 25 novembre 2026

### Correzioni

- **Riunioni di staff** ([#104](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/104)): in **Riunioni di ogni settimana** le serie di staff si vedevano (titolo, orari e luogo) anche dagli altri capi. Ora le vedono solo i capi di quegli staff e i capigruppo, come le singole riunioni. Le serie con partecipanti selezionati le vedono anche i capi invitati.

### Aggiornare

```bash
scripts/aggiorna.sh v1.47.1
```

Nessuna migrazione del database.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.47.0 — 25 novembre 2026

### Novità

**Avviso nei dispositivi troppo vecchi** ([#102](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/102)): dove il browser non ha le funzioni che servono all'app (per esempio un iPhone prima di iOS 17.5), in cima alla pagina un avviso lo dice e invita ad aggiornare il dispositivo o a usarne un altro. Compare anche se l'app non parte e si può chiudere. Chi può usare l'app non lo vede.

### Aggiornare

```bash
scripts/aggiorna.sh v1.47.0
```

Nessuna migrazione del database.

### Documentazione

L'introduzione del manuale spiega l'avviso.

Provata con i test e simulando nel browser le funzioni mancanti, non su un dispositivo vecchio vero. Se qualcosa non va, segnalalo con una issue.

## 1.46.0 — 25 novembre 2026

### Novità

**Partecipanti selezionati** ([#100](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/100)): creando una riunione, in **Di chi** c'è **Partecipanti selezionati**: si scelgono direttamente le persone, e il titolo è obbligatorio. Lo staff sceglie tra i ragazzi/e delle sue unità (anche collegate) e tutti i capi, i capigruppo tra tutti i soci. La vedono solo gli invitati, i genitori dei minorenni invitati, chi l'ha creata e i capigruppo; la gestiscono chi l'ha creata e i capigruppo, che dalla pagina della riunione aggiungono e tolgono partecipanti. Singola o in serie, con ordine del giorno, verbale, uniforme, anche online o mista.

**Avvisa gli invitati** ([#100](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/100)): creando una riunione si può mandare un'email agli invitati e ai genitori dei minorenni. La spunta è accesa per le riunioni singole e con partecipanti selezionati, spenta per le altre serie; per una serie parte una sola email. Riunioni dei genitori e assemblea hanno come prima la convocazione.

**I miei eventi e gli altri** ([#101](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/101)): chi vede anche eventi a cui non è invitato, come i capigruppo, distingue i suoi (propri, dei figli e delle unità in cui è in servizio): fondo pieno nel mese, barra a lato in Prossimi eventi e nelle pagine Eventi e Riunioni.

**Fine proposta dopo l'inizio** ([#99](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/99)): in riunioni ed eventi, cambiando l'inizio la fine si sposta e la durata resta la stessa; in un evento nuovo si propone due ore dopo.

### Correzioni

- **Calendario**: cambiando vista mentre il calendario si caricava potevano restare gli eventi della vista di prima.

### Aggiornare

```bash
scripts/aggiorna.sh v1.46.0
```

Una migrazione del database, applicata dallo script.

### Documentazione

Il capitolo sulle riunioni spiega i partecipanti selezionati, l'avviso agli invitati e i colori del calendario.

Provata con i test e nel browser con i dati di prova. Se qualcosa non va, segnalalo con una issue.

## 1.45.0 — 24 novembre 2026

### Novità

**Quota per i capi negli eventi** ([#98](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/98)): la quota di un evento ha il campo **Quota per i capi**. Vuoto, il caso normale, i capi non pagano; con un importo, più basso di quello dei ragazzi/e, lo pagano in una volta con il saldo, senza sconto famiglia. Conta come capo chi è nella Comunità capi il primo giorno dell'evento. Salvando la quota, quelle dei capi non ancora pagate seguono il campo: con il campo vuoto si annullano (così si tolgono quelle emesse per errore, come all'Apertura); quelle già pagate restano.

### Aggiornare

```bash
scripts/aggiorna.sh v1.45.0
```

Una migrazione del database, applicata dallo script. Per togliere le quote dei capi emesse per errore, apri l'evento, **Cambia la quota** e salvala con **Quota per i capi** vuota.

### Documentazione

Il capitolo sugli eventi spiega la quota per i capi.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.44.0 — 24 novembre 2026

### Novità

**Pagine lunghe divise in gruppi** ([#96](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/96)): la scheda di un socio, la pagina dell'unità e quella di un evento, la Progressione personale e le Impostazioni sono divise in gruppi che si aprono e si chiudono. All'apertura è aperto il gruppo principale (i dati del socio, le squadriglie del reparto o lo staff delle altre unità, i dettagli dell'evento, le tappe, il sito); se ne apre uno alla volta. Tornando indietro da un'altra pagina si ritrova il gruppo che era aperto.

**Soci: ordine dell'elenco** ([#97](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/97)): sopra l'elenco dei soci e dei genitori, **Ordina per** cognome, nome (allora si legge «Nome Cognome») o codice socio; la scelta resta tornando indietro.

### Correzioni

- **Aggiornamento** ([#93](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/93)): prima di costruire la nuova versione lo script mette da parte le immagini di quella installata con un nome di riserva. Con le versioni recenti di Docker, senza nome venivano cancellate appena partiva la nuova versione, e il ritorno indietro avrebbe dovuto ricostruirle, con l'app in manutenzione per minuti. I nomi di riserva si tolgono alla fine di un aggiornamento riuscito.

### Aggiornare

Per usare già lo script con i nomi di riserva in questo aggiornamento, dalla cartella dell'app:

```bash
git fetch --tags && git show v1.44.0:scripts/aggiorna.sh > /tmp/aggiorna.sh
QDC_RADICE="$PWD" bash /tmp/aggiorna.sh v1.44.0
```

Altrimenti, come sempre:

```bash
scripts/aggiorna.sh v1.44.0
```

Nessuna migrazione del database.

### Documentazione

L'introduzione spiega i gruppi delle pagine lunghe; il capitolo sui soci l'ordine dell'elenco e i gruppi della scheda. Rifatte le schermate delle pagine divise in gruppi.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.43.3 — 24 novembre 2026

### Correzioni

- **Aggiornamento** ([#93](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/93)): con le versioni recenti di Docker le immagini della versione precedente le cancella Docker stesso appena si avvia la nuova; lo script ora le conta come tolte, invece di dire «Non riesco a togliere l'immagine… No such image».

### Aggiornare

```bash
scripts/aggiorna.sh v1.43.3
```

Nessuna migrazione del database.

Provata con Podman su immagini di prova. Se qualcosa non va, segnalalo con una issue.

## 1.43.2 — 24 novembre 2026

### Correzioni

- **Menu a tendina sul telefono** ([#95](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/95)): non escono più dal loro riquadro (per esempio «Sposta in…» nella riorganizzazione delle squadriglie di due reparti collegati) e la pagina non scorre più di lato; una voce troppo lunga viene accorciata.

### Aggiornare

Per usare già lo script di aggiornamento corretto nella 1.43.1, dalla cartella dell'app:

```bash
git fetch --tags && git show v1.43.2:scripts/aggiorna.sh > /tmp/aggiorna.sh
QDC_RADICE="$PWD" bash /tmp/aggiorna.sh v1.43.2
```

Nessuna migrazione del database.

Provata con i test e nel browser a larghezza da telefono. Se qualcosa non va, segnalalo con una issue.

## 1.43.1 — 24 novembre 2026

### Correzioni

- **Aggiornamento** ([#93](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/93)): con le versioni recenti di Docker lo script non toglieva le immagini della versione precedente («tolte: 0»). Ora le trova per nome e, se una non si può togliere, dice perché.

### Aggiornare

Lo script che gira è quello della versione installata: per usare già quello corretto, dalla cartella dell'app:

```bash
git fetch --tags && git show v1.43.1:scripts/aggiorna.sh > /tmp/aggiorna.sh
QDC_RADICE="$PWD" bash /tmp/aggiorna.sh v1.43.1
```

Nessuna migrazione del database. Le immagini senza nome lasciate dagli aggiornamenti precedenti si tolgono una volta a mano con `docker image prune -f` (solo quelle che nessun container usa).

Provata con Podman su immagini di prova. Se qualcosa non va, segnalalo con una issue.

## 1.43.0 — 24 novembre 2026

### Novità

**Aggiornamenti con meno manutenzione** ([#93](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/93)): `scripts/aggiorna.sh` costruisce la nuova versione mentre l'app è ancora in linea; la manutenzione dura solo backup, migrazioni e avvio. Se la costruzione non riesce, l'app non va mai in manutenzione. Se la nuova versione non risponde, si torna a quella di prima senza ricostruirla. Dopo un aggiornamento riuscito si cancellano le immagini della versione precedente (solo quelle dell'app) e, con Docker, la cache di costruzione più vecchia di quattro settimane.

### Aggiornare

Lo script che gira è quello della versione installata: per usare già il nuovo ordine in questo aggiornamento, dalla cartella dell'app:

```bash
git fetch --tags && git show v1.43.0:scripts/aggiorna.sh > /tmp/aggiorna.sh
QDC_RADICE="$PWD" bash /tmp/aggiorna.sh v1.43.0
```

Altrimenti, come sempre (il nuovo ordine varrà dal prossimo aggiornamento):

```bash
scripts/aggiorna.sh v1.43.0
```

Nessuna migrazione del database.

### Documentazione

La guida d'installazione, in «Aggiornamenti», descrive il nuovo ordine.

Provata con Podman su immagini di prova. Se qualcosa non va, segnalalo con una issue.

## 1.42.1 — 24 novembre 2026

### Correzioni

- **Aggiornamento dell'app** ([#94](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/94)): quando c'è una nuova versione compare un solo avviso. Se il browser l'ha già scaricata c'è solo il riquadro in basso con **Aggiorna** e **Più tardi**; altrimenti, o dopo **Più tardi**, il pulsante **Aggiorna** nel piè di pagina.

### Aggiornare

```bash
scripts/aggiorna.sh v1.42.1
```

Nessuna migrazione del database.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.42.0 — 24 novembre 2026

### Novità

**Modelli delle email divisi per argomento** ([#92](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/92)): in **Impostazioni** → **Modelli delle email** i modelli sono raggruppati (account e accesso, iscrizioni, lista d'attesa, eventi e riunioni, quote e spese, bacheca, BuonaCaccia, maggiore età, squadriglie, riepiloghi per i capigruppo, Babbo Natale segreto), tutti chiusi; se ne apre uno alla volta. Accanto a ogni gruppo: quanti modelli, quanti personalizzati e quanti da correggere.

**Babbo Natale segreto: chi non si può avvisare** ([#91](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/91)): per un partecipante senza account né email, e senza genitori con un'email, chi gestisce lo scambio vede dopo l'estrazione a chi fa il regalo, per dirglielo a voce. Gli altri abbinamenti restano segreti.

### Aggiornare

```bash
scripts/aggiorna.sh v1.42.0
```

Nessuna migrazione del database.

### Documentazione

Il capitolo sulle impostazioni descrive i gruppi dei modelli; quello sul Babbo Natale segreto chi va avvisato a voce.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.41.2 — 24 novembre 2026

### Correzioni

- **Babbo Natale segreto** ([#91](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/91)): dopo l'estrazione l'email arriva a tutti i partecipanti, anche a chi ha un account, che riceve in più la notifica. Il testo per chi ha un account è un modello nuovo, **Babbo Natale segreto (con account)**, in **Modelli delle email**.

### Aggiornare

```bash
scripts/aggiorna.sh v1.41.2
```

Nessuna migrazione del database.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.41.1 — 24 novembre 2026

### Correzioni

- **Babbo Natale segreto** ([#91](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/91)): le email dell'estrazione partono subito, senza aspettare nella coda delle email né il limite giornaliero, e sempre, anche se le email a capi, genitori o ragazzi sono spente nelle impostazioni.

### Aggiornare

```bash
scripts/aggiorna.sh v1.41.1
```

Nessuna migrazione del database.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.41.0 — 24 novembre 2026

### Novità

**Funzioni facoltative** ([#91](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/91)): in **Impostazioni** il riquadro **Funzioni facoltative** permette ai capigruppo e all'amministratore tecnico di accendere e spegnere le funzioni che il gruppo può scegliere di non usare. Una funzione nuova arriva spenta. Spenta, sparisce per tutti con le sue email e notifiche; quello che contiene resta e torna riaccendendola.

**Babbo Natale segreto** ([#91](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/91)), la prima funzione facoltativa: lo staff di un'unità e i capigruppo creano uno scambio di regali, scelgono i partecipanti (un'unità o una squadriglia intera, poi le singole persone) e fanno l'estrazione. Ognuno fa il regalo a un altro, in un unico giro, e se possibile fratelli e sorelle non si estraggono tra loro. Chi ha un account riceve una notifica e lo vede nell'app; chi non ce l'ha riceve un'email con l'invito ad attivarlo; per i più piccoli l'email va ai genitori. Nessuno vede gli abbinamenti, neanche chi organizza. Dopo l'estrazione si può ritirare o aggiungere qualcuno (cambia solo chi è toccato) e rimandare l'avviso a chi si sceglie. Il testo delle due email si cambia nei modelli delle email.

### Aggiornare

```bash
scripts/aggiorna.sh v1.41.0
```

Due migrazioni del database, applicate dallo script. Il Babbo Natale segreto è spento: per usarlo accendilo in **Impostazioni** → **Funzioni facoltative**.

### Documentazione

Un capitolo nuovo, «Babbo Natale segreto», e nel capitolo sulle impostazioni le funzioni facoltative.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.40.0 — 23 novembre 2026

### Novità

**Uscita dal gruppo registrata nell'app** ([#90](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/90)): nella scheda di un socio, il riquadro **Uscita dal gruppo** permette allo staff dell'unità (per i suoi ragazzi/e) e ai capigruppo (per tutti, capi compresi) di registrare che ha lasciato il gruppo, da un giorno scelto, senza aspettare BuonaStrada. Da quel giorno esce dalle unità, dalla squadriglia e dagli incarichi; si scelgono le quote non pagate da annullare. L'account del socio e dei genitori resta. L'uscita va tra le correzioni da inoltrare alla segreteria; l'importazione la chiude quando BuonaStrada dà il socio uscito, e la mostra tra le differenze finché lo dà ancora attivo. Si annulla dalla scheda, o scartando la correzione.

**Come capo squadriglia nella bozza delle squadriglie** ([#88](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/88)): nella bozza lo staff segna chi sarà «come capo squadriglia». Applicandola, dal suo primo giorno lo è solo chi è segnato, fino al 30 settembre; annullandola torna tutto come prima. Chi è segnato vede la bozza come i futuri capi squadriglia, senza il segno; il PDF per i capi lo riporta.

### Correzioni

- **Soci** ([#89](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/89)): tornando indietro dalla scheda di un socio restano l'unità scelta e la ricerca.

### Aggiornare

```bash
scripts/aggiorna.sh v1.40.0
```

Due migrazioni del database, applicate dallo script.

### Documentazione

Il capitolo sui soci spiega l'uscita dal gruppo, quello su BuonaStrada la correzione da inoltrare, quello sull'unità il segno nella bozza delle squadriglie.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.39.0 — 23 novembre 2026

### Novità

**Come capo squadriglia** ([#88](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/88)): un vice capo squadriglia, o uno squadrigliere, che fa parte del Consiglio capi può avere nell'app gli stessi compiti del capo squadriglia, nella sua squadriglia e insieme al capo squadriglia, compreso l'invito alle riunioni del Consiglio capi. Lo staff del reparto accende l'interruttore **Come capo squadriglia** accanto al suo nome, nella pagina del reparto. Il suo incarico non cambia e lo sanno solo i capi, lui/lei (con un messaggio in **La mia squadriglia**) e i suoi genitori. Vale fino al 30 settembre, poi va riacceso; finisce prima se lo staff lo spegne o se cambia squadriglia.

### Aggiornare

```bash
scripts/aggiorna.sh v1.39.0
```

### Documentazione

I capitoli sull'unità (capi) e sul capo squadriglia (ragazzi/e) spiegano l'interruttore.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.38.0 — 23 novembre 2026

### Novità

**Nome di totem scritto da sé** ([#87](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/87)): nella scheda di una persona, il riquadro **Nome di totem** ha l'interruttore **Modifica totem**: chi lo accende permette alla persona di scrivere o cambiare da sé il proprio nome di totem, una volta sola. Lo vede e lo accende qualsiasi capo che ha già un nome di totem, mai per sé stesso; finché nessun capo ne ha uno, i capigruppo. Dopo ogni modifica del nome, chiunque la faccia, l'interruttore si spegne. Il ragazzo/a lo scrive in **Il mio profilo**, dove un messaggio gli dice che può farlo una volta sola; finché non l'ha scritto, **La mia tribù** non mostra niente, e senza nome di totem e con l'interruttore spento non vede alcun riferimento al totem. Lo staff dell'unità e i capigruppo continuano ad assegnarlo come prima.

### Aggiornare

```bash
scripts/aggiorna.sh v1.38.0
```

### Documentazione

Il capitolo sui nomi di totem del manuale generico spiega come scrivere il proprio nome di totem e come permetterlo con **Modifica totem**.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.37.0 — 23 novembre 2026

### Novità

**Compleanni** ([#86](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/86)): nel **Calendario** ragazzi/e e capi trovano **Prossimi compleanni**, con chi compie gli anni nei prossimi 30 giorni, il giorno, gli anni e l'unità; nel calendario del mese una piccola torta segna i giorni dei compleanni. I ragazzi/e vedono la propria unità, capi compresi; i capi tutto il gruppo, con la Comunità capi in evidenza. Chi ha le notifiche sul telefono riceve alle 8 quelle dei compleanni del giorno, con il solo nome di battesimo: i ragazzi/e per la propria unità, i capi per le unità in cui sono in servizio e per la Comunità capi. Si spengono in **Privacy e preferenze** con **Compleanni del giorno**; non c'è un'email. I genitori non vedono i compleanni.

### Aggiornare

```bash
scripts/aggiorna.sh v1.37.0
```

Aggiungi al cron la riga di `avvisa_compleanni` di `deploy/cron/qdc.crontab` (alle 8, manda le notifiche dei compleanni).

### Documentazione

I capitoli sul calendario dei capi e dei ragazzi/e e quello sulle notifiche descrivono i compleanni; la guida d'installazione elenca il nuovo lavoro giornaliero.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.36.2 — 21 novembre 2026

### Correzioni

**Aggiornamenti delle librerie**: l'editor di testo e la libreria che mostra i PDF dentro l'app (pdf.js 6.5) sono aggiornati, con piccole correzioni. Per chi usa l'app non cambia niente.

### Aggiornare

```bash
scripts/aggiorna.sh v1.36.2
```

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.36.1 — 21 novembre 2026

### Correzioni

**Aggiornamenti di sicurezza**: Django passa alla 6.1.3, che corregge sette problemi di sicurezza (tra cui gli hash delle password visibili a chi nell'amministrazione ha solo il permesso di vedere gli utenti), e django-ninja alla 1.7.3, che non manda più nelle risposte campi oltre a quelli previsti. Per chi usa l'app non cambia niente.

### Aggiornare

```bash
scripts/aggiorna.sh v1.36.1
```

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.36.0 — 21 novembre 2026

### Novità

**Nomi di totem** ([#85](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/85)): ogni socio dal reparto in su, capi compresi, può avere un nome di totem, assegnato dallo staff della sua unità o dai capigruppo (quello di un capo dai capigruppo), con un'immagine che lo rappresenta. Le immagini caricate dai ragazzi/e le vedono gli altri dopo l'approvazione di un capo; un capo può togliere un'immagine non adatta scrivendo il motivo. La pagina **La mia tribù** (in **Attività**) la vedono i capi e chi ha un nome di totem: la descrizione della tribù e tutti i nomi di totem del gruppo; di chi è ogni nome lo sanno i capi, i ragazzi/e solo per la propria unità e per i capi. I genitori non vedono i nomi di totem. Nelle **Impostazioni** i capigruppo cambiano la descrizione e possono scrivere la cerimonia del totem, che leggono e scaricano in PDF solo i capi.

### Aggiornare

```bash
scripts/aggiorna.sh v1.36.0
```

### Documentazione

I nomi di totem sono descritti solo nel [manuale generico](https://qdc-manuale.readthedocs.io), non in quello di Avellino 1.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.35.0 — 20 novembre 2026

### Novità

**Invita nel gruppo dalla lista d'attesa** ([#83](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/83)): nella lista d'attesa dei capi, in alto accanto al titolo, **Invita nel gruppo** porta al link, al QR code e al volantino della lista d'attesa. Resta anche nel menu del profilo.

### Aggiornare

```bash
scripts/aggiorna.sh v1.35.0
```

### Documentazione

Il capitolo sulle iscrizioni dei capi dice dove trovare **Invita nel gruppo** nella lista d'attesa.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.34.1 — 14 novembre 2026

### Correzioni

**Inviti e quote di chi esce dall'unità** ([#80](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/80)): chi esce dall'unità (anche con un passaggio preparato) e ha una quota dell'evento non ancora pagata la vede annullata da sola, con il motivo «Non è più nell'unità», e non è più invitato; prima restava invitato. Se ha già pagato, anche in parte, o ha segnalato un pagamento ancora da verificare, resta invitato e decide lo staff.

### Aggiornare

```bash
scripts/aggiorna.sh v1.34.1
docker compose exec -T web python manage.py allinea_inviti
```

Il secondo comando applica subito la correzione a quello che c'è già; altrimenti lo fa il cron della notte.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.34.0 — 14 novembre 2026

### Correzioni

**Invitati sempre allineati ai membri delle unità** ([#80](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/80)): gli invitati di riunioni ed eventi ancora da fare seguono chi è oggi nelle unità. Chi entra (nuovo socio, passaggio, spostamento) è invitato subito, senza aspettare che qualcuno apra la riunione; chi esce non lo è più, a meno che abbia già presenze o quote; chi è stato escluso a mano resta escluso. Con un passaggio preparato, dal giorno dopo la sua data il ragazzo/a esce dagli inviti dell'unità di partenza ed entra in quelli dell'unità di arrivo. Il passato resta com'è.

### Aggiornare

```bash
scripts/aggiorna.sh v1.34.0
docker compose exec -T web python manage.py allinea_inviti
```

Il secondo comando allinea una volta le riunioni e gli eventi già creati; aggiungi anche la riga di `allinea_inviti` di `deploy/cron/qdc.crontab` al cron, che lo ripete ogni notte come rete di sicurezza.

### Documentazione

Il capitolo sugli eventi spiega come cambiano gli invitati.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.33.0 — 14 novembre 2026

### Novità

**Eliminare una riunione** ([#79](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/79)): oltre ad annullarla, una riunione si può eliminare del tutto, per esempio quella di una serie che cade in un giorno festivo. In fondo alla sua pagina, **Elimina la riunione…** chiede conferma e dice che cosa si perde con lei (presenze, verbale, ordine del giorno, allegati); con **Avvisa gli invitati** parte l'email dell'annullamento. Una riunione senza presenze né verbale la elimina chi la gestisce; con presenze o verbale solo un capogruppo. Una riunione con movimenti di cassa si può solo annullare.

### Aggiornare

```bash
scripts/aggiorna.sh v1.33.0
```

### Documentazione

Il capitolo sulle riunioni spiega come eliminarne una.

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.32.2 — 14 novembre 2026

### Correzioni

**Riunione dal + del calendario** ([#78](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/78)): passando a **Ogni settimana**, le riunioni partivano da oggi e non dal giorno scelto. Ora partono da quel giorno, con il suo giorno della settimana.

### Aggiornare

```bash
scripts/aggiorna.sh v1.32.2
```

Provata con i test. Se qualcosa non va, segnalalo con una issue.

## 1.32.1 — 14 novembre 2026

### Correzioni

**Il menu del + nel calendario** ([#78](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/78)): era trasparente e non si leggeva, perché si vedeva il calendario sotto. Ora ha lo sfondo delle schede.

### Aggiornare

```bash
scripts/aggiorna.sh v1.32.1
```

### Documentazione

Nuova schermata del menu del **+** nel capitolo sulle riunioni.

Provata con i test e guardando la schermata con dati inventati. Se qualcosa non va, segnalalo con una issue.

## 1.32.0 — 14 novembre 2026

### Novità

**Creare dal calendario** ([#78](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/78)): nel calendario del mese ogni giorno da oggi in poi ha in alto a destra un piccolo **+**, che apre **Nuova riunione** o **Nuovo evento** con quel giorno già scelto. Lo vede chi può creare riunioni o eventi, anche il capo squadriglia; chi può creare solo riunioni va dritto al modulo.

**Ordine del giorno nel calendario del telefono** ([#78](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/78)): nelle riunioni dei genitori e nell'assemblea, l'ordine del giorno è nelle note dell'evento, come nella convocazione. Le riunioni della Comunità capi e di staff portano solo il link alla riunione nell'app: il loro ordine del giorno resta riservato.

### Aggiornare

```bash
scripts/aggiorna.sh v1.32.0
```

I calendari del telefono già collegati prendono le note nuove al loro prossimo aggiornamento.

### Documentazione

Il capitolo sulle riunioni spiega il **+** del calendario e cosa arriva nel calendario del telefono; quello del genitore cosa c'è nelle note degli eventi.

Provata con i test; non ancora su un telefono vero. Se qualcosa non va, segnalalo con una issue.

## 1.31.0 — 14 novembre 2026

### Novità

**La bozza delle squadriglie in PDF** ([#77](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/77)): finché la bozza delle squadriglie future non è applicata, nella pagina del reparto c'è **Bozza delle squadriglie future (PDF)**, da condividere. Ha l'intestazione del gruppo, la scritta «Bozza» con la data di stampa, le squadriglie con capo, vice e membri, chi resta senza squadriglia e chi passa in R/S. Lo scaricano i capi della Comunità capi e i capigruppo, non i capi squadriglia.

**Chi passa in R/S** ([#77](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/77)): nella bozza, per chi è senza squadriglia, lo staff può spuntare **passa in R/S**; la bozza e il PDF lo mostrano a parte da chi resta nel reparto. È solo un'indicazione: il passaggio vero si prepara in **Passaggi**.

### Aggiornare

```bash
scripts/aggiorna.sh v1.31.0
```

L'aggiornamento migra il database; le bozze già preparate restano come sono.

### Documentazione

Il capitolo sull'unità spiega il PDF della bozza e la spunta «passa in R/S».

Provata con i test e guardando un PDF generato con dati inventati; non ancora in un browser con dati veri. Se qualcosa non va, segnalalo con una issue.

## 1.30.0 — 14 novembre 2026

### Novità

**Riorganizzazione delle squadriglie da una data** ([#75](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/75)): dalla pagina del reparto, **Riorganizza le squadriglie da una data** prepara una bozza di come saranno le squadriglie, per esempio dall'apertura, senza toccare quelle di oggi: squadriglie nuove, spostamenti (anche nel reparto collegato, nel rispetto dei sessi), capo e vice di ogni squadriglia. **Da controllare** dice cosa è cambiato nel frattempo. Dal giorno scelto uno dello staff, o un capogruppo, la applica: gli spostamenti valgono da quel giorno, cambiano capi e vice, le squadriglie rimaste vuote vengono archiviate. Un'applicazione per errore si annulla, finché nessuno ha cambiato squadriglie, membri o incarichi. Lo staff può mostrarla ai futuri capi squadriglia, che la leggono in **Le squadriglie future**.

**Squadriglia senza animale, lo sceglie il capo squadriglia** ([#73](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/73)): una squadriglia nuova si può creare senza animale: si chiama «Nuova Squadriglia 1» finché il suo capo squadriglia non sceglie l'animale da **La mia squadriglia**, una volta sola. Lo staff riceve un'email e una notifica e, se c'è un errore, lo corregge entro un mese.

### Correzioni

**Notifiche** ([#74](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/74)): toccando una notifica con l'app aperta in background, dopo lo sblocco con PIN o Face ID si va alla pagina della notifica e non più all'ultima pagina vista.

**Pagina Informazioni** ([#76](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/76)): su iPhone con iOS 26 o successivo mostrava una versione di iOS sbagliata (per esempio 18.7 invece di 27.2).

### Aggiornare

```bash
scripts/aggiorna.sh v1.30.0
```

L'aggiornamento migra il database; le squadriglie di oggi non cambiano.

### Documentazione

Il capitolo sull'unità spiega la riorganizzazione delle squadriglie e le squadriglie senza animale; quello del capo squadriglia la scelta dell'animale e le squadriglie future. Rifatta la schermata della pagina del reparto.

Provata con i test; non ancora in un browser con dati veri né su un telefono vero (la correzione delle notifiche va provata su iPhone). Se qualcosa non va, segnalalo con una issue.

## 1.29.1 — 14 novembre 2026

### Correzioni

**Unità sempre con tipo, nome e codice** ([#72](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/72)): due reparti paralleli possono avere lo stesso nome, e in alcuni punti non si distinguevano. Ora l'unità compare con il suo codice, per esempio «Reparto Millenium (M1)», anche nella scelta del reparto di una squadriglia nuova, in **La mia squadriglia**, nelle eccezioni sulla squadriglia e nel titolo proposto per le riunioni nuove. Le riunioni già create tengono il loro titolo; i contatti salvati nella rubrica del telefono restano senza codice.

### Aggiornare

```bash
scripts/aggiorna.sh v1.29.1
```

### Documentazione

Rifatta la schermata della squadriglia del ragazzo/a.

Provata con i test; non ancora su un telefono vero. Se qualcosa non va, segnalalo con una issue.

## 1.29.0 — 14 novembre 2026

### Novità

**Squadriglie archiviate** ([#68](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/68)): una squadriglia non si chiude più, si archivia, e solo quando è vuota. È per sempre: resta per memoria nella pagina **Squadriglie archiviate**, che si apre dalla pagina del reparto, con il periodo in cui è stata attiva. Una squadriglia nuova può avere lo stesso animale e lo stesso nome, ma è un'altra squadriglia. L'animale di una squadriglia non si cambia: per cambiarlo se ne apre una nuova, ci si spostano i membri e si archivia la vecchia.

**Storia delle squadriglie** ([#68](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/68)): esploratori e guide hanno una pagina con tutte le squadriglie del loro reparto, di oggi e del passato, con l'animale e gli anni in cui sono state attive, senza nomi di persone. Ci si arriva da **Attività** e da **La mia squadriglia**.

**Dalla progressione alla pagina dell'unità** ([#70](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/70)): nella Home e nel menu, in **Progressione personale**, il nome dell'unità apre la sua pagina. Nelle pagine di dettaglio (una persona, un'unità, un evento, una progressione) c'è **Indietro**, che riporta alla pagina da cui si arriva.

**Unità collegate in una pagina sola** ([#71](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/71)): la pagina di un reparto collegato a un altro mostra le squadriglie di tutti e due, ognuna con il nome del suo reparto, e da lì lo staff le gestisce tutte. Con un branco o un cerchio collegato ci sono anche le sue sestiglie e i suoi turni.

**Turni del gruppo** ([#71](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/71)): in **Il mio gruppo**, **Turni del gruppo** stabilisce turni che passano da un'unità all'altra, per esempio la pulizia della sede, ogni settimana, ogni mese o ogni tre mesi. Un periodo si può dare a mano a un'altra unità. Li stabiliscono i capigruppo e i capi della Comunità capi; capi, ragazzi/e e genitori li vedono sulle riunioni dell'unità a cui tocca.

### Aggiornare

```bash
scripts/aggiorna.sh v1.29.0
```

L'aggiornamento migra il database: le squadriglie chiuse diventano archiviate.

### Documentazione

Il manuale spiega l'archiviazione delle squadriglie, la loro storia per i ragazzi/e, le unità collegate, i turni del gruppo e il pulsante **Indietro**. Rifatte le schermate della pagina del reparto, dei turni, della Home e della squadriglia del ragazzo/a.

Provata con i test; non ancora in un browser con dati veri né su un telefono vero. Se qualcosa non va, segnalalo con una issue.

## 1.28.0 — 10 novembre 2026

### Novità

**Riunioni di staff e di staff congiunti** ([#65](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/65)): in **Nuove riunioni**, **Di staff** riunisce lo staff di un'unità oppure gli staff di più unità insieme, anche non collegate (per esempio branco e reparto per preparare i passaggi). Sono invitati i capi di quegli staff; la crea uno di loro o un capogruppo. La vedono solo gli invitati e i capigruppo: gli altri capi, i ragazzi/e e i genitori no. Ordine del giorno e verbale sono facoltativi.

**Riunioni online o miste** ([#65](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/65)): le riunioni della Comunità capi, di staff e dei genitori possono essere **Online** o **Mista**, con il link di Meet o di un'altra piattaforma. Si sceglie per la serie e si può cambiare sulla singola riunione. Il link si vede nella pagina della riunione (**Entra nella riunione**), nel calendario e nelle email. L'assemblea dei soci resta in presenza.

### Correzioni

Nell'elenco delle riunioni l'assemblea dei soci non porta più l'etichetta «Senza uniforme».

### Aggiornare

```bash
scripts/aggiorna.sh v1.28.0
```

L'aggiornamento migra il database: le riunioni già inserite restano in presenza.

### Documentazione

Il capitolo sulle riunioni spiega le riunioni di staff e quelle online. Nuova schermata della riunione di staff online; rifatte quelle delle riunioni e del modulo delle nuove riunioni.

Provata con i test e, per il modulo delle nuove riunioni, in un browser con dati inventati; non ancora su un telefono vero. Se qualcosa non va, segnalalo con una issue.

## 1.27.1 — 7 novembre 2026

### Correzioni

**Eventi su BuonaCaccia nell'elenco degli eventi** ([#64](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/64)): sotto il nome compariva «Campo · · Località», con una parte vuota tra due punti. Ora c'è scritto «BuonaCaccia», il tipo di evento e la località, per esempio «BuonaCaccia · Capi Squadriglia · Atripalda».

### Aggiornare

```bash
scripts/aggiorna.sh v1.27.1
```

Nessuna migrazione del database.

### Documentazione

Rifatta la schermata dell'elenco degli eventi.

Provata con i test e in un browser con dati inventati; non ancora su un telefono vero. Se qualcosa non va, segnalalo con una issue.

## 1.27.0 — 7 novembre 2026

### Novità

**Tipi di evento su BuonaCaccia e chi può iscriversi** ([#61](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/61)): ogni evento su BuonaCaccia ha un tipo, obbligatorio, scelto scrivendone il nome: all'inizio ci sono i 64 tipi del menu «Categoria» di BuonaCaccia (Piccole Orme, Capi Squadriglia, EPPPI, CFT, CFM, i moduli formativi, le assemblee…), più **Altro formazione capi** e **Altro**. Compaiono solo quelli delle branche che il gruppo ha: senza unità L/C niente Piccole Orme. Ogni tipo porta i suoi vincoli, che sull'evento si possono cambiare:

- branche, età alla partenza e livello minimo di formazione capi decidono chi si può iscrivere: chi non li rispetta non compare tra chi registrare e l'app non lo iscrive, dicendo perché;
- il massimo di iscritti per unità (le unità collegate contano ciascuna per sé) e per il gruppo danno solo un avviso nella pagina dell'evento.

L'elenco dei tipi lo gestisce ogni capo da **Amministrazione**, **Tipi di evento su BuonaCaccia**. Un tipo già usato non si toglie, si disattiva; **Altro** non ha vincoli e resta sempre.

**Capo abilitato come censito** ([#63](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/63)): quando l'iscrizione di un capo è completa ma il codice socio di BuonaStrada non è ancora arrivato, un capogruppo o l'assistente ecclesiastico di gruppo lo abilita dalla sua scheda, con **Abilita come censito…**: vede quello che vede ogni capo. La scheda dice da quando e da chi; si può togliere, e con il codice vero non serve più.

**Livello di formazione 1 con il codice provvisorio** ([#62](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/62)): chi entra in Comunità capi dall'app è tirocinante finché BuonaStrada non dice altro, nel fascicolo del capo, nell'elenco degli incarichi e nei vincoli degli eventi.

### Correzioni

Nel campo per scegliere da un elenco, se l'elenco arrivava mentre stavi già scrivendo, il testo si cancellava: ora resta e trova subito la voce giusta.

### Aggiornare

```bash
scripts/aggiorna.sh v1.27.0
```

L'aggiornamento migra il database: carica i tipi di evento e dà un tipo agli eventi su BuonaCaccia già inseriti. Le Piccole Orme e i campi CFT, CFA e CCG prendono il loro tipo; gli altri campi di formazione capi prendono **Altro formazione capi**, con la loro descrizione, e restano nell'elenco per la Zona; tutti gli altri prendono **Altro**. Dopo l'aggiornamento apri gli eventi in corso e scegli il tipo giusto con **Modifica l'evento**.

### Documentazione

Il capitolo sugli eventi su BuonaCaccia spiega il tipo, i vincoli e la pagina dei tipi; quello sulle iscrizioni l'abilitazione come censito. Nuove schermate del modulo dell'evento, dei tipi e dell'abilitazione; rifatta quella degli eventi su BuonaCaccia.

Provata con i test e in un browser, sul computer e con la larghezza di un telefono, con dati inventati; non ancora su un telefono vero. Se qualcosa non va, segnalalo con una issue.

## 1.26.0 — 7 novembre 2026

### Novità

**Ricerca mentre scrivi** ([#60](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/60)): nella ricerca degli eventi su BuonaCaccia, in **Impersona** e negli **Account** dell'amministratore tecnico i risultati compaiono mentre scrivi, dopo due lettere e una breve pausa; il pulsante **Cerca** non c'è più. Negli eventi, **Non c'è: aggiungilo** compare appena hai scritto qualcosa.

**Specialità e brevetti scrivendo il nome**: nella Progressione, la specialità o il brevetto da aggiungere si sceglie con lo stesso campo delle persone: scrivi parte del nome e l'elenco si restringe.

### Correzioni

Un campo obbligatorio per scegliere una persona, lasciato vuoto senza toccarlo, ora ferma il modulo come deve.

### Aggiornare

```bash
scripts/aggiorna.sh v1.26.0
```

Nessuna migrazione del database.

### Documentazione

Aggiornati i capitoli sugli eventi su BuonaCaccia, sull'impersonare, sulla Progressione e sull'amministratore tecnico. Rifatte le schermate degli eventi su BuonaCaccia, di Impersona e degli account.

Provata con i test e in un browser, sul computer e con la larghezza di un telefono, con dati inventati; non ancora su un telefono vero. Se qualcosa non va, segnalalo con una issue.

## 1.25.0 — 7 novembre 2026

### Novità

**Scegliere una persona scrivendo il nome** ([#58](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/58)): ovunque si sceglie una persona (incarichi, iscrizioni su BuonaCaccia, coniugi nelle quote, richieste privacy, verbali e convocazioni, imprese, deleghe di squadriglia, consenso dei genitori) al posto del menu a tendina c'è un campo: scrivi parte del nome o del cognome, in qualsiasi ordine e senza badare agli accenti, e l'elenco si restringe. Accanto a ogni nome c'è l'unità, «Co.Ca.» per i capi, così due persone con lo stesso nome non si confondono. Si accetta solo una persona dell'elenco, anche da tastiera, con le frecce e Invio.

**Più iscrizioni su BuonaCaccia insieme** ([#59](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/59)): in **Registra un'iscrizione** scegli uno o più soci, anche di unità diverse tra quelle che gestisci; chi è già iscritto non compare. Giorno, stato, liberatoria e quota valgono per tutti; il link di gestione di ciascuno lo aggiungi poi nella sua scheda. Si registrano tutte o nessuna, e ogni famiglia riceve la sua email.

### Aggiornare

```bash
scripts/aggiorna.sh v1.25.0
```

Nessuna migrazione del database.

### Documentazione

L'introduzione del manuale spiega il campo per scegliere una persona; il capitolo sugli eventi su BuonaCaccia le iscrizioni insieme. Rifatte le schermate dell'organigramma e della delega di squadriglia.

Provata con i test e in un browser, sul computer e con la larghezza di un telefono, con dati inventati; non ancora su un telefono vero. Se qualcosa non va, segnalalo con una issue.

## 1.24.0 — 7 novembre 2026

### Novità

**Orari e modifica degli eventi su BuonaCaccia** ([#54](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/54)): il giorno di inizio e di fine sono obbligatori, l'ora di ciascuno è facoltativa e si può aggiungere dopo. Dove manca si mostra il solo giorno, anche nel calendario del telefono, e l'evento resta in corso per tutto il suo ultimo giorno. Gli eventi già inseriti con le 00:00 passano da soli a «senza ora». Nella pagina dell'evento, **Modifica l'evento** è per i capigruppo, per chi lo ha creato e per chi gestisce un iscritto; se cambiano date, orari o luogo, gli invitati ricevono un avviso.

**Link all'evento** ([#51](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/51)): ogni evento su BuonaCaccia può avere il link alla sua pagina, che vedono anche gli iscritti e le famiglie. **Registra un'iscrizione** ora compare solo allo staff di un'unità e ai capigruppo.

**Nuovo evento su BuonaCaccia dagli Eventi** ([#52](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/52)): un pulsante accanto a **Nuovo evento** porta alla ricerca, perché ogni evento lì è nell'app una volta sola. Nel menu e nel percorso in alto, **Eventi su BuonaCaccia** sta sotto **Eventi**.

**Data reale dei passi** ([#55](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/55)): liberatoria arrivata e caricata, scheda compilata e pagamento su BuonaCaccia si segnano con la loro data, di base oggi, mai nel futuro. Accanto alla data ci sono **Cambia** e **Togli**.

**Pagamento solo se c'è una quota** ([#57](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/57)): con la quota per la famiglia vuota, 0 o tolta, il pagamento su BuonaCaccia non risulta mancante e non ha promemoria; si può comunque segnare, per quando paga il gruppo. Segnarlo non crea movimenti: l'uscita in prima nota la registra chi ha pagato. Le iscrizioni già segnate come pagate non cambiano: se il pagamento non c'è stato, tocca **Togli**.

**Socio e ragazzo/a nei testi** ([#56](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/56)): in moduli, pagine, messaggi, email e manuale si scrive «socio» per chi è iscritto al gruppo, «Ragazzo/a» per chi non lo è ancora, «ragazzi/e» dove vanno distinti dai capi. I modelli di email già personalizzati da un gruppo restano come sono.

### Correzioni

**«Scaduta, manca la scheda»** ([#53](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/53)): in **Iscrizioni da seguire** la scheda risultava mancante anche per gli eventi che non ne hanno una, e non c'era modo di togliere l'avviso. Ora l'elenco, la pagina dell'evento e i promemoria usano lo stesso calcolo.

**Giorno nell'email di iscrizione a BuonaCaccia** ([#54](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/54)): non era convertito nell'ora italiana, quindi un evento che inizia a mezzanotte risultava il giorno prima.

### Aggiornare

```bash
scripts/aggiorna.sh v1.24.0
```

Alcune migrazioni: aggiungono all'evento i dati sull'ora e il link, passano a «senza ora» gli eventi su BuonaCaccia già inseriti a mezzanotte e registrano i nuovi testi.

### Documentazione

Il capitolo sugli eventi su BuonaCaccia spiega orari, modifica, date dei passi e pagamento; tutto il manuale segue i nuovi testi. Sono rifatte le schermate di Home, eventi su BuonaCaccia e dei moduli che cambiano; le altre possono mostrare ancora le parole di prima.

Provata con i test e in un browser da computer, con dati inventati. Le notifiche reali e il file del calendario su un telefono vero non sono ancora provati. Se qualcosa non va, segnalalo con una issue.

## 1.23.0 — 7 novembre 2026

### Novità

**Pagina Informazioni** ([#49](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/49)): in fondo a ogni pagina e nel menu del profilo, anche prima dell'accesso e con l'app bloccata. Raccoglie versione dell'app e del server, modalità, browser, dispositivo, connessione, aggiornamento, protezione dei dati, sblocco con impronta o volto, notifiche e modifiche in sospeso, da copiare con un tocco, senza nomi né altri dati personali. Per segnalare un problema: **Scrivi al gruppo**, un'email privata con i dati già inseriti, se il gruppo ha scritto il suo indirizzo nei dati ufficiali; oppure **Apri una segnalazione**, che porta alle segnalazioni pubbliche su GitHub, dove serve un account, o al link che il gruppo sceglie in **Impostazioni**. Di conseguenza l'email del gruppo si può leggere anche senza account, come già nella privacy policy.

**Rinominare una passkey** ([#50](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/50)): in **Password e sicurezza**, **Rinomina…** cambia il nome nell'app; nel gestore delle password del telefono resta quello di quando è stata creata.

### Correzioni

**Sblocco con impronta o volto su più dispositivi** ([#50](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/50)): chi usa più dispositivi con lo stesso account Apple o Google trova su tutti la passkey creata su uno, e il dispositivo rifiutava di crearne un'altra: compariva «Su questo dispositivo c'è già una passkey» e lo sblocco non si attivava. Ora l'app chiede l'impronta o il volto e usa quella che c'è già. Chi rimuove una passkey è avvisato che può smettere di funzionare anche sugli altri suoi dispositivi.

### Aggiornare

```bash
scripts/aggiorna.sh v1.23.0
```

Una migrazione: aggiunge alle impostazioni il link per le segnalazioni, vuoto.

### Documentazione

L'introduzione del manuale ha il capitolo «Se qualcosa non va». Il capitolo sulla protezione del dispositivo spiega le passkey sincronizzate e il capitolo sulle impostazioni il link per le segnalazioni.

Provata con i test e in un browser da computer, con dati inventati: la passkey con un autenticatore virtuale di Chrome. Lo sblocco con una passkey arrivata davvero dal Portachiavi iCloud si può provare solo su un iPhone, con questa versione. Se qualcosa non va, segnalalo con una issue.

## 1.22.0 — 7 novembre 2026

### Novità

**Unità in ordine di branca** ([#42](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/42)): ovunque compaiano, le unità sono in ordine: Lupetti e Coccinelle, Esploratori e Guide, Rover e Scolte e per ultima la Comunità capi; dentro la branca per nome, oppure per codice se l'unità non ha un nome. Nel PDF degli incarichi per unità la Comunità capi resta la prima sezione.

**Spese da rimborsare** ([#43](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/43)): chi può rimborsare trova in **Gestione economica** la voce **Spese da rimborsare**, con il numero di quelle che lo aspettano; la scheda in Prima nota resta. Quando un capo registra una spesa, un'email e una notifica avvisano il tesoriere dell'unità o, se non c'è, il capo unità; per le spese del gruppo, e se in unità non può farlo nessuno, i tesorieri di gruppo o, se non ci sono, i capigruppo. Le spese dei capi restano fra capi: un tesoriere rover o scolta non le vede.

**Versione del server e pulsante Aggiorna** ([#44](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/44)): nel titolo e nel piè di pagina si può scrivere [Release server], che mostra la versione installata sul server. Se il telefono o il computer è rimasto indietro, nel piè di pagina compare a tutti il pulsante **Aggiorna**: l'aggiornamento parte solo quando lo tocchi. Di conseguenza la versione del server si può leggere anche senza account.

**Progressione delle altre unità** ([#45](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/45)): in **Progressione personale** i capi hanno la voce **Altre unità**, con le schede delle unità in cui non servono, da guardare; le modifiche spettano al loro staff.

**Menu riordinato** ([#46](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/46)): ogni gruppo del menu ha una pagina con le sue voci, che si apre toccandolo nel percorso in alto. **Il mio gruppo** ora ha, in ordine, Organigramma, Unità, Genitori, Soci, Richieste di iscrizione, Lista d'attesa e Formazione capi. **Modulistica**, **Richieste privacy** e **Animali di squadriglia** passano ad **Amministrazione**, **Invita nel gruppo** al **Profilo**. Genitori e ragazzi non hanno più il gruppo Il mio gruppo; i ragazzi del reparto trovano in Amministrazione gli animali di squadriglia.

**Incarichi di unità dall'Organigramma** ([#47](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/47)): i capigruppo assegnano e chiudono da lì anche capo unità, staff e assistente ecclesiastico, e un avviso segnala loro chi è capo unità o staff in più unità. Due unità collegate contano come una, l'assistente ecclesiastico non conta: servire più unità resta permesso.

**Avvisi solo a chi può agire** ([#48](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/48)): richieste di iscrizione, correzioni, verbali, documenti in scadenza, fine anno, scadenze BuonaCaccia e modelli di email da correggere non arrivano più a chi non può fare ciò che chiedono: account disattivato, nessun account o, dove la regola lo esclude, codice provvisorio. Per le scadenze BuonaCaccia, se nello staff non può agire nessuno, l'avviso va ai capigruppo.

### Correzioni

**Promemoria delle quote di un maggiorenne** ([#48](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/48)): ai genitori arrivava seguendo la scelta sulla scheda, non quella sulle quote: chi aveva tolto ai genitori la vista delle sole quote faceva arrivare loro comunque nome e importo. Ora arriva solo finché le vedono, come nella pagina delle quote.

### Aggiornare

```bash
scripts/aggiorna.sh v1.22.0
```

Una migrazione, che non cambia le tabelle né i dati: registra solo il nuovo ordine delle unità.

### Documentazione

Il manuale segue il nuovo menu, con le schermate della Home e dell'Organigramma rifatte; le altre schermate da computer mostrano ancora il menu laterale di prima. Spiega anche le altre unità, le spese da rimborsare e il pulsante Aggiorna.

Provata con i test e in un browser da computer, con dati inventati. Non sono ancora provati su un server in produzione né su un telefono il passaggio alla nuova versione con il pulsante Aggiorna, soprattutto su iPhone, e l'arrivo vero di email e notifiche per le spese. Se qualcosa non va, segnalalo con una issue.

## 1.21.0 — 6 novembre 2026

### Novità

**Notifica di prova** ([#39](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/39)): in **Impostazioni › Server di posta**, gli amministratori tecnici trovano **Manda una notifica di prova a me**. Parte subito verso i propri dispositivi con le notifiche attive, anche se qualche tipo di notifica è spento, e per ognuno dice se il servizio di notifiche l'ha accettata o il codice di errore. Serve a capire se un problema è nell'invio o sul dispositivo.

### Aggiornare

```bash
scripts/aggiorna.sh v1.21.0
```

Nessuna migrazione del database.

### Documentazione

Il capitolo sull'amministratore tecnico del manuale spiega il nuovo pulsante.

Provata con i test: l'invio vero al servizio di notifiche non è ancora provato col nuovo pulsante, e si può fare solo da un server in produzione. Se qualcosa non va, segnalalo con una issue.

## 1.20.1 — 6 novembre 2026

### Novità

**Nome del PDF dei verbali** ([#38](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/38)): il PDF di un verbale ora ha il titolo della riunione e la data, per esempio `Comunità capi-22112026.pdf`, invece di un numero. I verbali separati hanno un nome fisso con la data: `verbale_legale_rappresentante-22112026.pdf` per la nomina del legale rappresentante e il cambio di sede legale, `verbale_bilancio-22112026.pdf` per l'approvazione del bilancio. Lo ZIP con gli allegati non cambia.

### Aggiornare

```bash
scripts/aggiorna.sh v1.20.1
```

Nessuna migrazione del database.

Provata con i test: non ancora scaricando un PDF su un telefono o dall'app installata. Se qualcosa non va, segnalalo con una issue.

## 1.20.0 — 6 novembre 2026

### Novità

**Dati della riunione e del gruppo nei verbali** ([#36](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/36)): sopra il testo dei verbali scritti a mano ci sono dei pulsanti per inserire **[Data]**, **[Ora di inizio]**, **[Ora di fine]**, **[Denominazione gruppo]**, **[Codice fiscale gruppo]**, **[Partita IVA gruppo]**, **[Indirizzo completo]**, **[Indirizzo]** e **[Luogo]**, cioè solo la città. Chi scrive li vede tra parentesi quadre, chi legge la bozza vede il valore. Quando il verbale diventa definitivo il valore si copia nel testo e non cambia più, anche se poi la riunione cambia. I verbali già definitivi e i testi generati dal modello dell'assemblea restano come sono.

**Anteprima del verbale** ([#36](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/36)): il tasto **Anteprima** apre una finestra con il testo come risulterà, compreso quello non ancora salvato, e dice quali dati mancano. Lo dice anche la conferma di **Rendi definitivo**. Un dato che manca sparisce dal testo. La città si riconosce solo dopo il CAP nell'indirizzo: se non c'è, la scrivi a mano.

**Partita IVA del gruppo** ([#36](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/36)): si scrive nelle **Impostazioni**, in **Intestazione delle stampe**. È facoltativa e la cambiano i capigruppo; l'importazione da BuonaStrada non la tocca.

**File nell'app installata su un Mac** ([#37](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/37)): nell'app installata da Safari sul Mac i file si scaricano di nuovo come nel browser, invece di aprire un foglio di condivisione senza un modo per salvarli. Su iPhone e iPad non cambia nulla.

### Aggiornare

```bash
scripts/aggiorna.sh v1.20.0
```

Una migrazione del database, applicata da sola all'avvio: aggiunge il campo della partita IVA.

### Documentazione

Il manuale spiega i dati da inserire nei verbali e l'anteprima, con una nuova schermata. Dalle stesse pagine nasce anche un manuale senza gli indirizzi e il logo di Avellino 1 nel testo e nel sito, solo online ([#35](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/35)): le schermate restano le stesse, con quel logo.

Provata con i test e, per l'anteprima dei verbali, in un browser automatico. Il download sul Mac e la scrittura del verbale su un iPhone non sono ancora provati sui dispositivi veri. Se qualcosa non va, segnalalo con una issue.

## 1.19.1 — 6 novembre 2026

### Novità

**La barra non finisce più fuori schermo su iPhone** ([#34](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/34)): con l'app installata, dopo aver usato la tastiera o la fotocamera, barra e percorso di pagina potevano restare sopra il bordo dello schermo, e si usciva solo riavviando l'app. Ora la pagina resta sulla parte di schermo che il telefono mostra davvero, in tutte le pagine.

**Foto dello scontrino in Le mie spese** ([#34](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/34)): dopo aver registrato una spesa il campo della foto si svuota. Prima continuava a mostrare il file appena usato, e la spesa successiva poteva partire senza scontrino anche se il nome si vedeva: se hai registrato più spese di seguito, controlla che abbiano il link **Giustificativo**.

### Aggiornare

```bash
scripts/aggiorna.sh v1.19.1
```

Nessuna migrazione del database.

### Documentazione

La guida di installazione segue i menu attuali di Google Cloud per l'accesso con Google ([#33](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/33)).

Provata con i test e, solo per l'aspetto delle pagine, su un iPhone simulato con iOS 27: la correzione della barra non è ancora provata con la tastiera e la fotocamera su un telefono vero. Se qualcosa non va, segnalalo con una issue.

## 1.19.0 — 6 novembre 2026

### Novità

**Versione dell'app nel piè di pagina** ([#32](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/32)): nei titoli e nella riga del piè di pagina delle **Impostazioni** si può scrivere **[Release]**, che mostra la versione dell'app aperta su quel telefono o computer, per esempio v1.19.0. Serve quando qualcuno segnala un errore: si vede subito se sta usando l'ultima versione. Un telefono che non ha ancora accettato l'aggiornamento mostra il numero vecchio.

Il segnaposto è facoltativo: se il gruppo non lo scrive non cambia nulla. La riga del piè di pagina si vede anche prima dell'accesso, quindi chi lo usa lì mostra la versione anche a chi non ha un account. Nelle pagine di privacy e termini non vale.

### Aggiornare

```bash
scripts/aggiorna.sh v1.19.0
```

Nessuna migrazione del database. Per vedere la versione, scrivi per esempio `Versione [Release]` nella riga del piè di pagina.

### Documentazione

Il capitolo sulle impostazioni del manuale spiega il nuovo segnaposto.

Provata con i test e in Chromium sulla build di produzione, prima dell'accesso: non ancora su un telefono né durante un aggiornamento dell'app. Se qualcosa non va, segnalalo con una issue.

## 1.18.1 — 5 novembre 2026

### Novità

**Regolamento nella convocazione dell'assemblea** ([#30](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/30)): in una nuova assemblea dei soci il punto **Regolamento dell'Assemblea** parte non spuntato, perché si tratta solo se ci sono modifiche. Gli altri quattro punti restano spuntati e, se serve, il Regolamento si spunta a mano.

### Aggiornare

```bash
scripts/aggiorna.sh v1.18.1
```

Nessuna migrazione del database. Le assemblee con la convocazione già salvata restano come sono.

### Documentazione

Il manuale dell'assemblea descrive la nuova proposta, con la schermata aggiornata.

Provata con i test e in Chromium, aprendo la convocazione di una nuova assemblea. Se qualcosa non va, segnalalo con una issue.

## 1.18.0 — 5 novembre 2026

### Novità

**Nome e numero civico delle località** ([#29](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/29)):

- Oltre al **Nome** che la identifica nell'elenco (per esempio «Sede»), una località può avere un **Nome completo** (per esempio quello della parrocchia che la ospita). Se c'è, è quello che leggono gli invitati nella pagina della riunione, nelle email e nel calendario, e la convocazione dell'assemblea lo propone nel campo «presso».
- Il **Numero civico** ha un campo suo. Scegliendo una proposta il numero scritto resta, a meno che la proposta non ne abbia uno suo: spesso il servizio di ricerca ha solo la via. Il numero compare dopo la via, anche nel link **mappa**.

### Aggiornare

```bash
scripts/aggiorna.sh v1.18.0
```

Una migrazione del database, applicata da sola all'avvio. Dopo l'aggiornamento:

- le località già salvate restano come sono: per aggiungere nome completo e civico, aprile da **Impostazioni**. Salvando, le riunioni future mostrano il nuovo nome; quelle passate no.

Provata con i test e in Chromium, con Photon vero, creando una località nuova con il suo nome e il civico: non ancora la modifica di una località già salvata né le email su un server vero. Se qualcosa non va, segnalalo con una issue.

## 1.17.0 — 5 novembre 2026

### Novità

**Ordine del giorno delle riunioni** ([#26](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/26)): le riunioni della Comunità capi e dei genitori hanno il loro ordine del giorno.

- Si scrive creando la riunione, se è una sola; per quelle di ogni settimana, sulla singola riunione. Lo scrive chi gestisce la riunione e lo legge chi la vede; per la Comunità capi solo i capi. Serve la rete: non resta salvato sul telefono.
- Nel verbale c'è già `[Ordine del giorno]`, che si può togliere o spostare. Quando il verbale diventa definitivo, al suo posto si copia il testo, che non cambia più.
- L'email di convocazione lo riporta, se c'è. Se cambia dopo l'invio non parte un'altra email.
- Nell'assemblea dei soci i cinque punti del modello sono già tutti spuntati: si tolgono quelli che non servono. L'email di convocazione ora li riporta.

**Indirizzi delle località** ([#27](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/27)): mentre scrivi l'indirizzo di una località, l'app propone quelli trovati su OpenStreetMap, con il servizio gratuito Photon. Si può sempre scrivere a mano; le risposte arrivano in qualche secondo e senza risposta le proposte non compaiono. Il link **mappa** della riunione ora c'è anche per le località che hanno solo l'indirizzo.

**Azienda nei contatti** ([#28](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/28)): il file per la rubrica del telefono riporta come azienda il gruppo e chi è la persona: per esempio «AGESCI Avellino 1 - Reparto Antares», oppure «Capo», «Genitore», «Socio». Gruppo e unità restano nella rubrica del telefono, fuori dalla protezione con il PIN, anche per i minorenni.

### Aggiornare

```bash
scripts/aggiorna.sh v1.17.0
```

Una migrazione del database, applicata da sola all'avvio. Dopo l'aggiornamento:

- se avete personalizzato l'email **Convocazione di una riunione**, l'app userà il testo standard finché non aggiungete `[Ordine del giorno]` nel vostro: i capigruppo ricevono un avviso, una sola volta;
- se avete salvato una vostra privacy policy, aggiungete a mano che gli indirizzi di sedi e basi cercati passano dal servizio Photon: la frase nuova è solo nel testo standard;
- per non usare il servizio pubblico, o per usarne uno vostro, c'è `QDC_PHOTON_URL` in `.env`: vuota, niente proposte;
- le assemblee mai compilate partono con tutti i punti spuntati; quelle con dati salvati restano come sono.

Provata con i test e in Chromium, con Photon vero: non ancora il file dei contatti su un telefono, l'email di convocazione su un server di posta vero né le proposte sulle località del vostro gruppo. Se qualcosa non va, segnalalo con una issue.

## 1.16.0 — 5 novembre 2026

### Novità

**Criteri di ammissione dell'anno** ([#25](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/25)): i requisiti e i criteri che la Comunità capi delibera ogni anno, sulla carta intestata del gruppo.

- I capigruppo li compilano da **Download**, partendo da un testo di esempio modificabile, con il riferimento al verbale e i numeri massimi per unità.
- Chiunque li scarica in Download e, anche senza account, quando mette qualcuno in lista d'attesa. Se quelli dell'anno mancano, si vedono gli ultimi, con l'avviso che sono solo una traccia.
- Se cambiano durante l'anno si crea una nuova versione, con la data da cui vale. Le altre restano visibili, ognuna con il suo periodo.
- I numeri massimi non bloccano nulla: chi decide una richiesta vede quanti ragazzi ha l'unità e, se è già al massimo, un avviso. I numeri compaiono anche nella lista d'attesa dei capi.
- Le richieste di iscrizione in attesa mostrano i giorni che restano per rispondere: sessanta dalla richiesta, come chiede lo Statuto. Dieci giorni prima del termine chi decide riceve un'email.

### Aggiornare

```bash
scripts/aggiorna.sh v1.16.0
```

Due migrazioni del database, applicate da sole all'avvio. Dopo l'aggiornamento:

- il testo di esempio dei criteri va verificato con lo Statuto e il Regolamento e adattato alle decisioni della Comunità capi: il documento è pubblico, senza nomi né dati di persone;
- le richieste già in attesa da più di cinquanta giorni fanno partire subito un'email a chi decide, una sola volta per richiesta; quelle oltre i sessanta giorni risultano con il termine superato;
- finché mancano i criteri dell'anno, il primo di ogni mese i capigruppo ricevono un promemoria.

## 1.15.0 — 5 novembre 2026

### Novità

**Animali di squadriglia** ([#22](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/22)): un elenco unico per il gruppo, con 93 animali già pronti, generali e nautici: immagine, colori con i loro significati per il guidoncino e richiamo.

- Una squadriglia nuova si crea scegliendo l'animale: il suo nome è il plurale («Sq. Pantere»), non si scrive più a mano.
- L'immagine compare accanto al nome nell'unità, in «La mia squadriglia», negli eventi, nelle riunioni e nelle imprese, anche ai genitori. Senza rete restano quelle degli animali usati dalle squadriglie.
- L'elenco lo leggono ragazzi e staff dei reparti e i capigruppo; lo modificano gli staff dei reparti e i capigruppo. Una modifica vale ovunque. Un animale scelto da una squadriglia, anche chiusa, si disattiva e non si cancella.
- Per un animale nuovo si carica un'immagine SVG, PNG o JPEG. Un SVG viene ripulito e resta solo il disegno; se contiene collegamenti esterni viene rifiutato.

**Scheda incarichi** ([#23](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/23)): dall'organigramma, tutti i capi la leggono e i capigruppo definiscono nuovi incarichi per i capi, di gruppo o di unità, aggiuntivi o di servizio, educativi o no. Li assegnano solo i capigruppo e **non danno nessun permesso**: anche un servizio di unità non fa entrare il capo nello staff. Compaiono nell'organigramma, nel suo PDF e nel fascicolo del capo. Quelli già assegnati si disattivano e non si cancellano.

### Aggiornare

```bash
scripts/aggiorna.sh v1.15.0
```

Tre migrazioni del database, applicate da sole all'avvio: caricano i 93 animali e collegano le squadriglie il cui nome coincide con uno di loro, al singolare o al plurale, dando loro il plurale. Dopo l'aggiornamento:

- nella pagina di ogni reparto, **Da controllare** segnala le squadriglie con un nome diverso: lo staff o un capogruppo sceglie l'animale sotto il nome, e la squadriglia ne prende il plurale;
- c'è una dipendenza nuova, `py_svg_hush`, installata da sola con l'immagine del server.

## 1.14.0 — 4 novembre 2026

### Novità

**Modelli AGESCI per l'assemblea e la Comunità capi** ([#20](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/20)): convocazione e verbale dell'assemblea si compilano dai dati e il testo lo scrive l'app, sulla carta intestata del gruppo.

- La convocazione ha l'ordine del giorno a scelta, la prima convocazione di base alle 00:00 del giorno e la seconda all'orario della riunione; l'anno del bilancio e quello di elezione e quota si scelgono a parte.
- Il verbale chiede ore, scrutatori, voti (favorevoli e contrari, oppure unanimità), risultato di bilancio a mano e quote: se manca qualcosa non diventa definitivo. I verbali già scritti restano come sono.
- A richiesta, il verbale separato di approvazione del bilancio, con gli stessi dati.
- Nelle riunioni di Comunità capi, quando serve, il verbale su Capi Gruppo, rappresentante legale e sede, con le sole parti cambiate.

**Download** ([#19](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/19)): una nuova voce con i documenti caricati dai capi (PDF, Word, Excel, PowerPoint, fino a 20 MB), per la Comunità capi, per le unità e per i genitori. Alla scadenza il documento si cancella anche dal server, dopo un avviso una settimana prima.

**Progetto Educativo di Gruppo** ([#18](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/18)): lo caricano i capigruppo, soci e genitori vedono tutte le versioni in Download, chiunque vede quella in vigore all'indirizzo `/peg`, collegato dalla pagina di accesso e aperto ai motori di ricerca.

**Progetto del capo** ([#17](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/17)): nel fascicolo del capo, come testo o PDF, con le versioni. Lo scrive solo il capo, lo legge la Comunità capi; il PDF si legge dentro la pagina.

**Notifiche sul telefono** ([#21](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/21)): su riunioni ed eventi, scadenze di quote e BuonaCaccia, bacheca e documenti, avvisi per i capi. Per ogni tipo si sceglie email, notifica o entrambe, in Privacy e preferenze. Su iPhone servono l'app sulla schermata Home e il permesso. Il testo non contiene mai nomi di persone, importi o dati sanitari.

**Calendario** ([#16](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/16)): per i capi la nuova vista **Tutti i miei eventi** è quella predefinita. Le altre viste ora contano anche gli assistenti ecclesiastici di unità e le unità collegate.

### Aggiornare

```bash
scripts/aggiorna.sh v1.14.0
```

Sette migrazioni del database, applicate da sole all'avvio. Dopo l'aggiornamento:

- aggiungi al crontab il lavoro `pulisci_documenti` (la riga è in `deploy/cron/qdc.crontab`), altrimenti i documenti scaduti spariscono dalla vista ma non dal server;
- le notifiche non si configurano, ma servono `QDC_CHIAVE_SEGRETI` in `.env` e che il server raggiunga i servizi di Apple, Google, Mozilla e Microsoft; le invia il servizio `posta`;
- se il gruppo ha personalizzato l'informativa privacy, aggiungi il paragrafo sulle notifiche: è cambiato solo il testo predefinito;
- la prima volta che apri il calendario, la vista ricordata dal browser riparte da **Tutti i miei eventi**.

Le notifiche non sono ancora state provate su telefoni veri: se non arrivano, segnalalo con una issue.

## 1.13.1 — 4 novembre 2026

### Novità

**Schermata di avvio**: nell'app installata si vedeva solo per un istante ([#15](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/issues/15)). Ora resta per almeno due secondi dall'apertura, mentre l'app si carica sotto; nel browser sparisce appena l'app è pronta, come prima.

### Aggiornare

```bash
scripts/aggiorna.sh v1.13.1
```

Nessuna migrazione del database. In `.env` non devi cambiare nulla: per una durata diversa scrivi i secondi in `QDC_DURATA_AVVIO` (vuota: 2; `0`: non aspetta), prima di aggiornare.

## 1.13.0 — 4 novembre 2026

### Novità

**Verbali delle riunioni**: le riunioni di Comunità capi, dei genitori, di squadriglia, di Alta Squadriglia, di Consiglio Capi e di Con.Ca.Vi. e l'assemblea dei soci hanno un verbale, nella pagina della riunione.

- Si scrive con l'editor di testo, in bozza; chi ha la responsabilità della riunione può affidarlo a un'altra persona, poi lo rende definitivo o lo riapre indicando il motivo.
- Da definitivo si scarica in PDF su carta intestata, con lo spazio per le firme dove serve, e in uno ZIP con gli allegati.
- Gli allegati (PDF, immagini, Word, Excel, PowerPoint, audio e video) stanno sul Drive del gruppo, fino a 2 GB per file; senza Drive sul server, fino a 20 MB.
- Si scrive e si legge solo con la rete: il verbale non resta sul telefono.
- Per Comunità capi, riunioni dei genitori e assemblea arriva un promemoria se il verbale non è definitivo una settimana dopo.

**Riunioni dei genitori**: di una o più unità o di tutto il gruppo. Si aggiungono i documenti, poi si invia la convocazione con un'email agli invitati. Le presenze le segna lo staff. Un rover o una scolta maggiorenne può scegliere di partecipare al posto dei genitori.

**Assemblea dei soci**: la convocano i capigruppo per tutto il gruppo. Nel verbale ci sono presidente, segretari e l'elenco dei presenti con il diritto di voto; le votazioni si fanno fuori dall'app.

**Incarichi di squadriglia**: cassiere, cicala, cronista, guardiano dell'angolo, dello stile e del tempo, infermiere, liturgista, magazziniere e aiuto, mercurio. Li assegnano il capo squadriglia e lo staff del reparto; non danno permessi nell'app.

**Schermata di avvio**: all'apertura l'app mostra una pagina di quaderno con l'etichetta, il logo e il nome del gruppo.

### Aggiornare

Prima di aggiornare, in `.env` scrivi il nome del gruppo per la schermata di avvio (vuoto: solo il nome dell'app):

```bash
QDC_NOME_AVVIO=AGESCI Gruppo Avellino 1
```

Poi:

```bash
scripts/aggiorna.sh v1.13.0
```

Otto migrazioni del database, applicate da sole all'avvio. Dopo l'aggiornamento:

- aggiungi al crontab il lavoro `promemoria_verbali` (la riga è in `deploy/cron/qdc.crontab`);
- la convocazione delle riunioni dei genitori e dell'assemblea, e i nuovi documenti, partono **sempre**, anche con le email ai genitori spente nelle impostazioni;
- il server web ora lavora a thread (`--threads 4`), per poter scaricare file grandi;
- se usi il Drive, nella cartella dell'archivio l'app crea da sola `Verbali`: chi gestisce il Drive condiviso può vedere quei file;
- su un iPhone dove l'app era già installata, la nuova schermata di avvio può comparire solo reinstallandola sulla schermata Home.

## 1.12.1 — 4 novembre 2026

### Correzioni

**File sull'iPhone**: con l'app installata su iPhone, un PDF si apriva a tutto schermo senza modo di tornare all'app, di condividerlo o di salvarlo. Ora il file resta nell'app: si apre una finestra con «Condividi o salva», da cui si invia o si salva su File, e «Chiudi». Su Android, sul computer e nel browser non cambia nulla.

### Aggiornare

```bash
scripts/aggiorna.sh v1.12.1
```

## 1.12.0 — 4 novembre 2026

### Novità

**Organigramma**: dopo gli incarichi di Comunità capi ci sono gli staff delle unità, una sezione per unità (L/C, E/G, R/S) con capo unità, staff e assistente ecclesiastico. Si guardano soltanto: si nominano sempre dalla pagina dell'unità, che si apre toccando il suo nome.

**Elenco degli incarichi in PDF**:

- cognome e nome in maiuscolo, come negli elenchi di BuonaStrada;
- in ogni unità prima i capi unità e in Comunità capi prima i capigruppo, la capo prima del capo; poi gli altri per cognome;
- nel menu «Incarichi da includere», oltre a «Tutti» e «Nessuno», «Educativi» (tutti tranne tesorieri e amministratore tecnico) e «Non educativi» (tesoriere di gruppo, tesoriere di unità, amministratore tecnico).

### Aggiornare

```bash
scripts/aggiorna.sh v1.12.0
```

Nessuna migrazione del database. `.env`, `compose.prod.yml` e virtual host non cambiano.

## 1.11.0 — 4 novembre 2026

### Novità

**Riunioni**, separate dagli eventi, nel menu «Riunioni»:

- si creano come serie (per esempio ogni sabato dal 1° ottobre al 31 maggio) o singole; di una serie si annulla o si sposta una sola riunione, e solo allora parte un'email;
- tipi: di unità e di Comunità capi, di squadriglia, di Alta Squadriglia, Consiglio Capi, Con.Ca.Vi. e Consiglio degli Anziani;
- uniforme sì o no, informazioni scritte con l'editor, nessuna quota; presenze e calendario come prima;
- le località del gruppo (sedi, basi) le gestiscono i capigruppo nelle Impostazioni; una località nuova scritta creando una riunione entra subito nell'elenco;
- le riunioni già create sono diventate riunioni, con le loro presenze.

**Turni di squadriglia e di sestiglia**: dalla pagina dell'unità lo staff definisce i turni (pulizia, preghiera…) e le sestiglie, e li fa girare ogni settimana o ogni mese. Ognuno vede il turno della sua squadriglia o sestiglia sulle riunioni; lo staff può cambiarlo a mano.

**Email un po' alla volta**: le email a molte persone partono a blocchi (di base 20, poi 2 minuti di pausa, al massimo 400 al giorno), cambiabili in Impostazioni. Codici di accesso e nuove password partono subito.

**Account**:

- in Soci e Genitori, «Invita chi non ha un account» manda l'invito a più persone insieme;
- il link personale per un ragazzo dai 14 ai 18 anni senza account: lo generano lo staff, i capigruppo e il capo squadriglia, e si manda come si vuole (WhatsApp, a voce…); i genitori ricevono un'email quando l'account è creato;
- un capogruppo porta un genitore in Comunità capi con «Porta in Comunità capi…» e può annullare finché il codice socio è provvisorio; il vecchio link di iscrizione da capo non c'è più (quelli già mandati valgono fino alla scadenza);
- l'amministratore tecnico ha la pagina «Account», con tutti gli account e le azioni su ognuno (sblocca, disattiva, cambia l'email, cancella…): ogni azione chiede un motivo e la persona riceve un'email.

**Piccole cose**: cliccando sull'avatar accanto a un nome si apre la scheda, se si ha il permesso di vederla; nel PDF dell'organigramma i tipi di incarico si scelgono da un menu a scelta multipla; nell'elenco degli incarichi in PDF chi ha un codice provvisorio è «NUOVO CENSITO».

### Aggiornare

```bash
scripts/aggiorna.sh v1.11.0
```

Sei migrazioni del database, applicate da sole all'avvio. In `compose.prod.yml` c'è un servizio nuovo, `posta`, che manda le email in coda: si avvia con gli altri. Dopo l'aggiornamento controlla con `docker compose ps` che `posta` sia avviato; se resta fermo, le email a molte persone aspettano (i suoi messaggi sono in `docker compose logs posta`). In `.env.example` c'è la voce facoltativa `QDC_EMAIL_IN_CODA` (di base attiva): non serve aggiungerla. Il virtual host non cambia.

## 1.10.0 — 3 novembre 2026

### Novità

**Editor di testo** (modelli e piè di pagina delle email, privacy policy e termini):

- le immagini si ridimensionano: selezionandole compaiono **Piccola**, **Media**, **Grande** e **Originale**, e sul computer si può trascinare un angolo; nelle email un'immagine non è mai più larga del messaggio, anche sul telefono;
- testo e immagini si allineano a sinistra, al centro o a destra;
- il pulsante **HTML** mostra il codice da modificare a mano; restano solo gli elementi che le email possono contenere, e l'editor dice cosa ha tolto.

**Aggiornamenti più chiari**: `scripts/aggiorna.sh` mostra, prima di chiedere se aggiornare, le novità di ogni versione tra quella installata e quella nuova, prese da questo file (`CHANGELOG.md`). Lo fa lo script della versione installata: si vede dagli aggiornamenti che partono dalla 1.10.

**Manutenzione del progetto**: Node 26 (la versione a supporto lungo) per costruire l'app; gli aggiornamenti automatici delle librerie aspettano due settimane dall'uscita di una versione, tranne quelli di sicurezza.

### Aggiornare

```bash
scripts/aggiorna.sh v1.10.0
```

Nessuna migrazione del database. `.env` e virtual host non cambiano. L'immagine dell'app si costruisce con Node 26: lo scarica da solo la build.

## 1.9.0 — 3 novembre 2026

### Novità

**Invita nel gruppo**: chiunque usi l'app, genitori e ragazzi compresi, trova nel menu e nella Home, in «Il mio gruppo», la voce «Invita nel gruppo», con:

- il link della lista d'attesa, da mandare con il pulsante «Condividi» del telefono (WhatsApp, email…) o da copiare;
- il QR code da far inquadrare, che si può anche scaricare come immagine per volantini e post; link e QR funzionano anche senza rete;
- un volantino A4 in PDF da stampare, con l'intestazione del gruppo, un breve testo, il QR code e il link.

Il link è uguale per tutti e non dice chi l'ha condiviso. In fondo alla pagina pubblica della lista d'attesa c'è lo stesso pulsante «Condividi», così chi riceve il link può girarlo.

I capigruppo cambiano il testo del volantino nelle Impostazioni, in «Volantino della lista d'attesa», con i segnaposto [Gruppo] e [Sigla gruppo], e possono tornare al testo di base.

### Aggiornare

```bash
scripts/aggiorna.sh v1.9.0
```

Una migrazione del database (il testo del volantino), applicata da sola all'avvio. `.env` e virtual host non cambiano.

## 1.8.0 — 3 novembre 2026

I campi nuovi di Bootstrap 6 (tema 3.0.0a3), il PIN di 6 cifre, l'Organigramma, la Progressione divisa per unità, i pulsanti accanto ai numeri di telefono e i numeri nella rubrica.

### Novità

- **PIN di 6 cifre**: si sceglie e si scrive in sei caselle, e l'app si sblocca da sola alla sesta cifra.
  - Chi aveva scelto un PIN più lungo tocca «Il tuo PIN è più lungo di 6 cifre?», lo scrive una volta e subito dopo ne sceglie uno nuovo di 6 cifre. I dati sul telefono restano.
- **Codici nelle caselle**: il codice via email (8 lettere e cifre, anche con il trattino) e quello dell'app di autenticazione; si entra appena il codice è completo. Per il secondo fattore resta il codice di recupero.
- **Password**: ognuna si può mostrare in chiaro con l'occhio accanto; quelle nuove dicono quanto sono robuste.
- **Organigramma**: è il nuovo nome di «Incarichi di gruppo».
- **Modelli delle email**: in una pagina a parte, con un link dalle Impostazioni.
- **Progressione per unità**: chi serve in più unità trova una scheda per unità, con nome e codice, e dentro Progressione, Imprese, Carta di clan e Passaggi. Con due reparti in parallelo si vede subito di quale unità è ogni voce.
- **Pulsanti accanto ai numeri di telefono**: chiama e WhatsApp, e se vuoi anche SMS. Ognuno sceglie quali vedere in «Privacy e preferenze» (il nuovo nome di «Privacy»), e la scelta vale su tutti i suoi dispositivi.
- **Numeri nella rubrica del telefono**: i capi (elenco dei soci e dei genitori, pagina dell'unità) e il capo squadriglia («La mia squadriglia») scelgono le persone e scaricano un file di contatti che il telefono propone di salvare.
  - Si può solo con la rete, e solo per i numeri che già vedi.
  - Nel file ci sono solo nome e numeri.
- **Altri componenti nuovi**:
  - avatar con foto o iniziali negli elenchi;
  - sezioni apribili nella Home;
  - «€» dentro i campi importo;
  - passi in fila per la Progressione, le stagioni L/C e la richiesta di iscrizione;
  - scelte a chip per il «A chi» degli avvisi e per l'unità nell'elenco delle persone.

### Aggiornare

```bash
scripts/aggiorna.sh v1.8.0
```

Una migrazione del database (i pulsanti dei telefoni), applicata da sola all'avvio. `.env` e virtual host non cambiano.

## 1.7.0 — 3 novembre 2026

La professione da BuonaStrada, gli assistenti ecclesiastici solo presbiteri, l'ordine delle unità nell'elenco degli incarichi e la propria foto nel menu.

### Novità

- **Professione**: arriva da BuonaStrada per tutti i soci che l'hanno.
  - **Chi la vede:** la persona stessa e tutta la Comunità capi, nella scheda.
  - **Correzione:** come gli altri dati di BuonaStrada, scegliendo tra i valori di BuonaStrada.
- **Assistenti ecclesiastici**: di gruppo o di unità, può esserlo solo un presbitero.
  - Nel menu delle nomine compaiono solo i capi con la professione «Presbitero».
  - Una nomina senza quella professione viene rifiutata. Gli assistenti già nominati restano.
- **Elenco degli incarichi in PDF, per unità**: prima la Comunità capi, poi le unità L/C, E/G e R/S, ciascuna branca in ordine di codice.
- **La tua foto nel menu**: se nella tua scheda c'è una foto, compare al posto delle iniziali accanto al tuo nome. Senza rete tornano le iniziali.

### Aggiornare

```bash
scripts/aggiorna.sh v1.7.0
```

Una migrazione del database (la professione), applicata da sola all'avvio. `.env` e virtual host non cambiano. La professione si riempie con la prossima importazione da BuonaStrada: fino ad allora l'elenco per nominare un assistente ecclesiastico è vuoto. Se serve prima, correggi la professione dalla scheda del capo. Se aggiorni dalla 1.5.0, leggi anche le note della [1.6.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.6.0): prima va indicato in `.env` il logo del gruppo (`QDC_LOGO`).

## 1.6.1 — 3 novembre 2026

Correzione dell'elenco degli incarichi in PDF.

### Novità

- **Elenco degli incarichi, raggruppato per unità**: ogni incarico sta nella sua sezione. Gli incarichi di un'unità sono nell'unità; quelli di gruppo (capogruppo, assistente ecclesiastico di gruppo, tesoriere di gruppo, amministratore, servizi di supporto) sono in Comunità capi.
  - **Un capo in più sezioni:** compare in ognuna in cui ha un incarico spuntato, anche più volte. Per esempio, un capogruppo che è anche nello staff del reparto è sia nel reparto sia in Comunità capi.
  - **Accanto al nome:** solo gli incarichi di quella sezione.
  - **Capi senza servizio:** chi non ha un incarico di servizio (per esempio un tesoriere) compare anche in Comunità capi, con «Servizio di supporto al gruppo».

### Aggiornare

Dalla 1.5.0 in poi:

```bash
scripts/aggiorna.sh v1.6.1
```

Nessuna migrazione del database; `.env` e virtual host non cambiano. Se aggiorni dalla 1.5.0, leggi anche le note della [1.6.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.6.0): prima di aggiornare va indicato in `.env` il logo del gruppo (`QDC_LOGO`).

## 1.6.0 — 3 novembre 2026

Una sola passkey per entrare e sbloccare l'app, e un'installazione nuova senza riferimenti all'Avellino 1.

### Novità

- **Una sola passkey per dispositivo**: l'impronta o il volto sbloccano l'app con la stessa passkey che fa entrare con «Accedi con passkey».
  - **Niente più passkey di sblocco a parte:** prima comparivano anche all'accesso e davano «Codice errato».
  - **Dove si crea:** in *Password e sicurezza* → *Passkey per entrare*; quella del dispositivo è segnata «sblocca questo dispositivo». Si crea anche spuntando l'impronta quando si sceglie il PIN. Chi ha una password la conferma prima, per sicurezza.
  - **Il segreto che sblocca i dati resta sul dispositivo:** non arriva mai al server, e lo sblocco funziona senza rete.
  - **Rimuovere la passkey:** l'app si sblocca con il PIN, e il browser la toglie dal gestore delle password se lo permette.
  - **Browser che non danno il segreto** (per esempio Chrome installato come app sul Mac): la passkey serve per entrare e i dati si sbloccano con il PIN. Sul Mac l'app suggerisce Safari, con *File → Aggiungi al Dock*.
  - **Vecchie passkey di sblocco:** funzionano finché non crei la passkey del dispositivo, poi vengono tolte. Se all'accesso ne scegli una, l'app spiega cosa fare.
- **Logo**: un'installazione nuova ha il logo AGESCI per le icone dell'app, la barra in alto e le pagine di errore. Il gruppo può mettere il suo (vedi sotto).
- **Esempi nei testi dell'app** generici, senza l'Avellino 1.

### Per chi installa

- **Il logo del gruppo**: metti il file in `resources/` (SVG, oppure PNG quadrato di almeno 512 pixel) e indicalo in `.env` con `QDC_LOGO=resources/…`. Vuota, vale il logo AGESCI. Le icone si ricavano da quel file quando si costruisce l'app.
- L'immagine dell'app si costruisce dalla radice del repository (nuovo `.dockerignore`).
- **Nuova voce in `.env.example`:** `QDC_LOGO`.

### Aggiornare

Prima di aggiornare, **se il gruppo usa già il suo logo**, aggiungi `QDC_LOGO` in `.env` (vedi sotto): altrimenti dopo l'aggiornamento l'app mostra il logo AGESCI. Poi, dalla 1.5.0:

```bash
scripts/aggiorna.sh v1.6.0
```

Lo script mostra la voce nuova di `.env.example` e chiede se proseguire. Da una versione precedente alla 1.5.0 aggiorna a mano (pagina *Aggiornamenti* della guida). Nessuna migrazione del database; i virtual host non cambiano.

### Per l'Avellino 1 (qdc.avellino1.it)

Il logo del gruppo usato finora è nel repository, in `resources/logo-avellino1.png`. Sul server, con l'utente che gestisce l'app:

```bash
cd /srv/qdc            # la cartella dell'installazione
echo 'QDC_LOGO=resources/logo-avellino1.png' >> .env
scripts/aggiorna.sh v1.6.0
```

Se hai già aggiornato senza questa riga, aggiungila e ricostruisci: `docker compose up -d --build`. Per controllare, apri l'app: in alto deve esserci il logo dell'Avellino 1. Telefoni e computer con l'app installata aggiornano l'icona da soli, a volte dopo qualche giorno.

## 1.5.0 — 3 novembre 2026

Servizi di supporto in Comunità capi, sblocco con l'impronta più chiaro e un comando per aggiornare l'app.

### Novità

- **Servizi di supporto** al posto di «a disposizione»: «Servizio di supporto al gruppo» e «Servizio di supporto all'azione educativa» sono incarichi della Comunità capi.
  - **Regole:** ogni capo ne ha uno solo, li nominano i capigruppo e finiscono da soli quando il capo viene assegnato a un'unità.
  - **Chi era «a disposizione»:** l'incarico resta nello storico. In **Incarichi di gruppo** un avviso elenca chi lo ha ancora: assegnandogli uno dei due servizi, «a disposizione» si chiude da solo.
  - **Elenco degli incarichi in PDF:** un capo con soli incarichi aggiuntivi, per esempio tesoriere, compare in Co.Ca. con «Servizio di supporto al gruppo».
  - **Anni di servizio ricostruiti:** si possono indicare anche i due servizi di supporto.
- **Lista d'attesa**: è l'età a decidere chi si contatta. Per un maggiorenne il modulo non chiede più un genitore e non c'è più la casella «Sono io». I maggiorenni già in lista tramite un genitore restano così.
- **Trasferimento del fascicolo** a un altro gruppo: il file porta anche il percorso scout.
  - **Per chi lo riceve:** gli anni nel gruppo di provenienza diventano anni «in un altro gruppo», e i periodi già presenti non si raddoppiano.
  - **Rientro dall'archivio:** tornano gli anni in altri gruppi e quelli ricostruiti.
  - **File vecchi:** quelli delle versioni precedenti si leggono ancora.
- **Sblocco con impronta o volto**:
  - l'app chiede la passkey di questo dispositivo, invece di proporre il telefono con un QR code (da provare con l'app installata con Chrome su Mac);
  - quando l'app cancella i dati, o quando spegni l'impronta, chiede al gestore delle password di togliere la passkey che non serve più, se il browser lo permette;
  - il nome della passkey dice il dispositivo e la data.
- **«Questo dispositivo»** al posto di «questo telefono» nei messaggi sui dati salvati, anche su computer e tablet.

### Per chi installa

- **Servizio di sistema**: `sudo scripts/installa-servizio.sh` installa un servizio systemd. L'app parte all'avvio del server e si gestisce con `systemctl status|restart|stop qdc`, sia con Docker sia con Podman. Con Podman sostituisce `podman-restart.service`.
- **Aggiornamento con un comando**: `scripts/aggiorna.sh` aggiorna all'ultima versione, `scripts/aggiorna.sh vX.Y.Z` a una versione precisa.
  - **Passi:** mette la manutenzione, fa il backup, installa la versione nuova, controlla che l'app risponda e toglie la manutenzione.
  - **Se l'app non risponde:** torna da solo alla versione di prima. Se il database era già cambiato, dice di ripristinare il backup appena fatto.
- **Manutenzione dal server**: nuovo comando `python manage.py manutenzione [attiva|disattiva]`.

### Aggiornare

Prima fai un backup (pagina *Backup* della guida). Poi:

```bash
git fetch --tags
git checkout v1.5.0
docker compose up -d --build
```

Dalla prossima versione basterà `scripts/aggiorna.sh`. Due migrazioni del database, applicate da sole all'avvio. `.env` e virtual host non cambiano. Da una versione prima della 1.2.0 leggi anche le note della [1.2.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.2.0).

## 1.4.0 — 3 novembre 2026

Nuove funzioni per famiglie e capi, e la scheda sanitaria del gruppo al posto di quella AGESCI.

### Novità

- **Installare l'app**: su telefono e computer un banner spiega come installarla (il pulsante «Installa» dove il browser lo offre, le istruzioni su iPhone, iPad, Safari per Mac e Firefox per Android). Chiuso, ricompare dopo 14 giorni.
- **Home**: i gruppi di funzioni si aprono e si chiudono toccando il titolo, uno alla volta, e l'app ricorda l'ultimo aperto. Su un gruppo chiuso compare il numero delle cose da fare. Bacheca e Calendario restano sempre visibili.
- **Calendario**: nuova pagina, nella Home e nel menu sotto Eventi, con il mese o l'elenco dei prossimi eventi propri o dei figli. Per i capi ci sono tre viste: la propria unità, Co.Ca. e unità, tutto il gruppo. Si scarica il file del calendario (`.ics`), di tutti gli eventi o di uno solo dalla sua pagina, e c'è il link per iscriversi al calendario.
- **Percorso scout** nella scheda di ogni socio: i periodi da ragazzo e da capo, uno per riga, e l'anno di ingresso nel gruppo. Gli anni in altri gruppi arrivano dall'importazione da BuonaStrada. I periodi mancanti li aggiungono il capo stesso o un capogruppo. Negli anni di servizio dei capi compare il gruppo.
- **Elenco degli incarichi in PDF**, su carta intestata, per i capigruppo: si scelgono i tipi di incarico e si raggruppa per unità o per incarico. Si stampano gli incarichi di oggi o quelli alla fine di un anno passato.
- **Capi senza servizio**: un capogruppo senza un'unità non viene più segnalato.
- **Cassa comune di due unità collegate**: si uniscono dalla pagina dell'unità e i saldi si sommano. I tesorieri valgono per tutte e due. Si dividono di nuovo solo a inizio anno, prima del primo movimento.
- **Scheda sanitaria del gruppo**:
  - **Contenuti:** anamnesi, allergie in cinque tipi con sì/no, farmaco salvavita, data dell'antitetanica, farmaci da banco, telefono fisso o del lavoro dei genitori.
  - **Al campo:** il farmaco salvavita e l'autorizzazione ai farmaci da banco ci sono anche senza rete.
  - **Stampa:** sul modello del gruppo, con una versione per i maggiorenni. I testi di dichiarazione e consenso si cambiano nelle Impostazioni.
  - **Documenti e scheda firmata:** la famiglia li carica, un capo li verifica e li salva sul Drive del gruppo o sul suo computer. Poi vengono cancellati dal server.
  - **Allergie già inserite:** quelle generiche diventano «alimentari».

### Aggiornare

Prima fai un backup (pagina *Backup* della guida). Poi:

```bash
git fetch --tags
git checkout v1.4.0
docker compose up -d --build
```

Sette migrazioni del database, applicate da sole all'avvio. I virtual host non cambiano. In `.env` c'è una variabile nuova e facoltativa, `QDC_BANNER_INSTALLAZIONE_GIORNI`: è il numero di giorni dopo cui il banner chiuso ricompare (di base 14). Da una versione prima della 1.2.0 leggi anche le note della [1.2.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.2.0).

## 1.3.0 — 2 novembre 2026

Le note emerse installando l'app all'Avellino 1.

### Novità

- **Unità collegate**: il collegamento vale in tutte e due le direzioni e solo a coppie. Per cambiarlo si toglie prima quello esistente; si propongono solo unità attive e non ancora collegate. Per i permessi lo staff delle due unità conta come uno solo, tranne la cassa, che resta di ogni unità. I collegamenti esistenti diventano reciproci da soli; se uno è in conflitto, la pagina dell'unità lo segnala.
- **Ambientazione** (giungla o bosco) solo per il Branco/Cerchio.
- **Squadriglie dei reparti monosessuali**: solo dello stesso sesso del reparto. Una dell'altro sesso già esistente viene segnalata, da correggere o chiudere.
- **Assistenti ecclesiastici**: l'incarico di gruppo, con i poteri di un capogruppo, e quello di unità, che vale come lo staff.
- **Soci e Genitori**: due voci di menu al posto di Persone.
- **Un genitore che diventa capo**: dalla sua scheda un capogruppo gli manda il link per iscriversi in Comunità capi, con i dati che l'app ha già.
- **Importazione da BuonaStrada**: un dato sbagliato (un'email nella colonna del cellulare, un codice fiscale di 17 caratteri) non ferma più l'importazione. Viene lasciato fuori con un avviso.

### Guida di installazione

- Nuova pagina *Controllare l'installazione*: porta, moduli di Apache, pagina di errore, container, risposta in locale e dal dominio, Drive, posta.
- `scripts/configure-prod.sh` controlla che la porta dei container sia libera e propone la prima libera.
- Nuovo comando `manage.py controlla_drive`: verifica l'impostazione del Drive dell'archivio senza scriverci niente.
- Un solo utente gestisce l'app; un solo motore tra Docker e Podman; con un pannello, togliere le direttive di proxy che il pannello mette da sé; invito del primo capogruppo; posta in `.env` prima di `createsuperuser`.

### Aggiornare

Prima fai un backup (pagina *Backup* della guida). Poi:

```bash
git fetch --tags
git checkout v1.3.0
docker compose up -d --build
```

Due migrazioni del database, applicate da sole all'avvio. `.env` e i virtual host non cambiano. Da una versione prima della 1.2.0 leggi anche le note della [1.2.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.2.0).

## 1.2.1 — 2 novembre 2026

Versione di sola documentazione: l'app è la stessa della 1.2.0.

### Guida di installazione

- **Quale progetto Google Cloud usare**: Gmail (pagina *La posta*) e l'archivio sul Drive (pagina *Archivio sul Drive*) possono stare nello stesso progetto, perché l'account di servizio del Drive non usa la schermata di consenso. Resta a parte il progetto dell'accesso con Google.

### Aggiornare

Non serve aggiornare un'installazione già alla 1.2.0. Da una versione precedente segui la [guida di installazione](https://qdc-installazione.readthedocs.io), pagina *Aggiornamenti*, e le note della [1.2.0](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases/tag/v1.2.0) (nuova voce `QDC_CHIAVE_SEGRETI`, email da accendere per gruppo):

```bash
git fetch --tags
git checkout v1.2.1
docker compose up -d --build
```

## 1.2.0 — 2 novembre 2026

### Novità

- **Storico da BuonaStrada**: un export con più anni porta nell'app solo chi c'è nell'ultimo anno, con i periodi passati nelle unità (anno di ingresso nel gruppo, percorso, anni in Co.Ca.). Chi si è appena disiscritto entra **sospeso**, con il suo storico, così lo ritrovi se torna; dopo due anni lo propone l'archiviazione. Le unità che esistevano solo nel passato nascono chiuse.
- **Chi arriva da un altro gruppo** (in BuonaStrada «rinnovo con trasferimento») entra come un nuovo socio, con una nota per i capi.
- **Unità**: un'unità chiusa in cui tutti sono stati archiviati si archivia da *Fine anno e archivio* e torna da sola se rientra qualcuno; un'unità chiusa e vuota, creata per errore, si elimina.
- **Chi riceve le email**: nelle Impostazioni tre interruttori, Capi, Genitori e Ragazzi, spenti all'inizio. Puoi importare e preparare tutto, poi accendere un gruppo alla volta dopo avergli presentato l'app. Codici di accesso, inviti, iscrizione e lista d'attesa partono sempre.
- **Server di posta dalle Impostazioni** (amministratore tecnico): SMTP con la password cifrata, oppure **Gmail con un accesso Google**, senza password; sempre con un'email di prova.

### Correzioni importanti

- L'import da BuonaStrada legge le date di nascita dei genitori senza zeri iniziali e i genitori nati all'estero, come negli export del 2027: prima andavano persi.
- Lo stato I di BuonaStrada non fa più saltare la riga.

### Aggiornare

Segui la [guida di installazione](https://qdc-installazione.readthedocs.io), pagina *Aggiornamenti*: backup, poi

```bash
git fetch --tags
git checkout v1.2.0
docker compose up -d --build
```

Novità per chi installa:

- Nuova voce `QDC_CHIAVE_SEGRETI` in `.env`: cifra password e segreti della posta salvati nelle Impostazioni. Rilancia `scripts/configure-prod.sh` con le stesse opzioni per generarla (le voci che hai già restano), oppure generala tu (`python3 -c 'import secrets; print(secrets.token_hex(32))'`). Conservala con i backup.
- **Dopo l'aggiornamento le email a capi, genitori e ragazzi non partono** finché un capogruppo non accende i loro gruppi in *Impostazioni › Chi riceve le email*. Se l'app è già in uso con tutti, accendili subito.
- Nuova pagina della guida, *La posta*: client OAuth di Google per Gmail e relay SMTP di Google.

## 1.1.0 — 1 novembre 2026

### Novità

- **Manutenzione**: l'amministratore tecnico, dalle Impostazioni, mette l'app in manutenzione con un messaggio. Entrano solo gli amministratori tecnici; tutti gli altri vedono il messaggio, e i dati e le modifiche salvati sul telefono non si perdono.
- **Accessi bloccati**: l'amministratore tecnico vede chi è bloccato per troppe password sbagliate (per account o per indirizzo) e lo sblocca.
- **Pagine di errore** con l'aspetto dell'app e parole semplici, anche quando il server non risponde.
- **Apache con un pannello** (Virtualmin e simili): `configure-prod.sh --proxy apache-vhost` genera solo le direttive da aggiungere al sito creato dal pannello.
- **Backup** anche dei file caricati (moduli firmati, foto, giustificativi), con il ripristino spiegato e provato.

### Correzioni importanti

- Dietro il reverse proxy l'app vedeva per tutti lo stesso indirizzo: bastavano 5 password sbagliate di chiunque per bloccare l'accesso a tutto il gruppo per un'ora. Ora conta l'indirizzo vero di chi si collega, e il registro delle modifiche non accetta più un indirizzo falsificato.
- Dopo una modifica di `.env` e `docker compose up -d`, l'app poteva rispondere con un errore finché non si riavviava il container `app`: ora riparte da solo.
- I log non contengono più l'email digitata all'accesso né il browser.

### Aggiornare

Segui la [guida di installazione](https://qdc-installazione.readthedocs.io), pagina *Aggiornamenti*: backup, poi

```bash
git fetch --tags
git checkout v1.1.0
docker compose up -d --build
```

Da questa versione si installano le versioni rilasciate, non il ramo `main`. Novità per chi installa:

- `scripts/configure-prod.sh` genera `QDC_IMPRONTA_CHIAVE` se manca: se l'avevi già, resta quella.
- Con `nginx-host`, `apache-host` o `apache-vhost` rilancia lo script con le stesse opzioni e rimetti il virtual host o le direttive generati in `deploy/generated/`: contengono la pagina mostrata quando l'app non risponde.
- L'esempio `deploy/cron/qdc.crontab` ha il backup notturno: aggiungi la riga al tuo crontab.

## 1.0.0 — 31 ottobre 2026

Prima release del Quaderno di Caccia, l'app del gruppo AGESCI Avellino 1.

### Cosa c'è

- **Anagrafica e famiglie** da BuonaStrada, con le correzioni da inoltrare alla segreteria, gli inviti, l'iscrizione dall'app e la lista d'attesa.
- **Protezione del telefono**: dati cifrati con PIN o impronta, uso senza rete, revoca a distanza.
- **Scheda sanitaria** con la vista «Al campo» anche offline, il modulo AGESCI da firmare e il registro degli accessi.
- **Eventi e presenze**, anche offline; eventi su BuonaCaccia con liberatorie e schede.
- **Quote e cassa**: pagamenti e ricevute, PayPal e bonifici segnalati dalle famiglie, prima nota e rendiconto Modello D, estratto conto della banca.
- **Progressione Personale** per lupetti e coccinelle, esploratori e guide, rover e scolte; passaggi tra le branche.
- **Fascicolo**: note dei capi, fascicolo dell'anno, servizio e formazione dei capi, fine anno e archivio.
- **Bacheca**, impostazioni del gruppo, modelli delle email, privacy policy e termini.
