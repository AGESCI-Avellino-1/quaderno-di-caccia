# Aggiornamenti

Le nuove versioni sono nella pagina
[Releases](https://github.com/AGESCI-Avellino-1/quaderno-di-caccia/releases) del progetto,
ognuna con le sue note e il PDF del manuale d'uso: leggi le note prima di aggiornare. Le
novità di tutte le versioni sono anche nel file `CHANGELOG.md` del progetto.

## Dall'app

Dalla 1.57.0 l'amministratore tecnico aggiorna anche dall'app, dal browser: pagina
**Aggiornamenti** in Amministrazione (il manuale d'uso spiega come). Il container non tocca mai
Docker: scrive la richiesta nella cartella `aggiornamenti/` dell'installazione, e sul server
l'unità `qdc-aggiorna.path` di systemd la vede e avvia `qdc-aggiorna.service`, che lancia
`scripts/esegui-aggiornamento.sh` con il tuo utente; questo chiama `scripts/aggiorna.sh --si`
e scrive l'avanzamento, che la pagina mostra. I registri restano in `registri/` (gli
ultimi 20), una cartella che il container non vede. Dall'app si va solo avanti: una versione più
vecchia di quella installata viene rifiutata.

Per prepararlo serve il [servizio di sistema](installazione) installato con la 1.57.0 o
successiva. **Dopo aver aggiornato alla 1.57.0** (con lo script, qui sotto), una volta:

```bash
cd /srv/qdc
sudo scripts/installa-servizio.sh      # con --nome, se l'avevi installato con un altro nome
```

Lo script, oltre al servizio dell'app, installa le due unità dell'aggiornamento e dà alla
cartella `aggiornamenti/` i permessi per scambiare i file con il container, senza aprirla agli
altri utenti del server. Servono anche
`python3` e `flock` (pacchetto `util-linux`) sul server. Senza questo passo la pagina dice che
il server non è pronto.

Senza una password di sudo da digitare, l'aggiornamento dall'app riavvia i container con
`docker compose up -d` invece che con `systemctl restart`: il risultato è lo stesso.

### Permessi delle cartelle

`aggiornamenti/` e `secrets/` devono leggerle solo chi gestisce l'app e l'app stessa. Se ne occupa
`scripts/permessi.sh`, che gli aggiornamenti lanciano da soli: scrive in `.env` il gruppo della
cartella dell'installazione (`QDC_GRUPPO`), lo dà al container e poi toglie i permessi agli altri.
Lancialo anche tu, senza sudo, dopo aver aggiunto un file in `secrets/`:

```bash
cd /srv/qdc
scripts/permessi.sh
```

### Accettare solo versioni firmate (facoltativo)

Se chi pubblica le versioni le firma, il server può rifiutare quelle senza la sua firma. Metti la
sua chiave pubblica in un file fuori dalla cartella dell'app e indicalo a git, una volta:

```bash
git -C /srv/qdc config gpg.ssh.allowedSignersFile /percorso/firme-ammesse
```

Da allora `scripts/aggiorna.sh` si ferma, senza toccare l'app, se la versione non è firmata.

## Con lo script

Con l'utente che gestisce l'app:

```bash
cd /srv/qdc
scripts/aggiorna.sh            # all'ultima versione
scripts/aggiorna.sh v1.5.0     # a una versione precisa
```

Lo script:

1. controlla che nessun file dell'app sia stato modificato a mano e trova la versione (senza
   indicarla, l'ultima: il tag `vX.Y.Z` più recente);
2. ti mostra **cosa cambia** dalla versione installata a quella nuova: le novità di ogni
   versione intermedia, prese dal `CHANGELOG.md` della versione nuova. Lo fa lo script dalla
   1.10 in poi: aggiornando da una versione precedente (alla 1.10 compresa) leggi le note nella
   pagina Releases;
3. se cambia `.env.example`, ti mostra le differenze e chiede se proseguire: confrontale con il
   tuo `.env` e aggiungi le voci nuove che ti servono; se cambiano le configurazioni del
   reverse proxy sul server, ti dice di rilanciare `scripts/configure-prod.sh`;
4. controlla che ci sia **spazio** per il backup e per costruire la versione nuova, contando anche
   l'eventuale quota dell'utente: se non basta si ferma, senza toccare l'app, e dice quanto ne serve;
5. mette da parte le immagini della versione installata con un nome di riserva
   (`qdc-precedente:…`), così Docker non le cancella; poi passa alla versione nuova e la
   **costruisce mentre l'app è ancora in linea**: chi la usa non si accorge di niente. Se la
   costruzione non riesce, torna alla versione di prima e si ferma;
6. mette l'app in **manutenzione** (se c'era già, la lascia alla fine);
7. fa il [backup](backup) del database e dei file;
8. avvia la versione nuova (con `sudo systemctl restart`, se hai installato il
   [servizio di sistema](installazione), e allora ti chiede la password di sudo; se sudo non
   riesce, per esempio perché l'utente non può usarlo, riavvia i container con
   `docker compose up -d`);
9. aspetta fino a 5 minuti che l'app risponda: le migrazioni del database si applicano da
   sole all'avvio. Controlla anche che a rispondere siano i container della versione nuova: se
   sono ancora quelli di prima li riavvia una volta, e se restano quelli torna alla versione di
   prima e lo dice, invece di dare l'aggiornamento per fatto;
10. toglie la manutenzione, i nomi di riserva e le **immagini della versione di prima**, per liberare
   spazio: solo quelle dell'app, non quelle di altri programmi sullo stesso server. Con Docker
   toglie anche la cache di costruzione più vecchia di quattro settimane.

La manutenzione dura così solo il backup, le migrazioni e l'avvio. Questo ordine vale dalla
1.43.0: lo script che gira è quello della versione installata, quindi aggiornando da una
versione precedente la costruzione avviene ancora in manutenzione e le immagini vecchie restano
(si tolgono a mano con `docker image prune`, se sul server non ci sono altri programmi).

Con `--si` non chiede conferme (le novità e le differenze le mostra comunque).

### Se si ferma prima di avviare la versione nuova

Se il backup non riesce, o lo script si interrompe per un altro motivo, l'app in funzione è ancora
quella di prima: lo script toglie la manutenzione e rimette i file della versione installata. Se
non riesce a rimetterli, per esempio perché il disco è pieno, ti dice il comando da lanciare quando
hai risolto. Un backup non riuscito non lascia file a metà.

### Se l'app non risponde

Lo script **torna da solo alla versione di prima**, senza ricostruirla: le sue immagini sono
ancora sul server, con il nome di riserva. Poi:

- se il database non era ancora cambiato, riavvia la versione di prima, controlla che
  risponda e toglie la manutenzione: l'app è come prima dell'aggiornamento. Guarda le righe di
  `docker compose logs web` che lo script mostra e segnala il problema;
- se la versione nuova aveva già cambiato il database, la versione di prima potrebbe non
  funzionare: lo script lascia l'app in manutenzione e ti dice il nome del backup appena
  fatto. [Ripristinalo](backup) (con la versione di prima, che ora è quella in uso), controlla
  che l'app risponda e togli la manutenzione con `docker compose exec web python manage.py
  manutenzione disattiva`, o dall'app.

Aggiornando da una versione fino alla 1.4 lo script non riesce a mettere la manutenzione da sé:
te lo dice, e puoi metterla dall'app prima di proseguire.

## A mano

Prima di ogni aggiornamento fai un [backup](backup). Poi, con il numero della versione nuova
al posto di `v1.5.0`:

```bash
cd /srv/qdc
git fetch --tags
git checkout v1.5.0
docker compose up -d --build
```

Le migrazioni del database si applicano da sole all'avvio del container `web`. Se cambia
`.env.example`, confrontalo con il tuo `.env` per le voci nuove (per vederlo:
`git diff v1.4.0 v1.5.0 -- .env.example`, con la versione che avevi e quella nuova).

## Dopo l'aggiornamento

Se usi `nginx-host`, `apache-host` o `apache-vhost`, e le note della versione dicono che
cambiano, rilancia `scripts/configure-prod.sh` con le stesse opzioni e confronta il file in
`deploy/generated/` con il virtual host o le direttive installate.

Per un aggiornamento importante, provalo prima su un [server di prova](prova).
