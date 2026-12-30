# Lavori giornalieri

Alcuni comandi vanno lanciati ogni giorno: fanno il backup, emettono le quote, mandano
promemoria e riepiloghi, riassumono le presenze vecchie. L'esempio pronto è in
`deploy/cron/qdc.crontab`.

| Comando | Cosa fa | Ora nell'esempio |
| --- | --- | --- |
| `scripts/backup-db.sh` | il [backup](backup) del database e dei file caricati, tenuto 30 giorni | 02:30 |
| `riassumi_presenze` | le presenze più vecchie di due anni diventano totali per anno | 03:40 |
| `aggiorna_catalogo_scoutshop` | legge il catalogo dal sito dello ScoutShop e aggiorna prezzi e disponibilità; ai capigruppo un'email se ci sono articoli nuovi o tolti (solo con la funzione «Ordini ScoutShop» accesa) | 04:10 |
| `aggiorna_gruppi_google` | le [mailing list](gruppi-google) su Google seguono l'app (solo con la funzione accesa) | ogni 15 minuti dove è cambiato qualcosa; con `--tutto` alle 04:20, tutte |
| `emetti_quote` | emette le quote il cui periodo è iniziato (le mensili il primo del mese) | 06:05 |
| `segnala_correzioni` | ai capigruppo, le correzioni da inoltrare a BuonaStrada | 07:15 |
| `avvisa_maggiore_eta` | a chi compie 18 anni e ai genitori | 07:20 |
| `promemoria_iscrizioni` | richieste di iscrizione nuove, promemoria, sospensioni | 07:25 |
| `promemoria_quote` | le quote non pagate in scadenza entro una settimana | 07:30 |
| `ricontrolla_paypal` | i pagamenti e le restituzioni su PayPal rimasti a metà (solo con [PayPal collegato](paypal)) | ogni 15 minuti |
| `promemoria_buonacaccia` | le scadenze delle iscrizioni agli eventi su BuonaCaccia | 07:35 |
| `promemoria_lista_attesa` | dopo due anni in lista d'attesa, chiede se restare | 07:40 |
| `promemoria_verbali` | i verbali di Comunità capi da scrivere, ai capigruppo e a chi è indicato; toglie i nomi conservati quando i 5 anni sono finiti e i caricamenti interrotti | 07:45 |
| `pulisci_documenti` | avvisa una settimana prima chi ha caricato un documento in scadenza, e cancella anche dal server quelli scaduti |
| `promemoria_fine_anno` | ai capigruppo, l'anno da chiudere e chi è da archiviare | 07:50 |
| `promemoria_privacy` | una settimana prima della scadenza della privacy fissata dai capigruppo e il giorno stesso, a chi deve ancora il modulo | 07:55 |
| `promemoria_scoutshop` | allo staff, una volta, le richieste allo ScoutShop da confermare da più di 7 giorni (solo con la funzione «Ordini ScoutShop» accesa) | 09:00 |
| `applica_conservazione` | cancella per sempre i dati oltre i tempi di conservazione. Senza `--applica` li conta soltanto: se l'app è già in uso, guarda prima quanti sono | domenica 04:30 |
| `avvisa_compleanni` | la notifica sul telefono dei compleanni del giorno, a ragazzi/e e capi | 08:00 |

Per installarli, come l'utente che usa Docker:

```bash
crontab -e
```

e copia le righe di `deploy/cron/qdc.crontab`, correggendo il percorso `/srv/qdc` se hai
installato altrove (con Podman, `podman compose` al posto di `docker compose`). Gli orari sono
sfalsati perché le email non partano tutte insieme.
