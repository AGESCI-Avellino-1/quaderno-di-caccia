"""The privacy of the members (DEC-447)."""

from datetime import date, datetime

from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.text import slugify
from ninja import File, Router, Schema
from ninja.errors import HttpError
from ninja.files import UploadedFile
from ninja.responses import Status

from apps.anagrafica.models import Persona
from apps.organizzazione.models import Unita
from apps.permessi import policy
from apps.permessi.models import Azione, Categoria, registra_accessi

from . import servizi
from .models import ModuloPrivacy, PrivacyFirmata, TipoModulo

router = Router(tags=["privacy"])


def _da_gestire(request, persona_id: int) -> Persona:
    persona = get_object_or_404(Persona, pk=persona_id)
    if not policy.puo_gestire_privacy(request.auth, persona):
        if policy.livello_accesso(request.auth, persona) == policy.LivelloAccesso.NESSUNO:
            raise HttpError(404, "Persona non trovata.")
        raise HttpError(403, "La privacy la segnano lo staff dell'unità e i capigruppo.")
    return persona


@router.post("/persone/{persona_id}/privacy-buonastrada", response={204: None})
def segna_su_buonastrada(request, persona_id: int):
    """«Privacy compilata su BuonaStrada», when the export does not say (DEC-447)."""
    persona = _da_gestire(request, persona_id)
    try:
        servizi.segna_su_buonastrada(persona, policy.persona_di(request.auth))
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    return Status(204, None)


@router.delete("/persone/{persona_id}/privacy-buonastrada", response={204: None})
def togli_segno(request, persona_id: int):
    servizi.togli_segno(_da_gestire(request, persona_id))
    return Status(204, None)


# --- The forms in Modulistica (block 2) ------------------------------------------------------


class ModuloOut(Schema):
    tipo: str
    nome: str
    # A group's form instead of the app's: given blank, not filled in.
    del_gruppo: bool
    caricato_il: datetime | None


def _modulo_out(tipo: str) -> dict:
    del_gruppo = ModuloPrivacy.objects.filter(tipo=tipo).first()
    return {
        "tipo": tipo,
        "nome": TipoModulo(tipo).label,
        "del_gruppo": del_gruppo is not None,
        "caricato_il": del_gruppo.creato_il if del_gruppo else None,
    }


def _tipo(tipo: str) -> str:
    if tipo not in TipoModulo.values:
        raise HttpError(404, "Modulo non trovato.")
    return tipo


def _pdf(contenuto: bytes, nome: str) -> HttpResponse:
    risposta = HttpResponse(contenuto, content_type="application/pdf")
    risposta["Content-Disposition"] = f'attachment; filename="{nome}"'
    risposta["Cache-Control"] = "no-store"
    return risposta


@router.get("/privacy/moduli", response=list[ModuloOut])
def moduli(request):
    if not policy.puo_vedere_modulistica_privacy(request.auth):
        raise HttpError(403, "I moduli privacy li vedono i capi.")
    return [_modulo_out(t) for t in TipoModulo.values]


@router.get("/privacy/moduli/{tipo}/vuoto")
def modulo_vuoto(request, tipo: str):
    """The blank form: the group's, or the app's own."""
    if not policy.puo_vedere_modulistica_privacy(request.auth):
        raise HttpError(403, "I moduli privacy li vedono i capi.")
    return _pdf(servizi.modulo_vuoto(_tipo(tipo)), f"privacy-{tipo.lower()}.pdf")


@router.post("/privacy/moduli/{tipo}", response=ModuloOut)
def carica_modulo(request, tipo: str, file: File[UploadedFile]):
    """A newer AGESCI revision out before the release (DEC-447): given blank."""
    if not policy.puo_cambiare_moduli_privacy(request.auth):
        raise HttpError(403, "I moduli privacy li cambiano i capigruppo.")
    try:
        servizi.carica_modulo(_tipo(tipo), file.read(), request.auth)
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    return _modulo_out(tipo)


@router.delete("/privacy/moduli/{tipo}", response=ModuloOut)
def torna_al_modulo_dell_app(request, tipo: str):
    if not policy.puo_cambiare_moduli_privacy(request.auth):
        raise HttpError(403, "I moduli privacy li cambiano i capigruppo.")
    servizi.togli_modulo_del_gruppo(_tipo(tipo))
    return _modulo_out(tipo)


@router.get("/persone/{persona_id}/privacy/modulo")
def modulo_da_compilare(request, persona_id: int):
    """The form the member needs, already filled in with what the app knows (DEC-447); the
    other parent writes their own data by hand (DEC-580)."""
    persona = get_object_or_404(Persona, pk=persona_id)
    if not policy.compila_privacy(request.auth, persona):
        raise HttpError(404, "Persona non trovata.")
    if not persona.codice_socio:
        raise HttpError(400, "Il modulo privacy è dei soci.")
    tipo = servizi.tipo_richiesto(persona)
    contenuto = servizi.modulo_compilato(
        tipo,
        persona,
        lambda genitore: policy.vede_recapiti_del_genitore(request.auth, genitore, persona),
    )
    return _pdf(contenuto, "modulo-privacy.pdf")


# --- The signed forms (block 3) --------------------------------------------------------------


class FirmataOut(Schema):
    id: int
    tipo: str
    tipo_nome: str
    stato: str
    stato_nome: str
    caricata_il: datetime
    verificata_il: datetime | None
    verificata_da: str | None
    motivo_rifiuto: str
    consenso_foto: bool | None
    consenso_commerciale: bool | None


class PrivacyOut(Schema):
    stato: str
    a_posto: bool
    testo: str
    tipo: str
    tipo_nome: str
    # Whether the form given is filled in (the app's own) or blank (the group's).
    compilato: bool
    firmate: list[FirmataOut]
    puo_verificare: bool
    cartacea: bool = True


class VerificaIn(Schema):
    valida: bool
    motivo: str = ""
    consenso_foto: bool | None = None
    consenso_commerciale: bool | None = None


def _firmata_out(f: PrivacyFirmata) -> dict:
    return {
        "id": f.pk,
        "tipo": f.tipo,
        "tipo_nome": f.get_tipo_display(),
        "stato": f.stato,
        "stato_nome": f.get_stato_display(),
        "caricata_il": f.creato_il,
        "verificata_il": f.verificata_il,
        "verificata_da": str(f.verificata_da) if f.verificata_da else None,
        "motivo_rifiuto": f.motivo_rifiuto,
        "consenso_foto": f.consenso_foto,
        "consenso_commerciale": f.consenso_commerciale,
    }


def _da_compilare(request, persona_id: int) -> Persona:
    persona = get_object_or_404(Persona, pk=persona_id)
    if not policy.compila_privacy(request.auth, persona) or not persona.codice_socio:
        raise HttpError(404, "Persona non trovata.")
    return persona


def _privacy_out(request, persona: Persona) -> dict:
    stato = servizi.stato(persona)
    return {
        "stato": stato.stato,
        "a_posto": stato.a_posto,
        "testo": stato.testo,
        "tipo": stato.tipo,
        "tipo_nome": TipoModulo(stato.tipo).label,
        "compilato": not ModuloPrivacy.objects.filter(tipo=stato.tipo).exists(),
        "firmate": [
            _firmata_out(f) for f in persona.privacy_firmate.select_related("verificata_da")
        ],
        "puo_verificare": policy.puo_gestire_privacy(request.auth, persona),
        # A capo does it online, never on paper (DEC-458).
        "cartacea": not servizi.e_capo(persona),
    }


@router.get("/persone/{persona_id}/privacy", response=PrivacyOut)
def privacy_persona(request, persona_id: int):
    """What the member, their parents or the staff need to fill in and check (DEC-447)."""
    return _privacy_out(request, _da_compilare(request, persona_id))


@router.post("/persone/{persona_id}/privacy/firmata", response={201: PrivacyOut})
def carica_firmata(request, persona_id: int, file: File[list[UploadedFile]]):
    """The signed form: one PDF, or the photos of the pages joined into one PDF."""
    persona = _da_compilare(request, persona_id)
    try:
        servizi.carica_firmata(persona, [f.read() for f in file], request.auth)
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    return Status(201, _privacy_out(request, persona))


def _firmata(request, firmata_id: int) -> PrivacyFirmata:
    firmata = get_object_or_404(PrivacyFirmata.objects.select_related("persona"), pk=firmata_id)
    if not policy.puo_gestire_privacy(request.auth, firmata.persona):
        raise HttpError(404, "Modulo non trovato.")
    return firmata


@router.get("/privacy/firmate/{firmata_id}/file")
def file_firmata(request, firmata_id: int):
    """The signed form, to the unit staff and the capigruppo only; every opening goes in the
    access log (DEC-101)."""
    firmata = _firmata(request, firmata_id)
    registra_accessi(request, [firmata.persona], Categoria.MODULI, Azione.LETTURA)
    with firmata.file.open("rb") as file:
        contenuto = file.read()
    risposta = HttpResponse(contenuto, content_type="application/pdf")
    risposta["Content-Disposition"] = f'inline; filename="privacy-{firmata.pk}.pdf"'
    risposta["Cache-Control"] = "no-store"
    return risposta


@router.post("/privacy/firmate/{firmata_id}/verifica", response=PrivacyOut)
def verifica(request, firmata_id: int, dati: VerificaIn):
    firmata = _firmata(request, firmata_id)
    try:
        servizi.verifica(
            firmata,
            policy.persona_di(request.auth),
            request.auth,
            valida=dati.valida,
            motivo=dati.motivo,
            consenso_foto=dati.consenso_foto,
            consenso_commerciale=dati.consenso_commerciale,
        )
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    return _privacy_out(request, firmata.persona)


# --- The list for the capi and the reminder (block 4) ---------------------------------------


class SenzaPrivacyOut(Schema):
    persona_id: int
    nome: str
    cognome: str
    unita: str
    stato: str
    testo: str
    # Past the year's deadline (DEC-455).
    scaduta: bool = False


class ScadenzaOut(Schema):
    # The associative year, e.g. 2025/26.
    anno: str
    data: date | None
    puo_fissare: bool


class ScadenzaIn(Schema):
    # None takes the deadline away.
    data: date | None = None


def _scadenza_out(request) -> dict:
    from apps.core.anno import AnnoAssociativo

    s = servizi.scadenza()
    return {
        "anno": AnnoAssociativo.corrente().etichetta,
        "data": s.data if s else None,
        "puo_fissare": policy.puo_fissare_scadenza_privacy(request.auth),
    }


@router.get("/privacy/scadenza", response=ScadenzaOut)
def scadenza(request):
    """The day by which the privacy of the current year is due (DEC-455): for the capi."""
    if not policy.e_capo(request.auth):
        raise HttpError(403, "La scadenza della privacy la vedono i capi.")
    return _scadenza_out(request)


@router.put("/privacy/scadenza", response=ScadenzaOut)
def fissa_scadenza(request, dati: ScadenzaIn):
    if not policy.puo_fissare_scadenza_privacy(request.auth):
        raise HttpError(403, "La scadenza della privacy la fissano i capigruppo.")
    try:
        servizi.fissa_scadenza(dati.data, policy.persona_di(request.auth))
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    return _scadenza_out(request)


class PromemoriaIn(Schema):
    persone: list[int]


class PromemoriaOut(Schema):
    inviate: int
    # Who has no address to write to: to ask in person.
    senza_indirizzo: list[str]


@router.get("/privacy/elenco", response=list[SenzaPrivacyOut])
def senza_privacy(request):
    """The members without the privacy in order that this user manages (DEC-447)."""
    return servizi.senza_privacy(request.auth)


@router.post("/privacy/promemoria", response=PromemoriaOut)
def promemoria(request, dati: PromemoriaIn):
    """An email to the adult member, or the parents of a minor, chosen by the capo."""
    persone = list(Persona.objects.filter(pk__in=dati.persone))
    if len(persone) != len(set(dati.persone)) or not all(
        policy.puo_gestire_privacy(request.auth, p) for p in persone
    ):
        raise HttpError(403, "Puoi mandare il promemoria solo ai soci di cui segui la privacy.")
    return servizi.manda_promemoria(persone)


# --- The census table (DEC-458) ---------------------------------------------------------------


class SchedaCensimento(Schema):
    compilata: bool
    firmata_il: date | None = None
    documenti_da_verificare: int = 0


class RigaCensimento(Schema):
    persona_id: int
    nome: str
    cognome: str
    unita: str
    capo: bool
    codice_socio: str | None = None
    provvisorio: bool
    privacy_a_posto: bool
    privacy_testo: str
    # DIGITALE, CARTACEA, or empty when not chosen yet.
    modo: str
    digitale_completata: bool
    # GESTIONE DIGITALE = True from the export: completed, not to be switched off by hand.
    digitale_da_export: bool
    # The signed form in the app: VALIDA, DA_VERIFICARE, RIFIUTATA, or None.
    modulo: str | None = None
    caricato_su_buonastrada: bool
    # The member's data entered there this year (DEC-548); from the export: not to switch off.
    inserito_su_buonastrada: bool
    inserito_da_export: bool
    # PAGATA, DA_PAGARE, NESSUNA.
    quota: str
    scheda: SchedaCensimento
    da_completare: bool


class RiepilogoCensimento(Schema):
    """A summary in PDF the user may download (DEC-551); no unit = the whole group."""

    nome: str
    unita: int | None = None
    collegata: bool = False
    # The Comunità Capi alone (DEC-552).
    capi: bool = False


class CensimentoOut(Schema):
    anno: str
    # False for a staff, who reads its units' rows only (DEC-516).
    puo_modificare: bool = True
    riepiloghi: list[RiepilogoCensimento] = []
    righe: list[RigaCensimento]


class ModificaCensimento(Schema):
    persona_id: int
    modo: str = ""
    digitale_completata: bool = False
    caricato_su_buonastrada: bool = False
    inserito_su_buonastrada: bool | None = None


class CensimentoIn(Schema):
    righe: list[ModificaCensimento]


@router.get("/censimento", response=CensimentoOut)
def tabella_censimento(request):
    """The census of the year, member by member (DEC-458): the capigruppo and the delegate;
    a staff reads its units' rows (DEC-516)."""
    from . import censimento

    unita = policy.unita_censimento(request.auth)
    if unita is not None and not unita:
        raise HttpError(403, "Il censimento lo seguono i capigruppo e il delegato censimenti.")
    return censimento.tabella(unita)


@router.get("/censimento.xlsx")
def scarica_censimento(request):
    """The whole group's census for the Comunità Capi (DEC-536): who changes the table, never
    a staff. Never stored."""
    from . import censimento, esportazione

    if not policy.puo_gestire_censimento(request.auth):
        raise HttpError(
            403, "Il file del censimento lo scaricano i capigruppo e il delegato censimenti."
        )
    oggi = timezone.localdate()
    risposta = HttpResponse(
        esportazione.xlsx(censimento.tabella(), oggi),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    risposta["Content-Disposition"] = f'attachment; filename="censimento-{oggi.isoformat()}.xlsx"'
    return risposta


@router.get("/censimento.pdf")
def scarica_riepilogo_censimento(
    request, unita: int | None = None, collegata: bool = False, capi: bool = False
):
    """Fees, forms and account of each member (DEC-551): the ragazzi of a unit, with the linked
    one if asked, the whole group with the capi, or the capi alone (DEC-552). Never stored."""
    from . import riepilogo

    scelte = None
    if unita is not None and capi:
        raise HttpError(400, "Scegli un'unità oppure la Comunità Capi.")
    if unita is not None:
        scelta = get_object_or_404(Unita.objects.select_related("collegata_a"), pk=unita)
        scelte = riepilogo.con_collegata(scelta) if collegata else [scelta]
    if not policy.puo_scaricare_riepilogo_censimento(request.auth, scelte):
        raise HttpError(
            403,
            "Il riepilogo di un'unità lo scarica il suo staff; quello del gruppo e dei capi i "
            "capigruppo e il delegato censimenti.",
        )
    risposta = HttpResponse(riepilogo.pdf(scelte, solo_capi=capi), content_type="application/pdf")
    di_chi = "-".join(slugify(str(u)) for u in scelte) if scelte else "gruppo"
    if capi:
        di_chi = "comunita-capi"
    nome = f"censimento-{di_chi}-{timezone.localdate().isoformat()}.pdf"
    risposta["Content-Disposition"] = f'attachment; filename="{nome}"'
    return risposta


@router.get("/censimento-buonastrada.xlsx")
def scarica_per_buonastrada(request):
    """The data of who has completed the census, to enter on BuonaStrada, what changed since the
    last import in evidence (DEC-548): the capigruppo and the delegate. In the access log."""
    from . import per_buonastrada

    if not policy.puo_gestire_censimento(request.auth):
        raise HttpError(
            403, "Il file per BuonaStrada lo scaricano i capigruppo e il delegato censimenti."
        )
    righe, ultimo = per_buonastrada.righe()
    persone = {r["persona"].pk: r["persona"] for r in righe}
    persone |= {t.tutore_id: t.tutore for r in righe for t in r["tutele"]}
    oggi = timezone.localdate()
    contenuto = per_buonastrada.xlsx(righe, ultimo, oggi)
    registra_accessi(request, list(persone.values()), Categoria.ISCRIZIONI, Azione.ESPORTAZIONE)
    risposta = HttpResponse(
        contenuto,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    nome = f"per-buonastrada-{oggi.isoformat()}.xlsx"
    risposta["Content-Disposition"] = f'attachment; filename="{nome}"'
    return risposta


@router.put("/censimento", response=CensimentoOut)
def salva_censimento(request, dati: CensimentoIn):
    from . import censimento

    if not policy.puo_gestire_censimento(request.auth):
        raise HttpError(403, "Il censimento lo seguono i capigruppo e il delegato censimenti.")
    if len(dati.righe) > 1000:
        raise HttpError(400, "Troppe righe insieme.")
    try:
        censimento.salva([r.dict() for r in dati.righe], request.auth)
    except ValidationError as errore:
        raise HttpError(400, " ".join(errore.messages)) from errore
    return censimento.tabella()


# --- The documents waiting for a check, one after the other (DEC-516) -----------------------


class DocumentoDaVerificare(Schema):
    # PRIVACY = a signed privacy form; SANITARIO = a scan of the medical form.
    genere: str
    id: int
    persona_id: int
    nome: str
    cognome: str
    unita: str
    # The kind of form or scan, as the families see it.
    documento: str
    # Only for a scan: TESSERA, DOCUMENTO, DOC_GENITORE, SCHEDA (asks the signature's day).
    tipo: str
    nome_file: str
    tipo_contenuto: str
    caricato_il: datetime
    # A scan: the medical form exists in the app (the signed form is confirmed on it,
    # DEC-517), and this user may transcribe it.
    scheda_compilata: bool = True
    puo_trascrivere: bool = False


class DocumentiDaVerificare(Schema):
    documenti: list[DocumentoDaVerificare]
    # The group's Drive is linked: a scan may be saved there.
    drive: bool


@router.get("/documenti-da-verificare", response=DocumentiDaVerificare)
def documenti_da_verificare(request):
    """What this user may check, the oldest first: no file is read here, so no access log."""
    from apps.archivio import drive

    from . import documenti

    return {"documenti": documenti.da_verificare(request.auth), "drive": drive.configurato()}
