"""Every email the platform sends, with its default text (DEC-250).

The default texts are the ones the app sent before the templates existed. Indispensable
placeholders are what makes the email useful: links, codes, dates to respect, the data
or the text being communicated. A new email = a new entry here and in `GRUPPI` (the group of
the templates page, DEC-423), then `email.messaggio()` where it is sent.
"""

from .email import Segnaposto, TipoEmail


def _link(descrizione: str, esempio: str = "https://qdc.esempio.it/…") -> Segnaposto:
    return Segnaposto("Link", descrizione, esempio, indispensabile=True, link=True)


PERSONA = Segnaposto("Persona", "nome e cognome della persona", "Giulia Rossi")
NOME = Segnaposto("Nome", "il nome della persona", "Giulia")
FINO_AL = Segnaposto(
    "Fino al", "da quel giorno, se non sceglie, i genitori vedono solo le quote", "30/05/2027"
)
UNITA = Segnaposto("Unità", "l'unità", "Reparto Antares (N1)")
EVENTO = Segnaposto("Evento", "il titolo dell'evento", "Uscita di reparto")
RAGAZZO = Segnaposto("Ragazzo", "nome e cognome del ragazzo/a", "Giulia Rossi")
MOTIVO = Segnaposto("Motivo", "il motivo scritto dal capo", "Il reparto è al completo.", True)


def _scadenza(descrizione: str) -> Segnaposto:
    return Segnaposto("Scadenza", descrizione, "15/11/2026", indispensabile=True)


def _elenco(descrizione: str, esempio: str) -> Segnaposto:
    return Segnaposto("Elenco", descrizione, esempio, indispensabile=True)


_TIPI = [
    # --- Account and access ----------------------------------------------------------
    TipoEmail(
        "codice_accesso",
        "Codice di accesso",
        "A chi chiede di entrare con un codice via email.",
        "[Nome sito]: codice di accesso",
        "<p>Ciao,</p><p>il tuo codice di accesso è qui sotto: inseriscilo nella pagina "
        "dell'app che hai aperto.</p><p><strong>[Codice]</strong></p><p>Se non hai chiesto "
        "tu di entrare, ignora questa email.</p><p>[Nome sito]</p>",
        (Segnaposto("Codice", "il codice da inserire", "ABCD-EFGH", indispensabile=True),),
    ),
    TipoEmail(
        "invito",
        "Invito",
        "A chi viene invitato a creare il suo account, quando un capo lo invita.",
        "Invito al [Nome sito]",
        "<p>Ciao,</p><p>sei stato invitato a creare l'account del [Nome sito] ([Sigla sito]) "
        "per [Persona].</p><p>Apri questo link per completare l'iscrizione:<br>[Link]</p>"
        "<p>Il link vale fino al [Scadenza] e si può usare una sola volta.<br>Se non "
        "aspettavi questo messaggio puoi ignorarlo.</p>",
        (
            PERSONA,
            _link("il link per creare l'account"),
            _scadenza("fino a quando vale il link"),
        ),
    ),
    TipoEmail(
        "account_modificato",
        "Account cambiato dall'amministratore",
        "A chi ha l'account, quando l'amministratore tecnico ne cambia l'email o i modi di "
        "entrare, crea un link per la nuova password, o lo cancella.",
        "[Nome sito]: il tuo account è cambiato",
        "<p>Ciao,</p><p>l'amministratore tecnico del [Nome sito] ha cambiato il tuo account: "
        "[Cosa]</p><p>Se non te lo aspettavi, scrivi ai capi del gruppo.</p><p>[Nome sito]</p>",
        (Segnaposto("Cosa", "cosa è cambiato", "ha tolto le passkey.", indispensabile=True),),
    ),
    TipoEmail(
        "azione_amministratore",
        "Azione dell'amministratore su un account",
        "Ai capigruppo, a ogni azione dell'amministratore tecnico su un account.",
        "[Nome sito]: azione dell'amministratore su un account",
        "<p>Ciao,</p><p>[Chi], amministratore tecnico del [Nome sito], ha fatto un'azione su un "
        "account.</p><p>Azione: [Azione]<br>Account: [Account]<br>Motivo: [Motivo]</p><p>Se non "
        "te lo aspettavi, chiedi a chi l'ha fatta.</p><p>[Nome sito]</p>",
        (
            Segnaposto("Chi", "chi ha fatto l'azione", "Tea Tecnica", True),
            Segnaposto("Azione", "che cosa ha fatto", "Email cambiata", True),
            Segnaposto("Account", "l'indirizzo dell'account", "giulia.rossi@example.org", True),
            Segnaposto("Motivo", "il motivo scritto", "Chiesto dalla persona"),
        ),
    ),
    TipoEmail(
        "impostazioni_cambiate",
        "Conto o server di posta cambiati",
        "Ai capigruppo, a ogni modifica dell'IBAN, di PayPal o del server di posta, chiunque la "
        "faccia.",
        "[Nome sito]: è cambiato [Cosa]",
        "<p>Ciao,</p><p>il [Quando] [Chi] ha cambiato [Cosa] nelle Impostazioni del [Nome sito]."
        "</p><p>[Dettagli]</p><p>La modifica vale già. Se non te lo aspettavi, controlla subito "
        "qui e chiedi a chi l'ha fatta:<br>[Link]</p><p>[Nome sito]</p>",
        (
            Segnaposto("Chi", "chi ha fatto la modifica", "Tea Tecnica", True),
            Segnaposto("Cosa", "che cosa è cambiato", "il conto per i bonifici o PayPal", True),
            Segnaposto(
                "Dettagli", "le voci cambiate", "IBAN: finisce con 3456 (prima: nessuno)", True
            ),
            Segnaposto("Quando", "il giorno e l'ora", "12/11/2026 alle 21:30"),
            _link("la pagina delle Impostazioni"),
        ),
    ),
    TipoEmail(
        "attivazione_account",
        "Attivazione dal link personale",
        "Al socio che ha aperto il suo link personale e ha scritto la sua email.",
        "[Nome sito]: crea il tuo account",
        "<p>Ciao [Nome],</p><p>per creare il tuo account del [Nome sito] apri questo link:<br>"
        "[Link]</p><p>Il link vale fino al [Scadenza] e si può usare una sola volta.<br>Se non "
        "l'hai chiesto tu, ignora questa email.</p>",
        (
            NOME,
            _link("il link per creare l'account"),
            _scadenza("fino a quando vale il link"),
        ),
    ),
    TipoEmail(
        "account_figlio",
        "Account del figlio creato",
        "Ai genitori, quando il figlio crea il suo account dal link personale.",
        "[Nome sito]: [Ragazzo] ha creato il suo account",
        "<p>Ciao,</p><p>[Ragazzo] ha creato il suo account del [Nome sito] con il link "
        "personale ricevuto dai capi.</p><p>Se hai domande, scrivi ai capi "
        "dell'unità.</p><p>[Nome sito]</p>",
        (Segnaposto("Ragazzo", "nome e cognome del socio", "Giulia Rossi", True),),
    ),
    TipoEmail(
        "password_figlio",
        "Nuova password del figlio",
        "Ai genitori, quando la password del figlio senza email cambia con un nuovo link "
        "personale.",
        "[Nome sito]: nuova password per [Ragazzo]",
        "<p>Ciao,</p><p>la password dell'account di [Ragazzo] sul [Nome sito] è stata cambiata "
        "con un nuovo link personale, generato da [Capo].</p><p>Se non ne sapevate niente, "
        "scrivete ai capi dell'unità.</p><p>[Nome sito]</p>",
        (
            Segnaposto("Ragazzo", "nome e cognome del socio", "Giulia Rossi", True),
            Segnaposto("Capo", "chi ha generato il link", "Anna Bianchi"),
        ),
    ),
    TipoEmail(
        "reimposta_password",
        "Nuova password",
        "A chi chiede di reimpostare la password, anche tramite un capo che gliela fa arrivare.",
        "[Nome sito]: nuova password",
        "<p>Ciao,</p><p>hai chiesto di reimpostare la password del tuo account. Se non "
        "l'hai chiesto tu, ignora questa email; altrimenti apri il link qui sotto per "
        "sceglierne una nuova.</p><p>[Link]</p><p>[Nome sito]</p>",
        (_link("il link per scegliere la nuova password"),),
    ),
    TipoEmail(
        "verifica_email_registrazione",
        "Conferma dell'email alla registrazione",
        "A chi si registra con un codice di iscrizione, per confermare l'indirizzo.",
        "[Nome sito]: conferma il tuo indirizzo email",
        "<p>Ciao,</p><p>questo indirizzo è stato indicato per un account del [Nome sito]."
        "</p><p>Per confermarlo apri questo link:<br>[Link]</p><p>Se non aspettavi questo "
        "messaggio puoi ignorarlo.</p><p>[Nome sito]</p>",
        (_link("il link per confermare l'indirizzo"),),
    ),
    TipoEmail(
        "verifica_email",
        "Conferma dell'email",
        "A chi entra con un indirizzo non ancora confermato, o chiede di nuovo la conferma.",
        "[Nome sito]: conferma il tuo indirizzo email",
        "<p>Ciao,</p><p>questo indirizzo è stato indicato per un account del [Nome sito]."
        "</p><p>Per confermarlo apri questo link:<br>[Link]</p><p>Se non aspettavi questo "
        "messaggio puoi ignorarlo.</p><p>[Nome sito]</p>",
        (_link("il link per confermare l'indirizzo"),),
    ),
    TipoEmail(
        "conferma_mailing_list",
        "Mailing list: conferma dell'indirizzo",
        "Al nuovo indirizzo scelto per le mailing list, dalla persona o da chi le gestisce. Finché "
        "non è confermato resta in uso quello di prima. Arriva sempre.",
        "[Nome sito]: conferma l'indirizzo per le mailing list",
        "<p>Ciao,</p><p>questo indirizzo è stato indicato per le mailing list di [Gruppo].</p>"
        "<p>Per confermarlo apri questo link entro il [Scadenza] e tocca <strong>Conferma"
        "</strong>:<br>[Link]</p><p>Se non aspettavi questo messaggio ignoralo: senza la "
        "conferma l'indirizzo non viene usato.</p><p>[Nome sito]</p>",
        (
            _link("il link per confermare l'indirizzo"),
            Segnaposto("Scadenza", "fino a quando vale il link", "30/05/2027"),
        ),
    ),
    TipoEmail(
        "account_esistente",
        "Account già esistente",
        "A chi prova a registrarsi con un indirizzo che ha già un account.",
        "[Nome sito]: l'account esiste già",
        "<p>Ciao,</p><p>qualcuno (forse tu) ha provato a registrarsi con l'indirizzo "
        "[Email], che ha già un account del [Nome sito].</p><p>Se hai dimenticato la "
        "password, scegline una nuova da qui:<br>[Link]</p><p>Se non sei stato tu, ignora "
        "questa email.</p>",
        (
            Segnaposto("Email", "l'indirizzo usato", "giulia.rossi@example.org"),
            _link("il link per scegliere una nuova password"),
        ),
    ),
    TipoEmail(
        "avviso_account",
        "Modi di entrare cambiati",
        "A chi ha l'account, quando cambia la password, si aggiunge o si toglie una passkey o "
        "si entra per la prima volta con Google o Apple.",
        "[Nome sito]: è cambiato il modo di entrare nel tuo account",
        "<p>Ciao,</p><p>nel tuo account del [Nome sito], il [Quando]: [Cosa].</p><p>Se sei "
        "stato tu, non devi fare niente.</p><p>Se non sei stato tu, scegli subito una nuova "
        "password da qui e scrivi ai capi del gruppo:<br>[Link]</p><p>[Nome sito]</p>",
        (
            Segnaposto("Cosa", "cosa è cambiato", "la password è stata cambiata", True),
            Segnaposto("Quando", "il giorno e l'ora", "12/11/2026 alle 21:30"),
            _link("la pagina per scegliere una nuova password"),
        ),
    ),
    # --- Joining from the app ------------------------------------------------------------
    TipoEmail(
        "nuova_richiesta_iscrizione",
        "Nuova richiesta di iscrizione",
        "Ai capigruppo e allo staff dell'unità, ogni giorno, per le richieste nuove.",
        "[Nome sito]: nuova richiesta di iscrizione",
        "<p>Ciao,</p><p>c'è una nuova richiesta di iscrizione a [Unità].</p><p>La trovi "
        "qui:<br>[Link]</p>",
        (UNITA, _link("la pagina delle richieste")),
        facoltativa=True,
    ),
    TipoEmail(
        "iscrizione_accolta",
        "Iscrizione accolta",
        "A chi ha chiesto l'iscrizione, quando un capo la accoglie.",
        "[Nome sito]: iscrizione accolta",
        "<p>Ciao,</p><p>l'iscrizione di [Nome] a [Unità] è stata accolta.</p><p>Entro il "
        "[Scadenza] completa i dati e carica i moduli firmati dall'app:<br>[Link]</p>"
        "<p>L'iscrizione si completa con il pagamento della quota di censimento e dell'eventuale "
        "quota di gruppo. Le quote da pagare: [Quote]. Le trovi, con i modi per pagarle, "
        "qui:<br>[Link quote]</p>",
        (
            NOME,
            UNITA,
            _scadenza("entro quando completare"),
            _link("la pagina dell'iscrizione"),
            Segnaposto(
                "Quote",
                "le quote dell'anno da pagare, con importo e scadenza",
                "Censimento 2026/27: 45,00 € entro il 30/11/2026",
            ),
            Segnaposto(
                "Link quote",
                "la pagina «Le mie quote»",
                "https://qdc.esempio.it/mie-quote",
                link=True,
            ),
        ),
    ),
    TipoEmail(
        "iscrizione_rifiutata",
        "Iscrizione non accolta",
        "A chi ha chiesto l'iscrizione, quando un capo non la accoglie.",
        "[Nome sito]: iscrizione non accolta",
        "<p>Ciao,</p><p>l'iscrizione di [Nome] a [Unità] non è stata accolta:<br>[Motivo]"
        "</p><p>Per chiarimenti rivolgiti ai capi dell'unità.</p>",
        (NOME, UNITA, MOTIVO),
    ),
    TipoEmail(
        "iscrizione_da_decidere",
        "Richiesta di iscrizione da decidere",
        "A chi decide le iscrizioni dell'unità, dieci giorni prima del termine per rispondere.",
        "[Nome sito]: richiesta di iscrizione da decidere",
        "<p>Ciao,</p><p>c'è una richiesta di iscrizione a [Unità] ancora in attesa: "
        "lo Statuto chiede di rispondere, motivando un eventuale rifiuto, entro il "
        "[Scadenza].<br>[Link]</p>",
        (UNITA, _scadenza("il termine per rispondere"), _link("la pagina delle iscrizioni")),
    ),
    TipoEmail(
        "iscrizione_da_completare",
        "Iscrizione da completare",
        "Alla famiglia, una settimana prima del termine per completare l'iscrizione.",
        "[Nome sito]: completa l'iscrizione",
        "<p>Ciao,</p><p>entro il [Scadenza] vanno completati i dati e i moduli "
        "dell'iscrizione di [Nome]:<br>[Link]</p>",
        (NOME, _scadenza("il termine"), _link("la pagina dell'iscrizione")),
    ),
    TipoEmail(
        "iscrizione_sospesa",
        "Iscrizione sospesa",
        "Alla famiglia, quando il termine per completare l'iscrizione è passato.",
        "[Nome sito]: iscrizione sospesa",
        "<p>Ciao,</p><p>il [Scadenza] è scaduto il termine per completare l'iscrizione di "
        "[Nome]. Fino a quando non la completi, nell'app vedi solo l'iscrizione e non la "
        "sua scheda:<br>[Link]</p>",
        (NOME, _scadenza("il termine passato"), _link("la pagina dell'iscrizione")),
    ),
    # --- Waiting list (DEC-256…DEC-263) -------------------------------------------------------
    TipoEmail(
        "attesa_conferma",
        "Lista d'attesa: conferma",
        "A chi si mette in lista d'attesa, o viene messo in lista da un capo.",
        "[Nome sito]: siete in lista d'attesa",
        "<p>Ciao,</p><p>[Ragazzo] è in lista d'attesa per entrare in [Gruppo].</p><p>Potrà "
        "essere contattato [Quando]: i capi chiamano a inizio anno, secondo i posti nelle "
        "unità, non secondo l'ordine di arrivo.</p><p>Da questo link puoi correggere i dati o "
        "uscire dalla lista:<br>[Link]</p><p>Conserva questa email; se la perdi, il link si "
        "richiede di nuovo dal sito.</p>",
        (
            RAGAZZO,
            Segnaposto(
                "Quando",
                "da quando può essere contattato",
                "dall'anno scout 2027/28",
                indispensabile=True,
            ),
            _link("il link personale per correggere o uscire"),
        ),
    ),
    TipoEmail(
        "attesa_link",
        "Lista d'attesa: il link personale",
        "A chi chiede di nuovo il link per correggere i dati o uscire dalla lista.",
        "[Nome sito]: il tuo link per la lista d'attesa",
        "<p>Ciao,</p><p>ecco il link per correggere i dati di [Ragazzo] in lista d'attesa o "
        "per uscire dalla lista:<br>[Link]</p><p>Se non l'hai chiesto tu, ignora questa "
        "email.</p>",
        (RAGAZZO, _link("il link personale per correggere o uscire")),
    ),
    TipoEmail(
        "attesa_interesse",
        "Lista d'attesa: confermi l'interesse?",
        "Dopo due anni in lista senza essere contattati, e di nuovo dopo 15 giorni.",
        "[Nome sito]: vuoi restare in lista d'attesa?",
        "<p>Ciao,</p><p>[Ragazzo] è in lista d'attesa per entrare in [Gruppo] da due anni. "
        "Se volete restare in lista, confermatelo da qui entro 30 giorni:<br>[Link]</p><p>Senza "
        "conferma, dopo 30 giorni l'iscrizione alla lista si cancella.</p>",
        (RAGAZZO, _link("il link personale per confermare")),
    ),
    TipoEmail(
        "attesa_uscita",
        "Lista d'attesa: uscita",
        "Quando, dopo la domanda dei due anni, nessuno ha confermato entro 30 giorni.",
        "[Nome sito]: uscita dalla lista d'attesa",
        "<p>Ciao,</p><p>non avendo ricevuto conferma, [Ragazzo] non è più in lista d'attesa "
        "per [Gruppo] e i suoi dati sono stati cancellati.</p><p>Se volete, potete rimettervi "
        "in lista dal sito.</p>",
        (RAGAZZO,),
    ),
    TipoEmail(
        "attesa_iscrizione",
        "Lista d'attesa: iscrizione",
        "Alla famiglia (o al maggiorenne) quando i capi lo iscrivono in un'unità.",
        "[Nome sito]: l'iscrizione di [Ragazzo]",
        "<p>Ciao,</p><p>[Ragazzo] può entrare in [Unità]!</p><p>Per l'iscrizione apri questo "
        "link entro il [Scadenza]: troverai già i dati della lista d'attesa, da completare "
        "con quelli che servono all'associazione.<br>[Link]</p>",
        (
            RAGAZZO,
            UNITA,
            _link("il link per l'iscrizione"),
            _scadenza("fino a quando vale il link"),
        ),
    ),
    # --- Events ----------------------------------------------------------------------------
    TipoEmail(
        "evento_nuovo",
        "Nuovo evento",
        "Alle famiglie e ai soci maggiorenni invitati, quando un capo crea un evento.",
        "[Evento]",
        "<p>Ciao,</p><p>nuovo evento: [Evento]<br>[Quando]<br>[Dettagli]</p><p>I dettagli "
        "nell'app:<br>[Link]</p>",
        (
            EVENTO,
            Segnaposto("Quando", "data e orari", "sabato 7/11/2026, dalle 16:00 alle 19:00", True),
            Segnaposto("Dettagli", "luogo e quota, se ci sono", "Luogo: Parrocchia"),
            _link("la pagina dell'evento"),
        ),
        facoltativa=True,
    ),
    TipoEmail(
        "evento_modificato",
        "Evento cambiato",
        "Agli invitati, quando cambiano data, orari o luogo di un evento.",
        "Cambiato: [Evento]",
        "<p>Ciao,</p><p>è cambiato l'evento [Evento]: ora è [Quando].</p><p>I dettagli "
        "nell'app:<br>[Link]</p>",
        (
            EVENTO,
            Segnaposto(
                "Quando",
                "data, orari e luogo",
                "07/11/2026, dalle 16:00 alle 19:00, a Mercogliano",
                True,
            ),
            _link("la pagina dell'evento"),
        ),
        facoltativa=True,
    ),
    TipoEmail(
        "riunione_nuova",
        "Nuova riunione",
        "Agli invitati e ai genitori dei minorenni, quando chi crea una riunione o una serie "
        "sceglie di avvisarli.",
        "Nuova riunione: [Evento]",
        "<p>Ciao,</p><p>nuova riunione: [Evento]<br>[Quando]</p><p>I dettagli "
        "nell'app:<br>[Link]</p>",
        (
            EVENTO,
            Segnaposto(
                "Quando",
                "data, orari e luogo; di una serie anche il periodo",
                "07/11/2026, dalle 16:30 alle 18:30, a Sede",
                True,
            ),
            _link("la pagina della riunione"),
        ),
        facoltativa=True,
    ),
    TipoEmail(
        "riunione_spostata",
        "Riunione spostata",
        "Agli invitati, quando cambiano data, orari o luogo di una singola riunione.",
        "Spostata: [Evento]",
        "<p>Ciao,</p><p>la riunione [Evento] è spostata: ora è [Quando].</p><p>I dettagli "
        "nell'app:<br>[Link]</p>",
        (
            EVENTO,
            Segnaposto(
                "Quando",
                "data, orari e luogo",
                "07/11/2026, dalle 16:30 alle 18:30, in sede",
                True,
            ),
            _link("la pagina della riunione"),
        ),
        facoltativa=True,
    ),
    TipoEmail(
        "riunione_annullata",
        "Riunione annullata",
        "Agli invitati, quando una singola riunione è annullata.",
        "Annullata: [Evento]",
        "<p>Ciao,</p><p>la riunione [Evento] ([Quando]) è annullata: [Motivo]</p><p>I "
        "dettagli nell'app:<br>[Link]</p>",
        (
            EVENTO,
            Segnaposto("Quando", "data e orari", "07/11/2026, dalle 16:30 alle 18:30"),
            MOTIVO,
            _link("la pagina della riunione"),
        ),
        facoltativa=True,
    ),
    TipoEmail(
        "evento_annullato",
        "Evento annullato",
        "Agli invitati, quando un evento è annullato.",
        "Annullato: [Evento]",
        "<p>Ciao,</p><p>l'evento [Evento] ([Quando]) è annullato: [Motivo]</p><p>I dettagli "
        "nell'app:<br>[Link]</p>",
        (
            EVENTO,
            Segnaposto("Quando", "data e orari", "07/11/2026, dalle 16:00 alle 19:00"),
            MOTIVO,
            _link("la pagina dell'evento"),
        ),
        facoltativa=True,
    ),
    # --- Privacy of the members ------------------------------------------------------------
    TipoEmail(
        "privacy_da_compilare",
        "Modulo privacy da compilare",
        "Al socio maggiorenne, o ai genitori di un minore, quando lo staff o un capogruppo "
        "manda il promemoria dall'elenco dei soci senza privacy a posto.",
        "[Nome sito]: modulo privacy di [Persona]",
        "<p>Ciao,</p><p>per [Persona] manca il modulo privacy di AGESCI. Lo trovi già "
        "compilato con i dati che abbiamo: scaricalo, controllalo, firmalo e ricaricalo "
        "(anche con una foto delle pagine).</p><p>[Link]</p><p>Se l'hai già compilato su "
        "BuonaStrada, avvisa lo staff: non serve farlo di nuovo.</p>",
        (PERSONA, _link("la pagina del modulo")),
    ),
    TipoEmail(
        "privacy_in_scadenza",
        "Modulo privacy in scadenza",
        "Al socio maggiorenne, o ai genitori di un minore, che deve ancora la privacy: una "
        "settimana prima della scadenza fissata dai capigruppo per l'anno e il giorno stesso.",
        "[Nome sito]: modulo privacy di [Persona] entro il [Scadenza]",
        "<p>Ciao,</p><p>per [Persona] manca ancora il modulo privacy di AGESCI, da consegnare "
        "entro il [Scadenza]. Lo trovi già compilato con i dati che abbiamo: scaricalo, "
        "controllalo, firmalo e ricaricalo (anche con una foto delle pagine).</p><p>[Link]</p>"
        "<p>Se l'hai già compilato su BuonaStrada, avvisa lo staff: non serve farlo di nuovo.</p>",
        (PERSONA, _scadenza("il giorno entro cui consegnarlo"), _link("la pagina del modulo")),
    ),
    TipoEmail(
        "privacy_rifiutata",
        "Modulo privacy da rifare",
        "A chi ha caricato un modulo privacy firmato che lo staff o un capogruppo non ha "
        "accettato, con il motivo.",
        "[Nome sito]: modulo privacy di [Persona] da rifare",
        "<p>Ciao,</p><p>il modulo privacy di [Persona] che hai caricato non va bene:</p>"
        "<p><em>[Motivo]</em></p><p>Correggilo e caricalo di nuovo:<br>[Link]</p>",
        (PERSONA, MOTIVO, _link("la pagina del modulo")),
    ),
    TipoEmail(
        "documento_sanitario_rifiutato",
        "Documento della scheda medica da rifare",
        "A chi ha caricato un documento della scheda medica (tessera sanitaria, documento "
        "d'identità, scheda firmata) che lo staff o un capogruppo non ha accettato, con il "
        "motivo.",
        "[Nome sito]: [Documento] di [Persona] da rifare",
        "<p>Ciao,</p><p>il documento «[Documento]» di [Persona] che hai caricato non va bene:"
        "</p><p><em>[Motivo]</em></p><p>Caricalo di nuovo, in «Documenti da allegare»:<br>"
        "[Link]</p>",
        (
            PERSONA,
            Segnaposto("Documento", "il documento caricato", "Tessera sanitaria", True),
            MOTIVO,
            _link("la pagina della persona"),
        ),
    ),
    # --- Technical administration ----------------------------------------------------------
    TipoEmail(
        "aggiornamento_server",
        "Aggiornamento del server",
        "Agli amministratori tecnici, alla fine di un aggiornamento avviato dalla pagina "
        "Aggiornamenti.",
        "[Nome sito]: aggiornamento a [Versione] [Esito]",
        "<p>Ciao,</p><p>l'aggiornamento del server alla versione [Versione] è [Esito].</p>"
        "<p>[Messaggio]</p><p>I dettagli e il registro sono nella pagina Aggiornamenti:<br>"
        "[Link]</p>",
        (
            Segnaposto("Versione", "la versione richiesta", "v1.57.0", True),
            Segnaposto("Esito", "riuscito o non riuscito", "riuscito", True),
            Segnaposto(
                "Messaggio",
                "com'è andata, scritto dallo script di aggiornamento",
                "L'app è alla versione v1.57.0.",
                True,
            ),
            _link("la pagina Aggiornamenti"),
        ),
    ),
    # --- Fees ------------------------------------------------------------------------------
    TipoEmail(
        "ricevuta",
        "Ricevuta di un pagamento",
        "A chi ha pagato (ai genitori, per i minorenni), con la ricevuta in allegato.",
        "Ricevuta n. [Numero]",
        "<p>Ciao,</p><p>in allegato la ricevuta del pagamento di [Importo] del [Data]. Non è "
        "una ricevuta fiscale.</p><p>La trovi anche nell'app, alla pagina Quote.</p>",
        (
            Segnaposto("Numero", "il numero della ricevuta", "12/2026", True),
            Segnaposto("Importo", "l'importo pagato", "35,00 €", True),
            Segnaposto("Data", "la data del pagamento", "31/10/2026", True),
        ),
    ),
    TipoEmail(
        "quota_restituita",
        "Quota restituita",
        "A chi ha ricevuto la ricevuta del pagamento, quando il gruppo restituisce tutta o parte "
        "di una quota.",
        "Quota restituita",
        "<p>Ciao,</p><p>il gruppo ti restituisce [Importo] della quota «[Quota]», pagata con la "
        "ricevuta n. [Numero]. Motivo: [Motivo].</p><p>La trovi anche nell'app, alla pagina "
        "Quote.</p>",
        (
            Segnaposto("Importo", "l'importo restituito", "20,00 €", True),
            Segnaposto("Quota", "la quota", "Campo estivo, saldo", True),
            Segnaposto("Numero", "il numero della ricevuta", "2025-26/012"),
            Segnaposto("Motivo", "perché", "Non ha partecipato al campo"),
        ),
    ),
    TipoEmail(
        "credito_nato",
        "Credito per le prossime quote",
        "Alla famiglia di chi non partecipa più a un evento già pagato, quando il gruppo tiene "
        "da parte tutta o parte della quota.",
        "Un credito per le prossime quote",
        "<p>Ciao,</p><p>[Nome] non partecipa più e di «[Quota]» restano [Importo] come credito: "
        "l'app li usa da sola per le prossime quote della famiglia, finché non finiscono. Il "
        "credito non scade.</p><p>Motivo: [Motivo].</p><p>Lo trovi nell'app, alla pagina "
        "Quote:<br>[Link]</p>",
        (
            Segnaposto("Importo", "quanto resta a credito", "50,00 €", True),
            NOME,
            Segnaposto("Quota", "la quota pagata", "Quota Campo estivo", True),
            Segnaposto("Motivo", "perché", "Avviso dato per tempo"),
            _link("la pagina delle quote"),
        ),
    ),
    TipoEmail(
        "credito_usato",
        "Credito usato per una quota",
        "Alla famiglia, quando il suo credito paga una quota, con la ricevuta in allegato.",
        "Il tuo credito ha pagato una quota",
        "<p>Ciao,</p><p>[Importo] del tuo credito sono stati usati per:<br>[Quote]</p><p>Del "
        "credito restano [Resta]. In allegato la ricevuta n. [Numero]: non è un nuovo "
        "versamento.</p>",
        (
            Segnaposto("Importo", "quanto è stato usato", "35,00 €", True),
            Segnaposto(
                "Quote", "le quote pagate, una per riga", "- Giulia: Quota di gruppo, 35,00 €", True
            ),
            Segnaposto("Resta", "quanto resta del credito", "15,00 €", True),
            Segnaposto("Numero", "il numero della ricevuta", "2026-27/015"),
        ),
    ),
    TipoEmail(
        "credito_rimborsato",
        "Credito rimborsato",
        "Alla famiglia, quando il gruppo rende in denaro un credito o una sua parte.",
        "Credito rimborsato",
        "<p>Ciao,</p><p>il gruppo ti restituisce [Importo] del credito di [Nome]. Motivo: "
        "[Motivo].</p>",
        (
            Segnaposto("Importo", "l'importo reso", "20,00 €", True),
            NOME,
            Segnaposto("Motivo", "perché", "Ha lasciato il gruppo"),
        ),
    ),
    TipoEmail(
        "credito_da_rimborsare",
        "Credito da rimborsare a chi ha lasciato il gruppo",
        "Al tesoriere di gruppo e ai capigruppo, quando chi ha un credito lascia il gruppo e "
        "nessun altro della famiglia ne fa parte.",
        "Crediti da rimborsare",
        "<p>Ciao,</p><p>queste persone hanno lasciato il gruppo e hanno ancora un credito da "
        "rimborsare:<br>[Elenco]</p><p>Li trovi nella pagina Prima nota:<br>[Link]</p>",
        (
            _elenco("i crediti, uno per riga", "- Giulia Rossi: 50,00 €"),
            _link("la pagina Prima nota"),
        ),
    ),
    TipoEmail(
        "promemoria_quote",
        "Quote in scadenza",
        "Alle famiglie, una settimana prima della scadenza delle quote non pagate.",
        "Quote in scadenza",
        "<p>Ciao,</p><p>ti ricordiamo le quote in scadenza:<br>[Elenco]</p><p>I dettagli e "
        "come pagare nell'app:<br>[Link]</p>",
        (
            _elenco(
                "le quote, una per riga",
                "- Giulia: Quota di gruppo, 35,00 € entro il 15/11/2026",
            ),
            _link("la pagina delle quote"),
        ),
        facoltativa=True,
    ),
    TipoEmail(
        "pagamento_non_confermato",
        "Pagamento non confermato",
        "A chi ha segnalato un pagamento con PayPal o con bonifico, quando un capo non lo "
        "trova o non lo conferma.",
        "[Nome sito]: pagamento non confermato",
        "<p>Ciao,</p><p>il pagamento di [Importo] che hai segnalato il [Data] non è stato "
        "confermato:<br>[Motivo]</p><p>Le quote restano da pagare; trovi tutto qui:<br>[Link]"
        "</p><p>Per chiarimenti rivolgiti ai capi.</p>",
        (
            Segnaposto("Importo", "l'importo segnalato", "37,00 €", True),
            Segnaposto("Data", "il giorno del pagamento", "31/10/2026"),
            MOTIVO,
            _link("la pagina delle quote"),
        ),
    ),
    TipoEmail(
        "paypal_rifiutato",
        "Pagamento con PayPal non riuscito",
        "A chi ha pagato con PayPal dall'app, quando PayPal rifiuta un pagamento che era in "
        "sospeso.",
        "[Nome sito]: pagamento con PayPal non riuscito",
        "<p>Ciao,</p><p>PayPal non ha accettato il pagamento di [Importo] del [Data].</p>"
        "<p>Le quote restano da pagare; trovi tutto qui:<br>[Link]</p><p>Per chiarimenti "
        "rivolgiti ai capi.</p>",
        (
            Segnaposto("Importo", "l'importo pagato", "37,00 €", True),
            Segnaposto("Data", "il giorno del pagamento", "31/10/2026"),
            _link("la pagina delle quote"),
        ),
    ),
    TipoEmail(
        "paypal_da_controllare",
        "Pagamento con PayPal da controllare",
        "Al tesoriere di gruppo e ai capigruppo, quando un pagamento con PayPal viene "
        "contestato, o quando l'app non riesce a registrarlo o a restituirlo.",
        "[Nome sito]: pagamento con PayPal da controllare",
        "<p>Ciao,</p><p>[Cosa è successo]</p><p>Pagamento di [Importo], codice PayPal "
        "[Codice].</p><p>I pagamenti con PayPal sono nelle Impostazioni:<br>[Link]</p>",
        (
            Segnaposto(
                "Cosa è successo",
                "il motivo dell'avviso",
                "La famiglia ha aperto una contestazione su PayPal.",
                True,
            ),
            Segnaposto("Importo", "l'importo pagato", "37,00 €", True),
            Segnaposto("Codice", "il codice della transazione su PayPal", "3C679366HH908993F"),
            _link("le impostazioni dei pagamenti"),
        ),
    ),
    # --- Cash book (always sent, DEC-379) --------------------------------------------------
    TipoEmail(
        "spesa_da_rimborsare",
        "Spesa da rimborsare",
        "A chi deve rimborsare la spesa di un capo, quando viene registrata.",
        "[Nome sito]: spesa da rimborsare",
        "<p>Ciao,</p><p>[Capo] ha registrato una spesa da rimborsare: [Descrizione], "
        "[Importo].</p><p>La trovi qui:<br>[Link]</p>",
        (
            Segnaposto("Capo", "chi ha pagato la spesa", "Giulia Rossi"),
            Segnaposto("Descrizione", "per che cosa", "Corde per il campo"),
            Segnaposto("Importo", "l'importo della spesa", "12,50 €", True),
            _link("la pagina delle spese da rimborsare"),
        ),
    ),
    TipoEmail(
        "pagamento_fuori_prima_nota",
        "Pagamento fuori dalla prima nota",
        "A chi tiene la cassa del gruppo, quando un pagamento di quote non ha la cassa adatta "
        "(per esempio PayPal senza la sua cassa) e resta fuori dalla prima nota.",
        "[Nome sito]: un pagamento non è in prima nota",
        "<p>Ciao,</p><p>il pagamento di quote [Ricevuta] ([Importo], [Modo]) è registrato, ma non "
        "c'è una cassa adatta: non è in prima nota. Crea la cassa o scegline una e riportalo "
        "dalla scheda «Casse» della prima nota:<br>[Link]</p>",
        (
            Segnaposto("Ricevuta", "il numero della ricevuta", "n. 12/2027"),
            Segnaposto("Importo", "l'importo pagato", "45,00 €", True),
            Segnaposto("Modo", "come è stato pagato", "PayPal"),
            _link("la prima nota"),
        ),
    ),
    # --- ScoutShop orders (DEC-487) ---------------------------------------------------------
    TipoEmail(
        "scoutshop_nuova",
        "Nuova richiesta allo ScoutShop",
        "Allo staff dell'unità, quando una famiglia chiede un'uniforme o un distintivo.",
        "[Nome sito]: nuova richiesta allo ScoutShop",
        "<p>Ciao,</p><p>c'è una nuova richiesta per [Persona]: [Articolo], [Importo]. "
        "Confermala o annullala qui:<br>[Link]</p>",
        (
            PERSONA,
            Segnaposto("Articolo", "articolo, taglia e quantità", "Camicia XS", True),
            Segnaposto("Importo", "il prezzo", "25,90 €"),
            _link("la pagina degli ordini"),
        ),
    ),
    TipoEmail(
        "scoutshop_da_confermare",
        "Richiesta allo ScoutShop da confermare",
        "Allo staff dell'unità, una volta, se una richiesta aspetta da più di una settimana.",
        "[Nome sito]: richiesta allo ScoutShop da confermare",
        "<p>Ciao,</p><p>la richiesta per [Persona] ([Articolo]) aspetta da più di una "
        "settimana. Confermala o annullala qui:<br>[Link]</p>",
        (
            PERSONA,
            Segnaposto("Articolo", "articolo, taglia e quantità", "Camicia XS", True),
            _link("la pagina degli ordini"),
        ),
    ),
    TipoEmail(
        "scoutshop_confermata",
        "Richiesta allo ScoutShop confermata",
        "Alla famiglia, quando lo staff conferma le richieste: una sola email con tutti gli "
        "articoli confermati insieme, anche di più figli.",
        "[Nome sito]: richiesta confermata",
        "<p>Ciao,</p><p>lo staff ha confermato per [Persona]: [Articolo]. Totale [Importo], "
        "da pagare: [Scadenza].</p><p>Se allo ScoutShop un articolo è esaurito, "
        "potrai annullare la richiesta (con il rimborso, se l'hai già pagata) o aspettare che "
        "torni disponibile; se nel frattempo il prezzo cambia, lo staff può chiederti di "
        "integrare.</p><p>La trovi qui:<br>[Link]</p>",
        (
            PERSONA,
            Segnaposto(
                "Articolo",
                "gli articoli confermati, con taglia e quantità, separati da punto e virgola",
                "Camicia XS; Fazzolettone",
                True,
            ),
            Segnaposto("Importo", "il totale", "33,40 €", True),
            Segnaposto("Scadenza", "entro quando pagare, o alla consegna", "30/12/2026"),
            _link("la pagina degli ordini"),
        ),
    ),
    TipoEmail(
        "scoutshop_pronta",
        "Articoli dello ScoutShop pronti",
        "Alla famiglia, quando gli articoli sono pronti per il ritiro: una sola email con tutti "
        "quelli segnati insieme, anche di più figli.",
        "[Nome sito]: pronto per il ritiro",
        "<p>Ciao,</p><p>è pronto per il ritiro dallo staff, per [Persona]: [Articolo].</p>"
        "<p>[Link]</p>",
        (
            PERSONA,
            Segnaposto(
                "Articolo",
                "gli articoli pronti, con taglia e quantità, separati da punto e virgola",
                "Camicia XS; Fazzolettone",
                True,
            ),
            _link("la pagina degli ordini"),
        ),
    ),
    TipoEmail(
        "scoutshop_consegnata",
        "Articoli dello ScoutShop consegnati",
        "Alla famiglia, quando lo staff segna gli articoli consegnati: una sola email con tutti "
        "quelli segnati insieme, anche di più figli, e quanto resta da pagare.",
        "[Nome sito]: articoli consegnati",
        "<p>Ciao,</p><p>lo staff ha segnato come consegnato, per [Persona]: [Articolo].</p>"
        "<p>[Da pagare]</p><p>Se qualcosa non torna, dillo allo staff.</p><p>[Link]</p>",
        (
            PERSONA,
            Segnaposto(
                "Articolo",
                "gli articoli consegnati, con taglia e quantità, separati da punto e virgola",
                "Camicia XS; Fazzolettone",
                True,
            ),
            Segnaposto(
                "Da pagare",
                "quanto resta da pagare delle quote di questi articoli",
                "Resta da pagare 33,40 €: lo trovi in «Le mie quote».",
                True,
            ),
            _link("la pagina degli ordini"),
        ),
    ),
    TipoEmail(
        "scoutshop_cambiata",
        "Richiesta allo ScoutShop annullata o cambiata",
        "Alla famiglia, quando lo staff annulla la richiesta o ne cambia il prezzo.",
        "[Nome sito]: richiesta cambiata",
        "<p>Ciao,</p><p>la richiesta per [Persona] ([Articolo]) [Cosa].</p><p>[Link]</p>",
        (
            PERSONA,
            Segnaposto("Articolo", "articolo, taglia e quantità", "Camicia XS", True),
            Segnaposto("Cosa", "cosa è cambiato e perché", "è stata annullata: esaurita", True),
            _link("la pagina degli ordini"),
        ),
    ),
    # Items missing at the shop (DEC-502).
    TipoEmail(
        "scoutshop_mancante",
        "Articolo esaurito allo ScoutShop",
        "Alla famiglia, quando lo staff segna che allo ScoutShop l'articolo manca.",
        "[Nome sito]: articolo esaurito allo ScoutShop",
        "<p>Ciao,</p><p>allo ScoutShop [Articolo] per [Persona] è esaurito. Puoi annullare la "
        "richiesta (con il rimborso, se l'hai già pagata) o aspettare che torni disponibile: "
        "scegli qui, oppure dillo allo staff.<br>[Link]</p>",
        (
            PERSONA,
            Segnaposto("Articolo", "articolo, taglia e quantità", "Camicia XS", True),
            _link("la pagina delle richieste"),
        ),
    ),
    TipoEmail(
        "scoutshop_scelta",
        "La famiglia ha scelto per un articolo esaurito",
        "Allo staff dell'unità, quando la famiglia sceglie se aspettare o annullare un articolo "
        "esaurito allo ScoutShop.",
        "[Nome sito]: articolo esaurito, la famiglia ha scelto",
        "<p>Ciao,</p><p>per [Persona] ([Articolo]) la famiglia [Cosa].</p><p>[Link]</p>",
        (
            PERSONA,
            Segnaposto("Articolo", "articolo, taglia e quantità", "Camicia XS", True),
            Segnaposto("Cosa", "cosa ha scelto", "aspetta che l'articolo torni disponibile", True),
            _link("la pagina degli ordini"),
        ),
    ),
    TipoEmail(
        "scoutshop_mancante_attesa",
        "Articolo ancora esaurito dopo un mese",
        "Alla famiglia e allo staff, una volta, se l'articolo manca allo ScoutShop da 30 giorni.",
        "[Nome sito]: articolo ancora esaurito",
        "<p>Ciao,</p><p>[Articolo] per [Persona] manca allo ScoutShop da un mese. Vuoi "
        "continuare ad aspettare o annullare la richiesta?<br>[Link]</p>",
        (
            PERSONA,
            Segnaposto("Articolo", "articolo, taglia e quantità", "Camicia XS", True),
            _link("la pagina delle richieste"),
        ),
    ),
    # The nightly catalog reading (DEC-501).
    TipoEmail(
        "scoutshop_catalogo",
        "Catalogo dello ScoutShop aggiornato",
        "Ai capigruppo, dopo la lettura notturna del sito, solo se ci sono articoli nuovi, "
        "tolti o corretti a mano e cambiati sul sito, e non ancora segnati come visti.",
        "[Nome sito]: catalogo dello ScoutShop aggiornato",
        "<p>Ciao,</p><p>stanotte l'app ha letto il catalogo dal sito dello ScoutShop e ha "
        "aggiornato prezzi e disponibilità. Da guardare:</p><p>[Cambiamenti]</p>"
        "<p>Il catalogo è qui:<br>[Link]</p>",
        (
            Segnaposto(
                "Cambiamenti",
                "gli articoli nuovi, tolti o corretti a mano",
                "Articoli nuovi, da aggiungere dall'anteprima del catalogo: Fazzolettone.",
                True,
            ),
            _link("il catalogo"),
        ),
    ),
    TipoEmail(
        "scoutshop_catalogo_fermo",
        "Catalogo dello ScoutShop non letto",
        "Ai capigruppo, una volta, se il sito dello ScoutShop non risponde da tre notti.",
        "[Nome sito]: il sito dello ScoutShop non risponde",
        "<p>Ciao,</p><p>da [Notti] notti l'app non riesce a leggere il catalogo dal sito dello "
        "ScoutShop: prezzi e disponibilità restano quelli dell'ultima lettura. L'app riprova "
        "ogni notte; puoi anche provare con «Aggiorna dal sito»:<br>[Link]</p>",
        (
            Segnaposto("Notti", "da quante notti", "3"),
            _link("il catalogo"),
        ),
    ),
    # --- Patrols ----------------------------------------------------------------------------
    TipoEmail(
        "animale_squadriglia",
        "Animale scelto dal capo squadriglia",
        "Allo staff del reparto, quando il capo squadriglia sceglie l'animale di una squadriglia "
        "nuova.",
        "[Nome sito]: la squadriglia [Squadriglia]",
        "<p>Ciao,</p><p>il capo squadriglia ha scelto l'animale di una squadriglia nuova di "
        "[Unità]: ora si chiama [Squadriglia].</p><p>Se c'è un errore, lo staff può correggerlo "
        "fino al [Fino al]:<br>[Link]</p>",
        (
            Segnaposto("Squadriglia", "il nuovo nome della squadriglia", "Pantere", True),
            UNITA,
            Segnaposto("Fino al", "l'ultimo giorno per correggere", "14/12/2026"),
            _link("la pagina dell'unità"),
        ),
        facoltativa=True,
    ),
    # --- Notice board ----------------------------------------------------------------------
    TipoEmail(
        "avviso_bacheca",
        "Avviso della bacheca",
        "A chi legge un avviso, quando chi lo pubblica sceglie di avvisare.",
        "[Titolo]",
        "<p>Ciao,</p><p>[Titolo]</p><p>[Testo]</p><p>Nella bacheca dell'app:<br>[Link]</p>",
        (
            Segnaposto("Titolo", "il titolo dell'avviso", "Riunione dei genitori", True),
            Segnaposto(
                "Testo",
                "il testo dell'avviso, con le sue immagini e il link al video",
                "Venerdì alle 20:30 in sede.",
                True,
                html=True,
            ),
            _link("la bacheca"),
        ),
        facoltativa=True,
    ),
    TipoEmail(
        "avviso_non_uscito",
        "Avviso pianificato non uscito",
        "A chi ha scritto un avviso pianificato che all'ora scelta non si è potuto pubblicare.",
        "Avviso non pubblicato: [Titolo]",
        "<p>Ciao,</p><p>l'avviso «[Titolo]» non è uscito all'ora che avevi scelto: [Motivo]</p>"
        "<p>È rimasto come bozza nella bacheca:<br>[Link]</p>",
        (
            Segnaposto("Titolo", "il titolo dell'avviso", "Riunione dei genitori", True),
            Segnaposto(
                "Motivo",
                "perché non è uscito",
                "non puoi più pubblicare avvisi per questa unità o per questi lettori.",
                True,
            ),
            _link("la bacheca"),
        ),
    ),
    TipoEmail(
        "documento_nuovo",
        "Nuovo documento",
        "A chi può leggere un documento, quando chi lo carica sceglie di avvisare.",
        "Nuovo documento: [Titolo]",
        "<p>Ciao,</p><p>c'è un documento nuovo o aggiornato: <strong>[Titolo]</strong>.</p>"
        "<p>[Descrizione]</p><p>Lo trovi nell'app, in Download:<br>[Link]</p>",
        (
            Segnaposto("Titolo", "il titolo del documento", "Regolamento del campo", True),
            Segnaposto("Descrizione", "la breve descrizione", "Le regole per il campo estivo."),
            _link("la pagina Download"),
        ),
        facoltativa=True,
    ),
    TipoEmail(
        "documento_in_scadenza",
        "Documento in scadenza",
        "A chi ha caricato un documento (o ai capigruppo), una settimana prima che si cancelli. "
        "Arriva sempre.",
        "Documento in scadenza: [Titolo]",
        "<p>Ciao,</p><p>il documento <strong>[Titolo]</strong> si vede fino al [Scadenza]: dopo "
        "si cancella anche dal server. Se serve ancora, cambia la scadenza da Download:<br>"
        "[Link]</p>",
        (
            Segnaposto("Titolo", "il titolo del documento", "Regolamento del campo", True),
            Segnaposto("Scadenza", "l'ultimo giorno", "30/09/2027", True),
            _link("la pagina Download"),
        ),
    ),
    # --- Events on BuonaCaccia (always sent, DEC-168) --------------------------------------
    TipoEmail(
        "buonacaccia_iscrizione",
        "Iscrizione a un evento BuonaCaccia",
        "Alla famiglia, quando lo staff registra l'esito dell'iscrizione su BuonaCaccia.",
        "Iscrizione a [Evento]",
        "<p>Ciao,</p><p>[Nome] è iscritto su BuonaCaccia all'evento [Evento] ([Data]): "
        "[Stato].</p><p>[Cosa serve]</p><p>I dettagli nell'app:<br>[Link]</p>",
        (
            NOME,
            EVENTO,
            Segnaposto("Data", "il giorno di inizio", "14/11/2026"),
            Segnaposto("Stato", "l'esito: ammesso, in lista d'attesa…", "ammesso", True),
            Segnaposto(
                "Cosa serve",
                "quello che serve dalla famiglia, se serve qualcosa",
                "Ci serve:\n- le risposte alla scheda dell'evento, nell'app",
            ),
            _link("la pagina dell'evento"),
        ),
    ),
    TipoEmail(
        "liberatoria_da_firmare",
        "Liberatoria da firmare",
        "Alla famiglia, quando la liberatoria di un evento BuonaCaccia è nell'app.",
        "Liberatoria per [Evento]",
        "<p>Ciao,</p><p>nell'app c'è la liberatoria di [Nome] per [Evento]: scaricala, "
        "completala, firmala e caricala di nuovo nell'app entro il [Scadenza].</p><p>[Link]"
        "</p>",
        (NOME, EVENTO, _scadenza("entro quando caricarla"), _link("la pagina dell'evento")),
    ),
    TipoEmail(
        "liberatoria_rigettata",
        "Liberatoria da rifare",
        "Alla famiglia, quando la segreteria rigetta una liberatoria.",
        "Liberatoria da rifare: [Evento]",
        "<p>Ciao,</p><p>la segreteria ha rigettato la liberatoria di [Nome] per [Evento]: "
        "[Motivo]</p><p>Serve una liberatoria nuova: [Link]</p>",
        (NOME, EVENTO, MOTIVO, _link("la pagina dell'evento")),
    ),
    TipoEmail(
        "promemoria_liberatoria",
        "Promemoria della liberatoria",
        "Alla famiglia, due giorni prima e il giorno della scadenza, se manca ancora qualcosa.",
        "Promemoria: liberatoria per un evento",
        "<p>Ciao,</p><p>[Elenco]</p>",
        (
            _elenco(
                "per ogni iscrizione, cosa serve e il link",
                "Per Giulia (Campetto, https://qdc.esempio.it/eventi/5) ci serve:\n"
                "- la liberatoria firmata dai genitori",
            ),
        ),
    ),
    TipoEmail(
        "buonacaccia_scadenze",
        "Scadenze su BuonaCaccia",
        "Allo staff, due giorni prima e il giorno delle scadenze delle iscrizioni.",
        "Scadenze su BuonaCaccia",
        "<p>Ciao,</p><p>scadenze vicine delle iscrizioni su BuonaCaccia:<br>[Elenco]</p>"
        "<p>Nell'app: [Link]</p>",
        (
            _elenco(
                "le scadenze, una per riga",
                "- Rossi Giulia, Campetto: entro il 15/11/2026 su BuonaCaccia resta da "
                "pagare la quota",
            ),
            _link("la pagina degli eventi su BuonaCaccia"),
        ),
    ),
    TipoEmail(
        "buonacaccia_iscrizioni",
        "Iscrizioni su BuonaCaccia",
        "Il giorno in cui si aprono le iscrizioni a un evento su BuonaCaccia, due giorni "
        "prima e il giorno in cui si chiudono: allo staff per i ragazzi/e che possono "
        "iscriversi, direttamente ai capi e ai soci maggiorenni.",
        "Iscrizioni su BuonaCaccia",
        "<p>Ciao,</p><p>iscrizioni su BuonaCaccia da non perdere:<br>[Elenco]</p>"
        "<p>Nell'app: [Link]</p>",
        (
            _elenco(
                "gli eventi, uno per riga, con chi può iscriversi e il link",
                "- Campo di specialità (dal 10/01/2027): le iscrizioni su BuonaCaccia si "
                "aprono oggi alle 09:00. Possono iscriversi: Rossi Giulia. "
                "https://qdc.esempio.it/eventi/5",
            ),
            _link("la pagina degli eventi su BuonaCaccia"),
        ),
    ),
    TipoEmail(
        "buonacaccia_da_iscrivere",
        "Da iscrivere su BuonaCaccia",
        "Il giorno in cui si aprono le iscrizioni a un evento su BuonaCaccia, due giorni "
        "prima e il giorno in cui si chiudono, se nell'app c'è qualcuno da iscrivere: ai capi "
        "scelti per l'evento, ai capi unità indicati, ai capi e ai soci maggiorenni da "
        "iscrivere.",
        "Da iscrivere su BuonaCaccia",
        "<p>Ciao,</p><p>persone da iscrivere su BuonaCaccia:<br>[Elenco]</p>"
        "<p>Nell'app: [Link]</p>",
        (
            _elenco(
                "gli eventi, uno per riga, con chi è da iscrivere e il link",
                "- Campo di specialità (dal 10/01/2027): le iscrizioni su BuonaCaccia si "
                "aprono oggi alle 09:00. Da iscrivere: Rossi Giulia. "
                "https://qdc.esempio.it/eventi/5",
            ),
            _link("la pagina con chi è da iscrivere, o quella degli eventi su BuonaCaccia"),
        ),
    ),
    # --- At 18 (DEC-26) --------------------------------------------------------------------
    TipoEmail(
        "maggiore_eta_mese_prima",
        "Tra un mese compi 18 anni",
        "Al socio, un mese prima dei 18 anni.",
        "Tra un mese compi 18 anni",
        "<p>Ciao [Nome],</p><p>[Quando] compi 18 anni. Da quel giorno decidi tu cosa "
        "possono vedere i tuoi genitori nel [Nome sito]: contatti, farmaci e allergie, la "
        "tua scheda.<br>Se non scegli, continuano a vedere tutto fino al [Fino al] e poi solo "
        "le tue quote; se prendi la Partenza o entri in Comunità capi, solo le quote da quel "
        "giorno. Puoi scegliere, e cambiare idea, quando vuoi.</p><p>Scegli qui "
        "(serve il tuo account; se non l'hai, chiedilo ai tuoi capi):<br>[Link]</p>",
        (
            NOME,
            Segnaposto("Quando", "il giorno del compleanno", "il 30/11/2026", True),
            FINO_AL,
            _link("la pagina dove scegliere"),
        ),
        facoltativa=True,
    ),
    TipoEmail(
        "maggiore_eta",
        "Compi 18 anni",
        "Al socio, il giorno dei 18 anni.",
        "Compi 18 anni: cosa vedono i tuoi genitori",
        "<p>Ciao [Nome],</p><p>[Quando] compi 18 anni. Da quel giorno decidi tu cosa "
        "possono vedere i tuoi genitori nel [Nome sito]: contatti, farmaci e allergie, la "
        "tua scheda.<br>Se non scegli, continuano a vedere tutto fino al [Fino al] e poi solo "
        "le tue quote; se prendi la Partenza o entri in Comunità capi, solo le quote da quel "
        "giorno. Puoi scegliere, e cambiare idea, quando vuoi.</p><p>Scegli qui "
        "(serve il tuo account; se non l'hai, chiedilo ai tuoi capi):<br>[Link]</p>",
        (
            NOME,
            Segnaposto("Quando", "il giorno del compleanno", "oggi", True),
            FINO_AL,
            _link("la pagina dove scegliere"),
        ),
        facoltativa=True,
    ),
    TipoEmail(
        "maggiore_eta_genitori",
        "Un figlio compie 18 anni",
        "Ai genitori, un mese prima e il giorno dei 18 anni del figlio.",
        "[Nome] compie 18 anni",
        "<p>Gentile genitore,</p><p>[Quando] [Nome] compie 18 anni. Da quel giorno sarà "
        "[Nome] a decidere cosa resta visibile a voi nel [Nome sito]. Se non sceglie, "
        "continuate a vedere tutto come ora fino al [Fino al] e poi solo le quote; se prende "
        "la Partenza o entra in Comunità capi, solo le quote da quel giorno.</p>",
        (
            NOME,
            Segnaposto("Quando", "il giorno del compleanno", "il 30/11/2026", True),
            FINO_AL,
        ),
        facoltativa=True,
    ),
    # --- Summaries for the capigruppo --------------------------------------------------------
    TipoEmail(
        "correzioni_da_inoltrare",
        "Correzioni da inoltrare",
        "Ai capigruppo, ogni giorno, quando ci sono correzioni nuove ai dati di BuonaStrada.",
        "Correzioni da inoltrare alla segreteria",
        "<p>Ciao,</p><p>nel [Nome sito] ci sono [Nuove] nuove correzioni ai dati di "
        "BuonaStrada ([Da inoltrare] in tutto da inoltrare alla segreteria).</p><p>Le trovi "
        "qui:<br>[Link]</p><p>Dopo averle inoltrate, segnalale come inoltrate nell'app.</p>",
        (
            Segnaposto("Nuove", "quante sono le correzioni nuove", "2", True),
            Segnaposto("Da inoltrare", "quante sono in tutto da inoltrare", "3"),
            _link("la pagina delle correzioni"),
        ),
        facoltativa=True,
    ),
    TipoEmail(
        "convocazione_riunione",
        "Convocazione di una riunione",
        "Agli invitati, quando chi gestisce la riunione invia la convocazione, con i documenti "
        "allegati. Arriva sempre.",
        "Convocazione: [Evento]",
        "<p>Ciao,</p><p>sei convocato alla riunione <strong>[Evento]</strong>: [Quando].</p>"
        "<p>[Ordine del giorno]</p><p>[Documenti]</p><p>I dettagli nell'app:<br>[Link]</p>",
        (
            EVENTO,
            Segnaposto("Quando", "data, orari e luogo", "07/11/2026, dalle 18:00 alle 19:30", True),
            Segnaposto(
                "Ordine del giorno",
                "i punti dell'ordine del giorno, quando ci sono",
                "Ordine del giorno:\n1. Programma dell'anno\n2. Varie ed eventuali",
                True,
            ),
            Segnaposto(
                "Documenti",
                "i documenti della convocazione: allegati o da aprire nell'app",
                "In allegato: programma.pdf",
            ),
            _link("la pagina della riunione"),
        ),
    ),
    TipoEmail(
        "documento_riunione",
        "Nuovo documento di una riunione",
        "Agli invitati, quando si aggiunge un documento a una riunione già convocata. "
        "Arriva sempre.",
        "Nuovo documento: [Evento]",
        "<p>Ciao,</p><p>per la riunione <strong>[Evento]</strong> ([Quando]) c'è un nuovo "
        "documento.</p><p>[Documenti]</p><p>I dettagli nell'app:<br>[Link]</p>",
        (
            EVENTO,
            Segnaposto("Quando", "data e orari", "07/11/2026, dalle 18:00 alle 19:30"),
            Segnaposto(
                "Documenti",
                "il documento: allegato o da aprire nell'app",
                "In allegato: programma.pdf",
                True,
            ),
            _link("la pagina della riunione"),
        ),
    ),
    TipoEmail(
        "promemoria_verbale",
        "Verbale da scrivere",
        "A chi deve scrivere il verbale di una riunione e a chi può indicarlo: 7 giorni dopo la "
        "riunione, finché non è definitivo o si indica che non c'è. Arriva sempre.",
        "Verbale da scrivere: [Riunione] del [Data]",
        "<p>Ciao,</p><p>il verbale della riunione <strong>[Riunione]</strong> del [Data] non è "
        "ancora definitivo.</p><p>Lo trovi qui:<br>[Link]</p><p>[Nota]</p>",
        (
            Segnaposto("Riunione", "il titolo della riunione", "Comunità capi", True),
            Segnaposto("Data", "il giorno della riunione", "07/11/2026", True),
            Segnaposto(
                "Nota",
                "come fermare i promemoria, se per quella riunione si può",
                "Se per questa riunione il verbale non c'è, puoi indicarlo nella stessa pagina.",
            ),
            _link("la pagina della riunione"),
        ),
    ),
    TipoEmail(
        "promemoria_fine_anno",
        "Fine anno e archivio",
        "Ai capigruppo: l'anno da chiudere e chi è da archiviare.",
        "Fine anno e archivio nel [Nome sito]",
        "<p>Ciao,</p><p>[Elenco]</p><p>Trovi tutto qui:<br>[Link]</p>",
        (
            _elenco(
                "cosa c'è da fare, una cosa per riga",
                "- l'anno associativo 2025/26 è finito ma è ancora aperto: chiudilo quando "
                "rendiconto e verifiche sono fatti.",
            ),
            _link("la pagina del gruppo"),
        ),
        facoltativa=True,
    ),
    # --- Babbo Natale segreto (DEC-422): hidden while the feature is off (DEC-421) ------
    TipoEmail(
        "babbo_natale_account",
        "Babbo Natale segreto (con account)",
        "A chi partecipa a uno scambio di regali e ha un account, quando viene estratto a chi "
        "fa il regalo, insieme alla notifica. Arriva sempre.",
        "Babbo Natale segreto: [Scambio]",
        "<p>Ciao [Nome],</p><p>partecipi allo scambio di regali <strong>[Scambio]</strong>. "
        "Farai il regalo a:</p><p><strong>[A chi]</strong></p><p>Consegna: [Consegna].</p>"
        "<p>Non dirlo a nessuno: chi riceve il regalo scoprirà chi è stato solo alla "
        "consegna.</p><p>Lo trovi anche nell'app:<br>[Link]</p>",
        (
            NOME,
            Segnaposto("Scambio", "il nome dello scambio", "Natale in reparto", True),
            Segnaposto("A chi", "nome e cognome di chi riceve il regalo", "Marco Bianchi", True),
            Segnaposto("Consegna", "giorno e luogo della consegna", "20/12/2026, in sede", True),
            _link("la pagina dell'app"),
        ),
    ),
    TipoEmail(
        "babbo_natale_partecipante",
        "Babbo Natale segreto",
        "A chi partecipa a uno scambio di regali e non ha ancora un account, quando viene "
        "estratto a chi fa il regalo. Arriva sempre.",
        "Babbo Natale segreto: [Scambio]",
        "<p>Ciao [Nome],</p><p>partecipi allo scambio di regali <strong>[Scambio]</strong>. "
        "Farai il regalo a:</p><p><strong>[A chi]</strong></p><p>Consegna: [Consegna].</p>"
        "<p>Non dirlo a nessuno: chi riceve il regalo scoprirà chi è stato solo alla "
        "consegna.</p><p>Ti consigliamo di attivare il tuo account del [Nome sito]: lo "
        "vedrai anche nell'app e riceverai le notifiche.<br>[Link]</p>",
        (
            NOME,
            Segnaposto("Scambio", "il nome dello scambio", "Natale in reparto", True),
            Segnaposto("A chi", "nome e cognome di chi riceve il regalo", "Marco Bianchi", True),
            Segnaposto("Consegna", "giorno e luogo della consegna", "20/12/2026, in sede", True),
            _link("il link per attivare l'account, o l'indirizzo dell'app"),
        ),
    ),
    TipoEmail(
        "babbo_natale_genitori",
        "Babbo Natale segreto (genitori)",
        "Ai genitori di un ragazzo/a che partecipa a uno scambio di regali senza un account e "
        "un'email sua, quando viene estratto a chi fa il regalo. Arriva sempre.",
        "Babbo Natale segreto: [Scambio]",
        "<p>Ciao [Nome],</p><p>[Ragazzo] partecipa allo scambio di regali "
        "<strong>[Scambio]</strong> e farà il regalo a:</p><p><strong>[A chi]</strong></p>"
        "<p>Consegna: [Consegna].</p><p>Non dirlo a nessuno: chi riceve il regalo scoprirà "
        "chi è stato solo alla consegna.</p><p>Lo trovi anche nell'app:<br>[Link]</p>",
        (
            NOME,
            RAGAZZO,
            Segnaposto("Scambio", "il nome dello scambio", "Natale in reparto", True),
            Segnaposto("A chi", "nome e cognome di chi riceve il regalo", "Marco Bianchi", True),
            Segnaposto("Consegna", "giorno e luogo della consegna", "20/12/2026, in sede", True),
            _link("la pagina dell'app"),
        ),
    ),
]

TIPI: dict[str, TipoEmail] = {t.chiave: t for t in _TIPI}

# The groups of the templates page, in order (DEC-423): every type is in exactly one.
GRUPPI: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "Account e accesso",
        (
            "codice_accesso",
            "invito",
            "account_modificato",
            "azione_amministratore",
            "impostazioni_cambiate",
            "attivazione_account",
            "account_figlio",
            "password_figlio",
            "reimposta_password",
            "verifica_email_registrazione",
            "verifica_email",
            "conferma_mailing_list",
            "account_esistente",
            "avviso_account",
        ),
    ),
    (
        "Iscrizioni dall'app",
        (
            "nuova_richiesta_iscrizione",
            "iscrizione_accolta",
            "iscrizione_rifiutata",
            "iscrizione_da_decidere",
            "iscrizione_da_completare",
            "iscrizione_sospesa",
        ),
    ),
    (
        "Lista d'attesa",
        (
            "attesa_conferma",
            "attesa_link",
            "attesa_interesse",
            "attesa_uscita",
            "attesa_iscrizione",
        ),
    ),
    (
        "Eventi e riunioni",
        (
            "evento_nuovo",
            "evento_modificato",
            "riunione_nuova",
            "riunione_spostata",
            "riunione_annullata",
            "evento_annullato",
            "convocazione_riunione",
            "documento_riunione",
            "promemoria_verbale",
        ),
    ),
    (
        "Quote e spese",
        (
            "ricevuta",
            "quota_restituita",
            "credito_nato",
            "credito_usato",
            "credito_rimborsato",
            "credito_da_rimborsare",
            "promemoria_quote",
            "pagamento_non_confermato",
            "paypal_rifiutato",
            "paypal_da_controllare",
            "spesa_da_rimborsare",
            "pagamento_fuori_prima_nota",
        ),
    ),
    (
        "Ordini ScoutShop",
        (
            "scoutshop_nuova",
            "scoutshop_da_confermare",
            "scoutshop_confermata",
            "scoutshop_pronta",
            "scoutshop_consegnata",
            "scoutshop_cambiata",
            "scoutshop_catalogo",
            "scoutshop_catalogo_fermo",
            "scoutshop_mancante",
            "scoutshop_scelta",
            "scoutshop_mancante_attesa",
        ),
    ),
    (
        "Bacheca e documenti",
        ("avviso_bacheca", "avviso_non_uscito", "documento_nuovo", "documento_in_scadenza"),
    ),
    (
        "BuonaCaccia",
        (
            "buonacaccia_iscrizione",
            "liberatoria_da_firmare",
            "liberatoria_rigettata",
            "promemoria_liberatoria",
            "buonacaccia_scadenze",
            "buonacaccia_iscrizioni",
            "buonacaccia_da_iscrivere",
        ),
    ),
    ("Maggiore età", ("maggiore_eta_mese_prima", "maggiore_eta", "maggiore_eta_genitori")),
    ("Squadriglie", ("animale_squadriglia",)),
    ("Riepiloghi per i capigruppo", ("correzioni_da_inoltrare", "promemoria_fine_anno")),
    ("Privacy dei soci", ("privacy_da_compilare", "privacy_in_scadenza", "privacy_rifiutata")),
    ("Scheda medica", ("documento_sanitario_rifiutato",)),
    ("Amministrazione tecnica", ("aggiornamento_server",)),
    (
        "Babbo Natale segreto",
        ("babbo_natale_account", "babbo_natale_partecipante", "babbo_natale_genitori"),
    ),
)
GRUPPO_DI: dict[str, str] = {c: nome for nome, chiavi in GRUPPI for c in chiavi}
