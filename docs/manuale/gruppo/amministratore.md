# Amministratore tecnico

L'amministratore tecnico cura la parte tecnica dell'app. Il primo lo crea chi installa l'app;
gli altri li nominano i capigruppo nell'**Organigramma**, e devono essere capi.
L'incarico non dà accesso ai dati educativi dei ragazzi/e.

Può:

- cambiare le **Impostazioni** del sito, i modelli delle email e le pagine legali (vedi
  [Impostazioni](impostazioni));
- importare da BuonaStrada e gestire le correzioni (vedi [BuonaStrada](buonastrada));
- nominare il **primo capogruppo**, quando il gruppo non ne ha (nell'**Organigramma**), e in
  un'emergenza un altro capogruppo, da [Gli account](#gli-account);
- impostare il **server di posta** e aprire il **Pannello di amministrazione** e la
  **modalità di prova delle email**;
- mettere l'app in **manutenzione** e **sbloccare gli accessi** di chi ha sbagliato la
  password troppe volte;
- **aggiornare l'app** a una versione nuova, se cura anche il server;
- [usare l'app al posto di](../capo/impersona) un'altra persona, se è un capo censito, ma non di un
  capogruppo né dell'assistente ecclesiastico di gruppo.

## Il pannello di amministrazione

Apri l'app in una scheda del browser e nel menu, in **Amministrazione**, tocca **Pannello di
amministrazione**: è il pannello tecnico, per correggere a mano per esempio un'unità o una
scheda. Gli account, gli inviti, gli incarichi, le appartenenze alle unità e i genitori di un
ragazzo/a lì si guardano e basta: si cambiano nell'app. Usalo solo quando l'app non offre un'altra strada. Nell'app installata sul telefono
o sul computer la voce non c'è: il pannello serve per gli accessi delicati, che non si fanno
dall'app.

Il pannello non ha una pagina di accesso sua: si entra solo passando dall'app. Se l'ultimo
accesso non è di pochi minuti fa, l'app ti chiede di **confermare che sei tu**: con la password,
la passkey, il codice dell'app di autenticazione, oppure con un codice via email (non se usi
l'app di autenticazione). Poi il pannello resta aperto finché lo usi: dopo un'ora senza toccarlo,
o al massimo dopo otto ore, chiede di nuovo la conferma.

:::{warning}
Le schede sanitarie, le note e le regole sul rapporto con i minori non sono nel pannello.
Per questi dati il **registro delle modifiche** dice chi ha cambiato cosa e quando, senza i
valori. Per gli altri dati, come i contatti, i valori ci sono: per questo l'amministratore
tecnico è sempre un capo, o ha una delega dei capigruppo per i dati.
:::

### Babbo Natale segreto

Se qualcuno non riesce proprio a entrare nell'app e vuole sapere a chi fare il regalo, nel
pannello, in **Babbo Natale segreto**, apri **Partecipanti** e cerca il suo cognome: la colonna
**A chi** dice a chi fa il regalo. In **Scambi di regali** vedi ogni scambio con tutti i suoi
partecipanti. Qui puoi solo leggere: ritiri, aggiunte e nuovi avvisi si fanno nell'app. Lo vede
solo l'amministratore tecnico, non i capigruppo, e solo mentre la funzione è accesa. Rispetta
il segreto: dillo solo a chi te l'ha chiesto.

## Il server di posta

In **Impostazioni**, **Server di posta**, scegli da dove partono le email: server, porta,
sicurezza, utente, password e mittente. Se lo lasci vuoto vale quello configurato da chi ha
installato l'app. Poi tocca **Manda un'email di prova a me**: se qualcosa non va, l'app ti
dice cosa controllare.

Accanto c'è **Manda una notifica di prova a me**: parte subito verso i tuoi dispositivi con le
notifiche attive, anche se hai spento qualche tipo di notifica, e per ognuno dice se il servizio
di Apple, Google o degli altri browser l'ha accettata. Se è accettata ma non compare, controlla i
permessi delle notifiche sul dispositivo.

- **Gmail con accesso Google**, senza password: scegli questa voce, inserisci ID e segreto
  del client OAuth (li prepara chi installa, come spiega la guida di installazione), tocca
  **Salva** e poi **Collega Gmail**, ed entra con l'account da cui partono le email. Con
  **Scollega** togli il collegamento.
- **Google Workspace o Gmail via SMTP**: server `smtp.gmail.com`, porta 587, STARTTLS, utente
  l'indirizzo e come password una **password per le app** (la crei nell'account Google, con la
  verifica in due passaggi attiva; nel Workspace l'amministratore deve permetterle). Con il
  relay SMTP di Google: `smtp-relay.gmail.com`, senza utente né password.
- **Microsoft 365**: server `smtp.office365.com`, porta 587, STARTTLS, finché il tenant
  accetta utente e password. Per la posta istituzionale AGESCI decide chi amministra il tenant.
- **Un altro fornitore**: i dati che ti dà per l'SMTP.

Password e segreti restano cifrati sul server: dopo averli salvati non li rivedi più, puoi
solo sostituirli. Se cambi il server, la password salvata si cancella: scrivi quella nuova.

A ogni modifica del server di posta, e quando accendi o spegni la modalità di prova, tutti i
capigruppo ricevono un'email e una notifica. L'email parte due volte, dal server di prima e da
quello nuovo. Se il server di prima non risponde, la modifica si fa lo stesso e l'app te lo dice.

## Le email un po' alla volta

Le email a molte persone (inviti, avvisi, promemoria) non partono tutte insieme: aspettano in
coda e partono a blocchi, perché la casella del gruppo non finisca tra gli spammer. In
**Impostazioni**, **Invio un po' alla volta**, scegli quante email per blocco (di base 20),
quanti minuti di pausa tra un blocco e l'altro (2) e quante al massimo in un giorno (400:
quelle in più partono il giorno dopo), poi tocca **Salva**. Un indirizzo Gmail ne manda
circa 500 al giorno, un account Google Workspace 2000.

Sotto vedi quante email sono in attesa e quante sono partite oggi. Se il server di posta non
risponde, l'app riprova; dopo 5 tentativi falliti un'email resta ferma e compare **Riprova
quelle non partite**: tocca quando hai sistemato il server. I codici per entrare, il cambio
della password e la conferma dell'indirizzo partono sempre subito.

:::{container} schermate
![L'invio un po' alla volta sul telefono](../img/gruppo/coda-email-telefono.png){.telefono width="30%"}
![L'invio un po' alla volta sul computer](../img/gruppo/coda-email-computer.png){.computer width="65%"}
:::

## La modalità di prova delle email

Per provare l'app senza disturbare nessuno: in **Impostazioni**, **Email di prova**, accendi
**Trattieni le email in Mailpit**. Le email non partono: restano in **Mailpit**, che apri dal
menu **Amministrazione** e vedi solo tu. Finché è accesa, tutti vedono in alto un avviso.

:::{warning}
In Mailpit trovi anche i codici di accesso e gli inviti degli altri. La modalità di prova si
può accendere solo se chi ha installato il server l'ha permessa: è pensata per un server di
prova, non per quello con i dati veri.
:::

## La manutenzione

Quando devi aggiornare l'app o sistemare qualcosa senza che nessuno ci lavori nel frattempo,
in **Impostazioni**, **Manutenzione**, scrivi un messaggio (per esempio fino a quando dura) e
tocca **Metti in manutenzione**.

Da quel momento entrano solo gli amministratori tecnici: tu vedi in alto un avviso giallo,
tutti gli altri vedono il tuo messaggio al posto delle pagine, anche chi era già dentro. Si
fermano anche la richiesta di iscrizione, la lista d'attesa e il calendario sul telefono;
restano aperte solo la pagina di accesso, la privacy policy e i termini.

:::{container} schermate
![La manutenzione attiva sul telefono](../img/gruppo/manutenzione-telefono.png){.telefono width="30%"}
![La manutenzione attiva sul computer](../img/gruppo/manutenzione-computer.png){.computer width="65%"}
:::

Ecco cosa vede un genitore che stava usando l'app:

:::{container} schermate
![L'app in manutenzione sul telefono](../img/comune/manutenzione-telefono.png){.telefono width="30%"}
![L'app in manutenzione sul computer](../img/comune/manutenzione-computer.png){.computer width="65%"}
:::

Nessuno perde niente: i dati salvati sul telefono restano, e le modifiche fatte senza rete
(per esempio le presenze al campo) aspettano e partono da sole quando la manutenzione finisce.
La pagina si aggiorna da sola ogni minuto.

Per cambiare il messaggio tocca **Aggiorna il messaggio**; quando hai finito, **Termina la
manutenzione**.

## Aggiornare l'app

Le versioni nuove escono su
[GitHub](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases), ognuna con le sue
note (cosa cambia, se c'è qualcosa da fare sul server) e il PDF del manuale. Leggi le note
prima di aggiornare, e scegli un momento in cui l'app si usa poco: durante l'aggiornamento
resta in manutenzione per qualche minuto.

### Dall'app

Dal **browser del computer** (non dall'app installata), in **Amministrazione**, apri
**Aggiornamenti**. Vedi la versione installata; tocca **Controlla ora** per sapere l'ultima
pubblicata, con le sue novità. Se è più nuova compare **Aggiorna a vX.Y.Z**:

1. toccalo e leggi cosa succede, poi tocca **Sì, aggiorna**;
2. se l'ultimo accesso non è di pochi minuti fa, conferma che sei tu: con la password, la
   passkey, il codice dell'app di autenticazione o un codice via email;
3. la pagina segue l'aggiornamento (fasi, avanzamento, registro), anche mentre l'app per
   qualche istante non risponde; alla fine si ricarica con la versione nuova.

Finché il server non l'ha cominciato, **Annulla la richiesta** lo ferma. Alla fine tutti gli
amministratori tecnici ricevono un'email con l'esito; lo **storico** in fondo alla pagina
elenca gli aggiornamenti fatti dall'app. Se qualcosa va storto valgono le stesse regole di
quello fatto sul server, qui sotto. La pagina funziona se sul server è installato il servizio
di sistema (lo spiega la guida di installazione).

In fondo alla pagina, **Versioni dell'app sui dispositivi** dice quanti telefoni e computer usano
ogni versione, tra quelli visti negli ultimi 30 giorni, e quali sono da aggiornare.

### Sul server

Sul server, con l'utente che gestisce l'app:

```bash
cd /srv/qdc
scripts/aggiorna.sh
```

Lo script mette da solo l'app in manutenzione, fa il backup, installa la versione nuova,
controlla che risponda e toglie la manutenzione. I passi, uno per uno, sono nella guida di
installazione, in «Aggiornamenti».

Se la versione nuova non risponde, lo script **torna da solo alla versione di prima**:

- se dice che l'app è di nuovo alla versione di prima e risponde, non è cambiato niente:
  segnala il problema con le righe che lo script ha mostrato;
- se dice che il database era già cambiato, l'app resta in manutenzione: ripristina il backup
  che lo script ti indica, come spiega la guida di installazione in «Backup e ripristino»,
  poi togli la manutenzione da **Impostazioni**. Quello che era stato fatto dopo il backup si
  perde: avvisa i capi.

## Gli accessi bloccati

Dopo 5 tentativi sbagliati l'app smette di accettare la password per un'ora: per quell'account
dallo stesso browser, oppure per tutti da quell'indirizzo internet, per esempio la rete di
casa o della sede. In **Impostazioni**, **Accessi bloccati**, vedi i blocchi in corso: l'email
o l'indirizzo, quanti tentativi e fino a quando dura al massimo.

:::{container} schermate
![Gli accessi bloccati sul telefono](../img/gruppo/accessi-bloccati-telefono.png){.telefono width="30%"}
![Gli accessi bloccati sul computer](../img/gruppo/accessi-bloccati-computer.png){.computer width="65%"}
:::

Tocca **Sblocca** accanto a quello da togliere. L'elenco non si aggiorna da solo: tocca
**Aggiorna l'elenco** per vedere i blocchi nuovi.

:::{warning}
Sblocca quando la persona ti conferma di aver sbagliato lei. Se nessuno ha sbagliato, può
essere qualcuno che prova a entrare al posto suo: in quel caso lascia il blocco e avvisa i
capigruppo.
:::

## Gli account

Nel menu **Amministrazione**, **Account** elenca tutti gli account dell'app: l'email, la
persona collegata, da quando esiste e l'ultimo accesso, con cosa entra (password, passkey,
secondo fattore, Google, Apple), quanti dispositivi ha e se è bloccato per troppi tentativi.
Non ci sono i dati delle schede. Scrivi parte dell'email in alto: l'elenco si restringe mentre
scrivi.

Tocca **Gestisci** accanto a un account, scegli **Cosa fare** e scrivi il **Motivo**, poi
tocca **Conferma**:

- **Sblocca i tentativi di accesso**, se è bloccato;
- **Disattiva l'account**: non entra più finché non lo **riattivi**, e i suoi dispositivi sono
  revocati;
- **Manda l'email per la nuova password**: la persona riceve il link al suo indirizzo, tu non lo
  vedi. Per rimandarla aspetta 10 minuti;
- **Crea un link per la nuova password**, se l'email non le arriva: il link compare in alto, da
  mandare con **Condividi** o **Copia il link**, per esempio su WhatsApp. Chi lo apre può entrare
  nell'account, quindi mandalo solo alla persona. Si vede solo in quel momento, vale una volta sola
  e 3 giorni;
- **Cambia l'email**: il nuovo indirizzo è quello con cui entra;
- **Revoca i dispositivi**: la persona esce da telefoni, computer e browser, che cancellano i dati
  salvati al prossimo avvio;
- **Togli le passkey** o **Togli il secondo fattore**, per chi li ha persi: entrerà con la
  password o con il codice via email;
- **Nomina capogruppo (emergenza)**: solo se serve davvero, per esempio quando i capigruppo non
  possono entrare. La persona dev'essere un capo già censito, non puoi scegliere te stesso e i posti
  sono due. Di norma i capigruppo si nominano tra loro nell'**Organigramma**;
- **Cancella l'account**: toglie solo l'accesso. La persona e i suoi dati restano; per entrare
  di nuovo serve un nuovo invito. Per cancellare i dati di una persona c'è la richiesta
  dell'interessato.

Il motivo resta nel registro delle modifiche e in **Ultime azioni**, in fondo alla pagina. A ogni
azione i capigruppo ricevono un'email con cosa hai fatto, su quale account e perché.
Quando cambi l'email o i modi per entrare, crei un link per la nuova password o cancelli
l'account, la persona riceve un'email che glielo dice. Il tuo account non lo puoi disattivare né cancellare da qui. Mentre usi l'app
al posto di un altro, la pagina non si apre.

:::{container} schermate
![Gli account sul telefono](../img/gruppo/account-telefono.png){.telefono width="30%"}
![Gli account sul computer](../img/gruppo/account-computer.png){.computer width="65%"}
:::
