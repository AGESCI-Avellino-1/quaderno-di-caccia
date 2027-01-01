"""How long each datum stays, why, and who takes it away (DEC-584): the group's retention
table, in one place. `manage.py applica_conservazione` counts what is past its term, and
removes it only with `--applica`.

Every model of the app is either in a rule or in `ESENTI` (tests/test_conservazione.py): a
new one with personal data must say here how long it lasts.

The terms marked `APPROVATA` were approved by the maintainer on 30/12/2026. On a server already
in use the first run with `--applica` comes only after reading the count.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from auditlog.context import disable_auditlog
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from . import storico

APPROVATA = "approvata il 30/12/2026"
IN_VIGORE = "già in vigore"

GIORNO = timedelta(days=1)
MESE = 30 * GIORNO
ANNO = 365 * GIORNO

# The history of what is in the group's accounts lasts as the accounts do.
APP_CONTABILI = ("quote", "cassa", "banca")


@dataclass(frozen=True)
class Regola:
    chiave: str
    # What it is, for how long, who takes it away and why: Italian, for the table.
    dato: str
    quanto: str
    chi: str
    perche: str
    modelli: tuple[str, ...]
    stato: str = IN_VIGORE
    # What is past its term, and how it goes; None when something else sees to it.
    scaduti: Callable[[datetime], object] | None = None
    togli: Callable[[object], int] | None = None


COMANDO = "Pulizia automatica"


# --- What is past its term, and how it goes ---------------------------------------------------


def _elimina(righe) -> int:
    """The rows, with what the audit log says of them: otherwise the deletion itself would
    write their values there again."""
    chiavi = {str(pk) for pk in righe.values_list("pk", flat=True)}
    modello = righe.model
    with transaction.atomic(), disable_auditlog():
        storico.togli_voci({modello: chiavi}, tranne=frozenset())
        modello._base_manager.filter(pk__in=chiavi).delete()
    return len(chiavi)


def _elimina_account(righe) -> int:
    """With the entries of the addresses, passkeys and linked accounts that go with them."""
    from allauth.account.models import EmailAddress
    from allauth.mfa.models import Authenticator
    from allauth.socialaccount.models import SocialAccount

    chiavi = {str(pk) for pk in righe.values_list("pk", flat=True)}
    suoi = {
        modello: storico.chiavi(modello, "user", chiavi)
        for modello in (EmailAddress, Authenticator, SocialAccount)
    }
    with transaction.atomic():
        storico.togli_voci(suoi, tranne=frozenset())
        return _elimina(righe.model._base_manager.filter(pk__in=chiavi))


def _elimina_senza_storico(righe) -> int:
    """Rows that are not in the audit log themselves; one statement, they may be many."""
    quante = righe.count()
    with disable_auditlog():
        righe._raw_delete(righe.db) if not righe.model._meta.related_objects else righe.delete()
    return quante


def _togli_file(file) -> None:
    if file:
        file.storage.delete(file.name)


def _risposte_offline(adesso):
    from .models import RichiestaIdempotente

    # Past the offline window the device wipes itself, queue included: no replay can come.
    giorni = max(30, 2 * settings.QDC_OFFLINE_GIORNI)
    return RichiestaIdempotente.objects.filter(creato_il__lt=adesso - giorni * GIORNO)


def _ultima_importazione():
    """The same one `importazione.confronto` reads again (DEC-548)."""
    from apps.importazione.models import ImportazioneBuonaStrada, StatoImportazione

    return (
        ImportazioneBuonaStrada.objects.filter(stato=StatoImportazione.APPLICATA)
        .order_by("-applicata_il")
        .values_list("pk", flat=True)
        .first()
    )


def _anteprime_buonastrada(adesso):
    from apps.importazione.models import ImportazioneBuonaStrada, StatoImportazione

    return ImportazioneBuonaStrada.objects.exclude(stato=StatoImportazione.APPLICATA).filter(
        creato_il__lt=adesso - 7 * GIORNO
    )


def _elimina_anteprime(righe) -> int:
    quante = 0
    for importazione in righe:
        file = importazione.file
        importazione.delete()
        _togli_file(file)
        quante += 1
    return quante


def _export_superati(adesso):
    from apps.importazione.models import ImportazioneBuonaStrada, StatoImportazione

    return (
        ImportazioneBuonaStrada.objects.filter(
            stato=StatoImportazione.APPLICATA, applicata_il__lt=adesso - MESE
        )
        .exclude(pk=_ultima_importazione())
        .exclude(file="", riepilogo={})
    )


def _svuota_export(righe) -> int:
    quante = 0
    for importazione in righe:
        file = importazione.file
        nome, deposito = file.name, file.storage
        importazione.file, importazione.riepilogo = "", {}
        importazione.save(update_fields=["file", "riepilogo", "aggiornato_il"])
        if nome:
            deposito.delete(nome)
        quante += 1
    return quante


def _letture(adesso):
    from apps.permessi.models import AccessoDatoSensibile

    return AccessoDatoSensibile.objects.filter(creato_il__lt=adesso - 10 * ANNO)


def _storico(adesso):
    from auditlog.models import LogEntry

    return LogEntry.objects.filter(timestamp__lt=adesso - 3 * ANNO).exclude(
        content_type__app_label__in=APP_CONTABILI
    )


def _storico_contabile(adesso):
    from auditlog.models import LogEntry

    return LogEntry.objects.filter(
        timestamp__lt=adesso - 11 * ANNO, content_type__app_label__in=APP_CONTABILI
    )


def _storico_amministrazione(adesso):
    from django.contrib.admin.models import LogEntry

    return LogEntry.objects.filter(action_time__lt=adesso - 3 * ANNO)


def _sessioni(adesso):
    from django.contrib.sessions.models import Session

    return Session.objects.filter(expire_date__lt=adesso)


def _tentativi(modello: str):
    def scaduti(adesso):
        from django.apps import apps

        return apps.get_model("axes", modello).objects.filter(attempt_time__lt=adesso - 6 * MESE)

    return scaduti


def _inviti(adesso):
    """Never used, or used without the consent of a parent: that one is the proof (DEC-24)."""
    from apps.accounts.models import Invito

    return Invito.objects.filter(consenso_genitore_il__isnull=True).filter(
        Q(usato_il__isnull=True, scadenza__lt=adesso - 3 * MESE)
        | Q(usato_il__lt=adesso - ANNO, scadenza__lt=adesso)
    )


def _link_personali(adesso):
    from apps.accounts.models import LinkAttivazione

    return LinkAttivazione.objects.filter(scadenza__lt=adesso - 3 * MESE)


def _iscrizioni_rifiutate(adesso):
    from apps.iscrizioni.models import RichiestaIscrizione, StatoIscrizione

    return RichiestaIscrizione.objects.filter(
        stato=StatoIscrizione.RIFIUTATA, decisa_il__lt=adesso - ANNO
    )


def _elimina_richieste(righe) -> int:
    from apps.iscrizioni.models import AllegatoIscrizione

    quante = 0
    for richiesta in righe:
        allegati = AllegatoIscrizione.objects.filter(richiesta=richiesta)
        file = [a.file for a in allegati]
        with transaction.atomic(), disable_auditlog():
            chiavi = {str(richiesta.pk)}
            storico.togli_voci(
                {
                    type(richiesta): chiavi,
                    AllegatoIscrizione: storico.chiavi(AllegatoIscrizione, "richiesta", chiavi),
                },
                tranne=frozenset(),
            )
            richiesta.delete()
        for f in file:
            _togli_file(f)
        quante += 1
    return quante


def _dati_dei_codici(adesso):
    """Not while a request made with the code waits: the approval still reads them."""
    from apps.iscrizioni.models import CodiceIscrizione, StatoIscrizione

    return (
        CodiceIscrizione.objects.filter(scadenza__lt=(adesso - MESE).date())
        .exclude(dati_proposti={})
        .exclude(
            pk__in=CodiceIscrizione.objects.filter(
                richieste__stato=StatoIscrizione.IN_ATTESA
            ).values("pk")
        )
    )


def _email_ferme(adesso):
    from apps.impostazioni.models import EmailInCoda

    return EmailInCoda.objects.filter(inviata_il__isnull=True, creata_il__lt=adesso - MESE)


def _notifiche_ferme(adesso):
    from apps.notifiche.models import PushInCoda

    return PushInCoda.objects.filter(creato_il__lt=adesso - 7 * GIORNO)


def _dispositivi_revocati(adesso):
    """An unknown device counts as revoked (`dispositivi.api.stato_dispositivo`): a phone
    turned on again after years still wipes itself."""
    from apps.dispositivi.models import Dispositivo

    # A browser with no PIN ends with its session; its row says nothing more after that.
    return Dispositivo.objects.filter(
        Q(revocato_il__lt=adesso - ANNO) | Q(solo_online=True, ultimo_contatto__lt=adesso - ANNO)
    )


def _motivi_assenze(adesso):
    from apps.eventi.models import Partecipazione

    return Partecipazione.objects.filter(evento__fine__lt=adesso - ANNO).exclude(motivo="")


def _reperibilita(adesso):
    from apps.sanitaria.models import ReperibilitaEvento

    return ReperibilitaEvento.objects.filter(evento__fine__lt=adesso - MESE)


def _foto_buonacaccia(adesso):
    """Removed when the form is marked as filled in on BuonaCaccia
    (`buonacaccia.servizi.segna_passi`): here those from before, or never marked."""
    from apps.buonacaccia.models import IscrizioneBuonaCaccia

    return IscrizioneBuonaCaccia.objects.filter(
        Q(scheda_inviata_il__isnull=False) | Q(partecipazione__evento__fine__lt=adesso - ANNO)
    ).exclude(foto="")


def _togli_foto_buonacaccia(righe) -> int:
    from apps.buonacaccia.servizi import togli_foto

    quante = 0
    for iscrizione in righe:
        togli_foto(iscrizione)
        quante += 1
    return quante


def _link_buonacaccia(adesso):
    from apps.buonacaccia.models import IscrizioneBuonaCaccia

    return IscrizioneBuonaCaccia.objects.filter(
        partecipazione__evento__fine__lt=adesso - ANNO
    ).exclude(link_gestione="")


def _senza_legami(adesso):
    """In no unit, now or before, nobody's parent nor child, with no role, no open
    registration: typically a parent taken off by mistake or gone from BuonaStrada. A year from
    the last change, from the last login and from when the link to the child went."""
    from auditlog.models import LogEntry

    from apps.accounts.models import Invito
    from apps.anagrafica.models import Persona, RelazioneTutela
    from apps.iscrizioni.models import RichiestaIscrizione, StatoIscrizione

    limite = adesso - ANNO
    aperte = RichiestaIscrizione.objects.exclude(stato=StatoIscrizione.RIFIUTATA)
    tolte = LogEntry.objects.get_for_model(RelazioneTutela).filter(
        action=LogEntry.Action.DELETE, timestamp__gte=limite
    )
    recenti = {
        coppia[0]
        for changes in tolte.values_list("changes", flat=True)
        for campo in ("tutore", "minore")
        if isinstance(coppia := (changes or {}).get(campo), list) and coppia[0].isdigit()
    }
    persone = Persona.objects.filter(
        appartenenze__isnull=True,
        tutele__isnull=True,
        tutori__isnull=True,
        incarichi__isnull=True,
        archiviazioni__isnull=True,
        aggiornato_il__lt=limite,
    ).exclude(nome="Persona", cognome__startswith="cancellata n. ")
    for campo in ("persona_id", "persona_genitore_id", "persona_altro_id"):
        persone = persone.exclude(pk__in=aperte.filter(**{f"{campo}__isnull": False}).values(campo))
    return (
        persone.exclude(pk__in=recenti)
        .exclude(pk__in=Invito.objects.filter(scadenza__gte=adesso).values("persona_id"))
        .filter(
            Q(utente__isnull=True)
            | Q(utente__last_login__lt=limite)
            | Q(utente__last_login__isnull=True, utente__date_joined__lt=limite)
        )
        .exclude(_amministra("utente__"))
        .distinct()
    )


def _amministra(prefisso: str = "") -> Q:
    return (
        Q(**{f"{prefisso}amministratore_tecnico": True})
        | Q(**{f"{prefisso}is_superuser": True})
        | Q(**{f"{prefisso}is_staff": True})
    )


def _anonimizza(righe) -> int:
    """As an erasure asked by the person: who has money still open is left for a capogruppo."""
    from django.core.exceptions import ValidationError

    from apps.diritti.servizi import cancella

    quante = 0
    for persona in righe:
        try:
            cancella(persona)
        except ValidationError:
            continue
        quante += 1
    return quante


def _account_senza_persona(adesso):
    """Left by a registration not accepted, or by a person's record that went."""
    from apps.accounts.models import User
    from apps.iscrizioni.models import RichiestaIscrizione, StatoIscrizione
    from apps.permessi.policy import EMAIL_VISIONE
    from apps.quote.models import SegnalazionePagamento

    limite = adesso - ANNO
    return (
        User.objects.filter(persona__isnull=True)
        .filter(Q(last_login__lt=limite) | Q(last_login__isnull=True, date_joined__lt=limite))
        .exclude(_amministra())
        .exclude(email=EMAIL_VISIONE)
        .exclude(pk__in=SegnalazionePagamento.objects.values("segnalata_da"))
        .exclude(
            pk__in=RichiestaIscrizione.objects.exclude(stato=StatoIscrizione.RIFIUTATA)
            .filter(utente__isnull=False)
            .values("utente")
        )
    )


def _da_tre_anni(etichetta: str):
    def scaduti(adesso):
        from django.apps import apps

        return apps.get_model(etichetta).objects.filter(creato_il__lt=adesso - 3 * ANNO)

    return scaduti


def _richieste_diritti(adesso):
    from apps.diritti.models import RichiestaDiritti

    return RichiestaDiritti.objects.filter(evasa_il__lt=(adesso - 5 * ANNO).date())


# --- The table ----------------------------------------------------------------------------------

REGOLE: tuple[Regola, ...] = (
    Regola(
        "risposte_offline",
        "Traccia delle modifiche inviate dal telefono senza rete (solo l'esito, mai i dati)",
        "30 giorni, o il doppio dei giorni in cui un telefono può restare senza rete",
        COMANDO,
        "Serve a non registrare due volte la stessa modifica; dopo 14 giorni senza rete il "
        "telefono cancella tutto, quindi oltre non serve più.",
        ("core.RichiestaIdempotente",),
        APPROVATA,
        _risposte_offline,
        _elimina_senza_storico,
    ),
    Regola(
        "buonastrada_anteprime",
        "Export di BuonaStrada caricati e mai applicati (file e riepilogo)",
        "7 giorni",
        COMANDO,
        "È il file con più dati di tutta l'app e un'anteprima si applica subito o si rifà.",
        ("importazione.ImportazioneBuonaStrada",),
        APPROVATA,
        _anteprime_buonastrada,
        _elimina_anteprime,
    ),
    Regola(
        "buonastrada_superati",
        "Export di BuonaStrada applicati, tranne l'ultimo (file e riepilogo con i nomi)",
        "30 giorni; restano la data e chi l'ha fatto. L'ultimo applicato resta sempre",
        COMANDO,
        "L'ultimo serve per confrontare i dati con BuonaStrada; gli altri contengono anche chi "
        "è stato cancellato. Un mese basta per accorgersi di un'importazione sbagliata.",
        ("importazione.ImportazioneBuonaStrada",),
        APPROVATA,
        _export_superati,
        _svuota_export,
    ),
    Regola(
        "registro_accessi",
        "Registro di chi ha letto i dati delicati",
        "10 anni",
        COMANDO,
        "Serve a rispondere ai genitori e all'autorità giudiziaria: dieci anni è il termine "
        "ordinario entro cui si può chiedere conto di un danno.",
        ("permessi.AccessoDatoSensibile",),
        APPROVATA,
        _letture,
        _elimina_senza_storico,
    ),
    Regola(
        "storico_modifiche",
        "Storico delle modifiche (chi, quando, quale campo, e i valori non delicati)",
        "3 anni",
        COMANDO,
        "Serve a ricostruire un errore: copre l'anno in corso e i due dopo i quali chi esce "
        "viene archiviato.",
        ("auditlog.LogEntry",),
        APPROVATA,
        _storico,
        _elimina_senza_storico,
    ),
    Regola(
        "storico_contabile",
        "Storico delle modifiche di quote, cassa e banca",
        "11 anni",
        COMANDO,
        "Come le scritture contabili, che si conservano per dieci anni, più l'anno in corso.",
        ("auditlog.LogEntry",),
        APPROVATA,
        _storico_contabile,
        _elimina_senza_storico,
    ),
    Regola(
        "storico_pannello",
        "Storico delle modifiche fatte dal pannello di amministrazione",
        "3 anni",
        COMANDO,
        "Come lo storico delle modifiche.",
        ("admin.LogEntry",),
        APPROVATA,
        _storico_amministrazione,
        _elimina_senza_storico,
    ),
    Regola(
        "sessioni",
        "Accessi scaduti (sessioni), anche di chi ha iniziato un'iscrizione senza finirla",
        "Fino alla scadenza (30 giorni)",
        COMANDO,
        "Una sessione scaduta non serve a niente e può contenere i dati di un modulo iniziato.",
        ("sessions.Session",),
        APPROVATA,
        _sessioni,
        _elimina_senza_storico,
    ),
    Regola(
        "tentativi_falliti",
        "Tentativi di accesso falliti (indirizzo email, indirizzo di rete, browser)",
        "6 mesi",
        COMANDO,
        "Servono a bloccare chi prova le password e a capire un attacco.",
        ("axes.AccessAttempt", "axes.AccessAttemptExpiration"),
        APPROVATA,
        _tentativi("AccessAttempt"),
        _elimina_senza_storico,
    ),
    Regola(
        "blocchi_accesso",
        "Registro degli accessi bloccati",
        "6 mesi",
        COMANDO,
        "Come i tentativi falliti.",
        ("axes.AccessFailureLog",),
        APPROVATA,
        _tentativi("AccessFailureLog"),
        _elimina_senza_storico,
    ),
    Regola(
        "accessi_riusciti",
        "Registro degli accessi riusciti (indirizzo email, indirizzo di rete, browser)",
        "6 mesi",
        COMANDO,
        "Come i tentativi falliti.",
        ("axes.AccessLog",),
        APPROVATA,
        _tentativi("AccessLog"),
        _elimina_senza_storico,
    ),
    Regola(
        "inviti",
        "Inviti scaduti o usati",
        "3 mesi dalla scadenza se non usati, 1 anno se usati; quelli con il consenso di un "
        "genitore restano finché resta la persona",
        COMANDO,
        "Dopo servono solo a vedere chi è stato invitato; il consenso del genitore invece è una "
        "prova.",
        ("accounts.Invito",),
        APPROVATA,
        _inviti,
        _elimina,
    ),
    Regola(
        "link_personali",
        "Link personali per creare l'account, scaduti o usati",
        "3 mesi dalla scadenza",
        COMANDO,
        "Durano 30 giorni; dopo servono solo a capire chi li ha creati.",
        ("accounts.LinkAttivazione",),
        APPROVATA,
        _link_personali,
        _elimina,
    ),
    Regola(
        "iscrizioni_rifiutate",
        "Richieste di iscrizione non accolte, con i documenti caricati",
        "1 anno dalla decisione",
        COMANDO,
        "Copre l'anno delle ammissioni, se la famiglia chiede spiegazioni; poi sono dati di chi "
        "non è mai entrato.",
        ("iscrizioni.RichiestaIscrizione", "iscrizioni.AllegatoIscrizione"),
        APPROVATA,
        _iscrizioni_rifiutate,
        _elimina_richieste,
    ),
    Regola(
        "dati_dei_codici",
        "Dati della lista d'attesa messi in un codice di iscrizione personale mai usato",
        "30 giorni dalla scadenza del codice",
        COMANDO,
        "Chi esce dalla lista d'attesa non lascia dati; un mese per rifare il codice a chi è in "
        "ritardo.",
        ("iscrizioni.CodiceIscrizione",),
        APPROVATA,
        _dati_dei_codici,
        lambda righe: righe.update(dati_proposti={}),
    ),
    Regola(
        "email_ferme",
        "Email in coda mai partite",
        "30 giorni",
        COMANDO,
        "Contengono il messaggio intero; dopo un mese non avrebbe più senso mandarle.",
        ("impostazioni.EmailInCoda",),
        APPROVATA,
        _email_ferme,
        _elimina_senza_storico,
    ),
    Regola(
        "email_inviate",
        "Email in coda già partite",
        "Testo e indirizzi si svuotano all'invio, la riga resta 2 giorni",
        "Il servizio che manda le email",
        "La riga serve solo a contare le email del giorno.",
        ("impostazioni.EmailInCoda",),
    ),
    Regola(
        "notifiche_ferme",
        "Notifiche in coda mai partite",
        "7 giorni",
        COMANDO,
        "Una notifica vecchia di una settimana non serve più.",
        ("notifiche.PushInCoda",),
        APPROVATA,
        _notifiche_ferme,
        _elimina_senza_storico,
    ),
    Regola(
        "iscrizioni_notifiche",
        "Indirizzo del browser per le notifiche",
        "Finché si resta collegati su quel dispositivo",
        "L'app, prima di ogni invio",
        "Senza il collegamento non si manda più niente a quel dispositivo.",
        ("notifiche.IscrizionePush",),
    ),
    Regola(
        "dispositivi_revocati",
        "Dispositivi scollegati",
        "1 anno dalla revoca; senza PIN, 1 anno dall'ultimo collegamento",
        COMANDO,
        "Per rispondere a chi chiede quando è stato scollegato un telefono perso. Un telefono "
        "riacceso dopo si cancella lo stesso.",
        ("dispositivi.Dispositivo",),
        APPROVATA,
        _dispositivi_revocati,
        _elimina,
    ),
    Regola(
        "motivi_assenze",
        "Motivo scritto quando non si partecipa a un evento (o non si è invitati)",
        "1 anno dalla fine dell'evento; resta che non ha partecipato",
        COMANDO,
        "Spesso parla di salute e serve solo a organizzare quell'evento.",
        ("eventi.Partecipazione",),
        APPROVATA,
        _motivi_assenze,
        lambda righe: righe.update(motivo=""),
    ),
    Regola(
        "presenze",
        "Presenze a eventi e riunioni",
        "2 anni associativi in dettaglio, poi solo i totali dell'anno",
        "Il riassunto notturno delle presenze",
        "Il dettaglio serve al cammino recente; i totali al fascicolo.",
        ("eventi.Presenza", "eventi.PresenzeAnnue"),
    ),
    Regola(
        "reperibilita",
        "Contatto per le emergenze di un solo evento",
        "30 giorni dalla fine dell'evento",
        COMANDO,
        "Nome e telefono di una persona spesso estranea al gruppo, validi per quei giorni.",
        ("sanitaria.ReperibilitaEvento",),
        APPROVATA,
        _reperibilita,
        _elimina,
    ),
    Regola(
        "foto_buonacaccia",
        "Foto per la scheda di BuonaCaccia",
        "Fino a quando la scheda è segnata compilata su BuonaCaccia; se nessuno lo segna, 1 anno "
        "dalla fine dell'evento",
        "L'app quando si segna la scheda compilata; per le altre la pulizia automatica",
        "Serve solo per caricarla su BuonaCaccia.",
        ("buonacaccia.IscrizioneBuonaCaccia",),
        APPROVATA,
        _foto_buonacaccia,
        _togli_foto_buonacaccia,
    ),
    Regola(
        "link_buonacaccia",
        "Link di gestione delle iscrizioni su BuonaCaccia",
        "1 anno dalla fine dell'evento",
        COMANDO,
        "Serve per seguire l'iscrizione.",
        ("buonacaccia.IscrizioneBuonaCaccia",),
        APPROVATA,
        _link_buonacaccia,
        lambda righe: righe.update(link_gestione=""),
    ),
    Regola(
        "risposte_buonacaccia",
        "Risposte e presentazione per la scheda di BuonaCaccia, o la scheda compilata in PDF",
        "Come l'anagrafica: restano nel fascicolo personale",
        "Un capogruppo, con l'archiviazione",
        "Fanno parte del cammino di ciascuno.",
        ("buonacaccia.IscrizioneBuonaCaccia",),
    ),
    Regola(
        "archivi_drive",
        "Archivio (ZIP) sul Drive del gruppo di chi è uscito, scheda sanitaria compresa",
        "Senza scadenza, finché qualcuno non lo cancella dal Drive; nell'app restano nome, anni "
        "nel gruppo e l'impronta per riconoscere chi rientra",
        "Chi gestisce il Drive del gruppo, a mano",
        "Permette di riprendere il percorso di chi rientra, anche da capo.",
        ("archivio.Archiviazione",),
    ),
    Regola(
        "senza_legami",
        "Persone rimaste senza legami: mai state in un'unità, non più genitori di nessuno",
        "1 anno dall'ultima modifica, dall'ultimo accesso e dalla fine del legame",
        COMANDO,
        "L'archiviazione non le trova mai; un anno per correggere un genitore tolto per errore.",
        ("anagrafica.Persona",),
        APPROVATA,
        _senza_legami,
        _anonimizza,
    ),
    Regola(
        "account_senza_persona",
        "Account senza una persona (per esempio dopo un'iscrizione non accolta)",
        "1 anno dall'ultimo accesso",
        COMANDO,
        "Non aprono niente; un anno come per le richieste non accolte.",
        ("accounts.User",),
        APPROVATA,
        _account_senza_persona,
        _elimina_account,
    ),
    Regola(
        "azioni_account",
        "Azioni dell'amministratore tecnico sugli account, con il motivo",
        "3 anni",
        COMANDO,
        "Come lo storico delle modifiche.",
        ("accounts.AzioneAccount",),
        APPROVATA,
        _da_tre_anni("accounts.AzioneAccount"),
        _elimina,
    ),
    Regola(
        "impersonazioni",
        "Usi dell'app al posto di un altro",
        "3 anni",
        COMANDO,
        "Come lo storico delle modifiche: la persona può chiedere chi ha agito al suo posto.",
        ("impersonazione.Impersonazione",),
        APPROVATA,
        _da_tre_anni("impersonazione.Impersonazione"),
        _elimina,
    ),
    Regola(
        "visioni",
        "Visioni dell'app come un altro",
        "3 anni",
        COMANDO,
        "Come gli usi al posto di un altro.",
        ("impersonazione.Visione",),
        APPROVATA,
        _da_tre_anni("impersonazione.Visione"),
        _elimina,
    ),
    Regola(
        "richieste_diritti",
        "Registro delle richieste privacy",
        "5 anni dalla chiusura",
        COMANDO,
        "Prova che il gruppo ha risposto in tempo: cinque anni è il termine per una sanzione.",
        ("diritti.RichiestaDiritti",),
        APPROVATA,
        _richieste_diritti,
        _elimina,
    ),
    # --- What something else already takes away -------------------------------------------------
    Regola(
        "anagrafica",
        "Anagrafica, account e scelte della persona",
        "Finché è socio o genitore di un socio, poi 2 anni; dopo restano nome e anni nel gruppo",
        "Un capogruppo, con l'archiviazione (o la cancellazione su richiesta)",
        "Chi esce può rientrare; dopo due anni si archivia.",
        (
            "accounts.User",
            "impostazioni.MessaggioLetto",
            "account.EmailAddress",
            "account.EmailConfirmation",
            "socialaccount.SocialAccount",
            "socialaccount.SocialToken",
            "mfa.Authenticator",
            "anagrafica.Persona",
            "anagrafica.RelazioneTutela",
            "anagrafica.Appartenenza",
            "anagrafica.AppartenenzaSquadriglia",
            "anagrafica.PeriodoPercorso",
            "anagrafica.DerogaSquadriglia",
            "anagrafica.CorrezioneAnagrafica",
            "anagrafica.UscitaDalGruppo",
            "anagrafica.EccezioneUnita",
            "anagrafica.VisibilitaGenitori",
            "anagrafica.PreferenzeEmail",
            "anagrafica.FotoProfilo",
            "organizzazione.Incarico",
            "organizzazione.EquiparazioneCsq",
            "organizzazione.BozzaSquadriglie",
            "organizzazione.SquadrigliaInBozza",
            "organizzazione.MembroInBozza",
            "dispositivi.Dispositivo",
            "notifiche.PreferenzePush",
            "eventi.CalendarioPersonale",
            "eventi.ConfermaCapo",
            "eventi.DelegaSquadriglia",
            "eventi.MembroAltaSquadriglia",
            "eventi.MembroSestiglia",
            "eventi.Partecipazione",
            "buonacaccia.DaIscrivere",
            "buonacaccia.IscrizioneBuonaCaccia",
            "iscrizioni.RichiestaIscrizione",
            "iscrizioni.AllegatoIscrizione",
            "iscrizioni.PassaggioInCoca",
            "privacy.PrivacyFirmata",
            "privacy.CensimentoSocio",
            "tribu.Totem",
            "tribu.ModificaTotem",
            "babbonatale.Partecipante",
            "cerimonie.PartecipazioneVoce",
            "gruppi_google.MembroLista",
            "gruppi_google.SceltaPersona",
            "gruppi_google.Uscita",
            "scoutshop.RichiestaShop",
        ),
    ),
    Regola(
        "sanitarie",
        "Scheda sanitaria e regole sul rapporto con il minore",
        "Come l'anagrafica; le scansioni dei documenti solo fino alla verifica",
        "Un capogruppo, con l'archiviazione; chi verifica i documenti",
        "Servono finché la persona partecipa alle attività.",
        (
            "sanitaria.InformazioniSanitarie",
            "sanitaria.Allergia",
            "sanitaria.Farmaco",
            "sanitaria.AllegatoSanitario",
            "note.RegoleRapporto",
        ),
    ),
    Regola(
        "percorso",
        "Progressione personale, note, servizio e formazione dei capi",
        "Come l'anagrafica",
        "Un capogruppo, con l'archiviazione",
        "Accompagnano il cammino di ciascuno.",
        (
            "progressione.PeriodoBranca",
            "progressione.Tappa",
            "progressione.Promessa",
            "progressione.Barretta",
            "progressione.ConsegnaDistintivo",
            "progressione.Obiettivo",
            "progressione.Impegno",
            "progressione.Revisione",
            "progressione.PercorsoCompetenza",
            "progressione.PostoAzione",
            "progressione.PassaggioPersona",
            "progressione.FirmaCarta",
            "progressione.PuntoStrada",
            "progressione.Conclusione",
            "progressione.AllegatoPP",
            "note.Nota",
            "fascicolo.ServizioPassato",
            "fascicolo.ProgettoCapo",
            "fascicolo.Formazione",
        ),
    ),
    Regola(
        "quote",
        "Quote, agevolazioni, pagamenti e ricevute di una persona",
        "Come l'anagrafica",
        "Un capogruppo, con l'archiviazione",
        "I conti ufficiali del gruppo sono nell'app dei bilanci dell'AGESCI; il dettaglio resta "
        "nell'archivio.",
        (
            "quote.Quota",
            "quote.Agevolazione",
            "quote.LegameConiugale",
            "quote.Pagamento",
            "quote.RipartizionePagamento",
            "quote.Restituzione",
            "quote.Credito",
            "quote.UsoCredito",
            "quote.RimborsoCredito",
            "quote.SegnalazionePagamento",
            "quote.OrdinePayPal",
            "quote.RigaOrdinePayPal",
            "quote.RimborsoPayPal",
            "buonacaccia.QuotaFormazione",
        ),
    ),
    Regola(
        "contabilita",
        "Prima nota, spese anticipate dai capi, righe dell'estratto conto",
        "Senza scadenza; dopo una cancellazione senza i nomi (le righe della banca restano com'erano)",
        "Nessuno",
        "Scritture contabili: almeno dieci anni. I saldi di oggi dipendono da quelli di ieri.",
        (
            "cassa.Movimento",
            "cassa.VerificaCassa",
            "cassa.SpesaAnticipata",
            "banca.EstrattoConto",
            "banca.RigaBanca",
            "banca.TransazionePOS",
            "banca.VoceImparata",
        ),
    ),
    Regola(
        "verbali",
        "Verbali delle riunioni e loro allegati",
        "Senza scadenza; dopo 5 anni si tolgono i nomi di chi è stato cancellato",
        "Il controllo quotidiano dei verbali",
        "Sono documenti del gruppo.",
        ("verbali.Verbale", "verbali.VerbaleCollegato", "verbali.AllegatoVerbale"),
    ),
    Regola(
        "lista_attesa",
        "Lista d'attesa",
        "Fino all'uscita dalla lista; dopo 2 anni si chiede se restare",
        "Chi esce, lo staff o i capigruppo",
        "Chi esce dalla lista non lascia dati.",
        ("attesa.InAttesa",),
    ),
    Regola(
        "bacheca",
        "Avvisi della bacheca, con foto e allegati",
        "Senza scadenza: quelli scaduti restano nell'archivio dei capi",
        "Chi li gestisce, a mano",
        "Memoria del gruppo; possono contenere nomi e foto.",
        ("bacheca.Avviso", "bacheca.ImmagineAvviso", "bacheca.AllegatoAvviso"),
    ),
    Regola(
        "documenti",
        "Documenti della pagina Download",
        "Fino alla scadenza scelta da chi li carica",
        "La pulizia notturna dei documenti",
        "Chi carica decide quanto serve.",
        ("documenti.Documento",),
    ),
    Regola(
        "cerimonie",
        "Libro delle cerimonie e tradizioni",
        "Senza scadenza; i nomi di chi c'era come l'anagrafica",
        "Chi lo scrive, a mano",
        "Memoria del gruppo.",
        ("cerimonie.VoceLibro", "cerimonie.AllegatoVoce"),
    ),
)

_CATALOGO = "Un catalogo o un'impostazione del gruppo, senza dati di persone."
_VITA = "Vita del gruppo: chi c'era sta in altre tabelle."

# No personal data, or only who set something up.
ESENTI: dict[str, str] = {
    **dict.fromkeys(
        (
            "auth.Permission",
            "auth.Group",
            "contenttypes.ContentType",
            "socialaccount.SocialApp",
            "organizzazione.Gruppo",
            "organizzazione.Unita",
            "organizzazione.AnimaleSquadriglia",
            "organizzazione.Squadriglia",
            "organizzazione.TipoIncarico",
            "organizzazione.AnnoChiuso",
            "anagrafica.ContatoreCodiceProvvisorio",
            "iscrizioni.ModuloVuoto",
            "quote.TipoQuota",
            "quote.ContatoreRicevute",
            "quote.CollegamentoPayPal",
            "quote.EventoPayPal",
            "cassa.Cassa",
            "cassa.AssegnazioneConto",
            "cassa.AnnoFuoriPrimaNota",
            "banca.CartaUnita",
            "banca.FormatoEstratto",
            "buonacaccia.TipologiaBuonaCaccia",
            "buonacaccia.ModelloScheda",
            "buonacaccia.VersioneScheda",
            "progressione.CartaClan",
            "progressione.DistintivoPP",
            "progressione.LetturaDistintivi",
            "documenti.VersionePeg",
            "documenti.VersioneCriteri",
            "documenti.MassimoUnita",
            "notifiche.ChiaviPush",
            "impostazioni.Impostazioni",
            "impostazioni.ModelloEmail",
            "impostazioni.ImmagineEmail",
            "attesa.ConteggioAttesa",
            "gruppi_google.Configurazione",
            "gruppi_google.Prefisso",
            "gruppi_google.Lista",
            "scoutshop.ArticoloShop",
            "scoutshop.AggiornamentoCatalogo",
            "scoutshop.CategoriaSitoShop",
            "scoutshop.NovitaVistaShop",
            "scoutshop.OrdineShop",
            "scoutshop.KitShop",
            "scoutshop.VoceShop",
            "scoutshop.RigaKitShop",
            "scoutshop.ChiusuraShop",
            "scoutshop.MovimentoScorta",
            "scoutshop.SogliaScorta",
            "aggiornamenti.UltimaRelease",
            "aggiornamenti.RichiestaAggiornamento",
            "privacy.ModuloPrivacy",
            "privacy.ScadenzaPrivacy",
        ),
        _CATALOGO,
    ),
    **dict.fromkeys(
        (
            "eventi.Localita",
            "eventi.RiunioneRicorrente",
            "eventi.Evento",
            "eventi.AltaSquadriglia",
            "eventi.Sestiglia",
            "eventi.TurniUnita",
            "eventi.TurnoCambiato",
            "eventi.TurnoGruppo",
            "eventi.PeriodoCambiato",
            "buonacaccia.EventoBuonaCaccia",
            "progressione.Impresa",
            "progressione.Passaggio",
            "progressione.Stagione",
            "babbonatale.ScambioRegali",
        ),
        _VITA,
    ),
}


def conta(adesso: datetime | None = None) -> list[tuple[Regola, int]]:
    """How many are past their term, rule by rule. Changes nothing."""
    adesso = adesso or timezone.now()
    return [(r, r.scaduti(adesso).count()) for r in REGOLE if r.scaduti is not None]


def applica(adesso: datetime | None = None) -> list[tuple[Regola, int]]:
    """Remove them; how many went. Each rule on its own: one that fails half way leaves
    what it did, and starts again from the rest the next time."""
    adesso = adesso or timezone.now()
    return [(r, r.togli(r.scaduti(adesso))) for r in REGOLE if r.scaduti is not None]


def tabella() -> str:
    """The table in Markdown, to read it."""
    righe = ["| Dato | Quanto | Chi lo toglie | Perché | Stato |", "| --- " * 5 + "|"]
    righe += [f"| {r.dato} | {r.quanto} | {r.chi} | {r.perche} | {r.stato} |" for r in REGOLE]
    return "\n".join(righe)
