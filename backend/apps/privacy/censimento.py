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
from .models import CensimentoSocio, ModoPrivacy


def _quota(persona: Persona, anno: int) -> str:
    """PAGATA, DA_PAGARE, or NESSUNA when no census fee was issued to them this year."""
    from apps.quote.models import CategoriaQuota, Quota

    quote = list(
        Quota.objects.valide().filter(
            persona=persona, tipo__categoria=CategoriaQuota.CENSIMENTO, tipo__anno=anno
        )
    )
    if not quote:
        return "NESSUNA"
    return "PAGATA" if all(q.residuo <= 0 for q in quote) else "DA_PAGARE"


def _scheda(persona: Persona) -> dict:
    """Filled in or not, and the day of the paper signature: never the health data."""
    from apps.sanitaria.models import InformazioniSanitarie

    info = InformazioniSanitarie.objects.filter(persona=persona).first()
    return {"compilata": info is not None, "firmata_il": info.firmata_il if info else None}


def membri() -> list[tuple[Persona, str, bool]]:
    """Everyone in the group today, with the unit shown and whether a capo: also who is still
    «S» in the last export and who joined from the app with a provisional code. A ragazzo's
    unit is shown rather than the Co.Ca."""
    persone: dict[int, Persona] = {}
    unita: dict[int, str] = {}
    capi: set[int] = set()
    for a in (
        Appartenenza.objects.attive()
        .select_related("persona", "unita")
        .order_by("persona__cognome", "persona__nome")
    ):
        persone.setdefault(a.persona_id, a.persona)
        if a.ruolo == RuoloAppartenenza.CAPO:
            capi.add(a.persona_id)
        if a.persona_id not in unita or a.unita.tipo != TipoUnita.COMUNITA_CAPI:
            unita[a.persona_id] = str(a.unita)
    return [(p, unita[pk], pk in capi) for pk, p in persone.items()]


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
    quota = _quota(persona, anno)
    caricato = bool(record and record.caricato_su_buonastrada)
    da_completare = (
        not situazione.a_posto
        or quota != "PAGATA"
        or (modo == ModoPrivacy.CARTACEA and not caricato)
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
        "quota": quota,
        "scheda": _scheda(persona),
        "da_completare": da_completare,
    }


def tabella() -> dict:
    anno = AnnoAssociativo.corrente()
    return {
        "anno": anno.etichetta,
        "righe": [riga(p, u, c, anno.anno_fine) for p, u, c in membri()],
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
        record.aggiornato_da = utente
        record.save()
