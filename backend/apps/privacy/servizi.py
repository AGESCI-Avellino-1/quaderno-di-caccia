"""Who has the privacy in order (DEC-447): filled in on BuonaStrada (GESTIONE DIGITALE, or
marked by hand when the export does not say), or a signed form of the right kind checked
valid: the parents' form decays at 18 and the member's own is needed."""

from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.anagrafica.models import Persona
from apps.core.anno import AnnoAssociativo

from .models import ModuloPrivacy, PrivacyFirmata, ScadenzaPrivacy, StatoFirmata, TipoModulo

LIMITE = 10 * 1024 * 1024


@dataclass(frozen=True)
class StatoPrivacy:
    # DIGITALE, SEGNATA, CENSITO, VALIDA (in order); DA_VERIFICARE, MANCANTE, and for a capo
    # DIGITALE_DA_COMPLETARE (not yet).
    stato: str
    a_posto: bool
    # The form the member needs: the adult's own, or the parents' for a minor.
    tipo: str
    testo: str


def e_capo(persona: Persona) -> bool:
    from apps.anagrafica.models import Appartenenza, RuoloAppartenenza

    return (
        Appartenenza.objects.attive().filter(persona=persona, ruolo=RuoloAppartenenza.CAPO).exists()
    )


def tipo_richiesto(persona: Persona) -> str:
    return TipoModulo.MINORI if persona.e_minorenne() else TipoModulo.MAGGIORENNI


def stato(persona: Persona) -> StatoPrivacy:
    tipo = tipo_richiesto(persona)
    if persona.gestione_digitale:
        return StatoPrivacy("DIGITALE", True, tipo, "a posto: compilata su BuonaStrada")
    if persona.censimenti.filter(
        anno=AnnoAssociativo.corrente().anno_fine, modo="DIGITALE", digitale_completata=True
    ).exists():
        # Marked in the census table before the export says so (DEC-458).
        return StatoPrivacy("DIGITALE", True, tipo, "a posto: gestione digitale completata")
    if persona.privacy_su_buonastrada_il is not None:
        return StatoPrivacy("SEGNATA", True, tipo, "a posto: segnata come compilata su BuonaStrada")
    anno = AnnoAssociativo.corrente()
    if persona.censito_nel == anno.anno_fine:
        # Not censito without the signed form (DEC-455).
        return StatoPrivacy("CENSITO", True, tipo, f"a posto: censito per il {anno.etichetta}")
    firmate = persona.privacy_firmate.filter(tipo=tipo)
    if firmate.filter(stato=StatoFirmata.VALIDA).exists():
        return StatoPrivacy("VALIDA", True, tipo, "a posto: modulo firmato e verificato")
    if e_capo(persona):
        # The capi do it online, never on paper (DEC-458); a form verified before still counts.
        return StatoPrivacy(
            "DIGITALE_DA_COMPLETARE", False, tipo, "gestione digitale su BuonaStrada da completare"
        )
    if firmate.filter(stato=StatoFirmata.DA_VERIFICARE).exists():
        return StatoPrivacy("DA_VERIFICARE", False, tipo, "modulo firmato da verificare")
    return StatoPrivacy("MANCANTE", False, tipo, "manca il modulo firmato")


def segna_su_buonastrada(persona: Persona, chi: Persona | None) -> None:
    """Only while the export does not say: with a GESTIONE DIGITALE of BuonaStrada, that one
    counts (DEC-447)."""
    if persona.gestione_digitale is not None:
        raise ValidationError(
            "BuonaStrada dice già se la privacy è stata compilata lì: vale quello."
        )
    persona.privacy_su_buonastrada_il = timezone.now()
    persona.privacy_su_buonastrada_da = chi
    persona.save(
        update_fields=["privacy_su_buonastrada_il", "privacy_su_buonastrada_da", "aggiornato_il"]
    )


def togli_segno(persona: Persona) -> None:
    persona.privacy_su_buonastrada_il = None
    persona.privacy_su_buonastrada_da = None
    persona.save(
        update_fields=["privacy_su_buonastrada_il", "privacy_su_buonastrada_da", "aggiornato_il"]
    )


def ultima_firmata(persona: Persona) -> PrivacyFirmata | None:
    return persona.privacy_firmate.filter(tipo=tipo_richiesto(persona)).first()


# --- The blank forms (block 2) ---------------------------------------------------------------


def _e_pdf(contenuto: bytes) -> bool:
    return contenuto[:5] == b"%PDF-"


def modulo_vuoto(tipo: str) -> bytes:
    """The group's form, if a capogruppo uploaded one; otherwise the app's own."""
    from .precompila import FILE

    del_gruppo = ModuloPrivacy.objects.filter(tipo=tipo).first()
    if del_gruppo is not None:
        with del_gruppo.file.open("rb") as file:
            return file.read()
    return FILE[tipo].read_bytes()


def modulo_compilato(tipo: str, persona: Persona, vede_recapiti=None) -> bytes:
    """Filled in only on the app's own form, whose positions are known (DEC-447)."""
    from .precompila import compila

    if ModuloPrivacy.objects.filter(tipo=tipo).exists():
        return modulo_vuoto(tipo)
    return compila(tipo, persona, vede_recapiti)


def carica_modulo(tipo: str, contenuto: bytes, utente) -> ModuloPrivacy:
    from django.core.files.base import ContentFile

    if not _e_pdf(contenuto):
        raise ValidationError("Il modulo deve essere un PDF.")
    if len(contenuto) > LIMITE:
        raise ValidationError("Il modulo è troppo grande: il massimo è 10 MB.")
    togli_modulo_del_gruppo(tipo)
    modulo = ModuloPrivacy(tipo=tipo, caricato_da=utente)
    modulo.file.save("modulo.pdf", ContentFile(contenuto), save=False)
    modulo.save()
    return modulo


def togli_modulo_del_gruppo(tipo: str) -> None:
    for modulo in ModuloPrivacy.objects.filter(tipo=tipo):
        modulo.file.delete(save=False)
        modulo.delete()


# --- The signed forms (block 3) --------------------------------------------------------------

JPEG = b"\xff\xd8\xff"
PNG = b"\x89PNG\r\n\x1a\n"
FOTO_MASSIME = 12
TOTALE = 20 * 1024 * 1024  # the proxies stop at 20 MB
LATO = 2000  # pixels: a page stays readable, the file small


def unisci_foto(immagini: list[bytes]) -> bytes:
    """The photos of the pages, in order, as one PDF (DEC-447): turned as the phone took
    them, reduced, without metadata."""
    import io

    from PIL import Image, ImageOps

    pagine = []
    for contenuto in immagini:
        with Image.open(io.BytesIO(contenuto)) as originale:
            pagina = ImageOps.exif_transpose(originale).convert("RGB")
            pagina.thumbnail((LATO, LATO))
            pagine.append(pagina)
    uscita = io.BytesIO()
    pagine[0].save(uscita, "PDF", resolution=150, save_all=True, append_images=pagine[1:])
    return uscita.getvalue()


def carica_firmata(persona: Persona, file: list[bytes], utente) -> PrivacyFirmata:
    """One PDF, or the photos of the pages (JPEG or PNG) joined into one. Never for a capo,
    who does it online (DEC-458)."""
    from django.core.files.base import ContentFile

    if e_capo(persona):
        raise ValidationError("I capi fanno la privacy online su BuonaStrada: niente modulo.")
    if not file:
        raise ValidationError("Scegli il modulo firmato: un PDF o le foto delle pagine.")
    if sum(len(f) for f in file) > TOTALE:
        raise ValidationError("I file sono troppo grandi: in tutto al massimo 20 MB.")
    if len(file) == 1 and _e_pdf(file[0]):
        contenuto = file[0]
    elif all(f.startswith((JPEG, PNG)) for f in file):
        if len(file) > FOTO_MASSIME:
            raise ValidationError(f"Al massimo {FOTO_MASSIME} foto, una per pagina.")
        try:
            contenuto = unisci_foto(file)
        except OSError as errore:
            raise ValidationError("Non riesco a leggere una delle foto.") from errore
    else:
        raise ValidationError("Il modulo firmato va caricato come un PDF o come foto JPEG o PNG.")
    firmata = PrivacyFirmata(persona=persona, tipo=tipo_richiesto(persona), caricata_da=utente)
    firmata.file.save("firmata.pdf", ContentFile(contenuto), save=False)
    firmata.save()
    return firmata


def verifica(
    firmata: PrivacyFirmata,
    chi: Persona | None,
    utente,
    *,
    valida: bool,
    motivo: str = "",
    consenso_foto: bool | None = None,
    consenso_commerciale: bool | None = None,
) -> PrivacyFirmata:
    """Valid, with the consents of points b and c ticked, which become a correction to
    forward to BuonaStrada (DEC-31); refused, with a reason emailed to who uploaded it."""
    from django.db import transaction

    from apps.anagrafica.servizi import correggi_campo

    if firmata.stato != StatoFirmata.DA_VERIFICARE:
        raise ValidationError("Questo modulo è già stato verificato.")
    firmata.verificata_da = chi
    firmata.verificata_il = timezone.now()
    if not valida:
        if not motivo.strip():
            raise ValidationError(
                "Scrivi perché il modulo non va bene: arriva a chi l'ha caricato."
            )
        firmata.stato = StatoFirmata.RIFIUTATA
        firmata.motivo_rifiuto = motivo.strip()[:300]
        firmata.save()
        _avvisa_rifiuto(firmata)
        return firmata
    if consenso_foto is None or consenso_commerciale is None:
        raise ValidationError("Indica i consensi del modulo: foto e usi commerciali.")
    with transaction.atomic():
        firmata.stato = StatoFirmata.VALIDA
        firmata.consenso_foto = consenso_foto
        firmata.consenso_commerciale = consenso_commerciale
        firmata.save()
        persona = firmata.persona
        for campo, valore in (
            ("consenso_foto", consenso_foto),
            ("consenso_commerciale", consenso_commerciale),
        ):
            if getattr(persona, campo) != valore:
                correggi_campo(persona, campo, valore, richiesta_da=utente)
    return firmata


def _avvisa_rifiuto(firmata: PrivacyFirmata) -> None:
    from django.conf import settings

    from apps.impostazioni.email import invia

    utente = firmata.caricata_da
    if utente is None or not utente.email:
        return
    persona = firmata.persona
    invia(
        "privacy_rifiutata",
        {
            "Persona": f"{persona.nome} {persona.cognome}",
            "Motivo": firmata.motivo_rifiuto,
            "Link": f"{settings.FRONTEND_URL}/persone/{persona.pk}",
        },
        [utente.email],
    )


# --- The list for the capi and the reminder (block 4) ---------------------------------------


def senza_privacy(user) -> list[dict]:
    """Active members (ragazzi/e and capi) this user manages, whose privacy is not in order."""
    from apps.anagrafica.models import Appartenenza
    from apps.permessi import policy

    membri = (
        Appartenenza.objects.attive()
        .select_related("persona", "unita")
        .order_by("persona__cognome", "persona__nome")
    )
    visti: set[int] = set()
    righe = []
    termine = scadenza()
    oggi = timezone.localdate()
    for appartenenza in membri:
        persona = appartenenza.persona
        if persona.pk in visti or not persona.codice_socio:
            continue
        visti.add(persona.pk)
        if not policy.puo_gestire_privacy(user, persona):
            continue
        situazione = stato(persona)
        if situazione.a_posto:
            continue
        righe.append(
            {
                "persona_id": persona.pk,
                "nome": persona.nome,
                "cognome": persona.cognome,
                "unita": str(appartenenza.unita),
                "stato": situazione.stato,
                "testo": situazione.testo,
                # Past the year's deadline (DEC-455); a joining has its own.
                "scaduta": termine is not None
                and oggi > termine.data
                and not in_iscrizione(persona),
            }
        )
    return righe


def destinatari(persona: Persona) -> list[str]:
    """Who fills the form in: the adult member, or the parents with parental responsibility."""
    if persona.e_minorenne():
        chi = [
            t.tutore
            for t in persona.tutori.filter(responsabilita_genitoriale=True).select_related(
                "tutore__utente"
            )
        ]
    else:
        chi = [persona]
    indirizzi = []
    for p in chi:
        email = p.email or (p.utente.email if p.utente_id else "")
        if email and email not in indirizzi:
            indirizzi.append(email)
    return indirizzi


def manda_promemoria(persone: list[Persona]) -> dict:
    from django.conf import settings

    from apps.impostazioni.email import invia

    inviate, senza = 0, []
    for persona in persone:
        if stato(persona).a_posto:
            continue
        indirizzi = destinatari(persona)
        if not indirizzi:
            senza.append(f"{persona.nome} {persona.cognome}")
            continue
        inviate += invia(
            "privacy_da_compilare",
            {
                "Persona": f"{persona.nome} {persona.cognome}",
                "Link": f"{settings.FRONTEND_URL}/persone/{persona.pk}/privacy",
            },
            indirizzi,
        )
    return {"inviate": inviate, "senza_indirizzo": senza}


# --- The deadline of the year (DEC-455) -------------------------------------------------------


def scadenza(anno: AnnoAssociativo | None = None) -> ScadenzaPrivacy | None:
    anno = anno or AnnoAssociativo.corrente()
    return ScadenzaPrivacy.objects.filter(anno=anno.anno_fine).first()


def fissa_scadenza(data, chi: Persona | None) -> ScadenzaPrivacy | None:
    """The deadline of the current associative year; None takes it away."""
    anno = AnnoAssociativo.corrente()
    if data is None:
        ScadenzaPrivacy.objects.filter(anno=anno.anno_fine).delete()
        return None
    if not anno.inizio <= data <= anno.fine:
        raise ValidationError(
            f"La scadenza va nell'anno associativo {anno.etichetta}: "
            f"dal {anno.inizio:%d/%m/%Y} al {anno.fine:%d/%m/%Y}."
        )
    oggetto, _ = ScadenzaPrivacy.objects.update_or_create(
        anno=anno.anno_fine, defaults={"data": data, "fissata_da": chi}
    )
    return oggetto


def in_iscrizione(persona: Persona) -> bool:
    """Joined from the app and still completing it: the joining's own deadline counts
    (DEC-125), not the year's."""
    from apps.iscrizioni.models import DA_COMPLETARE

    return persona.iscrizioni.filter(stato__in=DA_COMPLETARE).exists()


def soggetto_a_scadenza(persona: Persona) -> bool:
    """Who the year's deadline and its reminders are for: not a capo, who has no form
    (DEC-458)."""
    return not stato(persona).a_posto and not in_iscrizione(persona) and not e_capo(persona)


def scaduta(persona: Persona, oggi=None) -> bool:
    """Past the year's deadline and still without the privacy (DEC-455)."""
    s = scadenza()
    oggi = oggi or timezone.localdate()
    return s is not None and oggi > s.data and soggetto_a_scadenza(persona)


def promemoria_scadenza(oggi=None) -> int:
    """A week before the year's deadline and on the day (DEC-455): an email to the adult
    member, or the parents of a minor, of every active member who still needs the privacy.
    Run daily (`manage.py promemoria_privacy`)."""
    from datetime import timedelta

    from django.conf import settings

    from apps.anagrafica.models import Appartenenza
    from apps.impostazioni.email import invia

    oggi = oggi or timezone.localdate()
    termine = scadenza(AnnoAssociativo.da_data(oggi))
    if termine is None or oggi not in (termine.data - timedelta(days=7), termine.data):
        return 0
    inviate = 0
    persone = Persona.objects.filter(
        pk__in=Appartenenza.objects.attive(oggi).values("persona_id"), codice_socio__isnull=False
    ).distinct()
    for persona in persone:
        if not persona.codice_socio or not soggetto_a_scadenza(persona):
            continue
        indirizzi = destinatari(persona)
        if not indirizzi:
            continue
        inviate += invia(
            "privacy_in_scadenza",
            {
                "Persona": f"{persona.nome} {persona.cognome}",
                "Scadenza": f"{termine.data:%d/%m/%Y}",
                "Link": f"{settings.FRONTEND_URL}/persone/{persona.pk}/privacy",
            },
            indirizzi,
        )
    return inviate
