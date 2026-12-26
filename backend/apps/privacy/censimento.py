"""The census table (DEC-458): for every member in the group today, the way their privacy goes
to BuonaStrada this year, the census fee and the medical form. Read and changed by the
capigruppo and the census delegate (`policy.puo_gestire_censimento`); one save for many rows."""

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.anagrafica.models import Appartenenza, Persona, RuoloAppartenenza
from apps.anagrafica.servizi import e_codice_provvisorio
from apps.core.anno import AnnoAssociativo
from apps.organizzazione.models import TipoUnita

from . import servizi
from .models import CensimentoSocio, ModoPrivacy, StatoFirmata

# The state of a row in the Excel file (DEC-541), which gives it its colour.
COMPLETATO = "COMPLETATO"
INIZIATO = "INIZIATO"
NON_INIZIATO = "NON_INIZIATO"
SENZA_ACCOUNT = "SENZA_ACCOUNT"

DA_CARICARE = "caricare la privacy su BuonaStrada"


def _quota(persona: Persona, anno: int) -> tuple[str, bool, bool]:
    """PAGATA, DA_PAGARE, or NESSUNA when no census fee was issued to them this year; whether
    what is left to pay was reported as paid and waits for the group's check; and whether the
    family has paid or reported anything yet."""
    from apps.quote import segnalazioni
    from apps.quote.models import CategoriaQuota, Quota

    quote = list(
        Quota.objects.valide().filter(
            persona=persona, tipo__categoria=CategoriaQuota.CENSIMENTO, tipo__anno=anno
        )
    )
    if not quote:
        return "NESSUNA", False, False
    dovute = [q for q in quote if q.residuo > 0]
    if not dovute:
        return "PAGATA", False, True
    in_verifica = segnalazioni.in_verifica(dovute)
    mossa = bool(in_verifica) or any(q.pagato > 0 for q in quote)
    return "DA_PAGARE", len(in_verifica) == len(dovute), mossa


def _scheda(persona: Persona) -> dict:
    """Filled in or not, and the day of the paper signature: never the health data."""
    from apps.sanitaria.models import InformazioniSanitarie

    info = InformazioniSanitarie.objects.filter(persona=persona).first()
    return {
        "compilata": info is not None,
        "firmata_il": info.firmata_il if info else None,
        # Scans uploaded and still to check (DEC-516): how many, never what they say.
        "documenti_da_verificare": persona.allegati_sanitari.filter(verificato_il__isnull=True)
        .exclude(file="")
        .count(),
    }


def membri(solo_unita: set[int] | None = None) -> list[tuple[Persona, str, bool]]:
    """Everyone in the group today, with the unit shown and whether a capo: also who is still
    «S» in the last export and who joined from the app with a provisional code. A ragazzo's
    unit is shown rather than the Co.Ca. With `solo_unita`, only the members of those units
    (a staff's rows, DEC-516)."""
    persone: dict[int, Persona] = {}
    unita: dict[int, str] = {}
    capi: set[int] = set()
    dentro: set[int] = set()
    for a in (
        Appartenenza.objects.attive()
        .select_related("persona", "unita")
        .order_by("persona__cognome", "persona__nome")
    ):
        persone.setdefault(a.persona_id, a.persona)
        if solo_unita is None or a.unita_id in solo_unita:
            dentro.add(a.persona_id)
        if a.ruolo == RuoloAppartenenza.CAPO:
            capi.add(a.persona_id)
        if a.persona_id not in unita or a.unita.tipo != TipoUnita.COMUNITA_CAPI:
            unita[a.persona_id] = str(a.unita)
    return [(p, unita[pk], pk in capi) for pk, p in persone.items() if pk in dentro]


def _mancanze(
    situazione: servizi.StatoPrivacy,
    modo: str,
    rifiutata: bool,
    caricato: bool,
    quota: str,
    quota_in_verifica: bool,
) -> tuple[list[str], list[str]]:
    """What is still missing: from the family (or the adult member), and from the group
    (DEC-536). A row is to complete when either has something."""
    famiglia: list[str] = []
    gruppo: list[str] = []
    if not situazione.a_posto:
        if situazione.stato == "DA_VERIFICARE":
            gruppo.append("verificare il modulo della privacy")
        elif modo == ModoPrivacy.DIGITALE:
            famiglia.append("completare la gestione digitale della privacy su BuonaStrada")
        elif rifiutata:
            famiglia.append("ricaricare il modulo della privacy (rifiutato)")
        elif modo == ModoPrivacy.CARTACEA:
            famiglia.append("caricare il modulo della privacy firmato")
        else:
            famiglia.append("fare la privacy (modulo firmato o gestione digitale)")
    elif modo == ModoPrivacy.CARTACEA and not caricato:
        gruppo.append(DA_CARICARE)
    if quota == "NESSUNA":
        gruppo.append("emettere la quota di censimento")
    elif quota == "DA_PAGARE" and quota_in_verifica:
        gruppo.append("verificare il pagamento della quota già segnalato")
    elif quota == "DA_PAGARE":
        famiglia.append("pagare la quota di censimento")
    return famiglia, gruppo


def _ha_account(persona: Persona) -> bool:
    """Who completes the census can enter the app: the adult member themself, for a minor at
    least one parent with parental responsibility (DEC-541)."""
    if persona.e_minorenne():
        return persona.tutori.filter(
            responsabilita_genitoriale=True, tutore__utente__is_active=True
        ).exists()
    return persona.utente_id is not None and persona.utente.is_active


def _stato(persona: Persona, famiglia: list[str], gruppo: list[str], iniziato: bool) -> str:
    """Completed also when only the upload to BuonaStrada is left: the file tells the group who
    is ready for it (DEC-542). The missing account counts only while the family still has
    something to do (DEC-541)."""
    if not famiglia and all(m == DA_CARICARE for m in gruppo):
        return COMPLETATO
    if famiglia and not _ha_account(persona):
        return SENZA_ACCOUNT
    return INIZIATO if iniziato else NON_INIZIATO


def riga(persona: Persona, unita: str, capo: bool, anno: int) -> dict:
    record = persona.censimenti.filter(anno=anno).first()
    situazione = servizi.stato(persona)
    firmata = servizi.ultima_firmata(persona)
    da_export = persona.gestione_digitale is True
    if record and record.modo:
        modo = record.modo
    elif capo or da_export:
        modo = ModoPrivacy.DIGITALE
    elif firmata is not None:
        modo = ModoPrivacy.CARTACEA
    else:
        modo = ""
    quota, quota_in_verifica, quota_mossa = _quota(persona, anno)
    caricato = bool(record and record.caricato_su_buonastrada)
    inserito_da_export = (persona.censito_nel or 0) >= anno
    manca_famiglia, manca_gruppo = _mancanze(
        situazione,
        modo,
        firmata is not None and firmata.stato == StatoFirmata.RIFIUTATA,
        caricato,
        quota,
        quota_in_verifica,
    )
    return {
        "persona_id": persona.pk,
        "nome": persona.nome,
        "cognome": persona.cognome,
        "unita": unita,
        "capo": capo,
        "codice_socio": persona.codice_socio,
        "provvisorio": e_codice_provvisorio(persona.codice_socio),
        "privacy_a_posto": situazione.a_posto,
        "privacy_testo": situazione.testo,
        "modo": modo,
        "digitale_completata": da_export or bool(record and record.digitale_completata),
        "digitale_da_export": da_export,
        "modulo": firmata.stato if firmata else None,
        "caricato_su_buonastrada": caricato,
        "inserito_su_buonastrada": inserito_da_export
        or bool(record and record.inserito_su_buonastrada),
        "inserito_da_export": inserito_da_export,
        "quota": quota,
        "scheda": _scheda(persona),
        "da_completare": bool(manca_famiglia or manca_gruppo),
        # Only for the Excel file (DEC-536, DEC-541): the page does not get them.
        "stato": _stato(
            persona,
            manca_famiglia,
            manca_gruppo,
            situazione.a_posto or firmata is not None or quota_mossa,
        ),
        "manca_famiglia": manca_famiglia,
        "manca_gruppo": manca_gruppo,
    }


def tabella(solo_unita: set[int] | None = None) -> dict:
    """Every member, or a staff's units only, read only (DEC-516)."""
    from . import riepilogo

    anno = AnnoAssociativo.corrente()
    return {
        "anno": anno.etichetta,
        "puo_modificare": solo_unita is None,
        "riepiloghi": riepilogo.scelte(solo_unita),
        "righe": [riga(p, u, c, anno.anno_fine) for p, u, c in membri(solo_unita)],
    }


@transaction.atomic
def salva(modifiche: list[dict], utente) -> None:
    """One save for many rows: the way, digital completed, entered on BuonaStrada."""
    anno = AnnoAssociativo.corrente().anno_fine
    nel_gruppo = {p.pk: c for p, _, c in membri()}
    for m in modifiche:
        persona_id = m["persona_id"]
        if persona_id not in nel_gruppo:
            raise ValidationError("Alcune persone non sono nel gruppo.")
        modo = m.get("modo") or ""
        if modo not in ("", *ModoPrivacy.values):
            raise ValidationError("Scegli gestione digitale o cartacea.")
        if nel_gruppo[persona_id] and modo == ModoPrivacy.CARTACEA:
            raise ValidationError("I capi hanno solo la gestione digitale.")
        record, _ = CensimentoSocio.objects.get_or_create(persona_id=persona_id, anno=anno)
        record.modo = modo
        record.digitale_completata = modo == ModoPrivacy.DIGITALE and bool(
            m.get("digitale_completata")
        )
        record.caricato_su_buonastrada = modo == ModoPrivacy.CARTACEA and bool(
            m.get("caricato_su_buonastrada")
        )
        # None: from a page not updated yet, which does not know the mark (DEC-548).
        if m.get("inserito_su_buonastrada") is not None:
            record.inserito_su_buonastrada = m["inserito_su_buonastrada"]
        record.aggiornato_da = utente
        record.save()
