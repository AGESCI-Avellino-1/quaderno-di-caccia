# Aggiornamento del server dall'app (DEC-446)

Per gli sviluppatori: come l'app e il server si scambiano la richiesta e l'avanzamento. Il
disegno è quello di Plancia.

## Chi fa cosa

| Pezzo | Dove | Cosa fa |
| --- | --- | --- |
| Pagina «Aggiornamenti» | `frontend/src/views/AggiornamentiView.vue` | Solo amministratore tecnico, solo dal browser; «Controlla ora», «Aggiorna», segue l'avanzamento |
| API | `backend/apps/aggiornamenti/api.py` | `GET /aggiornamenti`, `POST /aggiornamenti/controlla`, `POST /aggiornamenti/richiesta` (401 con i modi di conferma se l'ultimo accesso ha più di 5 minuti), `POST /aggiornamenti/richiesta/annulla` |
| Servizi | `backend/apps/aggiornamenti/servizi.py` | Release da GitHub (`QDC_REPOSITORY`), scrittura della richiesta, lettura dello stato, email con l'esito |
| Esito a fine lavoro | `manage.py esito_aggiornamento` | Lo lancia lo script esecutore: registra l'esito e manda l'email anche se nessuno ha la pagina aperta |
| Unità systemd | `scripts/installa-servizio.sh` | `NOME-aggiorna.path` (vede `richiesta.json`) e `NOME-aggiorna.service` (lancia l'esecutore con l'utente dell'app) |
| Esecutore | `scripts/esegui-aggiornamento.sh` | Una richiesta alla volta (`flock`), la controlla, lancia `aggiorna.sh --si`, chiude sempre con un esito |
| Aggiornamento | `scripts/aggiorna.sh --stato-file … --id … --log …` | Lo stesso dell'aggiornamento a mano, con l'avanzamento in JSON |

## La cartella condivisa

`aggiornamenti/` nella radice dell'installazione (nel repository c'è solo `.gitkeep`), montata
nel container `web` come `/data/aggiornamenti` (`QDC_AGGIORNAMENTI_DIR`). Permessi `0777`: il
container gira con il suo utente, il server con quello dell'app. Ci finiscono solo file JSON;
`log/` è `0700`, solo per il server. Ogni file si scrive con un file temporaneo e un `rename`,
così chi legge non vede mai un file a metà.

| File | Lo scrive | Lo legge | Significato |
| --- | --- | --- | --- |
| `richiesta.json` | l'app | systemd, l'esecutore | richiesta nuova: `{"id", "versione", "richiesta_il"}` |
| `in-corso.json` | l'esecutore (`mv richiesta.json`) | l'app (solo se esiste) | il server l'ha presa: non si annulla più |
| `stato.json` | `aggiorna.sh` (o l'esecutore) | l'app | avanzamento ed esito |
| `log/` | l'esecutore | l'amministratore sul server | i registri completi, gli ultimi 20 |

`stato.json`:

```json
{
  "id": 12,
  "versione": "v1.57.0",
  "fase": "costruzione",
  "messaggio": "Costruzione della versione v1.57.0 (qualche minuto, l'app resta in linea)",
  "percentuale": 15,
  "esito": null,
  "aggiornato_il": "2026-12-01T10:15:03+01:00",
  "log": ["…le ultime 200 righe del registro…"]
}
```

`esito` è `null` mentre lavora, poi `riuscito` o `non_riuscito`. Fasi: `controllo` (5),
`costruzione` (15), `manutenzione` (50), `backup` (60), `avvio` (75), `ritorno` (90, quando la
versione nuova non risponde), `fine` (100).

## Le garanzie

- L'app chiede solo l'ultima release letta da GitHub, più nuova di quella installata, una alla
  volta; l'esecutore accetta solo un id intero e una versione `vX.Y.Z`, e `aggiorna.sh` solo un
  tag che esiste: anche chi potesse scrivere nella cartella sul server potrebbe al massimo
  avviare un aggiornamento a una versione ufficiale.
- Qualunque cosa succeda, l'esito arriva: `aggiorna.sh` lo scrive con un `trap` all'uscita,
  l'esecutore lo scrive se manca; una richiesta che l'esecutore non riesce a leggere chiude con
  un esito senza id, e l'app chiude la richiesta che il server aveva preso.
- L'email agli amministratori tecnici parte una volta sola per richiesta
  (`RichiestaAggiornamento.email_inviata_il`).
