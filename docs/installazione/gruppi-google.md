# Mailing list con i gruppi Google

Facoltativo, per i gruppi che hanno Google Workspace (anche l'edizione per il non profit) con un
dominio loro. L'app crea i gruppi Google di staff, genitori, R/S e Comunità capi e li tiene
aggiornati. Serve un **account di servizio** di Google Cloud con il ruolo di amministratore dei
gruppi: può essere lo stesso dell'[archivio](archivio).

1. Nel progetto di Google Cloud dell'account di servizio attiva due API: **Admin SDK API** e
   **Groups Settings API**. Se l'account di servizio non c'è ancora, crealo e scaricane la chiave
   JSON come spiegato per l'[archivio](archivio).
2. Nella Console di amministrazione di Google (`admin.google.com`), in **Account → Ruoli
   amministratore**, apri **Groups Admin** (Amministratore gruppi), scegli **Assegna account di
   servizio** e scrivi l'indirizzo email dell'account di servizio. Non serve la delega a livello di
   dominio.
3. Se l'app usa già la chiave dell'archivio non c'è altro da scrivere. Per usare un altro account
   di servizio metti la sua chiave in `secrets/gruppi.json`, accanto a `compose.prod.yml`, e in
   `.env`:

   ```bash
   QDC_GRUPPI_CREDENZIALI=/run/qdc-secrets/gruppi.json
   ```

   poi `docker compose up -d`.
4. Aggiungi al cron le due righe di `aggiorna_gruppi_google` che sono in `deploy/cron/qdc.crontab`
   ([lavori giornalieri](lavori-giornalieri)): una ogni quarto d'ora per i cambiamenti, una di
   notte che ricontrolla tutto.
5. Nell'app, un capogruppo o l'amministratore tecnico accende **Mailing list con i gruppi Google**
   in **Impostazioni → Funzioni facoltative**, poi in **Amministrazione → Mailing list** scrive
   dominio e proprietario e tocca **Controlla il collegamento**. Un ruolo appena dato può metterci
   qualche ora a valere.

Nessun gruppo cambia finché nell'app non si conferma chi entra e chi esce: come si fa è nel manuale
d'uso, nella parte dei capigruppo.

:::{note}
Con questa funzione gli indirizzi email di capi, genitori e R/S vanno a Google: verifica che
l'informativa privacy del gruppo lo preveda.
:::
