"""Publishing on the notice board, at once or at the chosen hour (DEC-545), the text with
its images, and the emails: on publishing, when the author asks, one message per address;
a kind of email the reader may refuse (DEC-157, DEC-219)."""

import logging
import re
import secrets
from datetime import datetime
from html import escape

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from apps.anagrafica.models import Appartenenza, Persona, RuoloAppartenenza
from apps.anagrafica.preferenze import accetta
from apps.impostazioni.email import invia as invia_email
from apps.impostazioni.html import IMMAGINI_AVVISO, pulisci
from apps.impostazioni.immagini import riduci
from apps.notifiche.servizi import notifica
from apps.permessi import policy
from apps.permessi.policy import genitori_vedono

from .models import Avviso, Destinatari, ImmagineAvviso

logger = logging.getLogger(__name__)

# The images in one notice, all together: every email carries them.
PESO_IMMAGINI = 5 * 1024 * 1024
# Those uploaded while writing, before the text is saved and the unused ones go.
PESO_CARICATE = 4 * PESO_IMMAGINI
NON_PUO = "non puoi più pubblicare avvisi per questa unità o per questi lettori."
SCADUTO = "il giorno fino a cui mostrarlo è già passato."
NON_RIUSCITO = "qualcosa non ha funzionato sul server: riprova a pubblicarlo."

_IMG = re.compile(r"<img\b[^>]*>")
_NOME = re.compile(rf'\ssrc="{IMMAGINI_AVVISO}([A-Za-z0-9_.-]+)"')


# --- The text and its images -------------------------------------------------------------------


def da_testo_semplice(testo: str) -> str:
    """Paragraphs from plain text: what an app not yet updated sends."""
    paragrafi = [p for p in re.split(r"\n\s*\n", testo.replace("\r\n", "\n").strip()) if p]
    return "".join(f"<p>{escape(p).replace(chr(10), '<br>')}</p>" for p in paragrafi)


def testo_pulito(testo: str) -> str:
    if not re.search(r"<[a-zA-Z]", testo):
        testo = da_testo_semplice(testo)
    return pulisci(testo, archivio=IMMAGINI_AVVISO)


def _nomi(testo: str) -> set[str]:
    return set(_NOME.findall(testo))


def scrivi_testo(avviso: Avviso, testo: str) -> None:
    """Only the notice's own images stay in the text."""
    sue = {i.nome: i for i in avviso.immagini.all()} if avviso.pk else {}

    def tieni(m: re.Match) -> str:
        nome = _NOME.search(m.group(0))
        return m.group(0) if nome and nome.group(1) in sue else ""

    pulito = _IMG.sub(tieni, testo_pulito(testo))
    if sum(sue[n].peso for n in _nomi(pulito)) > PESO_IMMAGINI:
        raise ValidationError(
            "Le immagini nel testo sono troppo pesanti: al massimo 5 MB in tutto. "
            "Togline qualcuna, oppure mettila negli allegati."
        )
    avviso.testo = pulito


def togli_immagini_non_usate(avviso: Avviso) -> None:
    usate = _nomi(avviso.testo)
    for immagine in avviso.immagini.all():
        if immagine.nome not in usate:
            _togli_file(immagine)
            immagine.delete()


def aggiungi_immagine(avviso: Avviso, file) -> ImmagineAvviso:
    contenuto, tipo, estensione = riduci(file)
    if sum(i.peso for i in avviso.immagini.all()) + len(contenuto) > PESO_CARICATE:
        raise ValidationError("Hai caricato troppe immagini: salva l'avviso e riprova.")
    immagine = ImmagineAvviso(avviso=avviso, tipo=tipo, peso=len(contenuto))
    immagine.file.save(f"{secrets.token_hex(16)}.{estensione}", ContentFile(contenuto), save=True)
    return immagine


def _togli_file(voce) -> None:
    """Once the database no longer has it: a change undone must not lose the file."""
    archivio, nome = voce.file.storage, voce.file.name
    transaction.on_commit(lambda: archivio.delete(nome))


def togli(avviso: Avviso) -> None:
    with transaction.atomic():
        for voce in [*avviso.allegati.all(), *avviso.immagini.all()]:
            _togli_file(voce)
        avviso.delete()


# --- Publishing --------------------------------------------------------------------------------


def pubblica(avviso: Avviso, adesso: datetime | None = None) -> None:
    """Out now, with the email and the notification if asked. The notice, the emails in the
    queue and the notifications stay together: all or nothing."""
    with transaction.atomic():
        avviso.pubblicato_il = adesso or timezone.now()
        avviso.pubblica_il = None
        avviso.full_clean()
        avviso.save()
        if avviso.da_avvisare:
            invia(avviso)


def _perche_non_esce(avviso: Avviso) -> str | None:
    autore = avviso.autore
    if (
        autore is None
        or not autore.is_active
        or not policy.puo_pubblicare_avviso(
            autore, avviso.unita, avviso.destinatari, altra=avviso.altra_unita
        )
    ):
        return NON_PUO
    return SCADUTO if avviso.scade_il < timezone.localdate() else None


def _resta_bozza(avviso: Avviso, motivo: str) -> None:
    """Back to a draft, and its author is told."""
    Avviso.objects.filter(pk=avviso.pk).update(pubblica_il=None)
    autore = avviso.autore
    if autore is None or not autore.is_active:
        return
    link = f"{settings.FRONTEND_URL}/bacheca"
    valori = {"Titolo": avviso.titolo, "Motivo": motivo, "Link": link}
    invia_email("avviso_non_uscito", valori, [autore.email])
    persona = getattr(autore, "persona", None)
    if persona is not None:
        notifica("avvisi", [persona], f"Avviso non pubblicato: {avviso.titolo}", "/bacheca")


def pubblica_pianificati(adesso: datetime | None = None) -> int:
    """The notices whose hour has come, from the "posta" service; return how many went out.
    One that fails goes back to a draft: tried again, it could send its emails twice."""
    adesso = adesso or timezone.now()
    usciti = 0
    da_fare = Avviso.objects.filter(pubblicato_il__isnull=True, pubblica_il__lte=adesso)
    for pk in list(da_fare.order_by("pubblica_il").values_list("pk", flat=True)):
        try:
            with transaction.atomic():
                # Changed, published or removed by someone meanwhile: not ours any more.
                avviso = (
                    da_fare.select_for_update(of=("self",), skip_locked=True)
                    .select_related("unita", "altra_unita", "autore")
                    .filter(pk=pk)
                    .first()
                )
                if avviso is None:
                    continue
                motivo = _perche_non_esce(avviso)
                if motivo is None:
                    pubblica(avviso, adesso)
                    usciti += 1
                else:
                    _resta_bozza(avviso, motivo)
        except Exception as errore:  # noqa: BLE001 - one notice must not stop the emails
            logger.error("Avviso pianificato %s non pubblicato: %s", pk, type(errore).__name__)
            fermo = Avviso.objects.select_related("autore").filter(pk=pk).first()
            if fermo is not None:
                _resta_bozza(fermo, NON_RIUSCITO)
    return usciti


# --- Emails ------------------------------------------------------------------------------------


def _email(persona: Persona) -> str:
    return persona.email or (persona.utente.email if persona.utente_id else "")


def lettori(avviso: Avviso) -> list[Persona]:
    """Who the notice is for, as people (not accounts: parents get emails before they
    have one), each once."""
    attive = Appartenenza.objects.attive().select_related("persona__utente")
    capi = attive.filter(ruolo=RuoloAppartenenza.CAPO)
    if avviso.destinatari == Destinatari.CAPI:
        return [a.persona for a in capi]
    ragazzi_app = attive.filter(ruolo=RuoloAppartenenza.RAGAZZO)
    if avviso.unita_id is not None:
        # None is in no list: a notice for one unit stays for that one.
        ragazzi_app = ragazzi_app.filter(unita_id__in=[avviso.unita_id, avviso.altra_unita_id])
    ragazzi = list({a.persona_id: a.persona for a in ragazzi_app}.values())
    chi: list[Persona] = []
    famiglie = (Destinatari.FAMIGLIE, Destinatari.TUTTI)
    if avviso.destinatari in (*famiglie, Destinatari.RAGAZZI):
        chi += ragazzi
    if avviso.destinatari in (*famiglie, Destinatari.GENITORI):
        for ragazzo in ragazzi:
            if not genitori_vedono(ragazzo, "scheda"):
                continue
            chi += [
                t.tutore
                for t in ragazzo.tutori.select_related("tutore__utente").filter(
                    responsabilita_genitoriale=True
                )
            ]
    if avviso.destinatari == Destinatari.TUTTI:
        if avviso.unita_id is None:
            chi += [a.persona for a in capi]
        else:
            for unita in filter(None, (avviso.unita, avviso.altra_unita)):
                chi += policy.staff_dell_unita(unita)
    return list({p.pk: p for p in chi}.values())


def invia(avviso: Avviso, persone: list[Persona] | None = None) -> int:
    """To every reader, or only to `persone`."""
    persone = lettori(avviso) if persone is None else persone
    indirizzi: list[str] = []
    for persona in persone:
        email = _email(persona)
        if email and email not in indirizzi and accetta(persona, "avvisi"):
            indirizzi.append(email)
    testo = avviso.testo
    if avviso.video:
        link = escape(avviso.video, quote=True)
        testo += f'<p>Guarda il video: <a href="{link}">{link}</a></p>'
    valori = {
        "Titolo": avviso.titolo,
        "Testo": testo,
        "Link": f"{settings.FRONTEND_URL}/bacheca",
    }
    # One at a time: with the images in it, all of them together would fill the memory.
    inviati = sum(invia_email("avviso_bacheca", valori, [a]) or 0 for a in indirizzi)
    notifica("avvisi", persone, f"Nuovo avviso: {avviso.titolo}", "/bacheca")
    avviso.email_inviata_il = timezone.now()
    avviso.save(update_fields=["email_inviata_il"])
    return inviati
