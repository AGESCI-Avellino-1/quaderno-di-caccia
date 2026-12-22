# Pagare con PayPal dall'app

Un gruppo con un conto **PayPal Business** può collegarlo: le famiglie pagano le quote dall'app, e
pagamento, ricevuta e prima nota si registrano da soli. Senza collegamento resta il link
paypal.me con la segnalazione della famiglia.

Serve un sito in HTTPS sulla porta normale (443), raggiungibile da internet: PayPal avvisa l'app
quando un pagamento va a buon fine, anche se la famiglia chiude la pagina prima di tornare. In
`.env` deve esserci `QDC_CHIAVE_SEGRETI`, che protegge le credenziali (lo script di
configurazione la crea).

## 1. L'app su PayPal

1. Entra su <https://developer.paypal.com> con il conto PayPal Business del gruppo.
2. In **Apps & Credentials** scegli **Live** in alto, poi crea un'app (**Create App**) con il nome
   che vuoi, per esempio «Quaderno di Caccia».
3. Copia il **Client ID** e il **Secret** dell'app.

L'indirizzo per gli avvisi (*webhook*) non va scritto a mano: lo crea il Quaderno di Caccia
quando colleghi il conto, ed è `https://<il tuo sito>/api/v1/paypal/avvisi`.

## 2. Il collegamento

1. Nel Quaderno di Caccia apri **Impostazioni › Gruppo**, scendi a **PayPal nell'app** e tocca
   **Collega PayPal** (capigruppo, tesoriere di gruppo o amministratore tecnico).
2. Incolla client ID e secret e tocca **Prova e collega**. Il secret si salva cifrato: nessuno può
   più rileggerlo dall'app.
3. In **Pagamenti** scegli cosa pagano in più le famiglie: la quota aggiuntiva del gruppo, come
   con il link (all'inizio nessuna), o la commissione esatta di PayPal. Con la commissione esatta
   controlla che la **commissione di PayPal** sia quella del vostro conto.

## 3. Il controllo dei pagamenti

Un lavoro del cron, `ricontrolla_paypal`, ricontrolla ogni quarto d'ora i pagamenti e le
restituzioni rimasti a metà, se un avviso di PayPal si perde. È in `deploy/cron/qdc.crontab`:
**se aggiorni un'installazione esistente aggiungilo** (vedi [Lavori giornalieri](lavori-giornalieri)).

## Provare con soldi finti

PayPal ha un ambiente di prova (*sandbox*). Si usa solo su un [server di prova](prova), mai su
quello con i dati veri: i pagamenti finti finirebbero nelle ricevute e nella prima nota.

1. Sul server di prova scrivi `QDC_PAYPAL_PROVA=true` in `.env` e riavvia.
2. Su developer.paypal.com scegli **Sandbox** invece di **Live** e crea lì l'app.
3. Nel collegamento scegli l'ambiente **Di prova, con soldi finti**.
4. Se il server di prova non è raggiungibile da internet, basta rendere pubblico
   l'indirizzo `/api/v1/paypal/avvisi` (HTTPS, porta 443) e scriverne il dominio in
   `QDC_PAYPAL_AVVISI_URL`. Senza, i pagamenti si registrano lo stesso quando torni nell'app o
   al controllo del cron.
5. Paga con uno dei conti finti che trovi in **Testing Tools › Sandbox Accounts**.
